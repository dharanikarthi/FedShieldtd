import { useEffect, useMemo, useRef, useState } from "react";
import { geoContains, geoMercator, geoPath, type GeoPermissibleObjects } from "d3-geo";
import { zoom as d3zoom, zoomIdentity, type ZoomBehavior, type ZoomTransform } from "d3-zoom";
import { select } from "d3-selection";
import "d3-transition";
import { quadtree } from "d3-quadtree";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { cssColor, get, inr, pct, session } from "../api";
const FIH = session()?.dataset === "fih26";
const DSN = FIH ? "FIH26" : "NFPC";

import { Stat, axis, tooltipStyle } from "../components/ui";
import INDIA_GEO from "../india.json";

type Kind = "mule" | "flagged" | "legit";
type Pin = {
  id: string; kind: Kind; lat: number; lon: number; city: string; btype: string;
  n: number; amt: number; ch: string; score: number | null; flag: string | null; reason: string | null;
  first: string | null; last: string | null; spread: number | null;
};
type Cell = { glat: number; glon: number; mule: number; other: number };
type Data = {
  generated: string; source: string; flag_threshold: number; geo_coverage: number; counts: Record<string, number>;
  pins: Pin[]; grid: { size: number; cells: Cell[] };
  cities: { city: string; rate: number; mules_all: number; labelled: number }[];
  channels: { channel: string; n: number; amt: number }[]; months: { m: string; n: number }[];
};
type StateRow = { name: string; mule: number; flagged: number; legit: number; money: number; txns: number; share: number; avgScore: number };

