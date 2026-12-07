import { useCallback, useEffect, useState } from "react";
import {
  Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis,
} from "recharts";
import { CHANNELS, COLORS, ZONE, ZONES, axisK, mon, monY, niceScale, num, short, signed, sshort } from "./lib.jsx";
import { Chevron, Spark, Table, Tip } from "./ui.jsx";

const AXIS = { fontSize: 11, fill: "#9a9ea6" };

/* ------------------------------------------------------------------ KPI tiles */
const KPI = [
  { key: "mailed", ask: "Explain the mailed volume trend by month and what drove the latest change.", label: "Mailed", fmt: (v) => short(v), exact: (v) => num(v), d: (v) => short(Math.abs(v)) },
  { key: "net_pl", ask: "Explain the Net P/L trend by month and which segments and list sources drove the latest change.", label: "Net P/L", fmt: (v) => short(v), exact: (v) => num(v), d: (v) => short(Math.abs(v)) },
  { key: "pl_per_1k", ask: "Why did Net P/L per 1,000 mailed change in the latest month? Break it down by list source and segment.", label: "P/L per 1k", fmt: (v) => signed(v), exact: (v) => signed(v, 1), d: (v) => num(Math.abs(v)) },
  { key: "orders_per_1k", ask: "Explain net orders per 1,000 mailed by month and by order channel.", label: "Orders per 1k", fmt: (v) => num(v, 1), exact: (v) => num(v, 2), d: (v) => num(Math.abs(v), 1) },
];

