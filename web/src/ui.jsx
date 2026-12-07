import { useEffect, useRef, useState } from "react";

const PATHS = { down: "M6 9l6 6 6-6", up: "M18 15l-6-6-6 6", left: "M15 18l-6-6 6-6", right: "M9 18l6-6-6-6" };
export const Chevron = ({ dir = "down", size = 14, className = "", stroke = 1.6 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={stroke}
       strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
    <path d={PATHS[dir]} />
  </svg>
);

export function Chip({ active, children, className = "", ...p }) {
  return (
    <button type="button" {...p}
      className={`h-8 px-3.5 rounded-full text-[13px] whitespace-nowrap transition-colors border ${
        active ? "bg-ink text-white border-ink" : "bg-white text-ink/70 border-line hover:border-line2 hover:text-ink"} ${className}`}>
      {children}
    </button>
  );
}

/** "All" + options; selecting every option collapses back to All. */
export function ChipGroup({ options, value, onChange, onPeek, fmt = (x) => x }) {
  const next = (o) => {
    const v = value.includes(o) ? value.filter((x) => x !== o) : [...value, o];
    return v.length === options.length ? [] : v;
  };
  return (
    <div className="flex items-center gap-1.5">
      <Chip active={value.length === 0} onClick={() => onChange([])} onMouseEnter={() => onPeek?.([])}>All</Chip>
      {options.map((o) => (
        <Chip key={o} active={value.includes(o)} onClick={() => onChange(next(o))} onMouseEnter={() => onPeek?.(next(o))}>{fmt(o)}</Chip>
      ))}
    </div>
  );
}

export function Dropdown({ label, children, align = "left", width = 300, active = false }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return;
    const h = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false);
    const k = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", h);
    document.addEventListener("keydown", k);
    return () => { document.removeEventListener("mousedown", h); document.removeEventListener("keydown", k); };
  }, [open]);
  return (
    <div className="relative" ref={ref}>
      <button type="button" onClick={() => setOpen((o) => !o)}
        className={`h-8 pl-3.5 pr-2.5 rounded-full border text-[13px] flex items-center gap-1.5 whitespace-nowrap transition-colors ${
          active ? "bg-ink text-white border-ink" : open ? "bg-white border-ink" : "bg-white text-ink/80 border-line hover:border-line2"}`}>
        {label}
        <Chevron dir={open ? "up" : "down"} size={13} />
      </button>
      {open && (
        <div className={`absolute z-50 top-full mt-2 ${align === "right" ? "right-0" : "left-0"} bg-white rounded-2xl border border-line shadow-[0_18px_44px_rgba(16,16,20,.12)] p-4`}
             style={{ width }}>
          {typeof children === "function" ? children(() => setOpen(false)) : children}
        </div>
      )}
    </div>
  );
}

export function Spark({ data, width = 132, height = 26, color = "#257de0" }) {
  if (!data || data.length < 2) return <div style={{ height }} />;
  const pad = 3, lo = Math.min(...data), hi = Math.max(...data), rng = hi - lo || 1;
  const pts = data.map((v, i) => [pad + (i * (width - 2 * pad)) / (data.length - 1), height - pad - ((v - lo) / rng) * (height - 2 * pad)]);
  const [lx, ly] = pts[pts.length - 1];
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className="block mx-auto overflow-visible" aria-hidden="true">
      <polyline points={pts.map((p) => p.join(",")).join(" ")} fill="none" stroke={color} strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={lx} cy={ly} r="2.8" fill={color} stroke="#fff" strokeWidth="1.5" />
    </svg>
  );
}

/** cols: [{ key, label, align, render(value,row), cls, w }] */
export function Table({ cols, rows, empty = "No rows" }) {
  return (
    <div className="h-full overflow-auto scroll-thin">
      <table className="w-full text-[12.5px] tnum border-separate border-spacing-0">
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c.key} style={{ width: c.w }}
                className={`sticky top-0 z-10 bg-white py-2 px-2 font-normal text-mute border-b border-line whitespace-nowrap ${c.align === "right" ? "text-right" : "text-left"}`}>
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr><td colSpan={cols.length} className="py-8 text-center text-mute">{empty}</td></tr>
          ) : rows.map((r, i) => (
            <tr key={i} className="hover:bg-canvas">
              {cols.map((c) => (
                <td key={c.key} className={`py-1.5 px-2 border-b border-[#f1f1f3] ${c.align === "right" ? "text-right" : "text-left"} ${c.cls || ""}`}>
                  {c.render ? c.render(r[c.key], r, i) : r[c.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Tip({ active, payload, title, rows }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="bg-white border border-line rounded-xl shadow-[0_10px_28px_rgba(16,16,20,.10)] px-3 py-2 text-[12px] min-w-[170px]">
      <div className="font-medium mb-1 text-ink">{title(p)}</div>
      {rows(p).map(([k, v]) => (
        <div key={k} className="flex justify-between gap-6"><span className="text-mute">{k}</span><span className="tnum text-ink">{v}</span></div>
      ))}
    </div>
  );
}

export const Center = ({ children }) => <div className="h-screen flex items-center justify-center text-mute text-[14px]">{children}</div>;
