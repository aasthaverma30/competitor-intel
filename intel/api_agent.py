"""Runs one research step through the Claude API (used on Vercel, or anywhere without Claude Code).

Tools: Anthropic's server-side web search + web fetch, and, when APIFY_TOKEN is set, two small
client tools that search the Apify Store and run an actor (ad libraries, social scrapers).
Each step must finish inside one serverless call, so a deadline makes Claude wrap up early.
"""
from __future__ import annotations

import copy
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

import anthropic

from .agent import StepResult, _json_from_text

MODELS = {"opus": "claude-opus-5-6", "sonnet": "claude-sonnet-5-6", "haiku": "claude-haiku-5-5"}
# list prices per 1M tokens (input, output); web search is $10 per 1,000 searches
PRICES = {"claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
FALLBACK_BETA = "server-side-fallback-2026-07-01"

ENV_NOTE = """
Environment for this step (it overrides any tool names mentioned below):
- You have web_search and web_fetch.{apify}
- Firecrawl, agent-reach, Bash and file tools are NOT available here; ignore instructions about them.
- You have a few minutes at most. Search efficiently, then return the JSON.
"""
APIFY_NOTE = " You also have apify_search_actors and apify_run_actor (Apify Store scrapers, e.g. Meta Ad Library, Instagram, TikTok, Trustpilot)."

APIFY_TOOLS = [
    {
        "name": "apify_search_actors",
        "description": "Search the Apify Store for scraper actors. Returns actor ids, titles, descriptions and usage counts. "
                       "Use it to find an actor for an ad library, social platform or review site before running one.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "apify_run_actor",
        "description": "Run an Apify actor and return up to 30 dataset items. Costs the user money: keep inputs small "
                       "(limits of 30 items or fewer). actor_id looks like 'apify/instagram-scraper'. input must follow "
                       "the actor's input schema; if the run fails, the error is returned so you can fix the input once.",
        "input_schema": {"type": "object", "properties": {
            "actor_id": {"type": "string"}, "input": {"type": "object"}}, "required": ["actor_id", "input"]},
    },
]


def _strict(schema: dict) -> dict:
    """Structured outputs need additionalProperties: false on every object."""
    s = copy.deepcopy(schema)

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node.setdefault("additionalProperties", False)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(s)
    return s


def _apify(name: str, args: dict, token: str) -> str:
    try:
        if name == "apify_search_actors":
            q = urllib.parse.urlencode({"search": args.get("query", ""), "limit": 6})
            with urllib.request.urlopen(f"https://api.apify.com/v2/store?{q}", timeout=30) as r:
                items = json.load(r).get("data", {}).get("items", [])
            return json.dumps([{"actor_id": f"{i.get('username')}/{i.get('name')}", "title": i.get("title"),
                                "description": (i.get("description") or "")[:300],
                                "users": (i.get("stats") or {}).get("totalUsers")} for i in items])
        actor = args.get("actor_id", "").replace("/", "~")
        q = urllib.parse.urlencode({"token": token, "timeout": 120, "maxItems": 30, "maxTotalChargeUsd": 0.5})
        req = urllib.request.Request(
            f"https://api.apify.com/v2/acts/{urllib.parse.quote(actor)}/run-sync-get-dataset-items?{q}",
            data=json.dumps(args.get("input") or {}).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=150) as r:
            items = json.load(r)
        return json.dumps(items[:30], ensure_ascii=False)[:60000]
    except urllib.error.HTTPError as e:
        return f"Apify error {e.code}: {e.read()[:500].decode('utf-8', 'replace')}"
    except Exception as e:
        return f"Apify error: {e}"


def _describe(block) -> str:
    inp = getattr(block, "input", None) or {}
    for k in ("query", "url", "actor_id"):
        if inp.get(k):
            return f"{block.name} → {str(inp[k])[:140]}"
    return block.name


def run_step_api(prompt: str, schema: dict, *, model: str = "sonnet", use_tools: bool = True,
                 use_apify: bool = True, deadline_s: float = 240,
                 on_event: Callable[[str], None] | None = None) -> StepResult:
    model_id = MODELS.get(model, model)
    client = anthropic.Anthropic()
    apify_token = os.environ.get("APIFY_TOKEN", "") if use_apify else ""

    tools: list = []
    if use_tools:
        tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": 8},
                 {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": 6}]
        if apify_token:
            tools += APIFY_TOOLS
    system = ENV_NOTE.format(apify=APIFY_NOTE if apify_token else "") if use_tools else \
        "No tools are available for this step: work only from the research data given."
    messages: list = [{"role": "user", "content": prompt}]

    # Try the strictest request first; drop optional features if this model/account rejects them.
    opts = {"format": True, "fallbacks": model_id != "claude-haiku-5-5"}
    started, tool_calls, cost, turns, nudged = time.time(), [], 0.0, 0, False
    final = None
    while True:
        kwargs = dict(model=model_id, max_tokens=32000, system=system, messages=messages,
                      output_config={"effort": "medium"})
        if tools:
            kwargs["tools"] = tools
        if opts["format"]:
            kwargs["output_config"] = {"effort": "medium",
                                       "format": {"type": "json_schema", "schema": _strict(schema)}}
        try:
            if opts["fallbacks"]:
                with client.beta.messages.stream(betas=[FALLBACK_BETA], fallbacks="default", **kwargs) as s:
                    msg = s.get_final_message()
            else:
                with client.messages.stream(**kwargs) as s:
                    msg = s.get_final_message()
        except anthropic.BadRequestError as e:
            if opts["fallbacks"]:
                opts["fallbacks"] = False
            elif opts["format"]:
                opts["format"] = False
                messages[0] = {"role": "user", "content": prompt + "\n\nReturn ONLY one JSON object matching this "
                               f"JSON Schema, no other text:\n{json.dumps(schema)}"}
            else:
                return StepResult(None, cost, turns, f"Claude API rejected the request: {e.message}", tool_calls)
            continue
        except anthropic.AuthenticationError:
            return StepResult(None, cost, turns, "ANTHROPIC_API_KEY is missing or invalid.", tool_calls)
        except anthropic.APIError as e:
            return StepResult(None, cost, turns, f"Claude API error: {e}", tool_calls)

        turns += 1
        u = msg.usage
        pin, pout = PRICES.get(model_id, (4.0, 20.0))
        cost += ((u.input_tokens or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0)) * pin / 1e6 \
            + (getattr(u, "cache_read_input_tokens", 0) or 0) * pin * 0.1 / 1e6 + (u.output_tokens or 0) * pout / 1e6
        stu = getattr(u, "server_tool_use", None)
        if stu is not None:
            cost += (getattr(stu, "web_search_requests", 0) or 0) * 0.01

        results = []
        for b in msg.content:
            if b.type in ("server_tool_use", "tool_use"):
                desc = _describe(b)
                tool_calls.append(desc)
                if on_event:
                    on_event(desc)
            if b.type == "tool_use":
                out = _apify(b.name, b.input or {}, apify_token) if apify_token else "Apify is not configured."
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})

        if msg.stop_reason == "refusal":
            return StepResult(None, cost, turns, "Claude declined this step.", tool_calls)
        if msg.stop_reason in ("pause_turn", "tool_use"):
            messages.append({"role": "assistant", "content": msg.content})
            if results:
                messages.append({"role": "user", "content": results})
            if time.time() - started > deadline_s and not nudged:
                nudged = True
                note = {"type": "text", "text": "Time is almost up. Stop researching and return the final JSON now."}
                if results:
                    messages[-1]["content"].append(note)
                else:
                    messages.append({"role": "user", "content": [note]})
            continue
        final = msg
        break

    text = "".join(b.text for b in final.content if b.type == "text")
    data = None
    if final.stop_reason != "schema_enforcement_failed":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = _json_from_text(text)
    if data is None:
        return StepResult(None, cost, turns, f"No usable JSON ({final.stop_reason}): {text[:300]}", tool_calls)
    return StepResult(data, cost, turns, None, tool_calls)