export function Kpis({ kpis, onAsk }) {
  return (
    <div className="focus-row grid grid-cols-4 gap-3">
      {KPI.map((k) => {
        const x = kpis[k.key];
        const d = x.delta;
        return (
          <div key={k.key} role="button" tabIndex={0} title="Ask the assistant about this metric" onClick={() => onAsk?.(k.ask)} onKeyDown={(e) => e.key === "Enter" && onAsk?.(k.ask)} className="card lift px-4 pt-3 pb-2.5 flex flex-col">
            <div className="flex items-center justify-between gap-2">
              <span className="eyebrow">{k.label}</span>
              {d && (
                <span title={`${monY(d.month)} vs ${monY(d.vs)}`}
                      className={`text-[13px] font-semibold tnum whitespace-nowrap ${d.value >= 0 ? "text-up" : "text-neg"}`}>
                  {d.value >= 0 ? "▲" : "▼"} {k.d(d.value)}
                  <span className="text-faint font-normal ml-1">vs {mon(d.vs)}</span>
                </span>
              )}
            </div>
            <div className="flex-1 flex items-center justify-center text-[44px] leading-[1.05] font-medium tracking-[-0.035em] tnum mt-1.5" title={k.exact(x.value)}>
              {k.fmt(x.value)}
            </div>
            {x.series.length > 1 && <div className="mt-1.5"><Spark data={x.series} /></div>}
          </div>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ action cards */
const QUESTION = {
  scale: (s) => `Why should we scale "${s}"? Show its monthly Net P/L per 1,000 and mailed volume, orders by channel, and what could go wrong.`,
  pause: (s) => `Why should we pause "${s}"? Show its monthly Net P/L per 1,000 and mailed volume and how much pausing saves.`,
  evidence: (s) => `What evidence do we still need on "${s}" before deciding? Show its monthly numbers and the volume needed.`,
};
export function Actions({ actions, th, onAsk }) {
  const cards = [
    { kind: "scale", tag: "Scale", color: "#0aac23", x: actions.scale?.[0] },
    { kind: "pause", tag: "Pause", color: "#dc3c3d", x: actions.pause?.[0] },
    { kind: "evidence", tag: "Test more", color: "#e09a00", x: actions.evidence?.[0] },
  ];
  return <div className="focus-row grid grid-cols-3 gap-3">{cards.map((c) => <ActionCard key={c.kind} {...c} th={th} onAsk={onAsk} />)}</div>;
}

function ActionCard({ kind, tag, color, x, th, onAsk }) {
  let line = "";
  if (x) {
    if (kind === "scale") line = `${sshort(x.pl_per_1k * 10)} per extra 10K mailed · ${x.positive_months}/${x.qualifying_months} months positive`;
    else if (kind === "pause") line = `Avoids ${short(Math.abs(x.net_pl), 1)} loss · ${x.qualifying_months - x.positive_months}/${x.qualifying_months} months negative`;
    else line = x.mailed < th ? `Only ${num(x.mailed)} mailed — test up to ${th / 1000}K` : `Positive ${x.positive_months}/${x.qualifying_months} months — re-read next month`;
  }
  return (
    <div role="button" tabIndex={0} title="Ask the assistant about this action"
         onClick={() => x && onAsk?.(QUESTION[kind](x.segment))} onKeyDown={(e) => e.key === "Enter" && x && onAsk?.(QUESTION[kind](x.segment))}
         className="card lift pl-5 pr-4 py-3">
      <span className="absolute left-0 top-0 bottom-0 w-[3px]" style={{ background: color }} />
      <div className="text-[11px] font-semibold tracking-[0.08em] uppercase" style={{ color }}>{tag}</div>
      {x ? (
        <>
          <div className="text-[15px] font-medium truncate mt-0.5" title={x.segment}>{x.segment}</div>
          <div className="flex items-baseline justify-center gap-1.5 mt-1.5">
            <span className="text-[32px] leading-none font-medium tracking-[-0.03em] tnum" style={{ color }}>{signed(x.pl_per_1k)}</span>
            <span className="text-[12px] text-mute">per 1k</span>
            <span className="w-px h-5 bg-line2 mx-2 self-center" />
            <span className="text-[19px] font-medium tnum">{short(x.mailed)}</span>
            <span className="text-[12px] text-mute">mailed</span>
          </div>
          <div className="text-[12px] text-mute mt-1.5 truncate text-center" title={x.text}>{line}</div>
        </>
      ) : <div className="text-[13px] text-mute mt-2">No segment meets the rule</div>}
    </div>
  );
}

/* ------------------------------------------------------------------ carousel */
export function Carousel({ slides }) {
  const [i, setI] = useState(0);
  const go = useCallback((d) => setI((x) => (x + d + slides.length) % slides.length), [slides.length]);
  useEffect(() => {
    const k = (e) => {
      if (e.target.closest?.("input, textarea, select, [contenteditable]")) return;
      if (e.key === "ArrowLeft") go(-1);
      if (e.key === "ArrowRight") go(1);
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [go]);
  const s = slides[i];
  return (
    <div className="card flex-1 min-h-0 flex flex-col">
      <div className="flex items-center gap-3 px-6 pt-3.5">
        <h2 className="text-[15px] font-medium">{s.title}</h2>
        <div className="flex items-center gap-1.5">
          {slides.map((x, j) => (
            <button key={x.title} onClick={() => setI(j)} aria-label={x.title} title={x.title}
                    className={`h-1.5 rounded-full transition-all duration-300 ${j === i ? "w-5 bg-ink" : "w-1.5 bg-line2 hover:bg-faint"}`} />
          ))}
        </div>
        {s.aside && <div className="ml-auto">{s.aside}</div>}
      </div>
      <div className="flex-1 min-h-0 px-8 pb-4 pt-2">{s.render()}</div>
      <Arrow side="left" onClick={() => go(-1)} />
      <Arrow side="right" onClick={() => go(1)} />
    </div>
  );
}

const Arrow = ({ side, onClick }) => (
  <button onClick={onClick} aria-label={side === "left" ? "Previous" : "Next"}
          className={`absolute top-1/2 -translate-y-1/2 ${side === "left" ? "-left-5" : "-right-5"} z-20 w-8 h-8 rounded-full bg-white border border-line
                      text-ink/60 hover:text-ink hover:border-line2 shadow-[0_2px_8px_rgba(16,16,20,.06)] flex items-center justify-center transition-colors`}>
    <Chevron dir={side} size={15} stroke={1.5} />
  </button>
);

/* ------------------------------------------------------------------ slide 1: overview */
const Pane = ({ title, children, footer }) => (
  <div className="pane min-h-0 flex flex-col">
    <h3 className="text-center text-[13.5px] font-medium text-ink/75 tracking-[-0.005em] whitespace-nowrap mb-2">{title}</h3>
    <div className="flex-1 min-h-0">{children}</div>
    {footer}
  </div>
);

export function Overview({ d }) {
  return (
    <div className="grid grid-cols-3 gap-8 h-full">
      <Pane title="Net P/L per 1k · by month"><MonthBars data={d.by_month} /></Pane>
      <Pane title="Net P/L per 1k · by list source"><SourceBars data={d.list_source} th={d.threshold} /></Pane>
      <Pane title="Orders per 1k · by channel"
            footer={<div className="flex justify-center gap-3.5 text-[11.5px] text-mute pt-1">{CHANNELS.map((c) => (
              <span key={c.key} className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full" style={{ background: c.color }} />{c.label}</span>))}</div>}>
        <ChannelBars data={d.channels} />
      </Pane>
    </div>
  );
}

function MonthBars({ data }) {
  const rows = data.map((r) => ({ ...r, label: mon(r.month) }));
  const vals = rows.map((r) => r.pl_per_1k ?? 0);
  const sc = niceScale(Math.min(0, ...vals), Math.max(0, ...vals));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={rows} margin={{ top: 22, right: 2, left: -14, bottom: 0 }} barCategoryGap="30%">
        <CartesianGrid vertical={false} stroke="#f0f0f2" />
        <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#6b6f76" }} />
        <YAxis tickLine={false} axisLine={false} tick={AXIS} width={40} domain={sc.domain} ticks={sc.ticks} />
        <ReferenceLine y={0} stroke="#c9cad0" />
        <Tooltip cursor={{ fill: "rgba(25,25,25,.03)" }}
                 content={<Tip title={(p) => monY(p.month)} rows={(p) => [["Net P/L per 1k", signed(p.pl_per_1k)], ["Mailed", num(p.mailed)], ["Net P/L", signed(p.net_pl)]]} />} />
        <Bar dataKey="pl_per_1k" radius={4} maxBarSize={42} isAnimationActive={false}>
          {rows.map((r) => <Cell key={r.month} fill={r.pl_per_1k >= 0 ? COLORS.pos : COLORS.neg} />)}
          <LabelList dataKey="pl_per_1k" position="top" formatter={(v) => signed(v)} style={{ fontSize: 12, fill: "#191919" }} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function SourceBars({ data, th }) {
  // scale on sources with enough volume, so a tiny list cannot flatten the real ones; outliers are clipped
  const base = data.filter((r) => r.mailed >= th).length ? data.filter((r) => r.mailed >= th) : data;
  const neg = Math.max(0, ...base.map((r) => -(r.pl_per_1k ?? 0)));
  const pos = Math.max(0, ...base.map((r) => r.pl_per_1k ?? 0));
  const span = neg + pos || 1;
  const zero = 16 + (neg / span) * 66;
  return (
    <div className="h-full flex flex-col justify-around py-1">
      {data.map((r) => {
        const v = r.pl_per_1k ?? 0;
        const isNeg = v < 0;
        const room = isNeg ? zero - 2 : 98 - zero - 10;
        const w = Math.min((Math.abs(v) / span) * 66, room);
        const low = r.mailed < th;
        return (
          <div key={r.list_source} className="grid grid-cols-[84px_1fr] items-center gap-2" title={`${r.list_source}: ${signed(v)} per 1k on ${num(r.mailed)} mailed`}>
            <div className="leading-tight">
              <div className="text-[12.5px] text-ink truncate">{r.list_source}</div>
              <div className="text-[11px] text-faint tnum">{short(r.mailed)} mailed</div>
            </div>
            <div className="relative h-6">
              <span className="absolute top-[-6px] bottom-[-6px] w-px bg-line2" style={{ left: `${zero}%` }} />
              <span className="absolute top-1 bottom-1 rounded-[4px]"
                    style={{ background: isNeg ? COLORS.neg : COLORS.pos, opacity: low ? 0.35 : 1, width: `${Math.max(w, 0.6)}%`,
                             ...(isNeg ? { right: `${100 - zero}%` } : { left: `${zero}%` }) }} />
              {isNeg ? (
                <span className="absolute top-1/2 -translate-y-1/2 text-[12px] tnum text-ink whitespace-nowrap"
                      style={w > zero - 16 ? { left: `${zero - w}%`, color: "#fff", paddingLeft: 6 } : { right: `calc(${100 - zero + w}% + 6px)` }}>
                  {signed(v)}
                </span>
              ) : (
                <span className="absolute top-1/2 -translate-y-1/2 text-[12px] tnum text-ink whitespace-nowrap" style={{ left: `calc(${zero + w}% + 6px)` }}>
                  {signed(v)}
                </span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function ChannelBars({ data }) {
  const rows = data.map((r) => ({ ...r, label: mon(r.month) }));
  const sc = niceScale(0, Math.max(0, ...rows.map((r) => CHANNELS.reduce((s, c) => s + (r[c.key] || 0), 0))));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={rows} margin={{ top: 8, right: 2, left: -12, bottom: 0 }} barCategoryGap="30%">
        <CartesianGrid vertical={false} stroke="#f0f0f2" />
        <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#6b6f76" }} />
        <YAxis tickLine={false} axisLine={false} tick={AXIS} width={40} domain={sc.domain} ticks={sc.ticks} />
        <Tooltip cursor={{ fill: "rgba(25,25,25,.03)" }}
                 content={<Tip title={(p) => `${monY(p.month)} · orders per 1k`} rows={(p) => CHANNELS.map((c) => [c.label, num(p[c.key], 2)])} />} />
        {CHANNELS.map((c, i) => (
          <Bar key={c.key} dataKey={c.key} name={c.label} stackId="a" fill={c.color} stroke="#fff" strokeWidth={1.5}
               radius={i === CHANNELS.length - 1 ? [4, 4, 0, 0] : 0} maxBarSize={42} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

/* ------------------------------------------------------------------ slide 2: decision map */
export function DecisionMap({ points, th, bench }) {
  if (!points.length) return <div className="h-full flex items-center justify-center text-mute text-[13px]">No segments for these filters</div>;
  const xs = points.map((p) => p.mailed);
  const lo = Math.max(100, Math.min(...xs) * 0.8), hi = Math.max(...xs) * 1.25;
  const ticks = [1e3, 3e3, 1e4, 3e4, 1e5, 3e5, 1e6].filter((t) => t >= lo && t <= hi);
  const smax = Math.max(1, ...points.map((p) => p.size || 0));
  return (
    <div className="pane h-full flex flex-col">
      <div className="flex justify-end gap-4 text-[12px] text-mute -mt-1 mb-1">
        {ZONES.map((z) => <span key={z} className="flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{ background: ZONE[z] }} />{z}</span>)}
      </div>
      <div className="flex-1 min-h-0">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 8, right: 12, left: -4, bottom: 0 }}>
            <CartesianGrid stroke="#f0f0f2" />
            <XAxis type="number" dataKey="mailed" scale="log" domain={[lo, hi]} ticks={ticks} allowDataOverflow
                   tickFormatter={axisK} tick={AXIS} tickLine={false} axisLine={false} />
            <YAxis type="number" dataKey="y" tick={AXIS} tickLine={false} axisLine={false} width={48} tickFormatter={(v) => num(v)} />
            <ZAxis type="number" dataKey="size" range={[18, 900]} domain={[0, smax]} />
            <ReferenceLine x={th} stroke="#9a9ea6" strokeDasharray="4 4"
                           label={{ value: `${th / 1000}K threshold`, position: "insideTopLeft", fontSize: 11, fill: "#6b6f76" }} />
            <ReferenceLine y={0} stroke="#c9cad0" />
            {bench != null && (
              <ReferenceLine y={bench} stroke={COLORS.pos} strokeDasharray="2 3"
                             label={{ value: `portfolio ${signed(bench)}/1k`, position: "insideTopLeft", fontSize: 11, fill: COLORS.pos }} />
            )}
            <Tooltip cursor={false}
                     content={<Tip title={(p) => p.segment} rows={(p) => [["Zone", p.zone], ["Net P/L per 1k", signed(p.pl_per_1k)], ["Mailed", num(p.mailed)], ["Net P/L", signed(p.net_pl)]]} />} />
            {ZONES.map((z) => (
              <Scatter key={z} name={z} data={points.filter((p) => p.zone === z)} fill={ZONE[z]} fillOpacity={0.82}
                       stroke="#fff" strokeWidth={1} isAnimationActive={false} />
            ))}
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ slide 3: ranked segments */
const Zone = ({ z }) => (
  <span className="inline-flex items-center gap-1.5 whitespace-nowrap"><span className="w-1.5 h-1.5 rounded-full" style={{ background: ZONE[z] }} />{z}</span>
);
const rate = (v) => <span className={v < 0 ? "text-neg" : ""}>{signed(v)}</span>;

export function Ranked({ d, months, setCmp }) {
  const c = d.compare;
  const A = c.month_a, B = c.month_b;
  const sel = "h-8 rounded-full border border-line bg-white px-3 text-[13px] outline-none hover:border-line2";
  return (
    <div className="grid grid-cols-[1fr_1.3fr] gap-7 h-full">
      <div className="pane min-h-0 flex flex-col">
        <div className="h-8 flex items-center text-[13px] text-mute">{d.period} · {d.ranked.length} segments with ≥ {d.threshold / 1000}K mailed</div>
        <div className="flex-1 min-h-0">
          <Table rows={d.ranked} cols={[
            { key: "i", label: "#", w: 28, render: (_, __, i) => <span className="text-faint">{i + 1}</span> },
            { key: "segment", label: "Segment", cls: "max-w-[230px] max-[1400px]:max-w-[160px] truncate", render: (v, r) => (
                <span title={`${v} · ${r.zone}`} className="inline-flex items-center gap-2 max-w-full">
                  <span className="w-2 h-2 rounded-full shrink-0" style={{ background: ZONE[r.zone] }} /><span className="truncate">{v}</span></span>) },
            { key: "pl_per_1k", label: "P/L per 1k", align: "right", render: rate },
            { key: "mailed", label: "Mailed", align: "right", render: (v) => short(v) },
          ]} />
        </div>
      </div>
      <div className="pane min-h-0 flex flex-col">
        <div className="h-8 flex items-center gap-2 text-[13px]">
          <select className={sel} value={B} onChange={(e) => setCmp((p) => ({ ...p, b: e.target.value }))}>
            {months.map((m) => <option key={m} value={m}>{monY(m)}</option>)}
          </select>
          <span className="text-mute">vs</span>
          <select className={sel} value={A} onChange={(e) => setCmp((p) => ({ ...p, a: e.target.value }))}>
            {months.map((m) => <option key={m} value={m}>{monY(m)}</option>)}
          </select>
          <span className="cmp-count ml-auto text-mute tnum whitespace-nowrap">ranked {c.ranked_counts[A] ?? 0} → {c.ranked_counts[B] ?? 0}</span>
        </div>
        <div className="flex-1 min-h-0">
          <Table rows={c.ranking} empty="No segment reaches the threshold in either month" cols={[
            { key: "segment", label: "Segment", cls: "max-w-[150px] max-[1400px]:max-w-[120px] truncate", render: (v) => <span title={v}>{v}</span> },
            { key: "pl_per_1k_b", label: monY(B), align: "right", render: (v, r) => (v == null ? <span className="text-faint">–</span>
                : <span className="whitespace-nowrap" title={`${num(r.mailed_b)} mailed`}><span className="text-faint">#{r.rank_b}</span> {rate(v)}</span>) },
            { key: "pl_per_1k_a", label: monY(A), align: "right", render: (v, r) => (v == null ? <span className="text-faint">–</span>
                : <span className="whitespace-nowrap" title={`${num(r.mailed_a)} mailed`}><span className="text-faint">#{r.rank_a}</span> {rate(v)}</span>) },
            { key: "rate_change", label: "Δ /1k", align: "right", render: (v) => (v == null ? <span className="text-faint">–</span> : rate(v)) },
          ]} />
        </div>
      </div>
    </div>
  );
}