const KIND: Record<Kind, { c: string; l: string }> = {
  mule: { c: "#d03b3b", l: "Confirmed mule" },
  flagged: { c: "#ec835a", l: "Flagged by model" },
  legit: { c: "#199e70", l: "Legitimate (sample)" },
};
const METRIC = {
  mule: { l: "Mule accounts", f: (r: StateRow) => r.mule, fmt: (v: number) => v.toLocaleString("en-IN") },
  money: { l: "Mule money moved", f: (r: StateRow) => r.money, fmt: (v: number) => inr(v) },
  txns: { l: "Mule transactions", f: (r: StateRow) => r.txns, fmt: (v: number) => v.toLocaleString("en-IN") },
  share: { l: "Mule share of mapped accounts", f: (r: StateRow) => r.share, fmt: (v: number) => pct(v) },
  flagged: { l: "New accounts flagged by model", f: (r: StateRow) => r.flagged, fmt: (v: number) => v.toLocaleString("en-IN") },
} as const;
type MetricKey = keyof typeof METRIC;
// sequential blue ramp (light->dark), its own steps per theme
const RAMP_LIGHT = ["#e8f1fd", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"];
const RAMP_DARK = ["#1e2633", "#0e3d7e", "#1757ac", "#2370cd", "#338ced", "#6aabf1", "#9dc8f7", "#cce3fd"];

const STATES: any[] = (INDIA_GEO as any).states.features;
const COUNTRY: any = (INDIA_GEO as any).country;

export default function FraudMap() {
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState<string>();
  const [show, setShow] = useState<Record<Kind, boolean>>({ mule: true, flagged: true, legit: false });
  const [metric, setMetric] = useState<MetricKey>("mule");
  const [state, setState] = useState<string>("");
  const [ch, setCh] = useState<string>("");
  const [sel, setSel] = useState<Pin | null>(null);
  const [hover, setHover] = useState<{ x: number; y: number; html: JSX.Element } | null>(null);
  const [size, setSize] = useState({ w: 800, h: 600 });
  const [t, setT] = useState<ZoomTransform>(zoomIdentity);           // settled transform (labels, hit-testing)
  const live = useRef<ZoomTransform>(zoomIdentity);                       // every frame, no React render
  const gMap = useRef<SVGGElement>(null);
  const gLab = useRef<SVGGElement>(null);
  const raf = useRef(0);
  const settle = useRef(0);
  const [dark, setDark] = useState(document.documentElement.dataset.theme === "dark");
  const wrap = useRef<HTMLDivElement>(null);
  const svg = useRef<SVGSVGElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const zb = useRef<ZoomBehavior<SVGSVGElement, unknown>>();

  useEffect(() => { get<Data>("/fraud-map").then(setD).catch((e) => setErr(e.message)); }, []);
  useEffect(() => {
    const mo = new MutationObserver(() => setDark(document.documentElement.dataset.theme === "dark"));
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => mo.disconnect();
  }, []);
  useEffect(() => {
    if (!wrap.current) return;
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }));
    ro.observe(wrap.current);
    return () => ro.disconnect();
  }, []);

  const proj = useMemo(() => geoMercator().fitExtent([[12, 12], [size.w - 12, size.h - 12]], COUNTRY), [size]);
  const path = useMemo(() => geoPath(proj), [proj]);
  const shapes = useMemo(() => STATES.map((f) => {
    const c = path.centroid(f), a = path.area(f);
    return { name: f.properties.name as string, f, dstr: path(f) ?? "", cx: c[0], cy: c[1], area: a, bounds: path.bounds(f) };
  }), [path]);

  // assign every pin and grid cell to a state once (point-in-polygon on the bundled boundaries)
  const assigned = useMemo(() => {
    if (!d) return null;
    const find = (lon: number, lat: number) => STATES.find((f) => geoContains(f as GeoPermissibleObjects, [lon, lat]))?.properties.name ?? "";
    const pinState = new Map<string, string>();
    // FIH26 sends each pin's / cell's state (from the branch record): skip the slow point-in-polygon test
    for (const p of d.pins) pinState.set(p.id, (p as any).state ?? find(p.lon, p.lat));
    const s = d.grid.size / 2;
    const cellState = d.grid.cells.map((c) => (c as any).state ?? find(c.glon + s, c.glat + s));
    return { pinState, cellState };
  }, [d]);

  const rows = useMemo<StateRow[]>(() => {
    if (!d || !assigned) return [];
    const m = new Map<string, StateRow & { scoreSum: number; scoreN: number }>();
    const row = (n: string) => m.get(n) ?? (m.set(n, { name: n, mule: 0, flagged: 0, legit: 0, money: 0, txns: 0, share: 0, avgScore: 0, scoreSum: 0, scoreN: 0 }), m.get(n)!);
    for (const f of STATES) row(f.properties.name);
    for (const p of d.pins) {
      const n = assigned.pinState.get(p.id); if (!n) continue;
      const r = row(n); r[p.kind]++;
      if (p.kind === "mule") { r.money += p.amt; if (p.score != null) { r.scoreSum += p.score; r.scoreN++; } }
    }
    d.grid.cells.forEach((c, i) => { const n = assigned.cellState[i]; if (n) row(n).txns += c.mule; });
    return [...m.values()].map((r) => ({ ...r, share: r.mule + r.legit ? r.mule / (r.mule + r.legit) : 0, avgScore: r.scoreN ? r.scoreSum / r.scoreN : 0 }));
  }, [d, assigned]);
  const byName = useMemo(() => new Map(rows.map((r) => [r.name, r])), [rows]);

  const M = METRIC[metric];
  const ramp = dark ? RAMP_DARK : RAMP_LIGHT;
  const maxV = Math.max(...rows.map(M.f), 1e-9);
  const fillOf = (n: string) => {
    const v = byName.get(n) ? M.f(byName.get(n)!) : 0;
    if (!v) return ramp[0];
    return ramp[Math.min(ramp.length - 1, 1 + Math.floor(Math.sqrt(v / maxV) * (ramp.length - 1)))];
  };

  const pins = useMemo(() => (d?.pins ?? []).filter((p) =>
    show[p.kind] && (!ch || p.ch === ch) && (!state || assigned?.pinState.get(p.id) === state)), [d, show, ch, state, assigned]);
  // many accounts share a location: draw ONE bubble per place and kind, sized by how many accounts are there.
  // Kinds at the same place sit side by side, so a mule never hides a legitimate account or vice versa.
  const projected = useMemo(() => {
    const g = new Map<string, { p: Pin; n: number }>();
    for (const p of pins) {
      const k = `${p.kind}|${p.lat.toFixed(1)},${p.lon.toFixed(1)}`;
      const o = g.get(k);
      if (!o) g.set(k, { p, n: 1 }); else { o.n++; if ((p.score ?? 0) > (o.p.score ?? 0)) o.p = p; }
    }
    const off: Record<Kind, number> = { mule: 0, flagged: 1, legit: -1 };
    return [...g.values()].map(({ p, n }) => { const [x, y] = proj([p.lon, p.lat])!; return { p, n, x, y, dx: off[p.kind] * 5, dy: 0 }; });
  }, [pins, proj]);
  const qt = useMemo(() => quadtree(projected, (o) => o.x, (o) => o.y), [projected]);

  // zoom: d3-zoom drives one transform; SVG gets it as a group transform, pins are redrawn on canvas
  useEffect(() => {
    if (!svg.current) return;
    const z = d3zoom<SVGSVGElement, unknown>().scaleExtent([1, 24])
      .translateExtent([[-40, -40], [size.w + 40, size.h + 40]])
      .wheelDelta((e: WheelEvent) => -e.deltaY * (e.deltaMode === 1 ? 0.05 : e.deltaMode ? 1 : 0.0022))
      .on("zoom", (e) => {
        const tr: ZoomTransform = e.transform;
        live.current = tr;
        gMap.current?.setAttribute("transform", tr.toString());
        if (gLab.current) { gLab.current.setAttribute("transform", tr.toString()); gLab.current.setAttribute("font-size", String(11 / tr.k)); gLab.current.setAttribute("stroke-width", String(3 / tr.k)); }
        cancelAnimationFrame(raf.current);
        raf.current = requestAnimationFrame(() => drawRef.current());
        window.clearTimeout(settle.current);
        settle.current = window.setTimeout(() => setT(tr), 120);
      });
    select(svg.current).call(z).on("dblclick.zoom", null);
    zb.current = z;
    const el = svg.current;
    return () => { select(el).on(".zoom", null); };
  }, [size]);

  const drawRef = useRef<() => void>(() => {});
  drawRef.current = () => {
    const cv = canvas.current; if (!cv) return;
    const t = live.current;
    const dpr = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(size.w * dpr)) { cv.width = Math.round(size.w * dpr); cv.height = Math.round(size.h * dpr); }
    const g = cv.getContext("2d")!;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, size.w, size.h);
    const ring = cssColor("var(--c-surface)");
    const r0 = Math.min(7, 2.6 + Math.log2(t.k) * 0.9);
    for (const k of ["legit", "flagged", "mule"] as Kind[]) {
      g.fillStyle = KIND[k].c; g.strokeStyle = ring; g.lineWidth = 1;
      g.globalAlpha = k === "legit" ? 0.55 : 0.85;
      const r = k === "legit" ? r0 * 0.75 : r0;
      for (const o of projected) {
        if (o.p.kind !== k) continue;
        const x = t.applyX(o.x) + o.dx * Math.min(2, t.k), y = t.applyY(o.y) + o.dy;
        if (x < -10 || y < -10 || x > size.w + 10 || y > size.h + 10) continue;
        g.beginPath(); g.arc(x, y, Math.min(r * (0.75 + 0.45 * Math.sqrt(o.n)), 18), 0, 6.2832); g.fill(); g.stroke();
      }
    }
    if (sel) {
      const [x0, y0] = proj([sel.lon, sel.lat])!;
      g.globalAlpha = 1; g.lineWidth = 2; g.strokeStyle = cssColor("var(--c-ink)");
      g.beginPath(); g.arc(t.applyX(x0), t.applyY(y0), r0 + 4, 0, 6.2832); g.stroke();
    }
  };
  useEffect(() => drawRef.current(), [projected, size, sel, dark, proj]);

  function zoomTo(name: string) {
    const s = shapes.find((x) => x.name === name);
    const z = zb.current; if (!z || !svg.current) return;
    let tr = zoomIdentity;
    if (s && name) {
      const [[x0, y0], [x1, y1]] = s.bounds;
      const k = Math.min(20, 0.85 / Math.max((x1 - x0) / size.w, (y1 - y0) / size.h));
      tr = zoomIdentity.translate(size.w / 2, size.h / 2).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2);
    }
    select(svg.current).transition().duration(750).call(z.transform, tr);
  }
  function pickState(name: string) {
    const next = name === state ? "" : name;
    setState(next); setSel(null); zoomTo(next);
  }
  function nearPin(e: React.MouseEvent) {
    const r = wrap.current!.getBoundingClientRect();
    const lt = live.current;
    const [mx, my] = lt.invert([e.clientX - r.left, e.clientY - r.top]);
    return qt.find(mx, my, 8 / lt.k);
  }
  function onMove(e: React.MouseEvent) {
    const r = wrap.current!.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const o = nearPin(e);
    if (o) { setHover({ x, y, html: <>{o.n > 1 ? <><b>{o.n} accounts</b> · {KIND[o.p.kind].l}<br />around {o.p.city} · click for the riskiest one</> : <><b>{o.p.id}</b> · {KIND[o.p.kind].l}<br />{o.p.city} branch · {inr(o.p.amt)} moved</>}</> }); return; }
    const name = (e.target as Element).getAttribute?.("data-state");
    if (name && byName.get(name)) {
      const s = byName.get(name)!;
      setHover({ x, y, html: <><b>{name}</b><br />{M.l}: {M.fmt(M.f(s))}<br />{s.mule} mules · {s.flagged} new model flags · {inr(s.money)}</> });
    } else setHover(null);
  }
  function onClick(e: React.MouseEvent) {
    const o = nearPin(e);
    if (o) { setSel(o.p); return; }
    const name = (e.target as Element).getAttribute?.("data-state");
    if (name) pickState(name);
  }

  if (err) return <div className="card p-6 text-sm">Fraud map data is not built yet ({err}). Run <code>python scripts/build_fraud_map.py</code>.</div>;

  const ranked = [...rows].sort((a, b) => M.f(b) - M.f(a));
  const focus = state ? byName.get(state) : null;
  const scoped = (d?.pins ?? []).filter((p) => p.kind === "mule" && (!state || assigned?.pinState.get(p.id) === state));
  const chMix = Object.entries(scoped.reduce<Record<string, number>>((a, p) => ((a[p.ch] = (a[p.ch] ?? 0) + 1), a), {}))
    .map(([channel, n]) => ({ channel, n })).sort((a, b) => b.n - a.n).slice(0, 8);
  const months = Object.entries(scoped.reduce<Record<string, number>>((a, p) => { if (p.flag) a[p.flag.slice(0, 7)] = (a[p.flag.slice(0, 7)] ?? 0) + 1; return a; }, {}))
    .map(([m, n]) => ({ m, n })).sort((a, b) => a.m.localeCompare(b.m));
  const cities = Object.entries(scoped.reduce<Record<string, number>>((a, p) => ((a[p.city] = (a[p.city] ?? 0) + 1), a), {}))
    .sort((a, b) => b[1] - a[1]).slice(0, 5);
  const ink = "var(--c-ink)", halo = "var(--c-page)";

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1fr_400px] gap-4 h-full min-h-0">
      <div className="card p-0 overflow-hidden flex flex-col min-h-[520px]">
        <div className="flex flex-wrap items-center gap-2 px-3 py-2 border-b border-line text-xs">
          <span className="rounded-md bg-brand/10 text-brand px-2 py-1 font-medium" title={FIH ? "FIH26 accounts at their home branch location" : "AMLworld and BAF have no geography, so only NFPC is mapped"}>{FIH ? "FIH26 network" : "NFPC only"}</span>
          {(Object.keys(KIND) as Kind[]).map((k) => (
            <button key={k} onClick={() => setShow({ ...show, [k]: !show[k] })} aria-pressed={show[k]}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 ${show[k] ? "border-line bg-raised" : "border-transparent text-ink-muted"}`}>
              <span className="w-2.5 h-2.5 rounded-full" style={{ background: KIND[k].c, opacity: show[k] ? 1 : 0.3 }} />
              {KIND[k].l} <span className="text-ink-muted">{d?.counts[k]?.toLocaleString("en-IN") ?? ""}</span>
            </button>))}
          <label className="ml-auto inline-flex items-center gap-1.5">Shade states by
            <select value={metric} onChange={(e) => setMetric(e.target.value as MetricKey)} className="rounded-md border border-line bg-surface px-2 py-1">
              {(Object.keys(METRIC) as MetricKey[]).map((k) => <option key={k} value={k}>{METRIC[k].l}</option>)}
            </select></label>
          <select value={ch} onChange={(e) => setCh(e.target.value)} className="rounded-md border border-line bg-surface px-2 py-1" aria-label="Channel">
            <option value="">All channels</option>
            {d?.channels.map((c) => <option key={c.channel} value={c.channel}>{c.channel}</option>)}
          </select>
        </div>

        <div ref={wrap} className="relative flex-1 min-h-0 select-none" style={{ background: "var(--c-page)" }}
          onMouseMove={onMove} onMouseLeave={() => setHover(null)} onClick={onClick}>
          <svg ref={svg} width={size.w} height={size.h} className="absolute inset-0 cursor-grab active:cursor-grabbing">
            <g ref={gMap} transform={live.current.toString()}>
              {shapes.map((s) => (
                <path key={s.name} d={s.dstr} data-state={s.name} fill={fillOf(s.name)}
                  stroke={state === s.name ? ink : "var(--c-surface)"} strokeWidth={state === s.name ? 2.2 : 0.9} vectorEffect="non-scaling-stroke"
                  opacity={state && state !== s.name ? 0.45 : 1} style={{ transition: "fill .3s, opacity .3s" }} />))}
              <path d={path(COUNTRY) ?? ""} fill="none" stroke="var(--c-ink-2)" strokeWidth={1.3} vectorEffect="non-scaling-stroke" pointerEvents="none" />
            </g>
            <g ref={gLab} transform={live.current.toString()} pointerEvents="none" fontSize={11 / live.current.k} strokeWidth={3 / live.current.k}
              fontWeight={500} textAnchor="middle" stroke={halo} fill={ink} paintOrder="stroke" strokeLinejoin="round">
              {shapes.filter((s) => s.area * t.k * t.k > s.name.length * 45 || s.name === state).map((s) => (
                <text key={s.name} x={s.cx} y={s.cy} dy="0.35em">{s.name}</text>))}
            </g>
          </svg>
          <canvas ref={canvas} className="absolute inset-0 pointer-events-none" style={{ width: size.w, height: size.h }} />

          {!d && <div className="absolute inset-0 grid place-items-center text-ink-muted text-sm">Loading…</div>}
          {hover && (
            <div className="absolute z-20 pointer-events-none card px-2.5 py-1.5 text-xs shadow-lg max-w-[260px]"
              style={{ left: Math.min(hover.x + 14, size.w - 270), top: hover.y + 14 }}>{hover.html}</div>)}

          <div className="absolute right-3 top-3 flex flex-col gap-1">
            {([["+", 1.6], ["−", 1 / 1.6]] as const).map(([l, f]) => (
              <button key={l} className="card w-8 h-8 text-base leading-none" aria-label={l === "+" ? "Zoom in" : "Zoom out"}
                onClick={(e) => { e.stopPropagation(); if (svg.current && zb.current) select(svg.current).transition().duration(350).call(zb.current.scaleBy, f); }}>{l}</button>))}
            <button className="card w-8 h-8 text-xs" aria-label="Reset view" onClick={(e) => { e.stopPropagation(); setState(""); setSel(null); zoomTo(""); }}>⌂</button>
          </div>

          <div className="absolute left-3 top-3 card px-3 py-2 text-xs pointer-events-none">
            <div className="text-ink-2 mb-1">{M.l}</div>
            <div className="flex">{ramp.map((c) => <span key={c} className="w-5 h-2.5" style={{ background: c }} />)}</div>
            <div className="flex justify-between text-ink-muted mt-0.5"><span>0</span><span>{M.fmt(maxV)}</span></div>
          </div>

          {sel && (
            <div className="absolute left-3 bottom-3 z-10 card p-3 w-72 text-xs shadow-lg" onClick={(e) => e.stopPropagation()}>
              <div className="flex items-center"><b className="text-sm">{sel.id}</b>
                <button className="ml-auto text-ink-muted" onClick={() => setSel(null)} aria-label="Close">✕</button></div>
              <div className="mt-1 inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full" style={{ background: KIND[sel.kind].c }} />{KIND[sel.kind].l}</div>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1 mt-2">
                <dt className="text-ink-muted">State (GPS)</dt><dd>{assigned?.pinState.get(sel.id) || "—"}</dd>
                <dt className="text-ink-muted">Branch city</dt><dd>{sel.city} ({sel.btype})</dd>
                <dt className="text-ink-muted">Model score</dt><dd>{sel.score == null ? "—" : pct(sel.score)}</dd>
                <dt className="text-ink-muted">Geotagged txns</dt><dd>{sel.n.toLocaleString("en-IN")}</dd>
                <dt className="text-ink-muted">Amount moved</dt><dd>{inr(sel.amt)}</dd>
                <dt className="text-ink-muted">Main channel</dt><dd>{sel.ch}</dd>
                <dt className="text-ink-muted">Active</dt><dd>{sel.first} → {sel.last}</dd>
                {sel.flag && <><dt className="text-ink-muted">Flagged on</dt><dd>{sel.flag}</dd></>}
                {sel.reason && <><dt className="text-ink-muted">Alert reason</dt><dd>{sel.reason}</dd></>}
              </dl>
            </div>)}
        </div>
        <div className="px-3 py-1.5 border-t border-line text-[11px] text-ink-muted">
          Scroll or pinch to zoom, drag to pan, click a state to focus it, bubble size = number of accounts at that place; click one for its riskiest account. Boundaries: Natural Earth (India view).
        </div>
      </div>

      <div className="space-y-3 overflow-y-auto min-h-0 pr-1">
        {focus ? (
          <section className="card p-4">
            <div className="flex items-center"><h3 className="text-base font-semibold">{focus.name}</h3>
              <button className="ml-auto text-xs text-brand" onClick={() => pickState("")}>All India</button></div>
            <div className="grid grid-cols-2 gap-2 mt-3 text-xs">
              {[["Mule accounts", focus.mule.toLocaleString("en-IN")], ["Mule money", inr(focus.money)],
                ["Mule transactions", focus.txns.toLocaleString("en-IN")], ["New model flags", focus.flagged.toLocaleString("en-IN")],
                ["Mule share (mapped)", pct(focus.share)], ["Avg score of mules", pct(focus.avgScore)],
                ["Rank: " + M.l.toLowerCase(), `${ranked.findIndex((r) => r.name === focus.name) + 1} of ${ranked.length}`]].map(([l, v]) => (
                <div key={l} className="rounded-md bg-raised px-2.5 py-2"><div className="text-ink-muted">{l}</div><div className="text-sm font-semibold mt-0.5">{v}</div></div>))}
            </div>
            {cities.length > 0 && <div className="mt-3 text-xs"><div className="text-ink-muted mb-1">Home branches of these mules</div>
              {cities.map(([c, n]) => <div key={c} className="flex"><span>{c}</span><span className="ml-auto tabular-nums">{n}</span></div>)}</div>}
          </section>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            <Stat label="Mule accounts mapped" value={d?.counts.mule ?? 0} sub={`${rows.filter((r) => r.mule).length} states / UTs`} />
            <Stat label="Mule money moved" value={inr(rows.reduce((s, r) => s + r.money, 0))} sub="geotagged transactions" />
            <Stat label="New model flags" value={d?.counts.flagged ?? 0} sub={`unlabelled, score ≥ ${d ? pct(d.flag_threshold) : "…"}`} />
            <Stat label={FIH ? "Located" : "GPS coverage"} value={d ? pct(d.geo_coverage, 0) : "…"} sub={FIH ? "of accounts (home branch)" : "of NFPC transactions"} />
          </div>
        )}

        <section className="card p-4">
          <h3 className="text-sm font-semibold">States ranked by {M.l.toLowerCase()}</h3>
          <p className="text-xs text-ink-muted mt-0.5 mb-2">Click a row to zoom to the state.</p>
          <div className="space-y-0.5 max-h-72 overflow-y-auto pr-1">
            {ranked.filter((r) => M.f(r) > 0).map((r, i) => (
              <button key={r.name} onClick={() => pickState(r.name)}
                className={`w-full grid grid-cols-[18px_120px_1fr_auto] items-center gap-2 text-xs rounded px-1 py-1 ${state === r.name ? "bg-raised font-medium" : "hover:bg-raised"}`}>
                <span className="text-ink-muted tabular-nums text-right">{i + 1}</span>
                <span className="text-left truncate">{r.name}</span>
                <span className="h-1.5 rounded-full bg-raised"><span className="block h-1.5 rounded-full" style={{ width: `${(M.f(r) / maxV) * 100}%`, background: ramp[5] }} /></span>
                <span className="tabular-nums text-right min-w-[64px]">{M.fmt(M.f(r))}</span>
              </button>))}
          </div>
        </section>

        <section className="card p-4">
          <h3 className="text-sm font-semibold">Main channel of mule accounts{state && ` · ${state}`}</h3>
          <p className="text-xs text-ink-muted mt-0.5">Click a bar to show only those pins.</p>
          <div className="h-44 mt-2">
            <ResponsiveContainer>
              <BarChart data={chMix} layout="vertical" margin={{ left: 0, right: 12 }}>
                <XAxis type="number" {...axis} hide />
                <YAxis type="category" dataKey="channel" {...axis} width={40} />
                <Tooltip {...tooltipStyle} formatter={(v: number) => [v.toLocaleString("en-IN"), "Mule accounts"]} />
                <Bar dataKey="n" fill={KIND.mule.c} radius={[0, 4, 4, 0]} cursor="pointer" onClick={(x: any) => setCh(ch === x.channel ? "" : x.channel)} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="card p-4">
          <h3 className="text-sm font-semibold">Mules flagged per month{state && ` · ${state}`}</h3>
          <div className="h-40 mt-2">
            <ResponsiveContainer>
              <BarChart data={months} margin={{ left: -20, right: 8 }}>
                <XAxis dataKey="m" {...axis} interval="preserveStartEnd" />
                <YAxis {...axis} allowDecimals={false} />
                <Tooltip {...tooltipStyle} formatter={(v: number) => [v, "Mules flagged"]} />
                <Bar dataKey="n" fill={KIND.mule.c} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <p className="text-xs text-ink-muted px-1">
          {d?.source}. {FIH ? "A pin is the account's home branch (small jitter so pins don't stack); its state comes from that position." : "A pin is the median GPS position of an account's geotagged transactions; its state comes from that position."}
          "Mule share" compares mules with a random sample of 4,000 legitimate accounts, so compare it across states
          rather than reading it as a true fraud rate. {DSN} is synthetic competition data. Built {d?.generated}.
        </p>
      </div>
    </div>
  );
}
