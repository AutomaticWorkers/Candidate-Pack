# AI Marketing Decision Maker — direct-mail dashboard + AI assistant
Candidate: **Alexandr Tomilov** · Senior Data Analytics + AI Engineer assessment · 7 Dec 2026

One metric layer, two front ends: a one-screen **decision dashboard** for the marketing lead and an **AI assistant**
that answers through read-only tools built on the *same* code. Every number on screen and in chat comes from `metrics.py`.

**Live demo:** https://ai-orders.ru/candidate-pack/

> The assessment workbooks are not in the public Git repository. Put `Campaign Results.xlsx`, `Offer Catalog.xlsx`
> and `Campaign Response.xlsx` into `data/` (the emailed zip already contains them).

## Run (≈ 2 minutes)
```bash
pip install -r requirements.txt
copy .env.example .env        # put your approved model access here (ANTHROPIC_API_KEY, or gateway URL + token)
streamlit run app.py          # opens http://localhost:8501
```
Windows: double-click `run.bat`. The dashboard works without a key; only the 💬 Assistant tab needs model access.
CLI alternative: `python ask.py` (commands `/reload [folder]`, `/filters`, `/reset`, `/quit`).

**Refresh demo:** `python make_replacement.py` builds `data_replacement_demo/` (synthetic re-export: restated August P/L,
new September rows, withdrawn rows, catalog changes, channel-tracking issue). Open **🔄 Data** in the filter bar, type `data_replacement_demo`
→ **🔄 Refresh data** (or upload the replacement .xlsx files), then ask the assistant
*"What changed, what deserves attention and what should we do first?"* — same chat, no restart.

## What is on the screen
Layout: title in the centre, **one row of collapsible filters** (Months · Brand · Category · List source · Month A vs B ·
threshold · Data/refresh), **dashboard on the left**, **AI assistant always open on the right** — on top of it an auto-generated
**campaign report** (*what happened · for the next campaign · still to check*) that follows the filters, then the chat.

| Area | Purpose |
|---|---|
| Header chips | Period, active filters, threshold, data version (hash of the three files) — always visible |
| KPI row | Volume mailed · Actual Net P/L · **Net P/L per 1,000 mailed** · Net orders per 1,000 · share of all mailed; unfiltered total line incl. unmatched/unlabelled rows |
| **Action cards** | 🟢 Scale · 🔴 Pause · 🟡 Gather evidence — each with **rate per 1,000 AND mailed volume**, Net P/L, month consistency, and the money effect |
| 🔎 Key signals | Auto-generated: trend of P/L per 1,000 by month; list sources that make / lose money |
| Monthly chart | Volume (bars) vs Net P/L per 1,000 (line) — shows volume growing while yield falls |
| **Decision map** | Every segment: volume (log) × Net P/L per 1,000, bubble = Net P/L, colour = decision zone, dashed line = 10,000 threshold |
| Month comparison | Pick Month A/B: KPI deltas, segment ranking with the threshold **applied to each month separately**, **Net P/L bridge** (waterfall of biggest movers) |
| List source | Net P/L per 1,000 with volume on every bar + table (P/L per order, orders per 1,000) |
| Order channels | Orders per 1,000 by Mail / Phone / Web / Unknown by month or list source + channel shares, refund rate |
| Tabs under the charts | 🎯 Segments (decision map + ranking) · ↔️ Month vs month · 📞 Order channels · 🔁 What changed · 🧪 Data checks |

Filters (top bar): months (of `mail_date`), catalog **brand**, **category**, list source, ranking threshold (default 10,000). They also seed the assistant's context.

