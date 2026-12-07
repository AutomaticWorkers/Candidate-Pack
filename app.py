"""Direct-Mail Decision Board — dashboard + AI assistant on one metric layer (metrics.py).

Run:  streamlit run app.py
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
st.set_page_config(page_title="Direct-Mail Decision Board", page_icon="📬", layout="wide")

ZONE_COLORS = {"Scale": "#1a7f37", "Keep": "#8c959f", "Gather evidence": "#d4a72c", "Pause": "#cf222e"}
CH_COLORS = {"Mail": "#0969da", "Phone": "#8250df", "Web": "#1f883d", "Unknown": "#afb8c1"}
BLUE = "#0969da"

st.markdown("""
<style>
.block-container{padding-top:1.2rem;padding-bottom:1rem}
.card{border-radius:10px;padding:12px 16px;border:1px solid #d0d7de;min-height:205px}
.card.scale{border-left:7px solid #1a7f37;background:#f3fbf5}
.card.pause{border-left:7px solid #cf222e;background:#fff6f6}
.card.evid{border-left:7px solid #d4a72c;background:#fffbea}
.card .tag{font-size:.78rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:#57606a}
.card .seg{font-size:1.15rem;font-weight:700;margin:2px 0 6px 0}
.card .num{font-size:1.55rem;font-weight:800}
.card .sub{color:#57606a;font-size:.86rem;line-height:1.35}
.chip{display:inline-block;background:#eef2f6;border-radius:12px;padding:1px 9px;margin:0 4px 4px 0;font-size:.82rem}
div[data-testid="stMetricValue"]{font-size:1.65rem}
</style>""", unsafe_allow_html=True)


# ----------------------------------------------------------------------------- state
if "store" not in st.session_state:
    st.session_state.store = M.DataStore(HERE / "data")
    st.session_state.chat = []
    st.session_state.assistant = None
    st.session_state.last_diff = None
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
        return '<span class="chip">no filters — all rows</span>'
    return "".join(f'<span class="chip"><b>{k}</b>: {", ".join(v)}</span>' for k, v in f.items())


def route_upload(name: str) -> str | None:
    n = name.lower()
    return "results" if "result" in n else "catalog" if ("catalog" in n or "offer" in n) else "response" if "response" in n else None


# ----------------------------------------------------------------------------- sidebar
df_all = store.current.df
months = store.current.meta["months"]
with st.sidebar:
    st.markdown("### Filters")
    sel_months = st.multiselect("Months (mail_date)", months, default=months)
    brands = sorted(b for b in df_all["brand"].unique() if b != M.UNMATCHED) + [M.UNMATCHED]
    cats = sorted(c for c in df_all["category"].unique() if c != M.UNMATCHED) + [M.UNMATCHED]
    sel_brand = st.multiselect("Catalog brand", brands)
    sel_cat = st.multiselect("Catalog category", cats)
    sel_ls = st.multiselect("List source", sorted(df_all["list_source"].unique()), help="'External' means exactly External (Coops and Multis are separate).")
    th = st.number_input("Ranking threshold (mailed per segment)", 1_000, 200_000, M.THRESHOLD, step=1_000)
    store.threshold = int(th)
    st.markdown("### Compare months")
    c1, c2 = st.columns(2)
    ma = c1.selectbox("Month A", months, index=max(len(months) - 2, 0))
    mb = c2.selectbox("Month B", months, index=len(months) - 1)

    st.markdown("### Data")
    meta = store.current.meta
    st.caption(f"Version **{meta['version']}** · loaded {meta['loaded_at']} · {meta['rows']:,} rows")
    st.caption(" · ".join(f"{k.replace('.xlsx', '')} `{v['sha1']}`" for k, v in meta["files"].items()))
    ups = st.file_uploader("Replacement workbook(s)", type="xlsx", accept_multiple_files=True,
                           help="Drop any of the three workbooks; the file name decides which one is replaced.")
    folder = st.text_input("…or reload from folder", value=str(Path(meta["folder"]).name))
    if st.button("🔄 Refresh data", type="primary", width="stretch"):
        with st.spinner("Reloading, validating and comparing…"):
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

filters = {"months": sel_months if len(sel_months) != len(months) else [], "brand": sel_brand,
           "category": sel_cat, "list_source": sel_ls}
df_f, applied, notes = M.apply_filters(df_all, filters)
f_nomonth = {k: v for k, v in applied.items() if k != "months"}
df_nm, _, _ = M.apply_filters(df_all, f_nomonth)

tab_dash, tab_chat, tab_change, tab_checks = st.tabs(["📊 Decision board", "💬 Assistant", "🔁 What changed", "🧪 Data checks & definitions"])

# ============================================================================= DASHBOARD
with tab_dash:
    st.markdown(f"## Direct-mail decision board &nbsp;<span style='font-size:.9rem;color:#57606a'>what to scale · what to pause · where to test</span>",
                unsafe_allow_html=True)
    st.markdown(f"**Period:** {M.period_of(df_f)} &nbsp; {chips(applied)} <span class='chip'>threshold {th:,} mailed</span>"
                f"<span class='chip'>data {store.current.meta['version']}</span>", unsafe_allow_html=True)
    for n in notes:
        st.info(n, icon="ℹ️")

    tot = M.summarize(df_f).iloc[0]
    allt = M.summarize(df_all).iloc[0]
    k = st.columns(5)
    k[0].metric("Volume mailed", M.fmt_int(tot.mailed), help="Σ mailed")
    k[1].metric("Actual Net P/L", f"{tot.net_pl:,.0f}", help="Σ net_pl (reported actual, source units)")
    k[2].metric("Net P/L per 1,000 mailed", M.fmt_rate(tot.pl_per_1k), help="1,000 × Σ net_pl ÷ Σ mailed")
    k[3].metric("Net orders per 1,000", f"{tot.orders_per_1k:,.2f}", help="1,000 × Σ net_orders ÷ Σ mailed")
    k[4].metric("Share of all mailed", f"{tot.mailed / allt.mailed:.0%}",
                help=f"Unfiltered total: {allt.mailed:,.0f} mailed, Net P/L {allt.net_pl:,.0f} — includes {(~df_all.catalog_match).sum()} rows without a catalog match.")
    st.caption(f"Unfiltered total (all rows, incl. {(~df_all.catalog_match).sum()} without catalog match and "
               f"{(df_all.segment == M.UNNAMED).sum()} without segment label): {allt.mailed:,.0f} mailed · Net P/L {allt.net_pl:,.0f} · "
               f"{allt.pl_per_1k:+,.1f} per 1,000.")

    # ---- actions
    acts = M.recommend_actions(df_f, int(th))
    bench = acts["benchmark_pl_per_1k"]
    a1, a2, a3 = st.columns(3)

    def card(col, cls, tag, items, kind):
        if not items:
            col.markdown(f"<div class='card {cls}'><div class='tag'>{tag}</div><div class='seg'>No segment meets the rule</div>"
                         f"<div class='sub'>under the current filters (threshold {th:,}).</div></div>", unsafe_allow_html=True)
            return
        x = items[0]
        if kind == "scale":
            extra = f"Each extra 10,000 mailed ≈ <b>{x['pl_per_1k'] * 10:+,.0f}</b> if the rate holds — scale in steps."
        elif kind == "pause":
            extra = f"Not mailing it at this volume avoids ≈ <b>{abs(x['net_pl']):,.0f}</b>."
        else:
            extra = (f"Mail a controlled cell to reach {th:,} before deciding." if x["mailed"] < th
                     else "Hold volume, re-read next month.")
        why = x["reason"] if kind != "pause" else f"negative in {x['qualifying_months'] - x['positive_months']} of {x['qualifying_months']} month(s) with ≥ {th:,} mailed"
        others = " · ".join(f"{o['segment']} ({o['pl_per_1k']:+,.0f}/1k, {o['mailed']:,})" for o in items[1:3])
        col.markdown(
            f"<div class='card {cls}'><div class='tag'>{tag}</div><div class='seg'>{x['segment']}</div>"
            f"<span class='num'>{x['pl_per_1k']:+,.0f}</span> <span class='sub'>Net P/L per 1,000 on</span> "
            f"<span class='num'>{x['mailed']:,}</span> <span class='sub'>mailed</span>"
            f"<div class='sub'>Net P/L {x['net_pl']:+,.0f} · {x['orders_per_1k']:.1f} orders/1k · "
            f"{why}{'' if 'portfolio' in why else f' · portfolio {bench:+,.0f}/1k'}</div>"
            f"<div class='sub' style='margin-top:6px'>{extra}</div>"
            + (f"<div class='sub' style='margin-top:6px'>Next: {others}</div>" if others else "") + "</div>",
            unsafe_allow_html=True)

    card(a1, "scale", "Action 1 · Scale", acts["scale"], "scale")
    card(a2, "pause", "Action 2 · Pause", acts["pause"], "pause")
    card(a3, "evid", "Gather more evidence", acts["evidence"], "evidence")

    # ---- key signals (auto-generated from the same metrics)
    sig = []
    if len(mo := M.summarize(df_f, "month")) >= 2:
        f0, l0 = mo.iloc[0], mo.iloc[-1]
        sig.append(f"<b>Trend:</b> Net P/L per 1,000 {f0.pl_per_1k:+,.0f} in {f0.month} → {l0.pl_per_1k:+,.0f} in {l0.month} "
                   f"while volume went {f0.mailed:,.0f} → {l0.mailed:,.0f} mailed.")
    lsq = M.summarize(df_f, "list_source")
    lsq = lsq[lsq["mailed"] >= th].sort_values("pl_per_1k")
    if len(lsq) >= 2:
        b0, w0 = lsq.iloc[-1], lsq.iloc[0]
        neg = lsq[lsq["pl_per_1k"] < 0]
        sig.append(f"<b>List sources:</b> {b0.list_source} {b0.pl_per_1k:+,.0f}/1k on {b0.mailed:,.0f} mailed; "
                   + (", ".join(f"{r.list_source} {r.pl_per_1k:+,.0f}/1k on {r.mailed:,.0f}" for r in neg.itertuples()) + " lose money."
                      if len(neg) else f"weakest {w0.list_source} {w0.pl_per_1k:+,.0f}/1k on {w0.mailed:,.0f}."))
    if sig:
        st.markdown("<div style='background:#f6f8fa;border-radius:8px;padding:8px 14px;margin:6px 0 10px 0'>🔎 " + "<br>🔎 ".join(sig) + "</div>",
                    unsafe_allow_html=True)

    # ---- trend + decision map
    c1, c2 = st.columns([1, 1.15])
    mo = M.summarize(df_f, "month")
    fig = go.Figure()
    fig.add_bar(x=mo["month"], y=mo["mailed"], name="Mailed", marker_color="#c8d9f0",
                text=[f"{v / 1000:,.0f}k" for v in mo["mailed"]], textposition="inside")
    fig.add_scatter(x=mo["month"], y=mo["pl_per_1k"], name="Net P/L per 1,000", yaxis="y2", mode="lines+markers+text",
                    line=dict(color=BLUE, width=3), text=[f"{v:+,.0f}" for v in mo["pl_per_1k"]], textposition="top center")
    fig.update_layout(title="Monthly volume vs Net P/L per 1,000 mailed", height=360, margin=dict(l=10, r=10, t=50, b=10),
                      yaxis=dict(title="Mailed", showgrid=False), yaxis2=dict(title="Net P/L per 1,000", overlaying="y", side="right", zeroline=True),
                      legend=dict(orientation="h", y=-0.15), plot_bgcolor="white")
    c1.plotly_chart(fig, width="stretch")

    dec, _ = M.decisions(df_f, int(th))
    plot = dec[dec["mailed"] >= max(int(th) // 10, 500)].copy()
    if len(plot):
        lo, hi = plot["pl_per_1k"].quantile([0.02, 0.98])
        plot["y"] = plot["pl_per_1k"].clip(lo, hi)
        plot["size"] = plot["net_pl"].abs().clip(lower=1)
        f2 = px.scatter(plot, x="mailed", y="y", color="zone", size="size", size_max=38, log_x=True, hover_name="segment",
                        color_discrete_map=ZONE_COLORS, category_orders={"zone": M.ZONES},
                        hover_data={"y": False, "size": False, "pl_per_1k": ":+,.0f", "mailed": ":,", "net_pl": ":+,.0f", "reason": True})
        f2.add_vline(x=th, line_dash="dash", line_color="#57606a", annotation_text=f"{th:,} threshold", annotation_position="top")
        f2.add_hline(y=0, line_color="#cf222e", line_width=1)
        if bench is not None:
            f2.add_hline(y=bench, line_dash="dot", line_color=BLUE, annotation_text=f"portfolio {bench:+,.0f}/1k", annotation_position="bottom right")
        f2.update_layout(title="Decision map — segments by volume and Net P/L per 1,000 (bubble = |Net P/L|)", height=360,
                         margin=dict(l=10, r=10, t=50, b=10), xaxis_title="Mailed (log scale)", yaxis_title="Net P/L per 1,000",
                         legend=dict(orientation="h", y=-0.2, title=None), plot_bgcolor="white")
        c2.plotly_chart(f2, width="stretch")
        c2.caption("Right of the line = enough volume to decide. Green = scale, red = pause, amber = test more. Y clipped to the 2–98th percentile.")

    # ---- month comparison
    st.markdown(f"### Month comparison — {ma} vs {mb}")
    cm = M.compare_months(df_nm, ma, mb, int(th))
    ta, tb = cm["totals"][ma], cm["totals"][mb]
    m = st.columns(4)
    m[0].metric(f"Mailed {mb}", M.fmt_int(tb["mailed"]), delta=f"{tb['mailed'] - ta['mailed']:+,.0f} vs {ma}")
    m[1].metric(f"Net P/L {mb}", f"{tb['net_pl']:,.0f}", delta=f"{tb['net_pl'] - ta['net_pl']:+,.0f}")
    m[2].metric(f"Per 1,000 {mb}", M.fmt_rate(tb["pl_per_1k"]), delta=f"{(tb['pl_per_1k'] or 0) - (ta['pl_per_1k'] or 0):+,.1f}")
    m[3].metric(f"Ranked segments (≥{th:,})", f"{cm['ranked_counts'][ma]} → {cm['ranked_counts'][mb]}",
                help=f"Threshold applied to each month separately. Below threshold: {ma} {cm['below_threshold'][ma]['mailed']:,} mailed, "
                     f"{mb} {cm['below_threshold'][mb]['mailed']:,} mailed.")
    c1, c2 = st.columns([1.3, 1])
    rk = cm["ranking"].rename(columns={"rank_a": f"rank {ma}", "pl_per_1k_a": f"/1k {ma}", "mailed_a": f"mailed {ma}",
                                       "rank_b": f"rank {mb}", "pl_per_1k_b": f"/1k {mb}", "mailed_b": f"mailed {mb}",
                                       "rate_change": "Δ /1k"}).drop(columns=["net_pl_a", "net_pl_b"])
    c1.dataframe(rk, hide_index=True, width="stretch", height=360, column_config={
        f"/1k {ma}": st.column_config.NumberColumn(format="%+.0f"), f"/1k {mb}": st.column_config.NumberColumn(format="%+.0f"),
        "Δ /1k": st.column_config.NumberColumn(format="%+.0f"), f"mailed {ma}": st.column_config.NumberColumn(format="localized"),
        f"mailed {mb}": st.column_config.NumberColumn(format="localized"),
        f"rank {ma}": st.column_config.NumberColumn(format="%d"), f"rank {mb}": st.column_config.NumberColumn(format="%d")})
    br = cm["bridge"]
    wf = go.Figure(go.Waterfall(
        orientation="v", measure=["absolute"] + ["relative"] * len(br) + ["total"],
        x=[f"{ma}"] + [b["label"][:28] for b in br] + [f"{mb}"],
        y=[cm["net_pl_a"]] + [b["delta"] for b in br] + [cm["net_pl_b"]],
        increasing=dict(marker=dict(color="#1a7f37")), decreasing=dict(marker=dict(color="#cf222e")),
        totals=dict(marker=dict(color=BLUE)), connector=dict(line=dict(color="#d0d7de"))))
    wf.update_layout(title=f"Net P/L bridge {ma} → {mb}: biggest segment movers", height=360, margin=dict(l=10, r=10, t=50, b=10),
                     plot_bgcolor="white", xaxis=dict(tickangle=-35, type="category"))
    c2.plotly_chart(wf, width="stretch")

    # ---- list source + channels
    c1, c2 = st.columns(2)
    ls = M.summarize(df_f, "list_source").sort_values("pl_per_1k")
    f3 = go.Figure(go.Bar(y=ls["list_source"], x=ls["pl_per_1k"], orientation="h",
                          marker_color=["#cf222e" if v < 0 else "#1a7f37" for v in ls["pl_per_1k"]],
                          text=[f"{r:+,.0f}/1k · {mm / 1000:,.0f}k mailed" for r, mm in zip(ls["pl_per_1k"], ls["mailed"])],
                          textposition="auto"))
    f3.update_layout(title="List source — Net P/L per 1,000 (label: rate · volume)", height=330, margin=dict(l=10, r=10, t=50, b=10), plot_bgcolor="white")
    c1.plotly_chart(f3, width="stretch")
    c1.dataframe(ls.sort_values("mailed", ascending=False)[["list_source", "mailed", "net_pl", "pl_per_1k", "orders_per_1k", "pl_per_order"]],
                 hide_index=True, width="stretch", column_config={
                     "mailed": st.column_config.NumberColumn(format="localized"), "net_pl": st.column_config.NumberColumn(format="%+.0f"),
                     "pl_per_1k": st.column_config.NumberColumn("Net P/L /1k", format="%+.0f"),
                     "orders_per_1k": st.column_config.NumberColumn("orders /1k", format="%.2f"),
                     "pl_per_order": st.column_config.NumberColumn("P/L per order", format="%+.1f")})

    by = c2.radio("Order channels by", ["month", "list_source"], horizontal=True)
    ch = M.summarize(df_f, by)
    long = ch.melt(id_vars=[by, "mailed"], value_vars=M.CHANNELS, var_name="channel", value_name="orders")
    long["channel"] = long["channel"].map(M.CHANNEL_LABELS)
    long["orders_per_1k"] = 1000 * long["orders"] / long["mailed"]
    f4 = px.bar(long, x=by, y="orders_per_1k", color="channel", color_discrete_map=CH_COLORS,
                category_orders={"channel": list(CH_COLORS)}, hover_data={"orders": ":,"})
    f4.update_layout(title="Orders per 1,000 mailed by channel (response view)", height=330, margin=dict(l=10, r=10, t=50, b=10),
                     plot_bgcolor="white", legend=dict(orientation="h", y=-0.2, title=None), yaxis_title="orders per 1,000")
    c2.plotly_chart(f4, width="stretch")
    shares = ch[[by, "mail_share", "phone_share", "web_share", "unknown_share", "refund_rate", "pl_per_order"]]
    c2.dataframe(shares, hide_index=True, width="stretch", column_config={
        **{c: st.column_config.ProgressColumn(c.replace("_share", " %"), format="percent", min_value=0, max_value=1)
           for c in ["mail_share", "phone_share", "web_share", "unknown_share"]},
        "refund_rate": st.column_config.NumberColumn("refund rate", format="percent"),
        "pl_per_order": st.column_config.NumberColumn("P/L per order", format="%+.1f")})
    gap = int((df_f["channel_gap"] != 0).sum())
    if gap:
        c2.caption(f"⚠️ {gap} rows where the four channels don't add up to gross_orders (net {df_f['channel_gap'].sum():+,.0f} orders) — see Data checks.")

    with st.expander(f"All segments with decision zone ({len(dec)}) — ranked ones have ≥ {th:,} mailed"):
        show = dec.sort_values(["zone", "pl_per_1k"], ascending=[True, False])[
            ["segment", "zone", "mailed", "net_pl", "pl_per_1k", "orders_per_1k", "q_months", "pos_months", "reason"]]
        st.dataframe(show, hide_index=True, width="stretch", column_config={
            "mailed": st.column_config.NumberColumn(format="localized"), "net_pl": st.column_config.NumberColumn(format="%+.0f"),
            "pl_per_1k": st.column_config.NumberColumn("Net P/L /1k", format="%+.0f"),
            "q_months": st.column_config.NumberColumn("months ≥ threshold"), "pos_months": st.column_config.NumberColumn("of them positive")})

# ============================================================================= ASSISTANT
with tab_chat:
    bot = assistant()
    top = st.columns([3, 1, 1])
    top[0].markdown("Ask in plain English. Every answer shows **period, filters and numbers**, plus the exact **tool call, parameters and returned data**.")
    if bot and top[1].button("Use dashboard filters", help="Start the chat from the filters set in the sidebar"):
        bot.set_filters(applied)
        st.session_state.chat.append({"role": "note", "content": f"Context set from dashboard: {applied or 'no filters'}"})
    if bot and top[2].button("Reset chat"):
        bot.reset()
        st.session_state.chat = []
    if bot is None:
        st.error("Assistant not available: " + st.session_state.get("assistant_error", "set ANTHROPIC_API_KEY (or gateway) in .env"))
    else:
        st.caption(f"Model `{bot.model}` · carried-forward filters: {json.dumps(bot.context['filters']) if bot.context['filters'] else 'none'}")

    examples = ["Which segments should we scale and which should we pause? Use August.",
                "Same filters, but only external lists — mailed volume, Net P/L per 1,000 and orders by channel?",
                "Compare July and August for POTENCY offers.",
                "What changed after the refresh, what deserves attention and what should we do first?"]
    ex = st.columns(4)
    clicked = None
    for i, q in enumerate(examples):
        if ex[i].button(q, key=f"ex{i}", width="stretch"):
            clicked = q

    for msg in st.session_state.chat:
        if msg["role"] == "note":
            st.info(msg["content"])
            continue
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                for t in msg.get("trace", []):
                    out = t["output"]
                    with st.expander(f"🔧 {t['tool']}  ·  {json.dumps(t['input'], ensure_ascii=False)[:140]}"):
                        st.markdown("**Parameters**")
                        st.json(t["input"])
                        st.markdown("**Returned data**")
                        for key in ("rows", "by_month", "segment_movers", "zone_changes"):
                            if isinstance(out.get(key), list) and out[key] and isinstance(out[key][0], dict):
                                st.caption(key)
                                st.dataframe(pd.DataFrame(out[key]), hide_index=True, width="stretch")
                        st.json({k: v for k, v in out.items() if k not in ("rows", "by_month", "segment_movers", "zone_changes")}, expanded=False)
            st.markdown(msg["content"])

    prompt = st.chat_input("Ask about mailings, Net P/L, segments, list sources, orders and channels…") or clicked
    if prompt and bot and not allow_question():
        st.session_state.chat.append({"role": "note", "content": "Daily question limit for this public demo is reached — please try again tomorrow "
                                                                 "or run the app locally (see README)."})
        st.rerun()
    if prompt and bot:
        st.session_state.chat.append({"role": "user", "content": prompt})
        with st.spinner("Querying the metric layer…"):
            try:
                res = bot.ask(prompt)
                st.session_state.chat.append({"role": "assistant", "content": res["answer"], "trace": res["trace"]})
            except Exception as e:
                st.session_state.chat.append({"role": "note", "content": f"⚠️ Model call failed: {e}"})
        st.rerun()

# ============================================================================= WHAT CHANGED
with tab_change:
    d = st.session_state.last_diff
    if not d:
        st.info("No refresh in this session yet. Use **🔄 Refresh data** in the sidebar — e.g. folder `data_replacement_demo` "
                "(a synthetic replacement workbook made by `make_replacement.py`) or upload a new workbook.")
    else:
        st.markdown(f"### {d['old_version']} → {d['new_version']}")
        st.success(d["headline"])
        c = st.columns(4)
        t = d["totals"]
        c[0].metric("Mailed", f"{t['mailed']['new']:,.0f}", delta=f"{t['mailed']['delta']:+,.0f}")
        c[1].metric("Net P/L", f"{t['net_pl']['new']:,.0f}", delta=f"{t['net_pl']['delta']:+,.0f}")
        c[2].metric("Net P/L per 1,000", f"{t['pl_per_1k']['new']:+,.1f}", delta=f"{t['pl_per_1k']['delta']:+,.1f}")
        c[3].metric("Unknown channel share", f"{t['unknown_share']['new']:.1%}", delta=f"{t['unknown_share']['delta'] * 100:+.1f} pp", delta_color="inverse")
        st.write({"files": d["files"], "rows added": d["rows_added"], "rows removed": d["rows_removed"],
                  "rows changed": d["rows_changed"], "changed columns": d["changed_columns"], "months added": d["months_added"]})
        cc = st.columns(2)
        cc[0].markdown("**By month**")
        cc[0].dataframe(pd.DataFrame(d["by_month"]), hide_index=True, width="stretch")
        cc[1].markdown("**Biggest segment movers (Net P/L)**")
        cc[1].dataframe(pd.DataFrame(d["segment_movers"]), hide_index=True, width="stretch")
        st.markdown("**Decision-zone changes (segments with ≥ threshold mailed)**")
        st.dataframe(pd.DataFrame(d["zone_changes"]), hide_index=True, width="stretch")
        st.markdown("**Data-check changes**")
        st.dataframe(pd.DataFrame(d["check_changes"]), hide_index=True, width="stretch")

# ============================================================================= CHECKS
with tab_checks:
    st.markdown("### Data checks (run on every load)")
    ck = store.current.checks.copy()
    ck.insert(0, "", ck["status"].map({"PASS": "✅", "INFO": "ℹ️", "WARN": "⚠️", "FAIL": "❌"}))
    st.dataframe(ck, hide_index=True, width="stretch")
    st.markdown("### Metric definitions (shared by dashboard and assistant)")
    st.dataframe(pd.DataFrame(M.DEFINITIONS, columns=["Metric", "Definition"]), hide_index=True, width="stretch")
    st.markdown("### Files")
    st.dataframe(pd.DataFrame([{"file": k, **v} for k, v in store.current.meta["files"].items()]), hide_index=True, width="stretch")
