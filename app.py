"""Competitor Intel — web app.

    uv run python app.py          then open http://localhost:8790   (port: INTEL_PORT env var)

Two research engines:
- claude-code (default on a PC with Claude Code): headless `claude -p`, using your Claude login, web search,
  your Apify / Firecrawl connectors and the agent-reach CLI. Runs in a background thread; results in runs/<id>/.
- api (default on Vercel, or INTEL_ENGINE=api): the Claude API with web search/fetch and Apify (APIFY_TOKEN).
  The browser drives it one step per request; results in runs/<id>/ locally or a private Vercel Blob store.
On Vercel the app needs APP_PASSWORD, ANTHROPIC_API_KEY and BLOB_READ_WRITE_TOKEN (see README).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from fastapi import Body, FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response

from intel.agent import CLAUDE
from intel.excel import build_xlsx
from intel.media import inline_images
from intel.pipeline import Run, read_json, slug
from intel import cloud
from intel.store import get_store

ROOT = Path(__file__).parent
RUNS = ROOT / "runs"
ON_VERCEL = bool(os.environ.get("VERCEL"))
if not ON_VERCEL:
    RUNS.mkdir(exist_ok=True)
STATIC = ROOT / "static"
ENGINE = os.environ.get("INTEL_ENGINE") or ("api" if ON_VERCEL or not shutil.which("claude") else "claude-code")
store = get_store()
PASSWORD = os.environ.get("APP_PASSWORD", "")
COOKIE = "ci_session"
ACTIVE: dict[str, Run] = {}
RUN_ID = re.compile(r"[a-z0-9-]{1,80}")
app = FastAPI(title="Competitor Intel")


def _is_local(run_id: str) -> bool:
    return (RUNS / run_id / "data.json").exists()


def _load(run_id: str) -> dict:
    if not RUN_ID.fullmatch(run_id):
        raise HTTPException(404)
    f = RUNS / run_id / "data.json"
    if f.exists():
        return read_json(f)
    d = cloud.assemble(store, run_id)
    if not d:
        raise HTTPException(404)
    return d


# ------------------------------------------------------------------ password (required on Vercel)
def _session_value() -> str:
    return hmac.new(PASSWORD.encode(), b"competitor-intel-session-v1", hashlib.sha256).hexdigest()


def _setup_problem() -> str | None:
    if not ON_VERCEL:
        return None
    missing = [n for n, ok in (("APP_PASSWORD", PASSWORD), ("ANTHROPIC_API_KEY", os.environ.get("ANTHROPIC_API_KEY")),
                               ("BLOB_READ_WRITE_TOKEN", store.kind == "blob")) if not ok]
    if missing:
        return ("Add these environment variables in the Vercel project, then redeploy: <b>" + ", ".join(missing) +
                "</b>. The app stays locked until then, because every research run spends your API credit.")
    return None


def _page(title: str, body: str) -> str:
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} – Competitor Intel</title><style>
body{{margin:0;min-height:100vh;display:grid;place-items:center;font-family:Inter,"Segoe UI",system-ui,sans-serif;background:linear-gradient(135deg,#1e1b4b,#312e81 55%,#4338ca);color:#191919}}
.box{{background:#fff;border-radius:14px;padding:32px 34px;width:min(380px,90vw);box-shadow:0 10px 40px rgba(0,0,0,.25)}}
h1{{margin:0 0 6px;font-size:22px}} p{{color:#555;line-height:1.5;font-size:14px}}
input{{width:100%;box-sizing:border-box;padding:11px 12px;border:1px solid #ccd;border-radius:9px;font:inherit;margin:8px 0 14px}}
button{{width:100%;padding:11px;border:0;border-radius:9px;background:#4f46e5;color:#fff;font:600 15px inherit;cursor:pointer}}
.err{{color:#c62828;font-size:13px;margin:0 0 8px}}</style></head><body><div class="box"><h1>{title}</h1>{body}</div></body></html>"""


@app.middleware("http")
async def guard(request: Request, call_next):
    problem = _setup_problem()
    if problem:
        return HTMLResponse(_page("Setup needed", f"<p>{problem}</p>"), status_code=503)
    if PASSWORD and request.url.path != "/login":
        if not hmac.compare_digest(request.cookies.get(COOKIE, ""), _session_value()):
            if request.url.path.startswith("/api/"):
                return JSONResponse({"detail": "Not signed in"}, status_code=401)
            return RedirectResponse("/login", status_code=303)
    return await call_next(request)


@app.get("/login", response_class=HTMLResponse)
def login_page(error: str = ""):
    msg = '<p class="err">Wrong password. Try again.</p>' if error else ""
    return _page("Competitor Intel", f"""<p>Enter the password to open the app.</p>{msg}
<form method="post" action="/login"><input type="password" name="password" autofocus autocomplete="current-password" aria-label="Password" placeholder="Password">
<button type="submit">Sign in</button></form>""")


@app.post("/login")
def login(password: str = Form("")):
    if not PASSWORD:
        return RedirectResponse("/", status_code=303)
    if not hmac.compare_digest(password.encode(), PASSWORD.encode()):
        time.sleep(1)
        return RedirectResponse("/login?error=1", status_code=303)
    r = RedirectResponse("/", status_code=303)
    r.set_cookie(COOKIE, _session_value(), max_age=30 * 86400, httponly=True, samesite="lax", secure=ON_VERCEL)
    return r


# mark runs that were cut off by an app restart
for f in ([] if ON_VERCEL else RUNS.glob("*/data.json")):
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("status") in ("running", "queued"):
            d["status"], d["stage"] = "interrupted", "Interrupted (app was restarted)"
            f.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/r/{run_id}", response_class=HTMLResponse)
