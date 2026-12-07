import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "./lib.jsx";
import { Center } from "./ui.jsx";
import Filters from "./Filters.jsx";
import Assistant from "./Assistant.jsx";
import { Actions, Carousel, DecisionMap, Kpis, Overview, Ranked } from "./Dashboard.jsx";

export default function App() {
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState(null);
  const [f, setF] = useState({ months: [], list_source: [], brand: [], category: [] });
  const [th, setTh] = useState(10000);
  const [cmp, setCmp] = useState({ a: null, b: null });
  const [d, setD] = useState(null);
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([]);
  const [ask, setAsk] = useState(null);
  const onAsk = (q) => setAsk({ q, id: Date.now() });

  const loadMeta = useCallback(() => api.meta().then(setMeta).catch((e) => setError(e.message)), []);
  useEffect(() => { loadMeta(); }, [loadMeta]);

  // client cache of dashboard responses (promise per request body) + hover prefetch
  const cache = useRef(new Map());
  const fetchDash = useCallback((body) => {
    const k = `${meta?.version}|${JSON.stringify(body)}`;
    let p = cache.current.get(k);
    if (!p) {
      p = api.dashboard(body).catch((e) => { cache.current.delete(k); throw e; });
      cache.current.set(k, p);
      if (cache.current.size > 200) cache.current.delete(cache.current.keys().next().value);
    }
    return p;
  }, [meta?.version]);
  const prefetch = useCallback((nf) => { if (meta) fetchDash({ filters: nf, threshold: th, month_a: cmp.a, month_b: cmp.b }).catch(() => {}); },
    [fetchDash, meta, th, cmp]);

  useEffect(() => {
    if (!meta) return undefined;
    let live = true;
    setLoading(true);
    fetchDash({ filters: f, threshold: th, month_a: cmp.a, month_b: cmp.b })
      .then((x) => { if (live) { setD(x); setError(null); } })
      .catch((e) => live && setError(e.message))
      .finally(() => live && setLoading(false));
    return () => { live = false; };
  }, [meta, f, th, cmp, fetchDash]);

  const onReloaded = (r) => {
    setMeta(r.meta);
    setMessages((m) => [...m, { role: "note", content: `Data refreshed → version ${r.diff.new_version}. ${r.diff.headline}. Ask “What changed”.` }]);
  };
  const note = (content) => setMessages((m) => [...m, { role: "note", content }]);

  const slides = useMemo(() => (d ? [
    { title: "Overview", render: () => <Overview d={d} /> },
    { title: "Decision map", render: () => <DecisionMap points={d.points} th={d.threshold} bench={d.benchmark} /> },
    { title: "Ranked segments", render: () => <Ranked d={d} months={meta.months} setCmp={setCmp} /> },
  ] : []), [d, meta]);

  if (!d) return <Center>{error ? `Could not load data: ${error}` : "Loading…"}</Center>;

  return (
    <div className="h-screen flex flex-col overflow-hidden">
      <div className="dim-overlay" />
      <header className="shrink-0 px-6 pt-4 pb-3 space-y-3">
        <h1 className="text-center text-[28px] leading-none font-medium tracking-[-0.025em]">AI Marketing Decision Maker</h1>
        <Filters meta={meta} f={f} setF={setF} th={th} setTh={setTh} onReloaded={onReloaded} onError={note} prefetch={prefetch} />
        {d.notes?.length > 0 && <div className="text-[12px] text-mute text-center -mb-1">{d.notes.join(" · ")}</div>}
      </header>
      <main className="flex-1 min-h-0 px-6 pb-5 grid grid-cols-[minmax(0,1fr)_clamp(360px,29vw,480px)] gap-6">
        <section className={`min-h-0 flex flex-col gap-3 transition-opacity duration-200 ${loading ? "opacity-70" : ""}`}>
          <Kpis kpis={d.kpis} onAsk={onAsk} />
          <Actions actions={d.actions} th={d.threshold} onAsk={onAsk} />
          <Carousel slides={slides} />
        </section>
        <Assistant report={d.report} period={d.period} messages={messages} setMessages={setMessages} filters={f} onData={loadMeta} ask={ask} />
      </main>
    </div>
  );
}
