"""Single source of truth: loading, cleaning, metric definitions, decision rules, data checks, refresh diff.

Both the dashboard (app.py) and the AI assistant (tools.py / agent.py) call ONLY these functions,
so a number on the screen and a number in the chat are computed by the same code.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

THRESHOLD = 10_000
FILES = {
    "results": "Campaign Results.xlsx",
    "catalog": "Offer Catalog.xlsx",
    "response": "Campaign Response.xlsx",
}
CHANNELS = ["mail_orders", "phone_orders", "web_orders", "unknown_orders"]
CHANNEL_LABELS = {"mail_orders": "Mail", "phone_orders": "Phone", "web_orders": "Web", "unknown_orders": "Unknown"}
RESP_NUM = CHANNELS + ["gross_orders", "net_orders", "refund_orders", "gross_sales", "refund_amount", "net_sales"]
SUM_COLS = ["records", "mailed", "net_pl"] + RESP_NUM
UNMATCHED = "(no catalog match)"
UNNAMED = "(unnamed segment)"
FILTER_KEYS = ("months", "brand", "category", "product_family", "list_source", "segment", "campaign_group")
CATALOG_KEYS = ("brand", "category", "product_family")
ZONES = ["Scale", "Keep", "Gather evidence", "Pause"]

DEFINITIONS = [
    ("Month", "Calendar month of mail_date (YYYY-MM). Comparison months are compared on the same filters."),
    ("Volume mailed", "Σ mailed."),
    ("Net P/L", "Σ net_pl — reported actual P/L in source units. predicted_pl is never mixed into actuals."),
    ("Net P/L per 1,000 mailed", "1,000 × Σ net_pl ÷ Σ mailed. A ratio of sums (volume-weighted), never an average of row ratios."),
    ("Net orders per 1,000 mailed", "1,000 × Σ net_orders ÷ Σ mailed (response rate)."),
    ("Net P/L per net order", "Σ net_pl ÷ Σ net_orders (profit quality of each response)."),
    ("Refund rate", "Σ refund_orders ÷ Σ gross_orders."),
    ("Channel mix", "Mail / phone / web / unknown orders and their share of the four-channel sum. Unknown is a real source bucket and is shown, not hidden."),
    ("Named segment", "segment label after trimming whitespace. Blank labels become '(unnamed segment)': kept in every total, excluded from segment rankings."),
    ("Ranking threshold", f"A segment is ranked only with ≥ {THRESHOLD:,} mailed after filters. In month comparisons the threshold is applied to each month separately."),
    ("Catalog enrichment", "offer_code trimmed + upper-cased, joined many-to-one to the catalog. Rows without a match stay in all unfiltered totals as '(no catalog match)'; a brand/category filter excludes them and the screen says how many."),
    ("Brand", "Catalog brand trimmed; case variants merged to the most frequent spelling (e.g. 'House of man' → 'House of Man')."),
    ("External lists", "list_source exactly 'External'. Coops and Multis are separate sources and are not included."),
    ("Decision zones", "Scale: ≥ threshold, rate above the filtered portfolio rate and positive in every month where it had ≥ threshold mailed (at least 2 such months; 1 when a single month is selected). "
                       "Pause: ≥ threshold, negative rate overall and in its latest qualifying month. "
                       "Gather evidence: below threshold, or rate changes sign between qualifying months, or recovered in the latest month. Keep: the rest."),
]


# ----------------------------------------------------------------------------- helpers
def records(df: pd.DataFrame, cols=None) -> list[dict]:
    d = df if cols is None else df[[c for c in cols if c in df.columns]]
    return json.loads(d.round(4).to_json(orient="records"))


def row_dict(s: pd.Series) -> dict:
    return json.loads(s.round(4).to_json())


def fmt_int(x) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:,.0f}"


def fmt_money(x) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:+,.0f}"


def fmt_rate(x) -> str:
    return "–" if x is None or pd.isna(x) else f"{x:+,.1f}"


def _ratio(a, b, scale=1.0):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = scale * a / b
    r[~np.isfinite(r)] = np.nan
    return r


def _sha(path: Path) -> str:
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()[:10]


# ----------------------------------------------------------------------------- build
def build(results: pd.DataFrame, catalog: pd.DataFrame, response: pd.DataFrame):
    """Clean + join the three workbooks. Returns (fact table, checks table)."""
    chk = []

    def add(check, ok, detail, rows=0, level="WARN", mailed=None):
        if isinstance(ok, (bool, np.bool_)):
            ok = bool(ok)
        chk.append({"check": check, "status": "PASS" if ok is True else (level if ok is False else ok),
                    "detail": detail, "rows": int(rows), "mailed": None if mailed is None else int(mailed)})

    r = results.copy()
    r.columns = [str(c).strip() for c in r.columns]
    n_rows = len(r)
    r["mailed"] = pd.to_numeric(r["mailed"], errors="coerce")
    total_mailed = r["mailed"].sum()

    dup = r["record_id"].duplicated()
    add("record_id unique in Campaign Results", not dup.any(), f"{dup.sum()} duplicate record_id", dup.sum(), "FAIL")

    r["mail_date"] = pd.to_datetime(r["mail_date"], errors="coerce")
    bad = r["mail_date"].isna()
    add("mail_date parses as a date", not bad.any(), f"{bad.sum()} rows without a valid mail_date", bad.sum(), "FAIL")
    r["month"] = r["mail_date"].dt.strftime("%Y-%m").fillna("(no date)")
    vc = r["month"].value_counts().sort_index()
    add("Months covered", "INFO", ", ".join(f"{m}: {n:,} rows" for m, n in vc.items()), n_rows)

    badm = r["mailed"].isna() | (r["mailed"] <= 0)
    add("mailed is a positive count", not badm.any(), f"{badm.sum()} rows with blank/zero/negative mailed", badm.sum())
    r["mailed"] = r["mailed"].fillna(0)
    r["net_pl"] = pd.to_numeric(r["net_pl"], errors="coerce")
    add("net_pl present", r["net_pl"].notna().all(), f"{r['net_pl'].isna().sum()} blank net_pl (counted as 0)", r["net_pl"].isna().sum())
    r["net_pl"] = r["net_pl"].fillna(0.0)
    pp = pd.to_numeric(r.get("predicted_pl"), errors="coerce")
    add("predicted_pl coverage", "INFO", f"{pp.notna().sum():,} of {n_rows:,} rows have predicted_pl (source estimate, may be blank) — not used in actual metrics", pp.isna().sum())

    s = r["segment"].astype("string")
    t = s.str.strip()
    ws = int((s.notna() & (s != t)).sum())
    add("Segment labels trimmed", "INFO", f"{ws} labels had leading/trailing whitespace and were grouped after trimming", ws)
    named = t.notna() & (t != "")
    r["segment"] = t.where(named, UNNAMED).astype(str)
    add("Blank segment labels", "INFO" if named.all() else "WARN",
        f"{(~named).sum()} rows / {r.loc[~named, 'mailed'].sum():,.0f} mailed ({r.loc[~named, 'mailed'].sum() / total_mailed:.2%}) — kept in totals, excluded from rankings",
        (~named).sum(), mailed=r.loc[~named, "mailed"].sum())

    for col in ("list_source", "campaign_group", "mailing_code", "source_code", "offer_code"):
        if col in r:
            r[col] = r[col].astype("string").fillna("(blank)").astype(str)
    near = sorted(v for v in r["list_source"].unique() if v.strip().casefold() == "external" and v != "External")
    add("list_source 'External' is exact", not near, f"values: {', '.join(sorted(r['list_source'].unique()))}" + (f"; near-variants NOT treated as External: {near}" if near else ""))

    # --- catalog
    c = catalog.copy()
    c.columns = [str(x).strip() for x in c.columns]
    c["offer_key"] = c["offer_code"].astype("string").str.strip().str.upper()
    dk = c["offer_key"].duplicated(keep=False)
    conflict = 0
    if dk.any():
        conflict = int((c[dk].groupby("offer_key")[list(CATALOG_KEYS)].nunique() > 1).any(axis=1).sum())
    add("Catalog offer_code is a unique key", not dk.any(),
        f"{c['offer_key'].duplicated().sum()} duplicate keys ({conflict} with conflicting brand/category) — first kept so the join cannot duplicate mailings",
        c["offer_key"].duplicated().sum())
    c = c.drop_duplicates("offer_key")
    b = c["brand"].astype("string").str.strip()
    canon = b.dropna().groupby(b.dropna().str.casefold()).agg(lambda x: x.value_counts().index[0])
    variants = b.dropna().groupby(b.dropna().str.casefold()).agg(lambda x: sorted(set(x)))
    merged = {canon[k]: v for k, v in variants.items() if len(v) > 1}
    c["brand"] = b.str.casefold().map(canon)
    add("Brand spelling variants merged", "INFO" if merged else True,
        "; ".join(f"{k} ← {v}" for k, v in merged.items()) or "no variants", sum(len(v) for v in merged.values()))
    c["category"] = c["category"].astype("string").str.strip().str.upper()
    c["product_family"] = c["product_family"].astype("string").str.strip()

    r["offer_key"] = r["offer_code"].str.strip().str.upper()
    exact = r["offer_code"].isin(set(catalog["offer_code"].astype(str)))
    r = r.merge(c[["offer_key", *CATALOG_KEYS]], on="offer_key", how="left", validate="many_to_one", indicator="_cat")
    r["catalog_match"] = r["_cat"] == "both"
    r = r.drop(columns="_cat")
    um = ~r["catalog_match"]
    codes = sorted(r.loc[um, "offer_code"].unique())
    add("Results rows matched to Offer Catalog", not um.any(),
        f"{um.sum()} rows / {r.loc[um, 'mailed'].sum():,.0f} mailed ({r.loc[um, 'mailed'].sum() / total_mailed:.2%}) have no catalog match — kept in totals as '{UNMATCHED}'. "
        f"{len(codes)} codes: {', '.join(codes[:8])}{' …' if len(codes) > 8 else ''}",
        um.sum(), mailed=r.loc[um, "mailed"].sum())
    norm_only = int((r["catalog_match"] & ~exact).sum())
    if norm_only:
        add("Matched only after trimming/upper-casing offer_code", "INFO", f"{norm_only} rows", norm_only)
    for col in CATALOG_KEYS:
        r[col] = r[col].astype("string").where(r["catalog_match"], UNMATCHED).fillna("(blank)").astype(str)

    # --- response
    sp = response.copy()
    sp.columns = [str(x).strip() for x in sp.columns]
    rd = sp["record_id"].duplicated()
    add("record_id unique in Campaign Response", not rd.any(), f"{rd.sum()} duplicates — first kept", rd.sum(), "FAIL")
    sp = sp.drop_duplicates("record_id")
    miss = ~r["record_id"].isin(sp["record_id"])
    extra = ~sp["record_id"].isin(r["record_id"])
    add("Every mailing has a response row", not miss.any(),
        f"{miss.sum()} mailing rows without response (orders = 0); {extra.sum()} response rows without a mailing (ignored)", miss.sum())
    r = r.merge(sp[["record_id"] + [x for x in RESP_NUM if x in sp.columns]], on="record_id", how="left", validate="one_to_one")
    for col in RESP_NUM:
        r[col] = pd.to_numeric(r[col], errors="coerce").fillna(0)
    r["has_response"] = ~miss
    gap = r["gross_orders"] - r[CHANNELS].sum(axis=1)
    add("Channel orders add up to gross_orders", not (gap != 0).any(),
        f"{(gap != 0).sum()} rows differ (net {gap.sum():+,.0f} orders). Channel views use channel columns; order totals use gross/net columns",
        (gap != 0).sum())
    r["channel_gap"] = gap
    ng = (r["gross_orders"] - r["refund_orders"]) != r["net_orders"]
    add("net_orders = gross_orders − refund_orders", not ng.any(), f"{ng.sum()} rows differ", ng.sum())
    sg = (r["gross_sales"] - r["refund_amount"] - r["net_sales"]).abs() > 0.01
    add("net_sales = gross_sales − refund_amount", not sg.any(), f"{sg.sum()} rows differ", sg.sum())

    ok = len(r) == n_rows and abs(r["mailed"].sum() - total_mailed) < 0.5
    add("Totals reconcile after joins (no rows lost or duplicated)", ok,
        f"{len(r):,} rows, {r['mailed'].sum():,.0f} mailed, Net P/L {r['net_pl'].sum():,.2f}", len(r), "FAIL")
    return r, pd.DataFrame(chk)


@dataclass
class Dataset:
    df: pd.DataFrame
    checks: pd.DataFrame
    meta: dict


def load_dataset(folder, overrides: dict | None = None) -> Dataset:
    folder = Path(folder)
    paths = {k: Path((overrides or {}).get(k) or folder / f) for k, f in FILES.items()}
    raw = {k: pd.read_excel(p) for k, p in paths.items()}
    df, checks = build(raw["results"], raw["catalog"], raw["response"])
    files = {FILES[k]: {"path": str(p), "sha1": _sha(p),
                        "modified": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")}
             for k, p in paths.items()}
    version = hashlib.sha1("".join(v["sha1"] for v in files.values()).encode()).hexdigest()[:8]
    meta = {"folder": str(folder), "files": files, "version": version,
            "loaded_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "rows": len(df),
            "months": sorted(m for m in df["month"].unique() if m != "(no date)")}
    return Dataset(df, checks, meta)


class DataStore:
    """Holds the current and the previous dataset so a refresh can be explained."""

    def __init__(self, folder, threshold: int = THRESHOLD):
        self.base = Path(folder).resolve().parent
        self.threshold = threshold
        self.previous: Dataset | None = None
        self.current = load_dataset(folder)

    @classmethod
    def from_dataset(cls, ds: "Dataset", base, threshold: int = THRESHOLD) -> "DataStore":
        """A per-session store that starts from an already loaded dataset (no disk read)."""
        obj = cls.__new__(cls)
        obj.base, obj.threshold, obj.previous, obj.current = Path(base).resolve(), threshold, None, ds
        return obj

    def _resolve(self, folder):
        p = Path(folder)
        p = (p if p.is_absolute() else self.base / p).resolve()
        if p != self.base and self.base not in p.parents:
            raise ValueError("folder must be inside the application folder")
        return p

    def reload(self, folder=None, overrides=None) -> dict:
        new = load_dataset(self._resolve(folder) if folder else self.current.meta["folder"], overrides)
        self.previous, self.current = self.current, new
        return what_changed(self.previous, self.current, self.threshold)

    def diff(self):
        return None if self.previous is None else what_changed(self.previous, self.current, self.threshold)


# ----------------------------------------------------------------------------- filtering + aggregation
def normalize_filters(filters) -> dict:
    out = {}
    for k, v in (filters or {}).items():
        if k not in FILTER_KEYS or v in (None, "", [], ()):
            continue
        vals = [str(x) for x in (v if isinstance(v, (list, tuple, set)) else [v]) if str(x).strip()]
        if vals:
            out[k] = vals
    return out


def _mask(df, f):
    m = pd.Series(True, index=df.index)
    notes = []
    for k, vals in f.items():
        col = "month" if k == "months" else k
        colv = df[col].astype(str).str.strip().str.casefold()
        want = {v.strip().casefold() for v in vals}
        present = set(colv.unique())
        missing = [v for v in vals if v.strip().casefold() not in present]
        if missing:
            notes.append(f"{k}: no rows for {missing}")
        m &= colv.isin(want)
    return m, notes


def apply_filters(df: pd.DataFrame, filters):
    """Returns (filtered df, applied filters, notes). Matching is case-insensitive on exact labels."""
    f = normalize_filters(filters)
    m, notes = _mask(df, f)
    if any(k in f for k in CATALOG_KEYS):
        other, _ = _mask(df, {k: v for k, v in f.items() if k not in CATALOG_KEYS})
        lost = other & ~df["catalog_match"]
        if lost.any():
            notes.append(f"{lost.sum()} rows / {df.loc[lost, 'mailed'].sum():,.0f} mailed have no catalog match, so a brand/category filter cannot include them "
                         f"(they stay in unfiltered totals)")
    return df[m], f, notes


def add_rates(g: pd.DataFrame) -> pd.DataFrame:
    g = g.copy()
    g["pl_per_1k"] = _ratio(g["net_pl"], g["mailed"], 1000)
    g["orders_per_1k"] = _ratio(g["net_orders"], g["mailed"], 1000)
    g["sales_per_1k"] = _ratio(g["net_sales"], g["mailed"], 1000)
    g["pl_per_order"] = _ratio(g["net_pl"], g["net_orders"])
    g["refund_rate"] = _ratio(g["refund_orders"], g["gross_orders"])
    tot = g[CHANNELS].sum(axis=1)
    for c in CHANNELS:
        g[c.replace("_orders", "_share")] = _ratio(g[c], tot)
    return g


def summarize(df: pd.DataFrame, by=None) -> pd.DataFrame:
    d = df.assign(records=1)
    if by:
        by = [by] if isinstance(by, str) else list(by)
        g = d.groupby(by, dropna=False)[SUM_COLS].sum().reset_index()
    else:
        g = pd.DataFrame([d[SUM_COLS].sum()])
    return add_rates(g)


def period_of(df) -> str:
    ms = sorted(m for m in df["month"].unique() if m != "(no date)")
    if not ms:
        return "no data"
    return ms[0] if len(ms) == 1 else f"{ms[0]} to {ms[-1]} ({len(ms)} months)"


def coverage(df_f, df_all, applied, threshold=THRESHOLD, notes=None) -> dict:
    mailed = float(df_f["mailed"].sum())
    allm = float(df_all["mailed"].sum()) or 1.0
    w = list(notes or [])
    if df_f.empty:
        w.append("No rows match these filters — cannot answer from this data.")
    elif mailed < threshold:
        w.append(f"Only {mailed:,.0f} mailed match — below the {threshold:,} threshold; treat any rate as directional.")
    un = df_f.loc[df_f["segment"] == UNNAMED, "mailed"].sum()
    if un:
        w.append(f"{un:,.0f} mailed ({un / max(mailed, 1):.1%}) have no segment label: in totals, not in rankings.")
    ch = df_f[CHANNELS].sum()
    if ch.sum():
        us = ch["unknown_orders"] / ch.sum()
        if us >= 0.15:
            w.append(f"Unknown channel is {us:.0%} of orders — channel conclusions are weaker.")
    gap = int((df_f["channel_gap"] != 0).sum())
    if gap:
        w.append(f"{gap} rows where channel orders ≠ gross_orders (net {df_f['channel_gap'].sum():+,.0f} orders).")
    if "months" in applied:
        miss = [m for m in applied["months"] if m not in set(df_all["month"])]
        if miss:
            w.append(f"Requested months not in data: {miss}.")
    same_period = df_all[df_all["month"].isin(set(df_f["month"]))]["mailed"].sum() or 1.0
    return {"rows": int(len(df_f)), "mailed": int(mailed),
            "share_of_mailed_in_same_months_unfiltered": round(mailed / same_period, 4),
            "share_of_all_mailed_all_months": round(mailed / allm, 4),
            "unmatched_catalog_rows_in_selection": int((~df_f["catalog_match"]).sum()), "warnings": w}


# ----------------------------------------------------------------------------- decisions
_DEC_CACHE: dict = {}


def decisions(df: pd.DataFrame, threshold=THRESHOLD):
    """Memoised for the same frame object (dashboard, actions and report reuse one filtered frame)."""
    key = (id(df), len(df), float(df["mailed"].sum()) if len(df) else 0.0, threshold)
    hit = _DEC_CACHE.get(key)
    if hit is not None and hit[0] is df:
        return hit[1].copy(), hit[2]
    seg, bench = _decisions(df, threshold)
    if len(_DEC_CACHE) > 8:
        _DEC_CACHE.clear()
    _DEC_CACHE[key] = (df, seg, bench)
    return seg.copy(), bench


def _decisions(df: pd.DataFrame, threshold=THRESHOLD):
    """Per named segment: totals, month consistency and a decision zone. Returns (table, portfolio rate)."""
    bench = float(summarize(df)["pl_per_1k"].iloc[0]) if len(df) else float("nan")
    named = df[df["segment"] != UNNAMED]
    if named.empty:
        return pd.DataFrame(columns=["segment", "zone", "reason"]), bench
    seg = summarize(named, "segment")
    pm = summarize(named, ["segment", "month"])
    q = pm[pm["mailed"] >= threshold].sort_values("month")
    st = q.groupby("segment").agg(q_months=("month", "count"),
                                  pos_months=("pl_per_1k", lambda s: int((s > 0).sum())),
                                  latest_q_month=("month", "last"),
                                  latest_q_rate=("pl_per_1k", "last")).reset_index()
    seg = seg.merge(st, on="segment", how="left")
    seg[["q_months", "pos_months"]] = seg[["q_months", "pos_months"]].fillna(0).astype(int)
    need = min(2, df["month"].nunique())  # one-month selection: consistency needs 1 qualifying month
    zones, reasons = [], []
    for r in seg.itertuples():
        if r.mailed < threshold:
            z, why = "Gather evidence", f"only {r.mailed:,.0f} mailed (< {threshold:,})"
        elif r.pl_per_1k < 0:
            if pd.notna(r.latest_q_rate) and r.latest_q_rate > 0:
                z, why = "Gather evidence", f"negative overall but +{r.latest_q_rate:,.0f}/1k in {r.latest_q_month}"
            else:
                z, why = "Pause", f"{r.pl_per_1k:+,.0f}/1k on {r.mailed:,.0f} mailed"
        elif r.q_months >= need and r.pos_months == r.q_months and r.pl_per_1k >= bench:
            z, why = "Scale", f"positive in {r.pos_months}/{r.q_months} qualifying months, above portfolio {bench:+,.0f}/1k"
        elif r.q_months >= 2 and r.pos_months < r.q_months:
            z, why = "Gather evidence", f"sign changes: positive in {r.pos_months}/{r.q_months} qualifying months"
        else:
            z, why = "Keep", "profitable, not (yet) proven to beat the portfolio every month"
        zones.append(z)
        reasons.append(why)
    seg["zone"] = zones
    seg["reason"] = reasons
    return seg, bench


def _action(row, bench, threshold, kind):
    d = {"segment": row["segment"], "mailed": int(row["mailed"]), "net_pl": round(float(row["net_pl"]), 2),
         "pl_per_1k": round(float(row["pl_per_1k"]), 2), "orders_per_1k": round(float(row["orders_per_1k"]), 2),
         "qualifying_months": int(row["q_months"]), "positive_months": int(row["pos_months"]), "reason": row["reason"]}
    if kind == "scale":
        d["text"] = (f"Scale '{row['segment']}': {row['pl_per_1k']:+,.0f} Net P/L per 1,000 on {row['mailed']:,.0f} mailed "
                     f"(Net P/L {row['net_pl']:+,.0f}; portfolio {bench:+,.0f}/1k). Each extra 10,000 mailed ≈ {row['pl_per_1k'] * 10:+,.0f} if the rate holds — add volume in steps.")
    elif kind == "pause":
        d["text"] = (f"Pause '{row['segment']}': {row['pl_per_1k']:+,.0f} Net P/L per 1,000 on {row['mailed']:,.0f} mailed "
                     f"(Net P/L {row['net_pl']:+,.0f}). Not mailing it at the same volume avoids ≈ {abs(row['net_pl']):,.0f}.")
    else:
        d["text"] = (f"Test '{row['segment']}': {row['pl_per_1k']:+,.0f} per 1,000 on {row['mailed']:,.0f} mailed — {row['reason']}. "
                     + (f"Mail a controlled cell to reach ≥ {threshold:,} before deciding." if row["mailed"] < threshold
                        else "Hold volume flat and re-read next month before scaling or pausing."))
    return d


def recommend_actions(df: pd.DataFrame, threshold=THRESHOLD, top=3) -> dict:
    dec, bench = decisions(df, threshold)
    out = {"benchmark_pl_per_1k": None if pd.isna(bench) else round(bench, 2), "threshold": threshold,
           "zone_counts": dec["zone"].value_counts().to_dict() if len(dec) else {}}
    if not len(dec):
        return {**out, "scale": [], "pause": [], "evidence": []}
    sc = dec[dec["zone"] == "Scale"].sort_values("pl_per_1k", ascending=False)
    pa = dec[dec["zone"] == "Pause"].sort_values("net_pl")
    ev = dec[(dec["zone"] == "Gather evidence") & (dec["net_pl"] > 0)].sort_values("net_pl", ascending=False)
    out["scale"] = [_action(r, bench, threshold, "scale") for _, r in sc.head(top).iterrows()]
    out["pause"] = [_action(r, bench, threshold, "pause") for _, r in pa.head(top).iterrows()]
    out["evidence"] = [_action(r, bench, threshold, "evidence") for _, r in ev.head(top).iterrows()]
    return out


# ----------------------------------------------------------------------------- month comparison
def compare_months(df: pd.DataFrame, a: str, b: str, threshold=THRESHOLD, dim="segment") -> dict:
    A, B = df[df["month"] == a], df[df["month"] == b]
    ta, tb = summarize(A).iloc[0], summarize(B).iloc[0]

    def rank(D):
        d = D[D["segment"] != UNNAMED] if dim == "segment" else D
        g = summarize(d, dim)
        q = g[g["mailed"] >= threshold].sort_values("pl_per_1k", ascending=False).reset_index(drop=True)
        q["rank"] = q.index + 1
        return q, g

    qa, ga = rank(A)
    qb, gb = rank(B)
    cols = [dim, "rank", "mailed", "net_pl", "pl_per_1k"]
    m = qa[cols].merge(qb[cols], on=dim, how="outer", suffixes=("_a", "_b"))
    m["rate_change"] = m["pl_per_1k_b"] - m["pl_per_1k_a"]
    m["status"] = np.select([m["rank_a"].notna() & m["rank_b"].notna(), m["rank_a"].notna()],
                            ["ranked in both", f"only {a}"], f"only {b}")
    m = m.sort_values(["rank_b", "rank_a"], na_position="last").reset_index(drop=True)
    pa = summarize(A, dim)[[dim, "net_pl"]]
    pb = summarize(B, dim)[[dim, "net_pl"]]
    br = pa.merge(pb, on=dim, how="outer", suffixes=("_a", "_b")).fillna({"net_pl_a": 0, "net_pl_b": 0})
    br["delta"] = br["net_pl_b"] - br["net_pl_a"]
    topb = br.reindex(br["delta"].abs().sort_values(ascending=False).index).head(8)
    bridge = [{"label": r[dim], "delta": round(r["delta"], 2)} for _, r in topb.iterrows()]
    bridge.append({"label": "All other", "delta": round(br["delta"].sum() - topb["delta"].sum(), 2)})
    return {"month_a": a, "month_b": b, "threshold": threshold, "dimension": dim,
            "totals": {a: row_dict(ta[["mailed", "net_pl", "pl_per_1k", "net_orders", "orders_per_1k"]]),
                       b: row_dict(tb[["mailed", "net_pl", "pl_per_1k", "net_orders", "orders_per_1k"]])},
            "ranked_counts": {a: len(qa), b: len(qb)},
            "below_threshold": {a: {"groups": int((ga["mailed"] < threshold).sum()), "mailed": int(ga.loc[ga["mailed"] < threshold, "mailed"].sum())},
                                b: {"groups": int((gb["mailed"] < threshold).sum()), "mailed": int(gb.loc[gb["mailed"] < threshold, "mailed"].sum())}},
            "ranking": m, "bridge": bridge, "net_pl_a": float(ta["net_pl"]), "net_pl_b": float(tb["net_pl"])}


# ----------------------------------------------------------------------------- refresh diff
COMPARE_COLS = ["mail_date", "segment", "list_source", "offer_code", "mailed", "net_pl", "brand", "category",
                "gross_orders", "net_orders", "net_sales"] + CHANNELS


def what_changed(old: Dataset, new: Dataset, threshold=THRESHOLD) -> dict:
    o, n = old.df.set_index("record_id"), new.df.set_index("record_id")
    added, removed = n.index.difference(o.index), o.index.difference(n.index)
    common = n.index.intersection(o.index)
    col_changes, changed = {}, pd.Index([])
    for c in COMPARE_COLS:
        if c in o and c in n:
            diff = o.loc[common, c].astype(str) != n.loc[common, c].astype(str)
            if diff.any():
                col_changes[c] = int(diff.sum())
                changed = changed.union(common[diff.values])
    files = {f: {"old": old.meta["files"][f]["sha1"], "new": new.meta["files"][f]["sha1"],
                 "changed": old.meta["files"][f]["sha1"] != new.meta["files"][f]["sha1"]} for f in new.meta["files"]}
    to, tn = summarize(old.df).iloc[0], summarize(new.df).iloc[0]
    keys = ["mailed", "net_pl", "pl_per_1k", "net_orders", "orders_per_1k", "unknown_share"]
    totals = {k: {"old": round(float(to[k]), 4), "new": round(float(tn[k]), 4), "delta": round(float(tn[k] - to[k]), 4)} for k in keys}
    mo, mn = summarize(old.df, "month"), summarize(new.df, "month")
    bm = mo[["month", "mailed", "net_pl", "pl_per_1k", "unknown_share"]].merge(
        mn[["month", "mailed", "net_pl", "pl_per_1k", "unknown_share"]], on="month", how="outer", suffixes=("_old", "_new"))
    for k in ("mailed", "net_pl", "pl_per_1k", "unknown_share"):
        bm[f"{k}_delta"] = bm[f"{k}_new"].fillna(0) - bm[f"{k}_old"].fillna(0)
    so = summarize(old.df, "segment")[["segment", "net_pl"]]
    sn = summarize(new.df, "segment")[["segment", "net_pl", "mailed", "pl_per_1k"]]
    sm = so.merge(sn, on="segment", how="outer", suffixes=("_old", "_new")).fillna({"net_pl_old": 0, "net_pl_new": 0})
    sm["delta"] = sm["net_pl_new"] - sm["net_pl_old"]
    movers = sm.reindex(sm["delta"].abs().sort_values(ascending=False).index).head(8)
    do, _ = decisions(old.df, threshold)
    dn, _ = decisions(new.df, threshold)
    z = do[["segment", "zone", "pl_per_1k", "mailed"]].merge(dn[["segment", "zone", "pl_per_1k", "mailed"]], on="segment", how="outer", suffixes=("_old", "_new"))
    z = z[z["zone_old"].fillna("-") != z["zone_new"].fillna("-")]
    z = z[(z["mailed_new"].fillna(0) >= threshold) | (z["mailed_old"].fillna(0) >= threshold)]
    ao, an = recommend_actions(old.df, threshold, 1), recommend_actions(new.df, threshold, 1)
    co = old.checks.set_index("check")[["status", "detail"]]
    cn = new.checks.set_index("check")[["status", "detail"]]
    cc = co.join(cn, how="outer", lsuffix="_old", rsuffix="_new")
    cc = cc[(cc["status_old"] != cc["status_new"]) | (cc["detail_old"] != cc["detail_new"])].reset_index()
    months_added = sorted(set(new.meta["months"]) - set(old.meta["months"]))
    headline = (f"{len(added)} rows added, {len(removed)} removed, {len(changed)} changed; "
                f"Net P/L {to['net_pl']:,.0f} → {tn['net_pl']:,.0f} ({tn['net_pl'] - to['net_pl']:+,.0f}); "
                f"per 1k {to['pl_per_1k']:+,.1f} → {tn['pl_per_1k']:+,.1f}"
                + (f"; new months {months_added}" if months_added else ""))
    return {"headline": headline, "old_version": old.meta["version"], "new_version": new.meta["version"],
            "files": files, "rows_added": int(len(added)), "rows_removed": int(len(removed)), "rows_changed": int(len(changed)),
            "changed_columns": col_changes, "months_added": months_added,
            "months_removed": sorted(set(old.meta["months"]) - set(new.meta["months"])),
            "totals": totals, "by_month": records(bm), "segment_movers": records(movers),
            "zone_changes": records(z), "top_actions_old": {k: ao[k][:1] for k in ("scale", "pause")},
            "top_actions_new": {k: an[k][:1] for k in ("scale", "pause", "evidence")},
            "check_changes": records(cc)}


# ----------------------------------------------------------------------------- campaign report (right panel)
def campaign_report(df: pd.DataFrame, threshold=THRESHOLD) -> dict:
    """Deterministic brief: what happened + what to do in the next campaign + what to check. Same metrics as everywhere."""
    if df.empty:
        return {"period": "no data", "happened": ["No rows match the filters."], "next": [], "check": []}
    t = summarize(df).iloc[0]
    mo = summarize(df, "month")
    hp = [f"**{t.mailed:,.0f}** mailed · Net P/L **{t.net_pl:+,.0f}** · **{t.pl_per_1k:+,.0f}** per 1,000 mailed."]
    l0 = None
    if len(mo) >= 2:
        f0, l0 = mo.iloc[0], mo.iloc[-1]
        hp.append(f"Yield per 1,000 went **{f0.pl_per_1k:+,.0f} ({f0.month}) → {l0.pl_per_1k:+,.0f} ({l0.month})** "
                  f"while volume went {f0.mailed / 1000:,.0f}k → {l0.mailed / 1000:,.0f}k.")
    ls = summarize(df, "list_source")
    lsq = ls[ls["mailed"] >= threshold].sort_values("pl_per_1k", ascending=False)
    neg = lsq[lsq["pl_per_1k"] < 0]
    if len(lsq):
        b = lsq.iloc[0]
        hp.append(f"Best list source **{b.list_source}**: {b.pl_per_1k:+,.0f}/1k on {b.mailed:,.0f} mailed.")
    if len(neg):
        hp.append("Losing list sources: " + ", ".join(
            f"**{r.list_source}** {r.pl_per_1k:+,.0f}/1k on {r.mailed:,.0f} ({r.net_pl:+,.0f})" for r in neg.itertuples()) + ".")
    ch = t[CHANNELS]
    if ch.sum():
        hp.append("Orders by channel: " + " · ".join(f"{CHANNEL_LABELS[c]} {ch[c] / ch.sum():.0%}" for c in CHANNELS)
                  + f" — {t.orders_per_1k:.1f} net orders per 1,000.")
    acts = recommend_actions(df, threshold)
    nx = []
    if acts["scale"]:
        a = acts["scale"][0]
        nx.append(f"**Scale {a['segment']}** — {a['pl_per_1k']:+,.0f}/1k on {a['mailed']:,} mailed; "
                  f"each +10k mailed ≈ {a['pl_per_1k'] * 10:+,.0f}. Add volume in steps.")
    if acts["pause"]:
        a = acts["pause"][0]
        nx.append(f"**Pause {a['segment']}** — {a['pl_per_1k']:+,.0f}/1k on {a['mailed']:,} mailed; avoids ≈ {abs(a['net_pl']):,.0f}.")
    if len(neg):
        w = neg.sort_values("net_pl").iloc[0]
        nx.append(f"**Cut or re-price {w.list_source} lists** — {w.pl_per_1k:+,.0f}/1k on {w.mailed:,.0f} mailed lost {abs(w.net_pl):,.0f}.")
    if acts["evidence"]:
        e = acts["evidence"][0]
        nx.append(f"**Test {e['segment']}** — {e['pl_per_1k']:+,.0f}/1k on {e['mailed']:,} mailed; "
                  + (f"mail a {threshold:,}+ cell before deciding." if e["mailed"] < threshold else "hold volume and re-read next month."))
    if l0 is not None and t.pl_per_1k > 0 and l0.pl_per_1k < 0.5 * t.pl_per_1k:
        nx.append(f"**Don't add volume blindly** — {l0.month} earned {l0.pl_per_1k:+,.0f}/1k vs {t.pl_per_1k:+,.0f}/1k for the period; fix the list/segment mix first.")
    ck = []
    um = ~df["catalog_match"]
    if um.any():
        ck.append(f"{um.sum()} rows / {df.loc[um, 'mailed'].sum():,.0f} mailed have no catalog match (kept in totals).")
    gap = int((df["channel_gap"] != 0).sum())
    if gap:
        ck.append(f"{gap} rows where channel orders ≠ gross orders.")
    un = df.loc[df["segment"] == UNNAMED, "mailed"].sum()
    if un:
        ck.append(f"{un:,.0f} mailed without a segment label (not ranked).")
    if ch.sum() and ch["unknown_orders"] / ch.sum() >= 0.05:
        ck.append(f"Unknown channel is {ch['unknown_orders'] / ch.sum():.0%} of orders.")
    return {"period": period_of(df), "happened": hp, "next": nx, "check": ck}