def report_page(run_id: str):
    _load(run_id)
    return (STATIC / "report.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health():
    if ENGINE == "api":
        if not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            return {"ok": False, "engine": "api", "error": "Set ANTHROPIC_API_KEY to run research with the Claude API."}
        return {"ok": True, "engine": "api", "claude": "API", "apify": bool(os.environ.get("APIFY_TOKEN")),
                "storage": store.kind}
    try:
        v = subprocess.run([CLAUDE, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:
        return {"ok": False, "error": f"Claude Code CLI not found ({e}). Install it and sign in with `claude`."}
    return {"ok": True, "engine": "claude-code", "claude": v}


@app.post("/api/runs")
def start_run(body: dict = Body(...)):
    mode = body.get("mode")
    brand = (body.get("brand") or "").strip()
    comps = [c.strip() for c in body.get("competitors") or [] if c and c.strip()]
    if mode == "brand" and not brand:
        raise HTTPException(400, "Enter your brand name.")
    if mode == "competitors" and not comps:
        raise HTTPException(400, "Add at least one competitor.")
    if mode not in ("brand", "competitors"):
        raise HTTPException(400, "Unknown mode.")
    params = {
        "mode": mode,
        "brand": brand,
        "website": (body.get("website") or "").strip(),
        "competitors": comps[:12],
        "market": (body.get("market") or "").strip(),
        "notes": (body.get("notes") or "").strip()[:1500],
        "depth": body.get("depth") if body.get("depth") in ("quick", "standard", "deep") else "standard",
        "model": body.get("model") if body.get("model") in ("sonnet", "opus", "haiku") else "sonnet",
        "use_apify": bool(body.get("use_apify", True)),
        "parallel": max(1, min(5, int(body.get("parallel") or 3))),
    }
    label = brand or (comps[0] if comps else "run")
    run_id = f"{time.strftime('%Y%m%d-%H%M')}-{slug(label)}-{uuid.uuid4().hex[:4]}"
    if ENGINE == "api":
        cloud.create(store, run_id, params)
        return {"id": run_id, "url": f"/r/{run_id}"}
    run = Run(RUNS, run_id, params)
    ACTIVE[run_id] = run
    threading.Thread(target=run.execute, daemon=True).start()
    return {"id": run_id, "url": f"/r/{run_id}"}


@app.post("/api/runs/{run_id}/next")
def next_step(run_id: str):
    """API engine: run one pending step inside this request (the browser keeps calling until finished)."""
    if not RUN_ID.fullmatch(run_id) or _is_local(run_id):
        raise HTTPException(404)
    return cloud.next_step(store, run_id)


@app.get("/api/runs")
def list_runs():
    out = []
    try:
        out += cloud.list_runs(store)
    except Exception:
        pass
    for f in sorted([] if ON_VERCEL else RUNS.glob("*/data.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:50]:
        try:
            d = read_json(f)
        except Exception:
            continue
        p = d.get("params", {})
        out.append({"id": d["id"], "created": d.get("created"), "status": d.get("status"),
                    "stage": d.get("stage"), "mode": p.get("mode"),
                    "label": p.get("brand") or ", ".join(p.get("competitors", [])[:3]),
                    "niche": (d.get("brand") or {}).get("niche"),
                    "competitors": len(d.get("competitors") or []), "cost_usd": d.get("cost_usd")})
    return sorted(out, key=lambda r: r.get("created") or "", reverse=True)[:50]


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    return JSONResponse(_load(run_id))


@app.get("/r/{run_id}/media/{name}")
def media(run_id: str, name: str):
    _load(run_id)
    if not re.fullmatch(r"[a-z0-9-]+\.(jpg|png|webp|gif)", name):
        raise HTTPException(404)
    f = RUNS / run_id / "media" / name
    if not f.is_file():
        raise HTTPException(404)
    return FileResponse(f)


@app.post("/api/runs/{run_id}/stop")
def stop_run(run_id: str):
    if not _is_local(run_id):
        _load(run_id)
        cloud.stop(store, run_id)
        return {"ok": True}
    run = ACTIVE.get(run_id)
    if not run:
        raise HTTPException(404, "Run is not active.")
    run.stop()
    return {"ok": True}


@app.post("/api/runs/{run_id}/resume")
def resume_run(run_id: str):
    d = _load(run_id)
    if d.get("engine") == "api":
        cloud.resume(store, run_id)
        return {"ok": True}
    if run_id in ACTIVE and ACTIVE[run_id].data.get("status") in ("running", "queued"):
        raise HTTPException(409, "This research is already running.")
    run = Run(RUNS, run_id, existing=d)
    ACTIVE[run_id] = run
    run.log("Resuming: running only the steps that have no result yet.")
    threading.Thread(target=run.execute, daemon=True).start()
    return {"ok": True}


@app.get("/api/runs/{run_id}/export.xlsx")
def export_xlsx(run_id: str):
    d = _load(run_id)
    name = slug((d.get("brand") or {}).get("name") or run_id)
    return Response(build_xlsx(d), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="competitor-intel-{name}.xlsx"'})


@app.get("/api/runs/{run_id}/export.html")
def export_html(run_id: str):
    d = _load(run_id)
    inline_images(d, RUNS / run_id)
    html = (STATIC / "report.html").read_text(encoding="utf-8")
    payload = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("/*__EMBED__*/null", payload)
    name = slug((d.get("brand") or {}).get("name") or run_id)
    return Response(html, media_type="text/html",
                    headers={"Content-Disposition": f'attachment; filename="competitor-intel-{name}.html"'})


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("INTEL_PORT", "8790"))
    print(f"Competitor Intel -> http://localhost:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)
