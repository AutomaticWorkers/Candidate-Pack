"""AI Marketing Decision Maker — direct-mail dashboard (left) + always-open AI assistant with campaign report (right).

One metric layer (metrics.py) for both. Run:  streamlit run app.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import metrics as M
from agent import Assistant, load_env

HERE = Path(__file__).resolve().parent
load_env()
st.set_page_config(page_title="AI Marketing Decision Maker", page_icon="📬", layout="wide", initial_sidebar_state="collapsed")

ZONE_COLORS = {"Scale": "#0aac23", "Keep": "#b4b4b4", "Gather evidence": "#fbb315", "Pause": "#dc3c3d"}
CH_COLORS = {"Mail": "#257de0", "Phone": "#f47230", "Web": "#00b894", "Unknown": "#b4b4b4"}
BLUE = "#257de0"
POS, NEG = "#257de0", "#dc3c3d"
FONT = dict(size=15)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stMarkdown, button, input, textarea, [data-testid="stMetricValue"] {font-family:'Inter',system-ui,sans-serif !important}
.stApp{background:#f3f5fa}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"]{display:none !important}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"]{display:none}
.block-container{padding:.6rem 1.4rem 1rem 1.4rem;max-width:100% !important}
.hero{text-align:center;padding:4px 0 6px}
.hero h1{color:#191919 !important;font-size:2.05rem !important;font-weight:800 !important;letter-spacing:-.03em;margin:0 !important;padding:0 !important}
.hero .sub{color:#c7d6f0;font-size:.95rem;margin-top:2px}
.hero .badge{display:inline-block;background:rgba(255,255,255,.14);color:#e8f0ff;border:1px solid rgba(255,255,255,.22);
             border-radius:999px;padding:2px 10px;font-size:.72rem;font-weight:600;letter-spacing:.06em;text-transform:uppercase;margin-bottom:4px}
div[data-testid="stPopover"] button{background:#fff;border:1px solid #dfe5ef;border-radius:10px;min-height:2.4rem;font-weight:600;font-size:.9rem;
      box-shadow:0 1px 2px rgba(16,24,40,.05);color:#1f2937}
div[data-testid="stPopover"] button:hover{border-color:#1d5fd1;color:#1d5fd1}
.ctx{text-align:center;margin:4px 0 8px 0}
.chip{display:inline-block;background:#fff;border:1px solid #e3e8f0;border-radius:999px;padding:3px 12px;margin:0 4px 4px 0;font-size:.88rem;color:#374151}
.kpi{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:12px 14px 8px;text-align:center;position:relative}
.kpi .l{color:#6b7280;font-size:.78rem;font-weight:700;letter-spacing:.07em;text-transform:uppercase}
.kpi .v{color:#191919;font-size:2.8rem;font-weight:800;letter-spacing:-.03em;line-height:1.05;margin:4px 0 2px}
.kpi .top{display:flex;justify-content:space-between;align-items:center;gap:6px}
.kpi .d{font-size:.92rem;font-weight:800;white-space:nowrap}
.kpi .vs{font-size:.72rem;color:#9ca3af;font-weight:600;margin-left:3px}
.kpi svg{display:block;margin:0 auto}
.up{color:#15803d}.down{color:#b91c1c}.flat{color:#6b7280}
.act{background:#fff;border:1px solid #e5e7eb;border-left:4px solid var(--c);border-radius:12px;padding:9px 13px}
.act .tag{font-size:.75rem;font-weight:800;letter-spacing:.08em;color:var(--c)}
.act .seg{font-size:1.02rem;font-weight:700;color:#191919;margin:1px 0 2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.act .big{font-size:1.9rem;font-weight:800;color:#191919;letter-spacing:-.02em;line-height:1.15}
.act .big small{font-size:.9rem;color:#666;font-weight:600}
.act .vol{font-size:1rem;color:#191919;font-weight:700;margin-left:8px}
.act .txt{color:#555;font-size:.85rem;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.st-key-c_month, .st-key-c_ls, .st-key-tabs{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:6px 10px 2px;}
.stTabs [data-baseweb="tab-list"]{gap:6px;background:#f3f5fa;padding:5px;border-radius:12px}
.stTabs [data-baseweb="tab"]{border-radius:9px;padding:6px 14px;height:auto;background:transparent}
.stTabs [aria-selected="true"]{background:#fff;box-shadow:0 1px 3px rgba(16,24,40,.12)}
.stTabs [data-baseweb="tab"] p{font-size:1rem;font-weight:600}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"]{display:none}
.st-key-assist{position:sticky;top:1rem;background:#fff;border:1px solid #e6ebf2;border-radius:20px;padding:0 16px 14px;
      box-shadow:0 10px 30px rgba(16,24,40,.08);overflow:hidden}
.ahead{background:#191919;margin:0 -16px 8px;padding:10px 16px;color:#fff}
.ahead .t{font-size:1.1rem;font-weight:800}.ahead .s{color:#c7d6f0;font-size:.86rem}
.rsec{border-radius:10px;padding:7px 11px;margin-bottom:6px;font-size:.85rem;line-height:1.4;color:#1f2937}
.rsec h5{margin:0 0 4px 0;font-size:.82rem;font-weight:800;letter-spacing:.06em;text-transform:uppercase}
.rsec ul, .rsec ol{margin:0;padding-left:1.1rem}.rsec li{margin:2px 0}
.r1{background:#eef4ff}.r1 h5{color:#1d4ed8}.r2{background:#ecfdf3}.r2 h5{color:#15803d}.r3{background:#fff8e6}.r3 h5{color:#a16207}
div[data-testid="stChatMessage"]{background:#f8fafc;border-radius:12px}
.st-key-cmp{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:6px 10px 2px}
.cmpl{font-size:.78rem;font-weight:700;color:#666;letter-spacing:.06em;text-transform:uppercase;margin:0}
.st-key-cmp [data-testid="stSelectbox"]{margin-bottom:-8px}
.st-key-fbar{background:#fff;border:1px solid #e5e7eb;border-radius:12px;padding:6px 10px 0;}
div[data-testid="stButtonGroup"] button{border-radius:999px !important;font-weight:600}
div[data-testid="stButtonGroup"] button[aria-checked="true"], div[data-testid="stButtonGroup"] button[kind*="Active"]{background:#257de0 !important;color:#fff !important;border-color:#257de0 !important}
</style>""", unsafe_allow_html=True)

