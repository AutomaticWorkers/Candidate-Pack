"""AI Marketing Decision Maker — FastAPI backend for the React front end (web/dist).

Every number comes from metrics.py (same code the assistant's read-only tools use).
Run:  python server.py   ->  http://localhost:8000
"""
from __future__ import annotations

import json
import math
import os
import shutil
import threading
import time
import uuid
import webbrowser
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import Body, FastAPI, File, Header, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

import metrics as M
from agent import Assistant, load_env

HERE = Path(__file__).resolve().parent
load_env()
DIST = HERE / "web" / "dist"
BASE = M.load_dataset(HERE / "data")
LOCK = threading.Lock()
SESSIONS: "OrderedDict[str, dict]" = OrderedDict()
KPI_COLS = ("mailed", "net_pl", "pl_per_1k", "orders_per_1k")

app = FastAPI(title="AI Marketing Decision Maker", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)
CACHE: "OrderedDict[str, bytes]" = OrderedDict()  # dashboard payloads by (data version, filters, threshold, months)


# ----------------------------------------------------------------------------- helpers
def clean(o):
    """JSON-safe: numpy -> python, NaN/inf -> null, DataFrames -> records."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return clean(M.records(o))
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if math.isnan(f) or math.isinf(f) else f
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def J(o, status: int = 200) -> Response:
    return Response(json.dumps(clean(o), ensure_ascii=False), status_code=status, media_type="application/json")


def session(sid: str | None) -> dict:
    sid = (sid or "anonymous")[:64]
    with LOCK:
        s = SESSIONS.get(sid)
        if s is None:
            s = {"store": M.DataStore.from_dataset(BASE, HERE), "assistant": None, "diff": None, "synced": None}
            SESSIONS[sid] = s
            while len(SESSIONS) > 300:
                SESSIONS.popitem(last=False)
        else:
            SESSIONS.move_to_end(sid)
    return s


def allow_question() -> bool:
    """Public-demo guard: CHAT_DAILY_LIMIT questions per day for the whole site (0 = unlimited)."""
    limit = int(os.getenv("CHAT_DAILY_LIMIT", "0") or 0)
    if limit <= 0:
        return True
    f = HERE / ".usage.json"
    today = datetime.now().strftime("%Y-%m-%d")
    with LOCK:
        try:
            u = json.loads(f.read_text())
        except Exception:
            u = {}
        n = u.get(today, 0)
        if n >= limit:
            return False
        f.write_text(json.dumps({today: n + 1}))
    return True


def folders() -> list[str]:
    out = []
    for p in sorted(HERE.iterdir()):
        if p.is_dir() and (p / M.FILES["results"]).exists():
            out.append(p.name)
    return out


def meta_payload(s: dict) -> dict:
    ds = s["store"].current
    df = ds.df
    return {
        "months": ds.meta["months"],
        "brands": sorted(b for b in df["brand"].unique() if b != M.UNMATCHED) + [M.UNMATCHED],
        "categories": sorted(c for c in df["category"].unique() if c != M.UNMATCHED) + [M.UNMATCHED],
        "list_sources": sorted(df["list_source"].unique()),
        "version": ds.meta["version"], "loaded_at": ds.meta["loaded_at"], "rows": ds.meta["rows"],
        "folder": Path(ds.meta["folder"]).name,
        "files": {k: {"sha1": v["sha1"], "modified": v["modified"]} for k, v in ds.meta["files"].items()},
        "threshold": M.THRESHOLD, "folders": folders(),
        "checks": M.records(ds.checks), "diff": s["diff"],
        "definitions": [{"metric": a, "definition": b} for a, b in M.DEFINITIONS],
    }


# ----------------------------------------------------------------------------- API
@app.get("/api/meta")
def api_meta(x_session: str | None = Header(None)):
    return J(meta_payload(session(x_session)))


@app.post("/api/dashboard")
def api_dashboard(body: dict = Body(...), x_session: str | None = Header(None)):
    s = session(x_session)
    store = s["store"]
    th = int(body.get("threshold") or M.THRESHOLD)
    store.threshold = th
    key = json.dumps([store.current.meta["version"], M.normalize_filters(body.get("filters")), th,
                      body.get("month_a"), body.get("month_b")], sort_keys=True)
    with LOCK:
        hit = CACHE.get(key)
        if hit is not None:
            CACHE.move_to_end(key)
    if hit is not None:
        return Response(hit, media_type="application/json")
    resp = build_dashboard(store, body, th)
    with LOCK:
        CACHE[key] = resp.body
        while len(CACHE) > 400:
            CACHE.popitem(last=False)
    return resp


def build_dashboard(store, body, th):
    df_all = store.current.df
    months = store.current.meta["months"]
    df_f, applied, notes = M.apply_filters(df_all, body.get("filters"))
    df_nm, _, _ = M.apply_filters(df_all, {k: v for k, v in applied.items() if k != "months"})

    tot = M.summarize(df_f).iloc[0]
    mo = M.summarize(df_f, "month")
    kpis = {}
    for c in KPI_COLS:
        d = None
        if len(mo) >= 2:
            d = {"value": float(mo[c].iloc[-1] - mo[c].iloc[-2]), "month": mo["month"].iloc[-1], "vs": mo["month"].iloc[-2]}
        kpis[c] = {"value": tot[c], "series": [float(x) for x in mo[c].fillna(0)], "delta": d}

    ls = M.summarize(df_f, "list_source").sort_values("pl_per_1k", ascending=False)
    ch = mo[["month", "mailed", *M.CHANNELS]].copy()
    for c in M.CHANNELS:
        ch[c.replace("_orders", "")] = 1000 * ch[c] / ch["mailed"].where(ch["mailed"] > 0)

    dec, bench = M.decisions(df_f, th)
    if dec.empty or "mailed" not in dec:
        points, ranked = [], []
    else:
        pts = dec[dec["mailed"] >= max(th // 10, 500)].copy()
        if len(pts):
            lo, hi = pts["pl_per_1k"].quantile([0.02, 0.98])
            pts["y"] = pts["pl_per_1k"].clip(lo, hi)
            pts["size"] = pts["net_pl"].abs()
        points = M.records(pts, ["segment", "zone", "mailed", "net_pl", "pl_per_1k", "y", "size", "reason"])
        ranked = M.records(dec[dec["mailed"] >= th].sort_values("pl_per_1k", ascending=False),
                           ["segment", "zone", "mailed", "net_pl", "pl_per_1k", "orders_per_1k", "q_months", "pos_months"])

    ma = body.get("month_a") if body.get("month_a") in months else (months[-2] if len(months) > 1 else months[0])
    mb = body.get("month_b") if body.get("month_b") in months else months[-1]
    cm = M.compare_months(df_nm, ma, mb, th)

    return J({
        "version": store.current.meta["version"], "period": M.period_of(df_f), "applied": applied, "notes": notes,
        "threshold": th, "kpis": kpis,
        "unfiltered": M.row_dict(M.summarize(df_all).iloc[0][["mailed", "net_pl", "pl_per_1k"]]),
        "actions": M.recommend_actions(df_f, th),
        "by_month": M.records(mo, ["month", "mailed", "net_pl", "pl_per_1k", "orders_per_1k"]),
        "list_source": M.records(ls, ["list_source", "mailed", "net_pl", "pl_per_1k", "orders_per_1k"]),
        "channels": M.records(ch),
        "points": points, "benchmark": bench, "ranked": ranked,
        "compare": {"month_a": ma, "month_b": mb, "ranking": cm["ranking"], "ranked_counts": cm["ranked_counts"],
                    "totals": cm["totals"], "bridge": cm["bridge"]},
        "report": M.campaign_report(df_f, th),
    })


@app.post("/api/chat")
def api_chat(body: dict = Body(...), x_session: str | None = Header(None)):
    s = session(x_session)
    msg = str(body.get("message") or "").strip()[:2000]
    if not msg:
        return J({"error": "empty message"}, 400)
    if not allow_question():
        return J({"error": "Daily question limit for this public demo is reached — please try tomorrow or run it locally."}, 429)
    if s["assistant"] is None:
        try:
            s["assistant"] = Assistant(s["store"])
        except Exception as e:  # no key / no network
            return J({"error": f"Assistant not available: {e}"}, 503)
    bot = s["assistant"]
    key = json.dumps(M.normalize_filters(body.get("filters")), sort_keys=True)
    if s["synced"] != key:  # dashboard filters become the starting context, then carry forward
        bot.set_filters(body.get("filters"))
        s["synced"] = key
    # run as a background job: the browser polls /api/chat/{id}, so no request waits on a slow model call
    job = {"id": uuid.uuid4().hex, "status": "running", "trace": [], "answer": None, "error": None, "started": time.time()}
    with LOCK:
        JOBS[job["id"]] = job
        while len(JOBS) > 300:
            JOBS.popitem(last=False)

    def run():
        try:
            res = bot.ask(msg, trace=job["trace"])
            s["tokens"] = s.get("tokens", 0) + int(res.get("tokens") or 0)
            for t in res["trace"]:
                if t["tool"] == "reload_data" and "error" not in t["output"]:
                    s["diff"] = t["output"]
            job.update(answer=res["answer"], version=s["store"].current.meta["version"], status="done")
        except Exception as e:  # network / gateway / model errors go back to the chat
            job.update(error=f"Model call failed: {e}", status="error")
        finally:
            _BAL["t"] = 0.0  # refresh the balance after model calls

    threading.Thread(target=run, daemon=True).start()
    return J({"job": job["id"]})


JOBS: "OrderedDict[str, dict]" = OrderedDict()


@app.get("/api/chat/{job_id}")
def api_job(job_id: str):
    j = JOBS.get(job_id)
    if j is None:
        return J({"error": "unknown job"}, 404)
    return J({"status": j["status"], "trace": list(j["trace"]), "answer": j["answer"], "error": j["error"],
              "version": j.get("version"), "elapsed": round(time.time() - j["started"], 1)})


_BAL = {"t": 0.0, "v": None}


def token_balance():
    """Remaining tokens on the model gateway key, if the gateway exposes /v1/balance (cached 30 s)."""
    import time
    import urllib.request
    base, tok = os.getenv("ANTHROPIC_BASE_URL"), os.getenv("ANTHROPIC_AUTH_TOKEN") or os.getenv("ANTHROPIC_API_KEY")
    if not base or not tok:
        return None
    if time.time() - _BAL["t"] < 30:
        return _BAL["v"]
    try:
        rq = urllib.request.Request(base.rstrip("/") + "/v1/balance", headers={"Authorization": f"Bearer {tok}", "x-api-key": tok,
                                                                              "User-Agent": "candidate-pack/1.0"})
        with urllib.request.urlopen(rq, timeout=8) as r:
            _BAL["v"] = json.loads(r.read().decode()).get("token_balance")
    except Exception:
        _BAL["v"] = None
    _BAL["t"] = time.time()
    return _BAL["v"]


def questions_left():
    limit = int(os.getenv("CHAT_DAILY_LIMIT", "0") or 0)
    if limit <= 0:
        return None
    try:
        u = json.loads((HERE / ".usage.json").read_text())
    except Exception:
        u = {}
    return max(0, limit - u.get(datetime.now().strftime("%Y-%m-%d"), 0))


@app.get("/api/usage")
def api_usage(x_session: str | None = Header(None)):
    s = session(x_session)
    budget = int(os.getenv("TOKEN_BUDGET", "0") or 0) or None
    return J({"balance": token_balance(), "budget": budget, "session_tokens": s.get("tokens", 0), "questions_left": questions_left()})


GUIDE = HERE / "docs" / "Instructions - AI Marketing Decision Maker.pdf"


@app.get("/api/guide")
def api_guide():
    if not GUIDE.exists():
        return J({"error": "guide not found"}, 404)
    return Response(GUIDE.read_bytes(), media_type="application/pdf",
                    headers={"Content-Disposition": 'inline; filename="Instructions - AI Marketing Decision Maker.pdf"'})


@app.post("/api/chat/reset")
def api_reset(x_session: str | None = Header(None)):
    s = session(x_session)
    if s["assistant"]:
        s["assistant"].reset()
    s["tokens"] = 0
    s["synced"] = None
    return J({"ok": True})


@app.post("/api/reload")
def api_reload(body: dict = Body(...), x_session: str | None = Header(None)):
    s = session(x_session)
    try:
        s["diff"] = s["store"].reload(body.get("folder") or "data")
    except Exception as e:
        return J({"error": str(e)}, 400)
    return J({"diff": s["diff"], "meta": meta_payload(s)})


@app.post("/api/upload")
def api_upload(files: list[UploadFile] = File(...), x_session: str | None = Header(None)):
    s = session(x_session)
    cur = s["store"].current.meta["files"]
    vdir = HERE / "data_versions" / f"{datetime.now():%Y%m%d_%H%M%S}_{(x_session or 'anon')[:8]}"
    vdir.mkdir(parents=True, exist_ok=True)
    for name in M.FILES.values():
        shutil.copy2(cur[name]["path"], vdir / name)
    used = []
    for f in files:
        n = (f.filename or "").lower()
        key = "results" if "result" in n else "catalog" if ("catalog" in n or "offer" in n) else "response" if "response" in n else None
        if key:
            data = f.file.read(30 * 1024 * 1024)
            (vdir / M.FILES[key]).write_bytes(data)
            used.append(M.FILES[key])
    if not used:
        return J({"error": "File names must contain Results, Catalog/Offer or Response."}, 400)
    try:
        s["diff"] = s["store"].reload(str(vdir))
    except Exception as e:
        return J({"error": str(e)}, 400)
    return J({"diff": s["diff"], "meta": meta_payload(s), "replaced": used})


# warm the cache for the first screen every visitor sees
CACHE[json.dumps([BASE.meta["version"], {}, M.THRESHOLD, None, None], sort_keys=True)] =     build_dashboard(M.DataStore.from_dataset(BASE, HERE), {"filters": {}}, M.THRESHOLD).body

if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    if not os.getenv("NO_BROWSER"):
        threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=port)
