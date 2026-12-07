import { useRef, useState } from "react";
import { Chip, ChipGroup, Dropdown } from "./ui.jsx";
import { api, mon, num } from "./lib.jsx";

const label = (v, all) => (v.length === 0 ? all : v.length === 1 ? v[0] : `${v[0]} +${v.length - 1}`);
const STATUS = { PASS: "#0aac23", INFO: "#9a9ea6", WARN: "#f2a600", FAIL: "#dc3c3d" };

function PickList({ options, value, onChange }) {
  const toggle = (o) => onChange(value.includes(o) ? value.filter((x) => x !== o) : [...value, o]);
  return (
    <div>
      <div className="flex flex-wrap gap-1.5">
        {options.map((o) => <Chip key={o} active={value.includes(o)} onClick={() => toggle(o)}>{o}</Chip>)}
      </div>
      {value.length > 0 && (
        <button className="mt-3 text-[12px] text-mute hover:text-ink" onClick={() => onChange([])}>Clear</button>
      )}
    </div>
  );
}

function DataMenu({ meta, onReloaded, onError }) {
  const [folder, setFolder] = useState(meta.folders.find((x) => x !== meta.folder) || meta.folder);
  const [busy, setBusy] = useState(false);
  const file = useRef(null);
  const run = async (fn) => {
    setBusy(true);
    try { onReloaded(await fn()); } catch (e) { onError(e.message); } finally { setBusy(false); }
  };
  return (
    <Dropdown label="Data" width={460} align="right">
      <div className="space-y-5">
        <div className="flex items-start justify-between">
          <div>
            <div className="eyebrow">Loaded</div>
            <div className="text-[14px] mt-1">Version <span className="font-medium">{meta.version}</span> · {num(meta.rows)} rows · {meta.folder}</div>
          </div>
          <div className="text-[12px] text-faint mt-0.5">{meta.loaded_at}</div>
        </div>
        <div>
          <div className="eyebrow mb-2">Refresh</div>
          <div className="flex gap-2">
            <select value={folder} onChange={(e) => setFolder(e.target.value)}
                    className="flex-1 h-9 rounded-xl border border-line px-3 text-[13px] bg-white outline-none focus:border-line2">
              {meta.folders.map((x) => <option key={x}>{x}</option>)}
            </select>
            <button disabled={busy} onClick={() => run(() => api.reload(folder))}
                    className="h-9 px-4 rounded-xl bg-ink text-white text-[13px] disabled:opacity-40">{busy ? "Loading…" : "Reload"}</button>
          </div>
          <input ref={file} type="file" accept=".xlsx" multiple className="hidden"
                 onChange={(e) => { if (e.target.files.length) run(() => api.upload(e.target.files)); e.target.value = ""; }} />
          <button disabled={busy} onClick={() => file.current.click()}
                  className="mt-2 w-full h-9 rounded-xl border border-dashed border-line2 text-[13px] text-mute hover:text-ink hover:border-ink disabled:opacity-40">
            Upload replacement workbook(s)
          </button>
        </div>
        {meta.diff && (
          <div>
            <div className="eyebrow mb-1.5">What changed</div>
            <div className="text-[13px] leading-snug">{meta.diff.headline}</div>
          </div>
        )}
        <div>
          <div className="eyebrow mb-2">Data checks</div>
          <div className="max-h-60 overflow-auto scroll-thin space-y-2 pr-1">
            {meta.checks.map((c) => (
              <div key={c.check} className="flex gap-2.5 text-[12.5px]">
                <span className="mt-1.5 w-2 h-2 rounded-full shrink-0" style={{ background: STATUS[c.status] || STATUS.INFO }} />
                <div><div>{c.check}</div><div className="text-mute leading-snug">{c.detail}</div></div>
              </div>
            ))}
          </div>
        </div>
        <details className="group">
          <summary className="eyebrow cursor-pointer list-none flex items-center gap-1.5 hover:text-ink">Metric definitions</summary>
          <div className="max-h-52 overflow-auto scroll-thin space-y-2 mt-2 pr-1">
            {(meta.definitions || []).map((x) => (
              <div key={x.metric} className="text-[12.5px]"><div>{x.metric}</div><div className="text-mute leading-snug">{x.definition}</div></div>
            ))}
          </div>
        </details>
      </div>
    </Dropdown>
  );
}

export default function Filters({ meta, f, setF, th, setTh, onReloaded, onError, prefetch }) {
  const set = (k) => (v) => setF((p) => ({ ...p, [k]: v }));
  const peek = (k) => (v) => prefetch?.({ ...f, [k]: v });
  return (
    <div className="card relative z-30 flex items-center gap-3 px-3 py-2">
      <ChipGroup options={meta.months} value={f.months} onChange={set("months")} onPeek={peek("months")} fmt={mon} />
      <span className="w-px h-5 bg-line shrink-0" />
      <ChipGroup options={meta.list_sources} value={f.list_source} onChange={set("list_source")} onPeek={peek("list_source")} />
      <div className="ml-auto flex items-center gap-1.5">
        <Dropdown label={label(f.brand, "All brands")} active={f.brand.length > 0} width={320}>
          <PickList options={meta.brands} value={f.brand} onChange={set("brand")} />
        </Dropdown>
        <Dropdown label={label(f.category, "All categories")} active={f.category.length > 0} width={440} align="right">
          <PickList options={meta.categories} value={f.category} onChange={set("category")} />
        </Dropdown>
        <Dropdown label={`≥ ${th / 1000}K mailed`} width={250} align="right">
          {(close) => (
            <div className="flex gap-1.5">
              {[5000, 10000, 20000, 50000].map((v) => (
                <Chip key={v} active={th === v} onClick={() => { setTh(v); close(); }}>{v / 1000}K</Chip>
              ))}
            </div>
          )}
        </Dropdown>
        <DataMenu meta={meta} onReloaded={onReloaded} onError={onError} />
      </div>
    </div>
  );
}
