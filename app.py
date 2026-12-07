"""AI Marketing Decision Maker — direct-mail dashboard (left) + always-open AI assistant with campaign report (right).

One metric layer (metrics.py) for both. Run:  streamlit run app.py
"""
from __future__ import annotations

import json
import os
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

ZONE_COLORS = {"Scale": "#1a7f37", "Keep": "#8c959f", "Gather evidence": "#d4a72c", "Pause": "#cf222e"}
CH_COLORS = {"Mail": "#0969da", "Phone": "#8250df", "Web": "#1f883d", "Unknown": "#afb8c1"}
BLUE = "#0969da"
FONT = dict(size=15)

st.markdown("""
<style>
html, body, [class*="css"] {font-size:17px}
.block-container{padding-top:3.4rem;padding-bottom:1rem;max-width:100%}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"]{display:none}
.title{text-align:center;font-size:2.5rem;font-weight:800;margin:0;letter-spacing:-.02em}
.subtitle{text-align:center;color:#57606a;font-size:1.05rem;margin:0 0 .6rem 0}
.ctx{text-align:center;margin:.2rem 0 .8rem 0}
.chip{display:inline-block;background:#eef2f6;border-radius:14px;padding:2px 11px;margin:0 4px 4px 0;font-size:.9rem}
.card{border-radius:12px;padding:14px 18px;border:1px solid #d0d7de;min-height:215px}
.card.scale{border-left:8px solid #1a7f37;background:#f3fbf5}
.card.pause{border-left:8px solid #cf222e;background:#fff6f6}
.card.evid{border-left:8px solid #d4a72c;background:#fffbea}
.card .tag{font-size:.85rem;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:#57606a}
.card .seg{font-size:1.3rem;font-weight:800;margin:3px 0 8px 0}
.card .num{font-size:1.7rem;font-weight:800}
.card .sub{color:#4b535c;font-size:.95rem;line-height:1.4}
div[data-testid="stMetricValue"]{font-size:2.1rem;font-weight:700}
div[data-testid="stMetricLabel"] p{font-size:1rem}
.st-key-assist{position:sticky;top:3.6rem;background:#fafbfc;border:1px solid #d0d7de;border-radius:14px;padding:12px 14px}
.stTabs [data-baseweb="tab"] p{font-size:1.05rem;font-weight:600}
div[data-testid="stPopover"] button{font-size:1rem;font-weight:600;min-height:2.8rem}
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
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=55 if title else 15, b=10), plot_bgcolor="white", font=FONT,
                      title=dict(text=title, font=dict(size=18)) if title else None)
    return fig


# ----------------------------------------------------------------------------- header + filter bar
df_all = store.current.df
months = store.current.meta["months"]
brands = sorted(b for b in df_all["brand"].unique() if b != M.UNMATCHED) + [M.UNMATCHED]
cats = sorted(c for c in df_all["category"].unique() if c != M.UNMATCHED) + [M.UNMATCHED]
lsrc = sorted(df_all["list_source"].unique())

st.markdown("<h1 style='text-align:center;font-size:2.7rem;font-weight:800;margin:0;padding:0'>🤖 AI Marketing Decision Maker</h1>"
            "<p class='subtitle'>Direct-mail campaigns · what to scale · what to pause · where to test</p>", unsafe_allow_html=True)

fb = st.columns(7)
with fb[0].popover(lab("📅 Months", "f_months", len(months)), width="stretch"):
    sel_months = st.multiselect("Months of mail_date", months, default=months, key="f_months")
with fb[1].popover(lab("🏷️ Brand", "f_brand"), width="stretch"):
    sel_brand = st.multiselect("Catalog brand", brands, key="f_brand")
with fb[2].popover(lab("📦 Category", "f_cat"), width="stretch"):
    sel_cat = st.multiselect("Catalog category", cats, key="f_cat")
with fb[3].popover(lab("📮 List source", "f_ls"), width="stretch"):
    sel_ls = st.multiselect("List source ('External' = exactly External)", lsrc, key="f_ls")
with fb[4].popover(f"↔️ {st.session_state.get('f_ma', months[-2] if len(months) > 1 else months[0])} vs "
                   f"{st.session_state.get('f_mb', months[-1])}", width="stretch"):
    ma = st.selectbox("Month A", months, index=max(len(months) - 2, 0), key="f_ma")
    mb = st.selectbox("Month B", months, index=len(months) - 1, key="f_mb")
with fb[5].popover(f"⚖️ Min {st.session_state.get('f_th', M.THRESHOLD) / 1000:,.0f}k mailed", width="stretch"):
    th = st.number_input("Segment ranking threshold (mailed, after filters)", 1_000, 200_000, M.THRESHOLD, step=1_000, key="f_th")
store.threshold = int(th)
with fb[6].popover(f"🔄 Data {store.current.meta['version']}", width="stretch"):
    meta = store.current.meta
    st.caption(f"Loaded {meta['loaded_at']} · {meta['rows']:,} rows")
    for k, v in meta["files"].items():
        st.caption(f"{k} · `{v['sha1']}` · {v['modified']}")
    ups = st.file_uploader("Replacement workbook(s)", type="xlsx", accept_multiple_files=True,
                           help="File name decides which workbook is replaced (Results / Catalog / Response).")
    folder = st.text_input("…or reload from folder", value=str(Path(meta["folder"]).name),
                           help="Demo: data_replacement_demo (synthetic replacement made by make_replacement.py)")
    if st.button("🔄 Refresh data", type="primary", width="stretch"):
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

filters = {"months": sel_months if len(sel_months) != len(months) else [], "brand": sel_brand, "category": sel_cat, "list_source": sel_ls}
df_f, applied, notes = M.apply_filters(df_all, filters)
df_nm, _, _ = M.apply_filters(df_all, {k: v for k, v in applied.items() if k != "months"})
st.markdown(f"<div class='ctx'><span class='chip'><b>Period</b>: {M.period_of(df_f)}</span>{chips(applied)}"
            f"<span class='chip'>ranking ≥ {th:,} mailed</span></div>", unsafe_allow_html=True)

left, right = st.columns([1.75, 1], gap="large")

# ============================================================================= LEFT: DASHBOARD
with left:
    for n in notes:
        st.info(n, icon="ℹ️")
    tot = M.summarize(df_f).iloc[0]
    allt = M.summarize(df_all).iloc[0]
    k = st.columns(4)
    k[0].metric("Volume mailed", M.fmt_int(tot.mailed), help="Σ mailed")
    k[1].metric("Actual Net P/L", f"{tot.net_pl:,.0f}", help="Σ net_pl (reported actual, source units)")
    k[2].metric("Net P/L per 1,000 mailed", M.fmt_rate(tot.pl_per_1k), help="1,000 × Σ net_pl ÷ Σ mailed")
    k[3].metric("Net orders per 1,000", f"{tot.orders_per_1k:,.2f}", help="1,000 × Σ net_orders ÷ Σ mailed")
    st.caption(f"Unfiltered total — all rows incl. {(~df_all.catalog_match).sum()} without catalog match and "
               f"{(df_all.segment == M.UNNAMED).sum()} without segment label: {allt.mailed:,.0f} mailed · Net P/L {allt.net_pl:,.0f} · "
               f"{allt.pl_per_1k:+,.1f} per 1,000. Selection = {tot.mailed / allt.mailed:.0%} of all mailed.")

    acts = M.recommend_actions(df_f, int(th))
    bench = acts["benchmark_pl_per_1k"]

    def card(col, cls, tag, items, kind):
        if not items:
            col.markdown(f"<div class='card {cls}'><div class='tag'>{tag}</div><div class='seg'>No segment meets the rule</div>"
                         f"<div class='sub'>under the current filters (threshold {th:,}).</div></div>", unsafe_allow_html=True)
            return
        x = items[0]
        if kind == "scale":
            extra = f"Each extra 10,000 mailed ≈ <b>{x['pl_per_1k'] * 10:+,.0f}</b> if the rate holds — scale in steps."
            why = x["reason"]
        elif kind == "pause":
            extra = f"Not mailing it at this volume avoids ≈ <b>{abs(x['net_pl']):,.0f}</b>."
            why = f"negative in {x['qualifying_months'] - x['positive_months']} of {x['qualifying_months']} month(s) with ≥ {th:,} mailed"
        else:
            extra = f"Mail a controlled cell to reach {th:,} before deciding." if x["mailed"] < th else "Hold volume, re-read next month."
            why = x["reason"]
        col.markdown(
            f"<div class='card {cls}'><div class='tag'>{tag}</div><div class='seg'>{x['segment']}</div>"
            f"<span class='num'>{x['pl_per_1k']:+,.0f}</span> <span class='sub'>per 1,000 on</span> "
            f"<span class='num'>{x['mailed']:,}</span> <span class='sub'>mailed</span>"
            f"<div class='sub'>Net P/L {x['net_pl']:+,.0f} · {why}</div>"
            f"<div class='sub' style='margin-top:6px'>{extra}</div></div>", unsafe_allow_html=True)

    a = st.columns(3)
    card(a[0], "scale", "Action 1 · Scale", acts["scale"], "scale")
    card(a[1], "pause", "Action 2 · Pause", acts["pause"], "pause")
    card(a[2], "evid", "Gather more evidence", acts["evidence"], "evidence")
    st.write("")

    c1, c2 = st.columns(2)
    mo = M.summarize(df_f, "month")
    fig = go.Figure()
    fig.add_bar(x=mo["month"], y=mo["mailed"], name="Mailed", marker_color="#c8d9f0",
                text=[f"{v / 1000:,.0f}k" for v in mo["mailed"]], textposition="inside")
    fig.add_scatter(x=mo["month"], y=mo["pl_per_1k"], name="Net P/L per 1,000", yaxis="y2", mode="lines+markers+text",
                    line=dict(color=BLUE, width=4), marker=dict(size=10), text=[f"{v:+,.0f}" for v in mo["pl_per_1k"]],
                    textposition="top center", textfont=dict(size=15, color=BLUE))
    fig.update_layout(xaxis=dict(type="category"), yaxis=dict(title="Mailed", showgrid=False),
                      yaxis2=dict(title="Net P/L per 1,000", overlaying="y", side="right"), legend=dict(orientation="h", y=-0.18))
    c1.plotly_chart(style(fig, 400, "Volume vs Net P/L per 1,000 by month"), width="stretch")

    ls = M.summarize(df_f, "list_source").sort_values("pl_per_1k")
    f3 = go.Figure(go.Bar(y=[f"{a_} · {m_ / 1000:,.0f}k mailed" for a_, m_ in zip(ls["list_source"], ls["mailed"])], x=ls["pl_per_1k"], orientation="h",
                          marker_color=["#cf222e" if v < 0 else "#1a7f37" for v in ls["pl_per_1k"]],
                          text=[f"{r:+,.0f}" for r in ls["pl_per_1k"]],
                          textposition="outside", cliponaxis=False, textfont=dict(size=14)))
    lo_, hi_ = float(min(ls["pl_per_1k"].min(), 0)), float(max(ls["pl_per_1k"].max(), 0))
    f3.update_layout(xaxis=dict(range=[lo_ * 1.3 - 60, hi_ * 1.3 + 60], zeroline=True, zerolinecolor="#57606a"))
    c2.plotly_chart(style(f3, 400, "List source — Net P/L per 1,000 (rate · volume)"), width="stretch")

    t1, t2, t3, t4, t5 = st.tabs(["🎯 Segments", "↔️ Month vs month", "📞 Order channels", "🔁 What changed", "🧪 Data checks"])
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
        f4.update_layout(xaxis=dict(type="category"), legend=dict(orientation="h", y=-0.2, title=None), yaxis_title="orders per 1,000 mailed")
        st.plotly_chart(style(f4, 400, "Orders per 1,000 mailed by channel"), width="stretch")
        st.dataframe(ch[[by, "mailed", "net_orders", "mail_share", "phone_share", "web_share", "unknown_share", "refund_rate", "pl_per_order"]],
                     hide_index=True, width="stretch", column_config={
                         "mailed": st.column_config.NumberColumn(format="localized"),
                         **{c: st.column_config.ProgressColumn(c.replace("_share", " %"), format="percent", min_value=0, max_value=1)
                            for c in ["mail_share", "phone_share", "web_share", "unknown_share"]},
                         "refund_rate": st.column_config.NumberColumn("refund rate", format="percent"),
                         "pl_per_order": st.column_config.NumberColumn("P/L per order", format="%+.1f")})
        gap = int((df_f["channel_gap"] != 0).sum())
        if gap:
            st.caption(f"⚠️ {gap} rows where the four channels don't add up to gross_orders (net {df_f['channel_gap'].sum():+,.0f} orders).")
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
        st.markdown("### 🤖 AI assistant")
        rep = M.campaign_report(df_f, int(th))
        with st.container(height=390, border=False):
            st.markdown(f"**Campaign report · {rep['period']}**")
            st.markdown("**What happened**\n" + "\n".join(f"- {x}" for x in rep["happened"]))
            st.markdown("**For the next campaign**\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(rep["next"], 1)))
            if rep["check"]:
                st.markdown("**Still to check**\n" + "\n".join(f"- {x}" for x in rep["check"]))
        st.divider()
        if bot is None:
            st.error("Assistant not available: " + st.session_state.get("assistant_error", "set ANTHROPIC_API_KEY (or gateway) in .env"))
        else:
            st.caption(f"Model `{bot.model}` · context: {json.dumps(bot.context['filters']) if bot.context['filters'] else 'all data'} · "
                       "every answer shows the tool call, parameters and returned data")
        examples = {"🎯 Scale / pause": "What should we scale and what should we pause in August?",
                    "📮 External": "Same filters, but only external lists: mailed volume, Net P/L per 1,000 and orders by channel.",
                    "🔁 What changed": "What changed after the data refresh, what deserves attention, and which action should we take first?"}
        clicked = None
        ex = st.columns(3)
        for i, (lbl, q) in enumerate(examples.items()):
            if ex[i].button(lbl, key=f"ex{i}", width="stretch", help=q):
                clicked = q
        with st.container(height=520, border=False):
            if not st.session_state.chat:
                st.caption("Ask anything about mailings, Net P/L, segments, list sources, orders and channels. "
                           "Filters from the bar above are used as the starting context and carried into follow-ups.")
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
