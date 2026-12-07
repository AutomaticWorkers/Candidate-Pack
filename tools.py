"""Read-only tool layer for the AI assistant. Every tool calls metrics.py — the same code as the dashboard.

The model never sees raw rows: it sees aggregates, the applied filters, the period and coverage warnings.
"""
from __future__ import annotations

import metrics as M

GROUPS = ["none", "month", "segment", "list_source", "brand", "category", "product_family", "campaign_group"]
ROW_COLS = ["records", "mailed", "net_pl", "pl_per_1k", "net_orders", "orders_per_1k", "gross_orders", "refund_rate",
            "pl_per_order", "net_sales", "mail_orders", "phone_orders", "web_orders", "unknown_orders",
            "mail_share", "phone_share", "web_share", "unknown_share"]
TOTAL_COLS = ROW_COLS

FILTERS = {
    "type": "object",
    "description": "Filters. Omit a key = no filter on it. Values are exact labels (case-insensitive).",
    "properties": {
        "months": {"type": "array", "items": {"type": "string"}, "description": "Months of mail_date as YYYY-MM"},
        "brand": {"type": "array", "items": {"type": "string"}, "description": "Catalog brand"},
        "category": {"type": "array", "items": {"type": "string"}, "description": "Catalog category, e.g. POTENCY"},
        "product_family": {"type": "array", "items": {"type": "string"}},
        "list_source": {"type": "array", "items": {"type": "string"},
                        "description": "Exact list_source: Internal, External, Coops, Multis, No category. 'External lists' = exactly External."},
        "segment": {"type": "array", "items": {"type": "string"}, "description": "Named segment label"},
        "campaign_group": {"type": "array", "items": {"type": "string"}},
    },
}

TOOLS = [
    {"name": "query_metrics",
     "description": "Read-only. Mailing volume, actual Net P/L, Net P/L per 1,000 mailed, orders, refunds, sales and order channels "
                    "(mail/phone/web/unknown) for a filtered selection, optionally grouped. Same definitions as the dashboard. "
                    "group_by=segment ranks only named segments with >= 10,000 mailed after filters (default min_mailed).",
     "input_schema": {"type": "object", "properties": {
         "filters": FILTERS,
         "group_by": {"type": "string", "enum": GROUPS},
         "min_mailed": {"type": "integer", "description": "Keep groups with at least this many mailed. Default 10000 for segment, 0 otherwise."},
         "sort_by": {"type": "string", "enum": ["pl_per_1k", "net_pl", "mailed", "net_orders", "orders_per_1k", "unknown_share"]},
         "order": {"type": "string", "enum": ["desc", "asc"]},
         "limit": {"type": "integer", "description": "Max groups returned (default 15)"}},
         "required": ["filters"]}},
    {"name": "compare_months",
     "description": "Read-only. Compare two months on the same filters: totals and deltas, segment (or other dimension) ranking with the "
                    "10,000-mailed threshold applied to EACH month separately, and a Net P/L bridge of the biggest movers.",
     "input_schema": {"type": "object", "properties": {
         "month_a": {"type": "string"}, "month_b": {"type": "string"}, "filters": FILTERS,
         "dimension": {"type": "string", "enum": ["segment", "list_source", "brand", "category", "campaign_group"]}},
         "required": ["month_a", "month_b"]}},
    {"name": "recommend_actions",
     "description": "Read-only. Decision zones (Scale / Keep / Gather evidence / Pause) per named segment for the filtered selection, "
                    "with the top candidates and their rate, volume and month consistency. Use for 'what to scale / pause / test'.",
     "input_schema": {"type": "object", "properties": {"filters": FILTERS}}},
    {"name": "data_quality",
     "description": "Read-only. Data checks: key uniqueness, catalog matches, blank segments, channel vs gross orders, reconciliation, months covered, data version.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "reload_data",
     "description": "Refresh: reload the three workbooks from a folder (default: the current data folder) and return what changed vs the previous version. "
                    "Use only when the user asks to refresh/reload/load a replacement workbook.",
     "input_schema": {"type": "object", "properties": {"folder": {"type": "string", "description": "Folder with the workbooks, e.g. data_replacement_demo"}}}},
    {"name": "what_changed",
     "description": "Read-only. Difference between the previous and the current data version loaded in this session: rows added/removed/changed, "
                    "totals and months, segment movers, decision-zone changes, top actions before/after, data-check changes.",
     "input_schema": {"type": "object", "properties": {}}},
]


