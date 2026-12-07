# AI Marketing Decision Maker — direct-mail dashboard + AI assistant
Candidate: **Alexandr Tomilov** · Senior Data Analytics + AI Engineer assessment · 7 Dec 2026

**Live demo:** https://ai-orders.ru/candidate-pack/ · **Code:** https://github.com/AutomaticWorkers/Candidate-Pack

One metric layer, two front ends that cannot disagree: a one-screen **decision dashboard** and an **AI assistant**
whose read-only tools call the *same* functions (`metrics.py`).

> The assessment workbooks are not in the public Git repository. Put `Campaign Results.xlsx`, `Offer Catalog.xlsx`
> and `Campaign Response.xlsx` into `data/` (the emailed zip already contains them).

## Run (≈ 2 minutes, no Node needed)
```bash
pip install -r requirements.txt
copy .env.example .env      # approved model access: ANTHROPIC_API_KEY (or gateway URL + token)
python server.py            # opens http://localhost:8000
```
Windows: `run.bat` (in the Git repository) does the same. The dashboard works without a key; only the assistant needs model access.
CLI alternative for the assistant: `python ask.py` (`/reload [folder]`, `/filters`, `/reset`, `/quit`).
Front-end development: `cd web && npm install && npm run dev` (Vite proxies `/api` to the Python server); `npm run build` refreshes `web/dist/index.html` (one self-contained file).
The earlier Streamlit prototype is kept as `streamlit run app.py`.

**Refresh demo:** `python make_replacement.py` builds `data_replacement_demo/` (synthetic re-export: restated August P/L, new
September rows, withdrawn rows, catalog changes, a channel-tracking issue). In the app open **Data → Reload** (or upload the
replacement .xlsx files), then ask the assistant *"What changed, what deserves attention and what should we do first?"* — same chat.

## Architecture
| Layer | File | Role |
|---|---|---|
| Metric layer | `metrics.py` | Load + clean + join, metric definitions, 18 data checks, decision rules, month comparison, refresh diff, campaign report |
| Read-only tools | `tools.py` | `query_metrics`, `compare_months`, `recommend_actions`, `data_quality`, `what_changed`, `reload_data` — aggregates only, never raw rows |
| Agent | `agent.py` | Claude tool-use loop, carried-forward filters, answer format (Period · Filters · Data version … Coverage) |
| API | `server.py` | FastAPI: `/api/meta`, `/api/dashboard`, `/api/chat`, `/api/reload`, `/api/upload`; one session per browser, so one viewer's refresh never changes another's data |
| UI | `web/` | React + Vite + Tailwind + Recharts, built into `web/dist` and served by `server.py` |

## The screen (fits one laptop screen, no page scroll)
- **Filter bar** — month chips and list-source chips work in one click (`All` = no filter); brand, category, ranking threshold
  (default 10,000) and **Data** (version, reload/upload, refresh diff, data checks, metric definitions) open in place.
- **KPI tiles** — volume mailed · actual Net P/L · **Net P/L per 1,000 mailed** · net orders per 1,000; each with the last month
  vs the previous month and a sparkline.
- **Action cards** — Scale / Pause / Test more: segment, **rate per 1,000 and mailed volume**, money effect, month consistency.
- **Carousel (‹ › or keyboard ← →)** — *Overview*: Net P/L per 1,000 by month, by list source (bars faded below the threshold),
  orders per 1,000 by channel · *Decision map*: every segment by volume (log) × Net P/L per 1,000, colour = decision zone ·
  *Ranked segments*: ranking for the period + month-vs-month ranking with the threshold applied to each month separately.
- **AI assistant (always open, full height)** — campaign report on top (what happened · next campaign · still to check), then the chat;
  every answer shows the tool calls with parameters and returned data.

## Metric definitions (shared by dashboard and assistant)
- **Month** = calendar month of `mail_date`. **Volume mailed** = Σ`mailed`. **Net P/L** = Σ`net_pl` (reported actual; `predicted_pl` never mixed in).
- **Net P/L per 1,000 mailed** = 1,000 × ΣNet P/L ÷ Σmailed — ratio of sums, not an average of row ratios.
- **Net orders per 1,000** = 1,000 × Σnet_orders ÷ Σmailed. **P/L per order** = ΣNet P/L ÷ Σnet_orders. **Refund rate** = Σrefund_orders ÷ Σgross_orders.
- **Named segment** = label after trimming whitespace; blanks → `(unnamed segment)`: in totals, never ranked.
- **Ranking rule**: named segments with ≥ 10,000 mailed **after filters**; in a month comparison the rule is applied to each month separately.
- **Catalog**: `offer_code` trimmed/upper-cased, joined many-to-one (validated). Unmatched rows stay in every unfiltered total as
  `(no catalog match)`; a brand/category filter excludes them and the screen says how many.
- **Brand** case variants merged (`House of man`, `House of Man` → `House Of Man`).
- **External lists** = `list_source` exactly `External` (Coops and Multis are separate sources).
- **Decision zones** — *Scale*: ≥ threshold, rate above the filtered portfolio rate and positive in every month with ≥ threshold mailed
  (≥ 2 such months; 1 if a single month is selected). *Pause*: ≥ threshold and negative overall and in its latest qualifying month.
  *Gather evidence*: below threshold, sign flips between months, or recovered in the latest month. *Keep*: the rest.

## How the metrics were checked (every load, see Data → Data checks)
record_id unique in both books · every mailing has a response row · dates parse · mailed > 0 · catalog key unique ·
unmatched catalog rows listed (32 rows / 42,204 mailed / 1.27%, code HAR-M-ML118) · brand variants merged ·
224 blank segments (1,076 mailed) · channel orders vs gross_orders (188 rows differ, net −272) · net = gross − refunds (13 rows differ) ·
**totals reconcile after joins**: 3,835 rows · 3,328,348 mailed · Net P/L 605,678.12 — identical to the raw workbook.

## What the data says (current workbook)
- Net P/L per 1,000 fell from **+296 (Apr)** to **+31 (Aug)** while volume rose from 543k to 873k mailed.
- **Internal lists +486 per 1,000 on 1.78M mailed**; External −129 (743k), Coops −234 (555k), Multis −133 (248k) lose money.
- **Action 1 – Scale `0-3 Month Multi`**: +610 per 1,000 on 493,543 mailed (Net P/L +300,973), positive in 5/5 months.
- **Action 2 – Pause `4Q25-1Q26 Male Buyers`**: −168 per 1,000 on 99,066 mailed (Net P/L −16,682), negative in 3/3 qualifying months.

## Notes
- Typeface: GT Eesti Display where installed (licensed desktop font, not redistributed); otherwise the free Onest.
- The public demo limits assistant questions per day (`CHAT_DAILY_LIMIT`); keys live only in `.env`.
- Full sample conversation incl. refresh: `docs/demo_transcript.txt`. Requirement-by-requirement map: `REQUIREMENTS.md`.
