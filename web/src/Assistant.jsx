import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api, num, short } from "./lib.jsx";
import { Chevron } from "./ui.jsx";

const SUGGESTIONS = [
  ["Scale / pause", "What should we scale and what should we pause in August?"],
  ["External lists", "Same filters, but only external lists: mailed volume, Net P/L per 1,000 and orders by channel."],
  ["What changed", "What changed after the data refresh, what deserves attention, and which action should we take first?"],
];

const Inline = ({ s }) => <ReactMarkdown components={{ p: ({ children }) => <>{children}</> }}>{s}</ReactMarkdown>;

function Report({ report, period }) {
  if (!report) return null;
  const sections = [
    ["What happened", report.happened, "#257de0"],
    ["Next campaign", report.next, "#0aac23"],
    ["Still to check", report.check, "#e09a00"],
  ].filter(([, items]) => items?.length);
  return (
    <div className="space-y-4">
      <div className="flex items-baseline justify-between">
        <span className="text-[13px] font-medium">Campaign report</span>
        <span className="text-[12px] text-faint">{period}</span>
      </div>
      {sections.map(([title, items, color]) => (
        <div key={title}>
          <div className="eyebrow flex items-center gap-2 mb-1.5"><span className="w-1.5 h-1.5 rounded-full" style={{ background: color }} />{title}</div>
          <ul className="space-y-1.5 text-[13px] leading-snug text-ink/90">
            {items.map((x, i) => (
              <li key={i} className="relative pl-3.5">
                <span className="absolute left-0 top-[0.6em] w-1 h-1 rounded-full bg-line2" />
                <Inline s={x} />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

const describe = (input = {}) => {
  const parts = [];
  Object.entries(input.filters || {}).forEach(([k, v]) => { if (v?.length) parts.push(`${k}=${[].concat(v).join(",")}`); });
  Object.entries(input).forEach(([k, v]) => { if (k !== "filters" && v != null && typeof v !== "object") parts.push(`${k}=${v}`); });
  return parts.join(" · ") || "no parameters";
};

function MiniTable({ rows }) {
  const cols = Object.keys(rows[0]).slice(0, 7);
  const cell = (v) => (typeof v === "number" ? num(v, Number.isInteger(v) ? 0 : 2) : String(v ?? "–"));
  return (
    <div className="overflow-x-auto scroll-thin">
      <table className="text-[11.5px] tnum w-full">
        <thead><tr>{cols.map((c) => <th key={c} className="text-left font-normal text-mute px-1.5 py-1 border-b border-line whitespace-nowrap">{c}</th>)}</tr></thead>
        <tbody>{rows.slice(0, 12).map((r, i) => <tr key={i}>{cols.map((c) => <td key={c} className="px-1.5 py-1 border-b border-[#f1f1f3] whitespace-nowrap">{cell(r[c])}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

function ToolCall({ t }) {
  const [open, setOpen] = useState(false);
  const out = t.output || {};
  const rows = Array.isArray(out.rows) && out.rows.length && typeof out.rows[0] === "object" ? out.rows : null;
  const rest = Object.fromEntries(Object.entries(out).filter(([k]) => k !== "rows"));
  return (
    <div className="rounded-xl border border-line text-[12px] overflow-hidden">
      <button onClick={() => setOpen((o) => !o)} className="w-full flex items-center gap-2 px-3 py-1.5 hover:bg-canvas text-left">
        <span className="font-mono text-[11.5px] text-ink shrink-0">{t.tool}</span>
        <span className="text-mute truncate flex-1">{describe(t.input)}</span>
        <Chevron dir={open ? "up" : "down"} size={12} className="text-faint shrink-0" />
      </button>
      {open && (
        <div className="border-t border-line px-3 py-2.5 space-y-3 bg-canvas/50">
          <div>
            <div className="eyebrow mb-1">Parameters</div>
            <pre className="text-[11.5px] font-mono whitespace-pre-wrap break-all text-ink/85">{JSON.stringify(t.input, null, 2)}</pre>
          </div>
          <div>
            <div className="eyebrow mb-1">Returned data</div>
            {rows && <MiniTable rows={rows} />}
            <pre className="text-[11px] font-mono whitespace-pre-wrap break-all max-h-56 overflow-auto scroll-thin mt-1.5 text-ink/75">{JSON.stringify(rest, null, 2)}</pre>
          </div>
        </div>
      )}
    </div>
  );
}

function Message({ m }) {
  if (m.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[86%] bg-ink text-white rounded-2xl rounded-br-md px-3.5 py-2 text-[13.5px] leading-snug whitespace-pre-wrap">{m.content}</div>
      </div>
    );
  }
  if (m.role === "note") return <div className="text-[12.5px] text-mute bg-canvas rounded-xl px-3 py-2 leading-snug">{m.content}</div>;
  return (
    <div className="space-y-2">
      {m.trace?.length > 0 && <div className="space-y-1.5">{m.trace.map((t, i) => <ToolCall key={i} t={t} />)}</div>}
      <div className="md">
        <ReactMarkdown remarkPlugins={[remarkGfm]}
                       components={{ table: ({ node: _n, ...p }) => <div className="overflow-x-auto scroll-thin"><table {...p} /></div> }}>
          {m.content}
        </ReactMarkdown>
      </div>
    </div>
  );
}

function Thinking({ steps, started }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 500); return () => clearInterval(t); }, []);
  return (
    <div className="space-y-1.5">
      {steps.map((t, i) => (
        <div key={i} className="flex items-center gap-2 rounded-xl border border-line px-3 py-1.5 text-[12px]">
          <span className="w-1.5 h-1.5 rounded-full bg-[#0aac23] shrink-0" />
          <span className="font-mono text-[11.5px] text-ink shrink-0">{t.tool}</span>
          <span className="text-mute truncate">{describe(t.input)}</span>
        </div>
      ))}
      <div className="flex items-center gap-2 text-[12.5px] text-mute">
        <span className="flex gap-1">{[0, 1, 2].map((i) => <span key={i} className="dot-blink w-1.5 h-1.5 rounded-full bg-mute" style={{ animationDelay: `${i * 0.18}s` }} />)}</span>
        {steps.length ? "Reading the results" : "Choosing the data to query"}
        <span className="text-faint tnum ml-auto">{Math.max(0, Math.round((now - started) / 1000))}s</span>
      </div>
    </div>
  );
}

export default function Assistant({ report, period, messages, setMessages, filters, onData, ask }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [usage, setUsage] = useState(null);
  const [live, setLive] = useState(null);
  const loadUsage = () => api.usage().then(setUsage).catch(() => {});
  useEffect(() => { loadUsage(); }, []);
  const end = useRef(null);
  const ta = useRef(null);

  useEffect(() => {
    if (messages.length || busy) end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy, live?.steps?.length]);
  useEffect(() => {
    if (!ta.current) return;
    ta.current.style.height = "auto";
    ta.current.style.height = `${Math.min(ta.current.scrollHeight, 128)}px`;
  }, [text]);

  const send = async (q) => {
    const question = (q ?? text).trim();
    if (!question || busy) return;
    setText("");
    setMessages((m) => [...m, { role: "user", content: question }]);
    setBusy(true);
    try {
      const { job } = await api.chat({ message: question, filters });
      const t0 = Date.now();
      setLive({ steps: [], started: t0 });
      let r;
      for (;;) {
        await new Promise((ok) => setTimeout(ok, 1000));
        r = await api.job(job);
        setLive({ steps: r.trace || [], started: t0 });
        if (r.status !== "running") break;
        if (Date.now() - t0 > 300000) throw new Error("The model is taking too long — please ask again.");
      }
      if (r.status === "error") throw new Error(r.error);
      setMessages((m) => [...m, { role: "assistant", content: r.answer, trace: r.trace }]);
      if (r.trace?.some((t) => t.tool === "reload_data")) onData?.();
    } catch (e) {
      setMessages((m) => [...m, { role: "note", content: e.message }]);
    } finally {
      setBusy(false);
      setLive(null);
      loadUsage();
    }
  };
  useEffect(() => { if (ask?.q) send(ask.q); }, [ask]); // eslint-disable-line react-hooks/exhaustive-deps
  const reset = async () => { await api.reset().catch(() => {}); setMessages([]); loadUsage(); };

  return (
    <aside className="card min-h-0 flex flex-col overflow-hidden">
      <div className="h-12 shrink-0 px-5 flex items-center justify-between border-b border-line">
        <div className="flex items-center gap-2"><span className="w-2 h-2 rounded-full bg-[#0aac23]" /><span className="text-[15px] font-medium">AI assistant</span></div>
        {messages.length > 0 && <button onClick={reset} className="text-[12px] text-mute hover:text-ink">New chat</button>}
      </div>
      <div className="flex-1 min-h-0 overflow-y-auto scroll-thin px-5 py-4 space-y-5">
        <Report report={report} period={period} />
        {messages.length > 0 && <div className="border-t border-line" />}
        {messages.map((m, i) => <Message key={i} m={m} />)}
        {busy && <Thinking steps={live?.steps || []} started={live?.started || Date.now()} />}
        <div ref={end} />
      </div>
      <div className="shrink-0 border-t border-line px-4 pt-3 pb-4">
        <div className="flex gap-1.5 mb-2.5">
          {SUGGESTIONS.map(([l, q]) => (
            <button key={l} disabled={busy} onClick={() => send(q)} title={q}
                    className="h-7 px-3 rounded-full border border-line text-[12px] text-ink/70 hover:border-line2 hover:text-ink disabled:opacity-40">{l}</button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(); }}
              className="chatbox flex items-end gap-2 rounded-2xl border border-line bg-canvas/60 pl-4 pr-2 py-2 transition-shadow">
          <textarea ref={ta} rows={1} value={text} onChange={(e) => setText(e.target.value)}
                    onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
                    placeholder="Ask about mailings, P/L, segments, orders, channels…"
                    className="flex-1 resize-none bg-transparent outline-none text-[14px] leading-6 py-0.5 placeholder:text-faint" />
          <button type="submit" disabled={busy || !text.trim()} aria-label="Send"
                  className="w-8 h-8 shrink-0 rounded-full bg-ink text-white flex items-center justify-center disabled:opacity-25">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 19V5M5 12l7-7 7 7" /></svg>
          </button>
        </form>
        <p className="mt-2 text-center text-[11.5px] font-medium text-neg">
          Answers can take 20–60 s — the demo server is not in the UAE.
        </p>
        {usage?.balance != null && usage?.budget ? (() => {
          const pct = Math.max(0, Math.min(100, Math.round((usage.balance / usage.budget) * 100)));
          const color = pct > 50 ? "#0aac23" : pct > 20 ? "#f2a600" : "#dc3c3d";
          const tip = `${num(usage.balance)} of ${num(usage.budget)} tokens left` +
            (usage.session_tokens ? ` · this chat used ${num(usage.session_tokens)}` : "") +
            (usage.questions_left != null ? ` · ${usage.questions_left} questions left today` : "");
          return (
            <div className="mt-3 flex items-center gap-3" title={tip}>
              <span className="eyebrow !text-[10.5px]">AI budget</span>
              <div className="flex-1 h-2 rounded-full bg-[#ececf0] overflow-hidden">
                <div className="h-full rounded-full transition-[width] duration-700" style={{ width: `${pct}%`, background: color }} />
              </div>
              <span className="text-[12px] font-semibold tnum text-ink w-9 text-right">{pct}%</span>
            </div>
          );
        })() : null}
      </div>
    </aside>
  );
}