class ToolBox:
    def __init__(self, store: M.DataStore):
        self.store = store

    @property
    def th(self):
        return self.store.threshold

    def run(self, name: str, args: dict) -> dict:
        fn = getattr(self, "t_" + name, None)
        if fn is None:
            return {"error": f"unknown tool {name}"}
        try:
            return fn(**(args or {}))
        except Exception as e:  # tool errors go back to the model, not crash the chat
            return {"error": f"{type(e).__name__}: {e}"}

    def _base(self, filters):
        df_all = self.store.current.df
        df, applied, notes = M.apply_filters(df_all, filters)
        return df, applied, M.coverage(df, df_all, applied, self.th, notes)

    def _head(self, df, applied):
        return {"data_version": self.store.current.meta["version"], "period": M.period_of(df),
                "applied_filters": applied or "none", "threshold_mailed": self.th}

    def t_query_metrics(self, filters=None, group_by="none", min_mailed=None, sort_by="pl_per_1k", order="desc", limit=15):
        df, applied, cov = self._base(filters)
        res = {**self._head(df, applied), "totals": M.row_dict(M.summarize(df).iloc[0][TOTAL_COLS]), "coverage": cov}
        if group_by and group_by != "none":
            d = df
            if group_by == "segment":
                d = df[df["segment"] != M.UNNAMED]
                min_mailed = self.th if min_mailed is None else min_mailed
                res["note"] = "Unnamed segments are in totals but not in the segment ranking."
            min_mailed = min_mailed or 0
            g = M.summarize(d, group_by)
            below = g[g["mailed"] < min_mailed]
            g = g[g["mailed"] >= min_mailed].sort_values(sort_by, ascending=(order == "asc"), na_position="last")
            res.update({"group_by": group_by, "min_mailed": min_mailed, "sort": f"{sort_by} {order}",
                        "groups_returned": int(min(len(g), limit)), "groups_meeting_min": int(len(g)),
                        "groups_below_min": {"count": int(len(below)), "mailed": int(below["mailed"].sum())},
                        "rows": M.records(g.head(limit), [group_by] + ROW_COLS)})
        return res

    def t_compare_months(self, month_a, month_b, filters=None, dimension="segment"):
        f = {k: v for k, v in (filters or {}).items() if k != "months"}
        df, applied, cov = self._base(f)
        c = M.compare_months(df, month_a, month_b, self.th, dimension)
        ta, tb = c["totals"][month_a], c["totals"][month_b]
        return {**self._head(df[df["month"].isin([month_a, month_b])], applied), "month_a": month_a, "month_b": month_b,
                "dimension": dimension, "totals": c["totals"],
                "delta_b_minus_a": {k: round(tb[k] - ta[k], 2) for k in ta if ta[k] is not None and tb[k] is not None},
                "ranked_counts": c["ranked_counts"], "below_threshold": c["below_threshold"],
                "rows": M.records(c["ranking"].head(20)), "net_pl_bridge": c["bridge"], "coverage": cov}

    def t_recommend_actions(self, filters=None):
        df, applied, cov = self._base(filters)
        return {**self._head(df, applied), **M.recommend_actions(df, self.th), "coverage": cov}

    def t_data_quality(self):
        meta = self.store.current.meta
        return {"data_version": meta["version"], "loaded_at": meta["loaded_at"], "files": meta["files"], "months": meta["months"],
                "rows": M.records(self.store.current.checks)}

    def t_reload_data(self, folder=None):
        return self.store.reload(folder)

    def t_what_changed(self):
        d = self.store.diff()
        return d or {"error": "No previous data version in this session — nothing to compare. Reload a replacement workbook first."}


def for_model(out: dict, max_rows: int = 25) -> dict:
    o = dict(out)
    for k in ("rows", "by_month", "segment_movers", "zone_changes"):
        if isinstance(o.get(k), list) and len(o[k]) > max_rows:
            o[k] = o[k][:max_rows] + [f"... {len(out[k]) - max_rows} more rows"]
    return o
