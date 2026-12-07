# Brief → implementation checklist

## 1. Decision dashboard
| # | Requirement from the brief | Where / how | Status |
|---|---|---|---|
| 1.1 | One screen with volume mailed, actual Net P/L, Net P/L per 1,000 mailed | KPI tiles at the top (with last-vs-previous month delta and sparkline) | ✅ |
| 1.2 | Compare months | Month chips in the filter bar; KPI deltas; Ranked segments slide compares any two months | ✅ |
| 1.3 | Inspect segment performance | Decision map slide (all segments) and Ranked segments slide (period + month-vs-month) | ✅ |
| 1.4 | Inspect list-source performance | Overview slide: Net P/L per 1,000 by list source with mailed volume | ✅ |
| 1.5 | Filter by catalog brand or category | Brand / Category menus in the filter bar; brand case variants merged; unmatched rows shown as `(no catalog match)` | ✅ |
| 1.6 | Two actions with supporting numbers, incl. rate AND mailing volume | Action cards: 🟢 Scale, 🔴 Pause (+ 🟡 Gather evidence), each with per-1,000 rate, mailed, Net P/L, months | ✅ |
| 1.7 | Use the month of mail_date | `month = mail_date` → YYYY-MM | ✅ |
| 1.8 | Rankings: named segments with ≥ 10,000 mailed after filters | Applied after filters; threshold adjustable, default 10,000; unnamed excluded | ✅ |
| 1.9 | Same threshold separately for any comparison month | `compare_months` ranks each month on its own volume; shows ranked counts and below-threshold volume per month | ✅ |
| 1.10 | Keep all rows in unfiltered totals, incl. rows without catalog match | Unfiltered-total line + reconciliation check (3,835 rows, 3,328,348 mailed, 605,678.12) | ✅ |
| 1.11 | One response or order-channel view | Overview slide: orders per 1,000 by Mail / Phone / Web / Unknown by month | ✅ |
| 1.12 | Other useful metrics | Net orders per 1,000, P/L per order, refund rate, unknown-channel share, decision zones, key signals | ✅ |
| 1.13 | Explain how metrics were defined and checked | Data menu: 18 automated checks + metric definitions; README | ✅ |
| 1.14 | Group named segments by label after trimming whitespace | `str.strip()`; trimmed count reported | ✅ |
| 1.15 | Check catalog key and unmatched records before use | Key uniqueness, many-to-one validated join, unmatched rows/codes listed (32 rows, 1.27% of mailed) | ✅ |
| 1.16 | Join response on record_id; Unknown is a real bucket | One-to-one validated join; Unknown shown, never dropped | ✅ |
| 1.17 | Exact External source for external lists | `list_source == "External"` only; Coops/Multis separate; near-variants flagged | ✅ |

## 2. AI assistant
| # | Requirement | Where / how | Status |
|---|---|---|---|
| 2.1 | Working chat, notebook or CLI | Assistant panel (always open, full height) + CLI `ask.py` | ✅ |
| 2.2 | Retrieves metrics through a read-only data tool / query layer | `tools.py` — 6 tools on `metrics.py`; model sees aggregates only | ✅ |
| 2.3 | Uses the dashboard's metric definitions | Same functions; definitions also in the system prompt | ✅ |
| 2.4 | Carries forward relevant filters on follow-ups | Context kept between turns; dashboard filters seed it | ✅ |
| 2.5 | Shows period, filters and numbers behind each answer | Mandatory first line Period · Filters · Data version | ✅ |
| 2.6 | Explains when coverage is insufficient | Coverage warnings from tools → **Coverage:** line | ✅ |
| 2.7 | Follow-ups combining mailing volumes + campaign filters with order counts and channels | `query_metrics` returns mailed, P/L and channel orders in one call | ✅ |
| 2.8 | Shows the tool call, its parameters and returned data | Collapsible tool call: parameters JSON + returned table/JSON; printed in CLI | ✅ |
| 2.9 | Refresh from a replacement workbook using the normal workflow | Data menu: reload folder or upload (versioned copy, hashes) or `reload_data` tool from chat | ✅ |
| 2.10 | Same chat: explain what changed, what deserves attention, which action first, with numbers, what still needs checking | `what_changed` diff (rows, columns, months, totals, segment movers, zone changes, check changes) → 4-part answer; see `docs/demo_transcript.txt` | ✅ |

## Handoff
| Requirement | Status |
|---|---|
| Runnable work + short run instructions | ✅ README.md, run.bat (`python server.py`), requirements.txt |
| Approved model access for supplied data | ✅ endpoint/key set only in `.env` (not shipped) |