# ----------------------------------------------------------------------------- state
if "store" not in st.session_state:
    st.session_state.store = M.DataStore(HERE / "data")
    st.session_state.chat = []
    st.session_state.assistant = None
    st.session_state.last_diff = None
    st.session_state.synced = None
store: M.DataStore = st.session_state.store


def assistant() -> Assistant | None:
    if st.session_state.assistant is None:
        try:
            st.session_state.assistant = Assistant(store)
        except Exception as e:
            st.session_state.assistant_error = str(e)
    return st.session_state.assistant


def allow_question() -> bool:
    """Public-demo guard: at most CHAT_DAILY_LIMIT assistant questions per day for the whole site (0 = unlimited)."""
    limit = int(os.getenv("CHAT_DAILY_LIMIT", "0") or 0)
    if limit <= 0:
        return True
    f = HERE / ".usage.json"
    today = datetime.now().strftime("%Y-%m-%d")
    try:
        u = json.loads(f.read_text())
    except Exception:
        u = {}
    n = u.get(today, 0)
    if n >= limit:
        return False
    f.write_text(json.dumps({today: n + 1}))
    return True


def chips(f: dict) -> str:
    if not f:
        return '<span class="chip">all data — no filters</span>'
    return "".join(f'<span class="chip"><b>{k}</b>: {", ".join(v)}</span>' for k, v in f.items())


def route_upload(name: str) -> str | None:
    n = name.lower()
    return "results" if "result" in n else "catalog" if ("catalog" in n or "offer" in n) else "response" if "response" in n else None


def lab(name, key, total=None):
    v = st.session_state.get(key) or []
    return f"{name}: all" if not v or (total and len(v) == total) else f"{name}: {len(v)} selected"


def style(fig, h=380, title=None):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=52 if title else 12, b=8), plot_bgcolor="#fff", paper_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Inter, system-ui, sans-serif", size=14, color="#334155"),
                      title=dict(text=title, font=dict(size=17, color="#0f172a"), x=0.01) if title else None,
                      hoverlabel=dict(font_family="Inter"))
    fig.update_xaxes(gridcolor="#eef1f6", linecolor="#e2e8f0")
    fig.update_yaxes(gridcolor="#eef1f6", linecolor="#e2e8f0")
    return fig


