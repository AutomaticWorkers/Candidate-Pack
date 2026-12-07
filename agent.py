"""Claude tool-use loop. Model + endpoint come from .env (ANTHROPIC_API_KEY, or ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN; CLAUDE_MODEL)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import anthropic

import metrics as M
from tools import TOOLS, ToolBox, for_model


def load_env(path=Path(__file__).resolve().parent / ".env"):
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


SYSTEM = f"""You are the campaign analytics assistant for a direct-mail marketing lead planning the next wave.
You answer ONLY from read-only tool results in this conversation. Never estimate, invent or recall numbers.

Metric definitions (identical to the dashboard):
- Month = calendar month of mail_date. Volume mailed = Σmailed. Net P/L = Σnet_pl (reported actual; predicted_pl is never used).
- Net P/L per 1,000 mailed = 1,000×ΣNet P/L÷Σmailed (ratio of sums). Net orders per 1,000 = 1,000×Σnet_orders÷Σmailed.
- Segment rankings: named segments (trimmed labels) with ≥ {M.THRESHOLD:,} mailed AFTER filters; in month comparisons the threshold applies to each month separately.
- Rows without a catalog match stay in unfiltered totals; a brand/category filter cannot include them — say so when it matters.
- "External lists" = list_source exactly "External" (not Coops, not Multis).
- Channels: mail, phone, web, unknown orders. Unknown is a real source bucket.

Conversation rules:
1. Carry filters forward. The carried-forward filters are given below. For a follow-up, pass ALL of them again in the tool call and only change
   what the user changes. If you drop one, say so. "Reset"/"all data" clears them.
2. Start every answer with one line: **Period:** … · **Filters:** … (or none) · **Data:** version …
3. Then answer briefly with the numbers. Any recommendation must give the rate (per 1,000) AND the mailed volume behind it.
4. End with **Coverage:** … whenever the tool returned coverage warnings, a group was below the threshold, or catalog/unknown-channel gaps matter.
   If coverage is insufficient to answer, say that plainly instead of guessing, and say what data would settle it.
5. After a refresh, when asked what changed: call what_changed (and other tools if needed) and answer in four parts —
   What changed · What deserves attention · Do first (one action, with rate + mailed volume) · Still to check.
6. Money in source units with thousands separators, no currency symbol. Be concise: bullets, no filler.
"""


class Assistant:
    def __init__(self, store: M.DataStore, model: str | None = None):
        load_env()
        self.store = store
        self.toolbox = ToolBox(store)
        self.client = anthropic.Anthropic()
        self.model = model or os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
        self.messages: list = []
        self.context: dict = {"filters": {}}

    def system(self) -> str:
        m = self.store.current.meta
        f = self.context["filters"]
        return (SYSTEM + f"\nCurrent data: version {m['version']}, loaded {m['loaded_at']}, months {', '.join(m['months'])}, {m['rows']:,} rows."
                + f"\nCarried-forward filters: {json.dumps(f) if f else 'none'}")

    def set_filters(self, filters: dict):
        self.context["filters"] = M.normalize_filters(filters)

    def reset(self):
        self.messages, self.context = [], {"filters": {}}

    def ask(self, text: str, max_steps: int = 8, trace: list | None = None) -> dict:
        self.messages.append({"role": "user", "content": text})
        trace = [] if trace is None else trace
        used = 0
        for _ in range(max_steps):
            resp = self.client.messages.create(model=self.model, max_tokens=2000, system=self.system(),
                                               tools=TOOLS, messages=self.messages)
            u = getattr(resp, "usage", None)
            if u is not None:
                used += sum(int(getattr(u, k, 0) or 0) for k in
                            ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            self.messages.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason != "tool_use":
                answer = "".join(b.text for b in resp.content if b.type == "text")
                return {"answer": answer, "trace": trace, "filters": dict(self.context["filters"]), "tokens": used}
            results = []
            for b in resp.content:
                if b.type != "tool_use":
                    continue
                out = self.toolbox.run(b.name, b.input)
                trace.append({"tool": b.name, "input": b.input, "output": out})
                if isinstance(out.get("applied_filters"), dict) or out.get("applied_filters") == "none":
                    af = out["applied_filters"]
                    self.context["filters"] = af if isinstance(af, dict) else {}
                results.append({"type": "tool_result", "tool_use_id": b.id,
                                "content": json.dumps(for_model(out), default=str, ensure_ascii=False)})
            self.messages.append({"role": "user", "content": results})
        return {"answer": "Stopped: too many tool steps for one question.", "trace": trace, "filters": dict(self.context["filters"]), "tokens": used}
