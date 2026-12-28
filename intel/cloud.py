"""Step-by-step runner for the Claude API engine (Vercel).

A serverless function can't run a 20-minute job, so the browser drives the run: it calls
POST /api/runs/<id>/next (up to 3 at once) and each call runs ONE step and saves its result.
Every step writes its own file (runs/<id>/steps/<key>.json), so parallel calls never overwrite
each other; GET /api/runs/<id> assembles them into the same shape the local engine produces.
"""
from __future__ import annotations

import time
from datetime import datetime

from . import prompts
from .api_agent import run_step_api
from .pipeline import DEPTHS, slug
from .store import get_json, put_json

STALE_S = 330          # a step "running" longer than this was cut off (function timeout); it may be retried
PARTS = {"presence": ("social & offers", "presence_prompt", "PRESENCE_SCHEMA"),
         "adlib": ("ads & creatives", "ads_prompt", "ADS_SCHEMA"),
         "reputation": ("complaints & reviews", "reputation_prompt", "REPUTATION_SCHEMA")}


def k_meta(rid): return f"runs/{rid}/meta.json"
def k_step(rid, key): return f"runs/{rid}/steps/{key}.json"


def create(store, run_id: str, params: dict) -> dict:
    meta = {"id": run_id, "engine": "api", "created": datetime.now().isoformat(timespec="seconds"),
            "params": params, "cancelled": False, "brand": None, "discovery": None, "competitors": None}
    put_json(store, k_meta(run_id), meta)
    return meta


def _steps(store, rid) -> dict:
    out = {}
    for key in store.list(f"runs/{rid}/steps/"):
        name = key.rsplit("/", 1)[-1][:-5]
        try:
            out[name] = get_json(store, key) or {}
        except Exception:
            pass
    return out


def _plan(meta) -> list[tuple[str, str]]:
    """All steps in order, as (key, label). Competitor steps exist only once discovery is done."""
    plan = [("discover", "Niche & competitor discovery")]
    if meta.get("competitors") is not None:
        for c in meta["competitors"]:
            for part, (lab, _, _) in PARTS.items():
                plan.append((f"{c['id']}-{part}", f"{c['name']}: {lab}"))
        plan.append(("niche", "Niche pain points (Reddit, Quora, Facebook groups)"))
        plan.append(("strategy", "Strategy & opportunities"))
    return plan


def _free(s: dict | None) -> bool:
    if not s:
        return True
    return s.get("status") == "running" and time.time() - s.get("started", 0) > STALE_S


def assemble(store, rid) -> dict | None:
    meta = get_json(store, k_meta(rid))
    if not meta:
        return None
    steps = _steps(store, rid)
    plan = _plan(meta)
    d = {k: meta.get(k) for k in ("id", "created", "params", "brand", "discovery", "engine")}
    d["competitors"] = []
    for c in meta.get("competitors") or []:
        c = dict(c)
        for part in PARTS:
            c[part] = (steps.get(f"{c['id']}-{part}") or {}).get("result")
        d["competitors"].append(c)
    d["niche"] = (steps.get("niche") or {}).get("result")
    d["strategy"] = (steps.get("strategy") or {}).get("result")
    d["steps"], d["log"], d["errors"] = {}, [], []
    cost = 0.0
    for key, label in plan:
        s = steps.get(key)
        if not s:
            continue
        status = s.get("status")
        if _free(s) and status == "running":
            status = "failed"
        d["steps"][key] = {"label": label, "status": status, "tools": len(s.get("tools", [])),
                           "cost": s.get("cost"), "started": s.get("started"), "ended": s.get("ended"),
                           **({"error": s["error"]} if s.get("error") else {})}
        cost += s.get("cost") or 0
        for t in s.get("log", []):
            d["log"].append({"t": t[0], "step": key, "msg": t[1]})
        if s.get("error"):
            d["errors"].append(f"{label}: {s['error']}")
    d["log"].sort(key=lambda x: x["t"])
    d["cost_usd"] = round(cost, 4)
    statuses = [d["steps"].get(k, {}).get("status") for k, _ in plan]
    if meta.get("cancelled"):
        d["status"], d["stage"] = "cancelled", "Stopped. Results so far are kept; Resume continues."
    elif all(s == "done" for s in statuses) and meta.get("competitors") is not None:
        d["status"], d["stage"] = "done", "Complete"
    elif any(s in (None, "running") for s in statuses):
        d["status"] = "running"
        d["stage"] = "Finding the niche and competitors" if meta.get("competitors") is None else \
            ("Writing the strategy" if statuses[-1] == "running" else
             f"Researching {len(meta['competitors'])} competitors and the niche")
    else:
        n = statuses.count("failed")
        d["status"], d["stage"] = "partial", f"Complete, {n} step(s) failed. Use Resume to retry them."
    return d


def next_step(store, rid) -> dict:
    """Claim and run one runnable step. Returns {"ran": key} or {"idle": reason}."""
    meta = get_json(store, k_meta(rid))
    if not meta:
        return {"idle": "missing"}
    if meta.get("cancelled"):
        return {"idle": "cancelled"}
    steps = _steps(store, rid)
    plan = _plan(meta)
    research = [k for k, _ in plan if k not in ("discover", "strategy")]
    pick = None
    for key, label in plan:
        s = steps.get(key)
        if not _free(s):
            continue
        if key == "strategy" and any(steps.get(k, {}).get("status") not in ("done", "failed") for k in research):
            continue
        pick = (key, label)
        break
    if not pick:
        busy = any(s.get("status") == "running" for s in steps.values())
        return {"idle": "waiting" if busy else "finished"}
    key, label = pick
    rec = {"status": "running", "started": time.time(), "log": [[time.strftime("%H:%M:%S"), f"Started: {label}"]]}
    put_json(store, k_step(rid, key), rec)
    _run(store, rid, meta, key, label, rec)
    return {"ran": key}