# ----------------------------------------------------------------------------- header + filter bar
df_all = store.current.df
months = store.current.meta["months"]
brands = sorted(b for b in df_all["brand"].unique() if b != M.UNMATCHED) + [M.UNMATCHED]
cats = sorted(c for c in df_all["category"].unique() if c != M.UNMATCHED) + [M.UNMATCHED]
lsrc = sorted(df_all["list_source"].unique())

st.markdown("<div class='hero'><h1>AI Marketing Decision Maker</h1></div>", unsafe_allow_html=True)

MON = {m: pd.Timestamp(m + "-01").strftime("%b") for m in months}


ALL = "All"


def all_pills(col, key, options, fmt=None):
    if key not in st.session_state:
        st.session_state[key] = [ALL]
        st.session_state[key + "_prev"] = [ALL]

    def cb():
        v = list(st.session_state[key] or [])
        prev = st.session_state.get(key + "_prev", [ALL])
        if ALL in v and ALL not in prev:
            v = [ALL]
        elif ALL in v and len(v) > 1:
            v = [x for x in v if x != ALL]
        if not v or len([x for x in v if x != ALL]) == len(options):
            v = [ALL]
        st.session_state[key] = v
        st.session_state[key + "_prev"] = v

    col.pills(key, [ALL] + list(options), selection_mode="multi", key=key, on_change=cb, label_visibility="collapsed",
              format_func=lambda x: x if x == ALL else (fmt(x) if fmt else x))
    v = st.session_state.get(key) or [ALL]
    return [] if ALL in v else v


def val(key, all_label):
    v = st.session_state.get(key) or []
    return all_label if not v else (v[0] if len(v) == 1 else f"{v[0]} +{len(v) - 1}")


with st.container(key="fbar"):
    fb = st.columns([2.3, 3.3, 1, 1, 0.8, 0.8], vertical_alignment="center")
    sel_months = all_pills(fb[0], "f_months", months, fmt=lambda m: MON[m])
    sel_ls = all_pills(fb[1], "f_ls", lsrc)
    with fb[2].popover(val("f_brand", "All brands"), width="stretch"):
        sel_brand = st.pills("Brand", brands, selection_mode="multi", key="f_brand") or []
    with fb[3].popover(val("f_cat", "All categories"), width="stretch"):
        sel_cat = st.pills("Category", cats, selection_mode="multi", key="f_cat") or []
    da, db = (months[-2] if len(months) > 1 else months[0]), months[-1]
    th_now = st.session_state.get("f_th") or M.THRESHOLD
    with fb[4].popover(f"≥{th_now / 1000:,.0f}K", width="stretch"):
        th = st.segmented_control("Ranking threshold", [5_000, 10_000, 20_000, 50_000], default=M.THRESHOLD,
                                  format_func=lambda v: f"{v / 1000:,.0f}k", key="f_th") or M.THRESHOLD
store.threshold = int(th)
with fb[5].popover("Data", width="stretch"):
    meta = store.current.meta
    st.caption(f"Loaded {meta['loaded_at']} · {meta['rows']:,} rows")
    for k, v in meta["files"].items():
        st.caption(f"{k} · `{v['sha1']}` · {v['modified']}")
    ups = st.file_uploader("Replacement workbook(s)", type="xlsx", accept_multiple_files=True,
                           help="File name decides which workbook is replaced (Results / Catalog / Response).")
    folder = st.text_input("…or reload from folder", value=str(Path(meta["folder"]).name),
                           help="Demo: data_replacement_demo (synthetic replacement made by make_replacement.py)")
    if st.button("Refresh data", type="primary", width="stretch"):
        with st.spinner("Reloading, validating, comparing…"):
            target = folder
            if ups:
                vdir = HERE / "data_versions" / datetime.now().strftime("%Y%m%d_%H%M%S")
                vdir.mkdir(parents=True, exist_ok=True)
                for f in M.FILES.values():
                    shutil.copy2(Path(meta["files"][f]["path"]), vdir / f)
                for u in ups:
                    key = route_upload(u.name)
                    if key:
                        (vdir / M.FILES[key]).write_bytes(u.getvalue())
                target = str(vdir)
            diff = store.reload(target)
            st.session_state.last_diff = diff
            st.session_state.chat.append({"role": "note", "content": f"🔄 Data refreshed → version {diff['new_version']}. {diff['headline']}. "
                                                                    "Ask: *What changed, what deserves attention and what should we do first?*"})
        st.rerun()

