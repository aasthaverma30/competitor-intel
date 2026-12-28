"""Runs one research step through headless Claude Code (`claude -p`).

Claude Code brings its own login, web search/fetch, and whatever MCP connectors the user
has (Apify, Firecrawl) plus the local `agent-reach` CLI. Each step gets a prompt and a
JSON Schema; the answer comes back as `structured_output`.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

CLAUDE = shutil.which("claude") or "claude"

RESEARCH_TOOLS = [
    "WebSearch",
    "WebFetch",
    "ToolSearch",
    "mcp__claude_ai_Firecrawl",
    "Bash(agent-reach:*)",
    "Bash(agent-reach *)",
    "PowerShell(agent-reach *)",
]
APIFY_TOOLS = ["mcp__claude_ai_Apify"]
BLOCKED_TOOLS = ["Write", "Edit", "NotebookEdit", "Agent", "Task"]


class Cancelled(Exception):
    pass


@dataclass
class StepResult:
    data: dict | None
    cost_usd: float = 0.0
    turns: int = 0
    error: str | None = None
    tool_calls: list[str] = field(default_factory=list)


def _describe_tool(name: str, args: dict) -> str:
    short = name.replace("mcp__claude_ai_", "").replace("__", ": ")
    for key in ("query", "url", "actor", "command", "q", "search", "actorId"):
        if key in args and args[key]:
            val = args[key]
            if not isinstance(val, str):
                val = json.dumps(val)[:120]
            return f"{short} → {val[:140]}"
    if "input" in args and isinstance(args["input"], dict):
        return f"{short} → {json.dumps(args['input'])[:140]}"
    return short


def run_step(
    prompt: str,
    schema: dict,
    *,
    cwd: Path,
    model: str = "sonnet",
    use_tools: bool = True,
    use_apify: bool = True,
    max_budget_usd: float | None = None,
    timeout_s: int = 1800,
    on_event: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
    procs: list | None = None,
) -> StepResult:
    cwd.mkdir(parents=True, exist_ok=True)
    cmd = [
        CLAUDE, "-p",
        "--model", model,
        "--output-format", "stream-json", "--verbose",
        "--json-schema", json.dumps(schema),
        "--no-session-persistence",
    ]
    blocked = list(BLOCKED_TOOLS)
    if use_tools:
        tools = RESEARCH_TOOLS + (APIFY_TOOLS if use_apify else [])
        cmd += ["--allowedTools", ",".join(tools)]
        if not use_apify:
            blocked.append("mcp__claude_ai_Apify")
    else:
        blocked += ["WebSearch", "WebFetch", "Bash", "PowerShell", "mcp__claude_ai_Apify", "mcp__claude_ai_Firecrawl"]
    cmd += ["--disallowedTools", ",".join(blocked)]
    if max_budget_usd:
        cmd += ["--max-budget-usd", f"{max_budget_usd:.2f}"]

    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    env.pop("CLAUDE_CODE_ENTRYPOINT", None)
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen(
        cmd, cwd=str(cwd), env=env,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", creationflags=flags,
    )
    if procs is not None:
        procs.append(proc)
    try:
        proc.stdin.write(prompt)
        proc.stdin.close()
    except OSError:
        pass

    stderr_buf: list[str] = []
    threading.Thread(target=lambda: stderr_buf.extend(proc.stderr), daemon=True).start()

    started = time.time()
    result_evt: dict | None = None
    tool_calls: list[str] = []
    log_path = cwd / "transcript.jsonl"
    with open(log_path, "a", encoding="utf-8") as log:
        for line in proc.stdout:
            log.write(line)
            if cancel is not None and cancel.is_set():
                proc.kill()
                raise Cancelled()
            if time.time() - started > timeout_s:
                proc.kill()
                return StepResult(None, error=f"timed out after {timeout_s // 60} min", tool_calls=tool_calls)
            try:
                evt = json.loads(line)
            except json.JSONDecodeError:
                continue
            if evt.get("type") == "assistant":
                for block in evt.get("message", {}).get("content", []):
                    if block.get("type") == "tool_use" and block.get("name") not in ("StructuredOutput", "ToolSearch"):
                        desc = _describe_tool(block.get("name", "?"), block.get("input") or {})
                        tool_calls.append(desc)
                        if on_event:
                            on_event(desc)
            elif evt.get("type") == "result":
                result_evt = evt
    proc.wait()
    if cancel is not None and cancel.is_set():
        raise Cancelled()

    if not result_evt:
        err = "".join(stderr_buf)[-600:].strip() or f"claude exited with code {proc.returncode}"
        return StepResult(None, error=err, tool_calls=tool_calls)

    cost = float(result_evt.get("total_cost_usd") or 0)
    data = result_evt.get("structured_output")
    if data is None:
        data = _json_from_text(result_evt.get("result") or "")
    error = None
    if data is None:
        error = (result_evt.get("result") or result_evt.get("subtype") or "no structured output")[:600]
    return StepResult(data, cost, int(result_evt.get("num_turns") or 0), error, tool_calls)


def _json_from_text(text: str) -> dict | None:
    text = text.strip()
    if "```" in text:
        parts = text.split("```")
        for chunk in reversed(parts):
            chunk = chunk.strip()
            if chunk.startswith("json"):
                chunk = chunk[4:]
            try:
                return json.loads(chunk)
            except json.JSONDecodeError:
                continue
    try:
        start, end = text.index("{"), text.rindex("}")
        return json.loads(text[start:end + 1])
    except (ValueError, json.JSONDecodeError):
        return None