## Metric definitions (shared by dashboard and assistant)
- **Month** = calendar month of `mail_date`.
- **Volume mailed** = Σ`mailed`. **Net P/L** = Σ`net_pl` (reported actual; `predicted_pl` is never mixed in).
- **Net P/L per 1,000 mailed** = 1,000 × ΣNet P/L ÷ Σmailed — ratio of sums (volume-weighted), not an average of row ratios.
- **Net orders per 1,000** = 1,000 × Σnet_orders ÷ Σmailed. **P/L per order** = ΣNet P/L ÷ Σnet_orders. **Refund rate** = Σrefund_orders ÷ Σgross_orders.
- **Named segment** = label after trimming whitespace; blanks → `(unnamed segment)`: in totals, never ranked.
- **Ranking rule**: named segments with ≥ 10,000 mailed **after filters**; in a month comparison the rule is applied to each month separately.
- **Catalog**: `offer_code` trimmed/upper-cased, joined many-to-one (validated). Unmatched rows stay in every unfiltered total as `(no catalog match)`; a brand/category filter excludes them and the screen says how many.
- **Brand** case variants merged (`House of man`, `House of Man` → `House Of Man`, most frequent spelling).
- **External lists** = `list_source` exactly `External` (Coops and Multis are separate sources).
- **Decision zones** — *Scale*: ≥ threshold, rate above the filtered portfolio rate and positive in every month it had ≥ threshold mailed (≥ 2 such months; 1 if a single month is selected). *Pause*: ≥ threshold and negative overall and in its latest qualifying month. *Gather evidence*: below threshold, sign flips between months, or recovered in the latest month. *Keep*: the rest.

## How the metrics were checked (run on every load, see 🧪 tab)
record_id unique in both books · every mailing has a response row · dates parse · mailed > 0 · catalog key unique (dupes would duplicate mailings) ·
unmatched catalog rows listed (32 rows / 42,204 mailed / 1.27%, code HAR-M-ML118) · brand variants merged ·
224 blank segments (1,076 mailed) · channel orders vs gross_orders (188 rows differ, net −272) · net = gross − refunds (13 rows differ) ·
**totals reconcile after joins**: 3,835 rows · 3,328,348 mailed · Net P/L 605,678.12 — identical to the raw workbook.

## What the data says (current workbook)
- Net P/L per 1,000 fell from **+296 (Apr)** to **+31 (Aug)** while volume rose from 543k to 873k mailed.
- **Internal lists +486 per 1,000 on 1.78M mailed**; External −129 (743k), Coops −234 (555k), Multis −133 (248k) lose money.
- **Action 1 – Scale `0-3 Month Multi`**: +610 per 1,000 on 493,543 mailed (Net P/L +300,973), positive in 5/5 months.
- **Action 2 – Pause `4Q25-1Q26 Male Buyers`**: −168 per 1,000 on 99,066 mailed (Net P/L −16,682), negative in every qualifying month.
- Gather evidence: `3-6 Month Multi` +69 per 1,000 on 204,826 but negative in 1 of 4 months; small high-yield cells (`0-3 Month COL Buyers` +2,137 on 6,414) need a ≥ 10k test.

## AI assistant
- `agent.py` — Claude tool-use loop; `tools.py` — 6 read-only tools: `query_metrics`, `compare_months`, `recommend_actions`,
  `data_quality`, `what_changed`, and `reload_data` (the refresh workflow). The model sees aggregates only, never raw rows.
- Every answer starts with **Period · Filters · Data version**, gives rate + volume for recommendations and ends with **Coverage** when relevant.
- Each tool call is shown with its **parameters and returned data** (expander + table in the UI, printed in the CLI).
- **Filters carry forward** (e.g. *August* → *only external lists* → *compare with July* keeps External), and can be seeded from the dashboard.
- Coverage warnings come from the tool layer: below-threshold volume, unmatched catalog rows excluded by brand/category filters, unlabelled segments,
  unknown-channel share, channel/gross mismatches, months not in data.
- After a refresh it answers in four parts: **What changed · What deserves attention · Do first · Still to check**.
- Full sample conversation incl. refresh: `docs/demo_transcript.txt`.

## Files
`app.py` dashboard + chat UI · `metrics.py` single metric layer, checks, decision rules, refresh diff · `tools.py` read-only tools ·
`agent.py` model loop · `ask.py` CLI · `make_replacement.py` synthetic replacement workbook · `data/` supplied workbooks ·
`docs/` screenshot and transcript · `REQUIREMENTS.md` brief → implementation checklist.

Stack: Python 3.11+, pandas, Streamlit, Plotly, Anthropic SDK (model set by `CLAUDE_MODEL`, default `claude-opus-5-5`).