filters = {"months": sel_months, "brand": sel_brand, "category": sel_cat, "list_source": sel_ls}
df_f, applied, notes = M.apply_filters(df_all, filters)
df_nm, _, _ = M.apply_filters(df_all, {k: v for k, v in applied.items() if k != "months"})
allt = M.summarize(df_all).iloc[0]
st.markdown(f"<div class='ctx'><span class='chip'><b>Period</b>: {M.period_of(df_f)}</span>{chips(applied)}"
            f"<span class='chip'>ranking ≥ {th:,} mailed</span>"
            f"<span class='chip'><b>Unfiltered</b>: {allt.mailed:,.0f} mailed · {allt.net_pl:,.0f} Net P/L · all rows</span></div>",
            unsafe_allow_html=True)

left, right = st.columns([1.75, 1], gap="large")

# ============================================================================= LEFT: DASHBOARD
with left:
    for n in notes:
        st.info(n, icon="ℹ️")
    tot = M.summarize(df_f).iloc[0]
    allt = M.summarize(df_all).iloc[0]
    def short(v, dec=0):
        a_ = abs(v)
        if a_ >= 1e6:
            return f"{v / 1e6:,.2f}M"
        if a_ >= 1e4:
            return f"{v / 1e3:,.0f}K"
        if a_ >= 1e3:
            return f"{v / 1e3:,.1f}K"
        return f"{v:,.{dec}f}"

    mo_k = M.summarize(df_f, "month")

    def delta(col, dec=0):
        if len(mo_k) < 2:
            return ""
        a_, b_ = mo_k.iloc[-2], mo_k.iloc[-1]
        dv = b_[col] - a_[col]
        cls = "flat" if round(dv, dec) == 0 else ("up" if dv > 0 else "down")
        return (f"<span class='d {cls}' title='{MON[b_.month]} vs {MON[a_.month]}'>{'▲' if dv > 0 else '▼'} {short(abs(dv), dec)}"
                f"<span class='vs'>vs {MON[a_.month]}</span></span>")

    def spark(col):
        v = list(mo_k[col].astype(float))
        if len(v) < 2:
            return ""
        w, h, pad = 150, 30, 4
        lo, hi = min(v), max(v)
        rng = (hi - lo) or 1
        pts = [(pad + i * (w - 2 * pad) / (len(v) - 1), h - pad - (x - lo) / rng * (h - 2 * pad)) for i, x in enumerate(v)]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        lx, ly = pts[-1]
        return (f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'><polyline points='{poly}' fill='none' stroke='#257de0' stroke-width='2' "
                f"stroke-linejoin='round' stroke-linecap='round'/><circle cx='{lx:.1f}' cy='{ly:.1f}' r='3.5' fill='#257de0' stroke='#fff' stroke-width='1.5'/></svg>")

    tiles = [("Mailed", short(tot.mailed), f"{tot.mailed:,.0f}", delta("mailed"), spark("mailed")),
             ("Net P/L", short(tot.net_pl), f"{tot.net_pl:,.0f}", delta("net_pl"), spark("net_pl")),
             ("P/L per 1k", f"{tot.pl_per_1k:+,.0f}", f"{tot.pl_per_1k:+,.1f}", delta("pl_per_1k"), spark("pl_per_1k")),
             ("Orders per 1k", f"{tot.orders_per_1k:,.1f}", f"{tot.orders_per_1k:,.2f}", delta("orders_per_1k", 1), spark("orders_per_1k"))]
    kc = st.columns(4)
    for col_, (l_, v_, exact, d_, sp_) in zip(kc, tiles):
        col_.markdown(f"<div class='kpi'><div class='top'><span class='l'>{l_}</span>{d_}</div><div class='v' title='{exact}'>{v_}</div>{sp_}</div>",
                      unsafe_allow_html=True)

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    acts = M.recommend_actions(df_f, int(th))
    bench = acts["benchmark_pl_per_1k"]

    def card(col, cls, tag, items, kind):
        c_ = {"scale": "#0aac23", "pause": "#dc3c3d"}.get(kind, "#d28e05")
        if not items:
            col.markdown(f"<div class='act' style='--c:#999'><div class='tag'>{tag}</div><div class='seg'>No segment meets the rule</div>"
                         f"<div class='txt'>threshold {th:,} mailed</div></div>", unsafe_allow_html=True)
            return
        x = items[0]
        if kind == "scale":
            line = f"+{x['pl_per_1k'] * 10 / 1000:,.1f}K per extra 10K mailed · {x['positive_months']}/{x['qualifying_months']} months positive"
        elif kind == "pause":
            line = f"Avoids {abs(x['net_pl']) / 1000:,.1f}K loss · {x['qualifying_months'] - x['positive_months']}/{x['qualifying_months']} months negative"
        else:
            line = (f"Only {x['mailed']:,} mailed — test to {th / 1000:,.0f}K" if x["mailed"] < th
                    else f"Positive {x['positive_months']}/{x['qualifying_months']} months — re-read")
        vol = f"{x['mailed'] / 1000:,.0f}K" if x["mailed"] >= 1000 else f"{x['mailed']:,}"
        col.markdown(f"<div class='act' style='--c:{c_}'><div class='tag'>{tag}</div><div class='seg' title=\"{x['segment']}\">{x['segment']}</div>"
                     f"<div class='big'>{x['pl_per_1k']:+,.0f}<small> /1k</small><span class='vol'>{vol} mailed</span></div>"
                     f"<div class='txt' title=\"{x['reason']}\">{line}</div></div>", unsafe_allow_html=True)

    a = st.columns(3)
    card(a[0], "scale", "SCALE", acts["scale"], "scale")
    card(a[1], "pause", "PAUSE", acts["pause"], "pause")
    card(a[2], "evid", "TEST MORE", acts["evidence"], "evidence")
    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    mo = M.summarize(df_f, "month")
    fig = go.Figure(go.Bar(
        x=[MON[m] for m in mo["month"]], y=mo["pl_per_1k"], marker=dict(color=[POS if v >= 0 else NEG for v in mo["pl_per_1k"]], cornerradius=4),
        text=[f"{v:+,.0f}" for v in mo["pl_per_1k"]], textposition="outside", cliponaxis=False, textfont=dict(color="#191919", size=15),
        customdata=mo[["mailed", "net_pl"]], width=0.55,
        hovertemplate="<b>%{x}</b><br>Net P/L per 1,000: %{y:+,.0f}<br>Mailed: %{customdata[0]:,}<br>Net P/L: %{customdata[1]:+,.0f}<extra></extra>"))
    fig.update_layout(xaxis=dict(type="category"), yaxis=dict(title=None, zeroline=True, zerolinecolor="#999"), showlegend=False)
    c1.container(key="c_month").plotly_chart(style(fig, 300, "Net P/L per 1,000 mailed · by month"), width="stretch")

    ls = M.summarize(df_f, "list_source").sort_values("pl_per_1k")
    f3 = go.Figure(go.Bar(y=[f"{a_} · {m_ / 1000:,.0f}k" for a_, m_ in zip(ls["list_source"], ls["mailed"])], x=ls["pl_per_1k"], orientation="h",
                          marker=dict(color=[NEG if v < 0 else POS for v in ls["pl_per_1k"]], cornerradius=4), width=0.6,
                          hovertemplate="%{y}<br>Net P/L per 1,000: %{x:+,.0f}<extra></extra>",
                          text=[f"{r:+,.0f}" for r in ls["pl_per_1k"]],
                          textposition="outside", cliponaxis=False, textfont=dict(size=14, color="#191919")))
    lo_, hi_ = float(min(ls["pl_per_1k"].min(), 0)), float(max(ls["pl_per_1k"].max(), 0))
    f3.update_layout(xaxis=dict(range=[lo_ * 1.3 - 60, hi_ * 1.45 + 120], zeroline=True, zerolinecolor="#57606a"))
    c2.container(key="c_ls").plotly_chart(style(f3, 300, "Net P/L per 1,000 · by list source (k = mailed)"), width="stretch")

    st.write("")
    tabs_box = st.container(key="tabs")
    t1, t2, t3, t4, t5 = tabs_box.tabs(["Segments", "Month vs month", "Order channels", "What changed", "Data checks"])
    with t1:
        dec, _ = M.decisions(df_f, int(th))
        plot = dec[dec["mailed"] >= max(int(th) // 10, 500)].copy()
        if len(plot):
            lo, hi = plot["pl_per_1k"].quantile([0.02, 0.98])
            plot["y"] = plot["pl_per_1k"].clip(lo, hi)
            plot["size"] = plot["net_pl"].abs().clip(lower=1)
            f2 = px.scatter(plot, x="mailed", y="y", color="zone", size="size", size_max=40, log_x=True, hover_name="segment",
                            color_discrete_map=ZONE_COLORS, category_orders={"zone": M.ZONES},
                            hover_data={"y": False, "size": False, "pl_per_1k": ":+,.0f", "mailed": ":,", "net_pl": ":+,.0f", "reason": True})
            f2.add_vline(x=th, line_dash="dash", line_color="#57606a", annotation_text=f"{th:,} threshold")
            f2.add_hline(y=0, line_color="#cf222e", line_width=1)
            if bench is not None:
                f2.add_hline(y=bench, line_dash="dot", line_color=BLUE, annotation_text=f"portfolio {bench:+,.0f}/1k", annotation_position="bottom right")
            f2.update_layout(xaxis_title="Mailed (log scale)", yaxis_title="Net P/L per 1,000", legend=dict(orientation="h", y=-0.2, title=None))
            st.plotly_chart(style(f2, 440, "Decision map — each bubble is a segment (size = |Net P/L|)"), width="stretch")
        ranked = dec[dec["mailed"] >= th].sort_values("pl_per_1k", ascending=False)
        st.markdown(f"**Ranked segments (≥ {th:,} mailed after filters): {len(ranked)}**")
        st.dataframe(ranked[["segment", "zone", "mailed", "net_pl", "pl_per_1k", "orders_per_1k", "q_months", "pos_months"]],
                     hide_index=True, width="stretch", height=380, column_config={
                         "mailed": st.column_config.NumberColumn(format="localized"), "net_pl": st.column_config.NumberColumn("Net P/L", format="%+.0f"),
                         "pl_per_1k": st.column_config.NumberColumn("Net P/L /1k", format="%+.0f"),
                         "orders_per_1k": st.column_config.NumberColumn("orders /1k", format="%.1f"),
                         "q_months": st.column_config.NumberColumn("months ≥ threshold"), "pos_months": st.column_config.NumberColumn("positive")})
    with t2:
        sc1, sc2, _sp = st.columns([1, 1, 3])
        mb = sc1.selectbox("Month", months, index=months.index(db), format_func=lambda m: f"{MON[m]} {m[:4]}", key="f_mb")
        ma = sc2.selectbox("compared with", months, index=months.index(da), format_func=lambda m: f"{MON[m]} {m[:4]}", key="f_ma")
        cm = M.compare_months(df_nm, ma, mb, int(th))
        ta, tb = cm["totals"][ma], cm["totals"][mb]
        m = st.columns(4)
        m[0].metric(f"Mailed {mb}", M.fmt_int(tb["mailed"]), delta=f"{tb['mailed'] - ta['mailed']:+,.0f} vs {ma}")
        m[1].metric(f"Net P/L {mb}", f"{tb['net_pl']:,.0f}", delta=f"{tb['net_pl'] - ta['net_pl']:+,.0f}")
        m[2].metric(f"Per 1,000 {mb}", M.fmt_rate(tb["pl_per_1k"]), delta=f"{(tb['pl_per_1k'] or 0) - (ta['pl_per_1k'] or 0):+,.1f}")
        m[3].metric("Ranked segments", f"{cm['ranked_counts'][ma]} → {cm['ranked_counts'][mb]}",
                    help="Threshold applied to each month separately.")
        br = cm["bridge"]
        wf = go.Figure(go.Waterfall(
            orientation="v", measure=["absolute"] + ["relative"] * len(br) + ["total"],
            x=[ma] + [b["label"][:26] for b in br] + [mb], y=[cm["net_pl_a"]] + [b["delta"] for b in br] + [cm["net_pl_b"]],
            increasing=dict(marker=dict(color="#1a7f37")), decreasing=dict(marker=dict(color="#cf222e")),
            totals=dict(marker=dict(color=BLUE)), connector=dict(line=dict(color="#d0d7de"))))
        wf.update_layout(xaxis=dict(type="category", tickangle=-30))
        st.plotly_chart(style(wf, 420, f"Net P/L bridge {ma} → {mb}: biggest segment movers"), width="stretch")
        rk = cm["ranking"].drop(columns=["net_pl_a", "net_pl_b"]).rename(columns={
            "rank_a": f"rank {ma}", "pl_per_1k_a": f"/1k {ma}", "mailed_a": f"mailed {ma}",
            "rank_b": f"rank {mb}", "pl_per_1k_b": f"/1k {mb}", "mailed_b": f"mailed {mb}", "rate_change": "Δ /1k"})
        st.dataframe(rk, hide_index=True, width="stretch", height=360, column_config={
            f"/1k {ma}": st.column_config.NumberColumn(format="%+.0f"), f"/1k {mb}": st.column_config.NumberColumn(format="%+.0f"),
            "Δ /1k": st.column_config.NumberColumn(format="%+.0f"), f"mailed {ma}": st.column_config.NumberColumn(format="localized"),
            f"mailed {mb}": st.column_config.NumberColumn(format="localized"),
            f"rank {ma}": st.column_config.NumberColumn(format="%d"), f"rank {mb}": st.column_config.NumberColumn(format="%d")})
    with t3:
        by = st.radio("Channels by", ["month", "list_source"], horizontal=True)
        ch = M.summarize(df_f, by)
        long = ch.melt(id_vars=[by, "mailed"], value_vars=M.CHANNELS, var_name="channel", value_name="orders")
        long["channel"] = long["channel"].map(M.CHANNEL_LABELS)
        long["orders_per_1k"] = 1000 * long["orders"] / long["mailed"]
        f4 = px.bar(long, x=by, y="orders_per_1k", color="channel", color_discrete_map=CH_COLORS,
                    category_orders={"channel": list(CH_COLORS)}, hover_data={"orders": ":,"})
        f4.update_traces(marker_line_color="#fff", marker_line_width=2)
        f4.update_layout(xaxis=dict(type="category"), legend=dict(orientation="h", y=-0.2, title=None), yaxis_title="orders per 1,000 mailed")
        st.plotly_chart(style(f4, 400, "Orders per 1,000 mailed by channel"), width="stretch")
        st.dataframe(ch[[by, "mailed", "net_orders", "mail_share", "phone_share", "web_share", "unknown_share", "refund_rate", "pl_per_order"]],
                     hide_index=True, width="stretch", column_config={
                         "mailed": st.column_config.NumberColumn(format="localized"),
                         **{c: st.column_config.ProgressColumn(c.replace("_share", " %"), format="percent", min_value=0, max_value=1)
                            for c in ["mail_share", "phone_share", "web_share", "unknown_share"]},
                         "refund_rate": st.column_config.NumberColumn("refund rate", format="percent"),
                         "pl_per_order": st.column_config.NumberColumn("P/L per order", format="%+.1f")})
    with t4:
        d = st.session_state.last_diff
        if not d:
            st.info("No refresh yet. Open **🔄 Data** in the filter bar → folder `data_replacement_demo` (synthetic replacement) → Refresh, "
                    "or upload a new workbook. Then ask the assistant what changed.")
        else:
            st.success(f"{d['old_version']} → {d['new_version']}: {d['headline']}")
            c = st.columns(4)
            t = d["totals"]
            c[0].metric("Mailed", f"{t['mailed']['new']:,.0f}", delta=f"{t['mailed']['delta']:+,.0f}")
            c[1].metric("Net P/L", f"{t['net_pl']['new']:,.0f}", delta=f"{t['net_pl']['delta']:+,.0f}")
            c[2].metric("Per 1,000", f"{t['pl_per_1k']['new']:+,.1f}", delta=f"{t['pl_per_1k']['delta']:+,.1f}")
            c[3].metric("Unknown channel", f"{t['unknown_share']['new']:.1%}", delta=f"{t['unknown_share']['delta'] * 100:+.1f} pp", delta_color="inverse")
            st.markdown("**By month**")
            st.dataframe(pd.DataFrame(d["by_month"]), hide_index=True, width="stretch")
            st.markdown("**Biggest segment movers · Decision-zone changes · Data-check changes**")
            st.dataframe(pd.DataFrame(d["segment_movers"]), hide_index=True, width="stretch")
            st.dataframe(pd.DataFrame(d["zone_changes"]), hide_index=True, width="stretch")
            st.dataframe(pd.DataFrame(d["check_changes"]), hide_index=True, width="stretch")
    with t5:
        ck = store.current.checks.copy()
        ck.insert(0, "", ck["status"].map({"PASS": "✅", "INFO": "ℹ️", "WARN": "⚠️", "FAIL": "❌"}))
        st.dataframe(ck, hide_index=True, width="stretch")
        st.markdown("**Metric definitions (shared by dashboard and assistant)**")
        st.dataframe(pd.DataFrame(M.DEFINITIONS, columns=["Metric", "Definition"]), hide_index=True, width="stretch")

# ============================================================================= RIGHT: ASSISTANT (always open)
with right:
    with st.container(key="assist"):
        bot = assistant()
        if bot and st.session_state.synced != json.dumps(applied, sort_keys=True):
            bot.set_filters(applied)  # dashboard filters become the assistant's starting context
            st.session_state.synced = json.dumps(applied, sort_keys=True)
        st.markdown("<div class='ahead'><div class='t'>AI assistant</div></div>", unsafe_allow_html=True)
        rep = M.campaign_report(df_f, int(th))

        def h(x):
            return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", x)

        with st.container(height=360, border=False):
            st.markdown(f"<div style='font-weight:700;color:#0f172a;margin:2px 0 8px'>Campaign report · {rep['period']}</div>"
                        "<div class='rsec r1'><h5>What happened</h5><ul>" + "".join(f"<li>{h(x)}</li>" for x in rep["happened"]) + "</ul></div>"
                        "<div class='rsec r2'><h5>For the next campaign</h5><ol>" + "".join(f"<li>{h(x)}</li>" for x in rep["next"]) + "</ol></div>"
                        + ("<div class='rsec r3'><h5>Still to check</h5><ul>" + "".join(f"<li>{h(x)}</li>" for x in rep["check"]) + "</ul></div>"
                           if rep["check"] else ""), unsafe_allow_html=True)
        if bot is None:
            st.error("Assistant not available: " + st.session_state.get("assistant_error", "set ANTHROPIC_API_KEY (or gateway) in .env"))
        examples = {"Scale / pause": "What should we scale and what should we pause in August?",
                    "External lists": "Same filters, but only external lists: mailed volume, Net P/L per 1,000 and orders by channel.",
                    "What changed": "What changed after the data refresh, what deserves attention, and which action should we take first?"}
        clicked = None
        ex = st.columns(3)
        for i, (lbl, q) in enumerate(examples.items()):
            if ex[i].button(lbl, key=f"ex{i}", width="stretch", help=q):
                clicked = q
        with st.container(height=440, border=False):
            for msg in st.session_state.chat:
                if msg["role"] == "note":
                    st.info(msg["content"])
                    continue
                with st.chat_message(msg["role"]):
                    if msg["role"] == "assistant":
                        for t in msg.get("trace", []):
                            out = t["output"]
                            with st.expander(f"🔧 {t['tool']} · {json.dumps(t['input'], ensure_ascii=False)[:90]}"):
                                st.markdown("**Parameters**")
                                st.json(t["input"])
                                st.markdown("**Returned data**")
                                for key in ("rows", "by_month", "segment_movers", "zone_changes"):
                                    if isinstance(out.get(key), list) and out[key] and isinstance(out[key][0], dict):
                                        st.dataframe(pd.DataFrame(out[key]), hide_index=True, width="stretch")
                                st.json({k2: v for k2, v in out.items() if k2 not in ("rows", "by_month", "segment_movers", "zone_changes")},
                                        expanded=False)
                    st.markdown(msg["content"])
        prompt = st.chat_input("Ask the assistant…", key="chat_in") or clicked
        if prompt and bot:
            if not allow_question():
                st.session_state.chat.append({"role": "note", "content": "Daily question limit for this public demo is reached — "
                                                                         "please try tomorrow or run the app locally (README)."})
                st.rerun()
            st.session_state.chat.append({"role": "user", "content": prompt})
            with st.spinner("Querying the metric layer…"):
                try:
                    res = bot.ask(prompt)
                    st.session_state.chat.append({"role": "assistant", "content": res["answer"], "trace": res["trace"]})
                except Exception as e:
                    st.session_state.chat.append({"role": "note", "content": f"⚠️ Model call failed: {e}"})
            st.rerun()