def _run(store, rid, meta, key, label, rec):
    p = meta["params"]
    depth = p.get("depth", "standard")
    cfg = DEPTHS.get(depth, DEPTHS["standard"])
    market, use_apify = p.get("market", ""), p.get("use_apify", True)
    use_tools = True
    if key == "discover":
        prompt, schema = prompts.discover_prompt(p["mode"], p.get("brand", ""), p.get("website", ""),
                                                 p.get("competitors", []), market, cfg["competitors"],
                                                 p.get("notes", "")), prompts.DISCOVER_SCHEMA
    elif key == "niche":
        disc = meta.get("discovery") or {}
        prompt, schema = prompts.niche_prompt(meta["brand"], meta["competitors"], disc.get("niche_keywords", []),
                                              disc.get("communities", []), market, use_apify, depth), prompts.NICHE_SCHEMA
    elif key == "strategy":
        prompt, schema, use_tools = prompts.synth_prompt(assemble(store, rid)), prompts.SYNTH_SCHEMA, False
    else:
        cid, part = key.rsplit("-", 1)
        comp = next(c for c in meta["competitors"] if c["id"] == cid)
        _, fn, sch = PARTS[part]
        prompt, schema = getattr(prompts, fn)(comp, meta["brand"], market, use_apify, depth), getattr(prompts, sch)

    def ev(m):
        rec["log"].append([time.strftime("%H:%M:%S"), m])

    try:
        res = run_step_api(prompt, schema, model=p.get("model", "sonnet"), use_tools=use_tools,
                           use_apify=use_apify, on_event=ev)
    except Exception as e:
        res = None
        err = str(e)
    rec["ended"] = time.time()
    if res is None or res.data is None:
        rec.update(status="failed", error=(res.error if res else err), cost=round(res.cost_usd, 4) if res else 0,
                   tools=res.tool_calls if res else [])
        ev(f"Failed: {label} — {rec['error']}")
        if key == "discover":
            _fallback_discovery(store, rid, meta, rec)
        put_json(store, k_step(rid, key), rec)
        return
    rec.update(status="done", result=res.data, cost=round(res.cost_usd, 4), tools=res.tool_calls)
    ev(f"Finished: {label} ({len(res.tool_calls)} tool calls, ${res.cost_usd:.2f})")
    if key == "discover":
        _save_discovery(store, rid, meta, res.data, cfg)
        ev(f"Niche: {res.data['brand'].get('niche')} — competitors: {', '.join(c['name'] for c in meta['competitors'])}")
    put_json(store, k_step(rid, key), rec)


def _save_discovery(store, rid, meta, disc, cfg):
    p = meta["params"]
    comps = disc["competitors"][: cfg["competitors"] if p["mode"] == "brand" else 12]
    seen, out = set(), []
    for c in comps:
        cid = slug(c["name"])
        while cid in seen:
            cid += "-2"
        seen.add(cid)
        out.append({**c, "id": cid})
    meta.update(brand=disc["brand"], competitors=out,
                discovery={"niche_keywords": disc.get("niche_keywords", []), "communities": disc.get("communities", [])})
    put_json(store, k_meta(rid), meta)


def _fallback_discovery(store, rid, meta, rec):
    """Competitor mode can continue without discovery: use the names the user typed."""
    p = meta["params"]
    if p["mode"] == "competitors" and p.get("competitors"):
        disc = {"brand": {"name": p.get("brand") or "Your brand", "website": p.get("website"), "niche": "",
                          "category": "", "description": "", "audience": "", "market": p.get("market", "")},
                "competitors": [{"name": c, "website": None, "type": "direct", "why": ""} for c in p["competitors"]]}
        _save_discovery(store, rid, meta, disc, {"competitors": 12})
        rec["status"] = "done"
        rec["result"] = disc


def stop(store, rid):
    meta = get_json(store, k_meta(rid))
    meta["cancelled"] = True
    put_json(store, k_meta(rid), meta)


def resume(store, rid):
    """Clear the cancel flag and forget failed steps so /next runs them again."""
    meta = get_json(store, k_meta(rid))
    meta["cancelled"] = False
    put_json(store, k_meta(rid), meta)
    for key, s in _steps(store, rid).items():
        if s.get("status") == "failed" or _free(s):
            put_json(store, k_step(rid, key), {})


def list_runs(store) -> list[dict]:
    ids = sorted({k.split("/")[1] for k in store.list("runs/") if k.endswith("/meta.json")}, reverse=True)[:50]
    out = []
    for rid in ids:
        d = assemble(store, rid)
        if not d:
            continue
        p = d["params"]
        out.append({"id": rid, "created": d.get("created"), "status": d["status"], "stage": d["stage"],
                    "mode": p.get("mode"), "label": p.get("brand") or ", ".join(p.get("competitors", [])[:3]),
                    "niche": (d.get("brand") or {}).get("niche"), "competitors": len(d["competitors"]),
                    "cost_usd": d["cost_usd"]})
    return out
