"""Research pipeline: discover → per-competitor presence/ads + reputation → niche pain points → strategy."""
from __future__ import annotations

import json
import os
import re
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from . import prompts
from .agent import Cancelled, run_step
from .media import save_ad_images

DEPTHS = {
    "quick": {"competitors": 3, "budget": 1.5},
    "standard": {"competitors": 5, "budget": 3.0},
    "deep": {"competitors": 8, "budget": 6.0},
}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "x"


def read_json(path: Path, tries: int = 20) -> dict:
    """Read a JSON file that another thread may be replacing (Windows locks files briefly)."""
    for i in range(tries):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (PermissionError, json.JSONDecodeError):
            if i == tries - 1:
                raise
            time.sleep(0.05)
    raise RuntimeError("unreachable")


class Run:
    """One research job. All state lives in runs/<id>/data.json so the UI can poll it."""

    def __init__(self, root: Path, run_id: str, params: dict | None = None, existing: dict | None = None):
        self.dir = root / run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.id = run_id
        self.cancel = threading.Event()
        self.procs: list = []
        self.lock = threading.RLock()
        if existing:
            self.data = existing
            self.params = existing["params"]
        else:
            self.params = params or {}
            self.data = {
                "id": run_id,
                "created": datetime.now().isoformat(timespec="seconds"),
                "params": self.params,
                "status": "queued",
                "stage": "",
                "steps": {},
                "log": [],
                "cost_usd": 0.0,
                "brand": None,
                "competitors": [],
                "niche": None,
                "strategy": None,
                "errors": [],
            }
        self.save()

    # ------------------------------------------------------------ state
    def save(self):
        with self.lock:
            text = json.dumps(self.data, ensure_ascii=False, indent=1)
            target = self.dir / "data.json"
            tmp = self.dir / "data.json.tmp"
            for i in range(40):
                try:
                    tmp.write_text(text, encoding="utf-8")
                    os.replace(tmp, target)
                    return
                except PermissionError:  # a reader has the file open (Windows); try again shortly
                    time.sleep(0.05 + i * 0.01)
            target.write_text(text, encoding="utf-8")  # last resort: overwrite in place

    def update(self, **fields):
        with self.lock:
            self.data.update(fields)
            self.save()

    def log(self, msg: str, step: str = ""):
        with self.lock:
            self.data["log"].append({"t": time.strftime("%H:%M:%S"), "step": step, "msg": msg})
            self.data["log"] = self.data["log"][-400:]
            self.save()

    def set_step(self, key: str, label: str, status: str, **extra):
        with self.lock:
            s = self.data["steps"].setdefault(key, {"label": label})
            s.pop("error", None)
            s.update(status=status, **extra)
            if status == "running":
                s["started"] = time.time()
            if status in ("done", "failed"):
                s["ended"] = time.time()
            self.save()

    def step(self, key: str, label: str, prompt: str, schema: dict, use_tools=True, budget=None):
        p = self.params
        self.set_step(key, label, "running")
        self.log(f"Started: {label}", key)
        try:
            res = run_step(
                prompt, schema,
                cwd=self.dir / "steps" / key,
                model=p.get("model", "sonnet"),
                use_tools=use_tools,
                use_apify=p.get("use_apify", True),
                max_budget_usd=budget,
                on_event=lambda m: self.log(m, key),
                cancel=self.cancel,
                procs=self.procs,
            )
        except Cancelled:
            self.set_step(key, label, "failed", error="stopped")
            raise
        except Exception as e:
            self.set_step(key, label, "failed", error=str(e))
            self.log(f"Failed: {label} — {e}", key)
            return None
        with self.lock:
            self.data["cost_usd"] = round(self.data["cost_usd"] + res.cost_usd, 4)
        if res.data is None:
            self.set_step(key, label, "failed", error=res.error, tools=len(res.tool_calls))
            self.log(f"Failed: {label} — {res.error}", key)
            with self.lock:
                self.data["errors"].append(f"{label}: {res.error}")
            return None
        self.set_step(key, label, "done", tools=len(res.tool_calls), cost=round(res.cost_usd, 3))
        self.log(f"Finished: {label} ({len(res.tool_calls)} tool calls, ${res.cost_usd:.2f})", key)
        return res.data

    def stop(self):
        self.cancel.set()
        for p in self.procs:
            try:
                p.kill()
            except Exception:
                pass

    # ------------------------------------------------------------ pipeline
    def execute(self):
        """Runs every step that has no result yet, so the same call also resumes a stopped run."""
        p = self.params
        depth = p.get("depth", "standard")
        cfg = DEPTHS.get(depth, DEPTHS["standard"])
        market = p.get("market", "")
        try:
            with self.lock:
                for s in self.data["steps"].values():
                    if s.get("status") == "running":  # cut off by a stop or restart
                        s["status"] = "queued"
            self.update(status="running", stage="Finding the niche and competitors", errors=[])

            if not self.data.get("brand"):
                self._discover(cfg, market)
            comps = self.data["competitors"]
            brand = self.data["brand"]
            disc = self.data.get("discovery") or {}
            use_apify = p.get("use_apify", True)

            todo = [(c, part) for c in comps for part in ("presence", "adlib", "reputation") if not c.get(part)]
            need_niche = not self.data.get("niche")
            self.update(stage=f"Researching {len(comps)} competitors and the niche")
            with ThreadPoolExecutor(max_workers=int(p.get("parallel", 3))) as pool:
                jobs = []
                for c, part in todo:
                    if part == "presence":
                        jobs.append(pool.submit(self._competitor_part, c, part, f"{c['name']}: social & offers",
                                                prompts.presence_prompt(c, brand, market, use_apify, depth),
                                                prompts.PRESENCE_SCHEMA, cfg["budget"]))
                    elif part == "adlib":
                        jobs.append(pool.submit(self._competitor_part, c, part, f"{c['name']}: ads & creatives",
                                                prompts.ads_prompt(c, brand, market, use_apify, depth),
                                                prompts.ADS_SCHEMA, cfg["budget"]))
                    else:
                        jobs.append(pool.submit(self._competitor_part, c, part, f"{c['name']}: complaints & reviews",
                                                prompts.reputation_prompt(c, brand, market, use_apify, depth),
                                                prompts.REPUTATION_SCHEMA, cfg["budget"]))
                if need_niche:
                    jobs.append(pool.submit(self._niche, brand, comps, disc, market, use_apify, depth, cfg["budget"] * 1.5))
                try:
                    for f in as_completed(jobs):
                        f.result()
                finally:
                    if self.cancel.is_set():
                        for j in jobs:
                            j.cancel()
            if self.cancel.is_set():
                raise Cancelled()

            self.update(stage="Writing the strategy")
            strat = self.step("strategy", "Strategy & opportunities", prompts.synth_prompt(self.data),
                              prompts.SYNTH_SCHEMA, use_tools=False, budget=cfg["budget"])
            failed = [s["label"] for s in self.data["steps"].values() if s.get("status") == "failed"]
            self.update(strategy=strat or self.data.get("strategy"),
                        status="done" if not failed else "partial",
                        stage="Complete" if not failed else f"Complete, {len(failed)} step(s) failed. Use Resume to retry them.")
            self.log(f"Research complete. Claude usage (list price) so far: ${self.data['cost_usd']:.2f}")
        except Cancelled:
            self.update(status="cancelled", stage="Stopped. Results so far are kept; Resume continues.")
            self.log("Stopped.")
        except Exception as e:  # keep partial results
            self.stop()
            with self.lock:
                self.data["errors"].append(traceback.format_exc()[-1500:])
            self.update(status="failed", stage=f"Failed: {e}")
            self.log(f"Run failed: {e}")

    def _discover(self, cfg, market):
        p = self.params
        disc = self.step("discover", "Niche & competitor discovery", prompts.discover_prompt(
            p["mode"], p.get("brand", ""), p.get("website", ""), p.get("competitors", []),
            market, cfg["competitors"], p.get("notes", "")), prompts.DISCOVER_SCHEMA, budget=cfg["budget"])
        if self.cancel.is_set():
            raise Cancelled()
        if not disc:
            if p["mode"] == "competitors" and p.get("competitors"):
                disc = {"brand": {"name": p.get("brand") or "Your brand", "website": p.get("website"),
                                  "niche": "", "category": "", "description": "", "audience": "", "market": market},
                        "competitors": [{"name": c, "website": None, "type": "direct", "why": ""} for c in p["competitors"]],
                        "niche_keywords": [], "communities": []}
            else:
                raise RuntimeError("Could not identify the niche/competitors. See the log.")
        comps = disc["competitors"][: cfg["competitors"] if p["mode"] == "brand" else 12]
        seen: set[str] = set()
        out = []
        for c in comps:
            cid = slug(c["name"])
            while cid in seen:
                cid += "-2"
            seen.add(cid)
            out.append({**c, "id": cid, "presence": None, "adlib": None, "reputation": None})
        self.update(brand=disc["brand"],
                    discovery={"niche_keywords": disc.get("niche_keywords", []), "communities": disc.get("communities", [])},
                    competitors=out)
        self.log(f"Niche: {disc['brand'].get('niche')} — competitors: {', '.join(c['name'] for c in out)}")

    def _competitor_part(self, comp, part, label, prompt, schema, budget):
        if self.cancel.is_set():
            return
        out = self.step(f"{comp['id']}-{part}", label, prompt, schema, budget=budget)
        with self.lock:
            comp[part] = out
            if part == "presence" and out and out.get("website") and not comp.get("website"):
                comp["website"] = out["website"]
            self.save()
        if part == "adlib" and out:
            try:
                save_ad_images(self.dir, comp, log=lambda m: self.log(m, f"{comp['id']}-adlib"))
            except Exception as e:
                self.log(f"Could not save ad images: {e}")
            with self.lock:
                self.save()

    def _niche(self, brand, comps, disc, market, use_apify, depth, budget):
        if self.cancel.is_set():
            return
        out = self.step("niche", "Niche pain points (Reddit, Quora, Facebook groups)", prompts.niche_prompt(
            brand, comps, disc.get("niche_keywords", []), disc.get("communities", []), market, use_apify, depth),
            prompts.NICHE_SCHEMA, budget=budget)
        self.update(niche=out)
