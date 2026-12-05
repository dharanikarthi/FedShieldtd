import { useEffect, useMemo, useState } from "react";
import { BANK_COLOR, bn, get, session } from "../api";
import { Tabs } from "../components/layout";
import { GrowBar } from "../components/motion";

type F = any;
const DS: Record<string, string> = { overview: "All datasets", nfpc: "NFPC", aml: "AMLworld", baf: "BAF", fih26: "FIH26" };
const POS: Record<string, string> = { nfpc: "mules", aml: "launderers", baf: "fraud", fih26: "mules" };
const FAM_COLOR: Record<string, string> = {
  volume: "#3987e5", velocity: "#d03b3b", counterparty: "#8b5cf6", flow: "#d95926", channel: "#199e70", timing: "#e0a10b",
  amount: "#0ea5a4", balance: "#64748b", device: "#a855f7", kyc: "#475569", network: "#1e40af", lifecycle: "#b45309",
  digital: "#a855f7", history: "#b45309", profile: "#475569", sessions: "#a855f7", payee: "#8b5cf6",
};
const fmt = (v: any) => v == null ? "—" : Math.abs(v) >= 1e5 ? Intl.NumberFormat("en-IN", { notation: "compact" }).format(v) : Math.abs(v) >= 100 ? Math.round(v).toLocaleString("en-IN") : (+v).toFixed(Math.abs(v) < 1 ? 3 : 2);

export default function FeatureStore() {
  const [ds, setDs] = useState(session()?.dataset === "fih26" ? "fih26" : "nfpc");
  const [d, setD] = useState<any>(null);
  const [dsList, setDsList] = useState<string[]>(["nfpc", "aml", "baf", "fih26"]);
  const [fam, setFam] = useState<string>("all");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<"importance" | "separation" | "name">("importance");
  const [sel, setSel] = useState<string>();
  const [tab, setTab] = useState("feature");
  useEffect(() => {
    setD(null);
    if (ds === "overview") { get("/fstore/overview").then((x) => { setD(x); setDsList(x.datasets.map((k: any) => k.key)); }).catch(() => setD({ error: true })); return; }
    get(`/fstore?dataset=${ds}`).then((x) => { setD(x); setDsList(x.datasets); setFam("all"); setSel(undefined); }).catch(() => setD({ error: true }));
  }, [ds]);
  const feats: F[] = ds === "overview" || !Array.isArray(d?.features) ? [] : d.features;
  const fams = useMemo(() => {
    const m: Record<string, number> = {};
    feats.forEach((f) => (m[f.family] = (m[f.family] ?? 0) + 1));
    return Object.entries(m).sort((a, b) => b[1] - a[1]);
  }, [feats]);
  const list = feats
    .filter((f) => (fam === "all" || f.family === fam) && (!q || (f.name + f.title + f.meaning + (f.about ?? "")).toLowerCase().includes(q.toLowerCase())))
    .sort((a, b) => sort === "name" ? a.name.localeCompare(b.name)
      : sort === "importance" ? (b.importance ?? -1) - (a.importance ?? -1) || (b.stats?.separation ?? 0) - (a.stats?.separation ?? 0)
      : (b.stats?.separation ?? 0) - (a.stats?.separation ?? 0));
  const cur = feats.find((f) => f.name === sel) ?? list[0];
  if (d?.error) return <div className="card p-6 text-sm text-ink-2">Feature store not built yet: run <code>python -m fedshield.fstore.build</code>.</div>;
  const defined = feats.filter((f) => f.defined).length;
  const par = feats.filter((f) => f.production_parity != null);
  const parOk = par.filter((f) => f.production_parity >= 0.99).length;

  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
      {/* header strip */}
      <div className="card px-4 py-2.5 flex flex-wrap items-center gap-x-4 gap-y-2">
        <div className="inline-flex shrink-0 rounded-lg border border-line overflow-hidden" role="tablist" aria-label="Dataset">
          {["overview", ...dsList].map((k: string) => (
            <button key={k} onClick={() => setDs(k)} className={`px-3 py-1.5 text-sm ${ds === k ? "bg-brand text-white" : "hover:bg-raised"}`}>{DS[k] ?? k}</button>
          ))}
        </div>
        {ds === "overview" ? <span className="text-xs text-ink-2">Every dataset in the store, side by side: what one row is, how many features, which families, and where it is used.</span> : <>
        <Chip n={feats.length} l={`features · one row per ${d?.unit ?? "…"}`} />
        <Chip n={defined} l="compiled from store definitions" />
        {par.length > 0 && <Chip n={`${parOk}/${par.length}`} l="match production exactly" good />}
        {d?.version && <span className="text-[11px] font-mono text-ink-muted">definitions v{d.version}</span>}</>}
        {ds !== "overview" && <div className="ml-auto flex shrink-0 items-center gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search features…" className="sel w-40" aria-label="Search features" />
          <select className="sel" value={sort} onChange={(e) => setSort(e.target.value as any)} aria-label="Sort">
            <option value="importance">By importance</option><option value="separation">By separation</option><option value="name">By name</option>
          </select>
        </div>}
      </div>

      {ds === "overview" ? <Overview d={d} open={(k) => setDs(k)} /> :
      <div className="flex-1 min-h-0 grid grid-cols-[210px_minmax(260px,330px)_1fr] gap-3">
        {/* families */}
        <div className="card p-2 overflow-y-auto min-h-0">
          <button onClick={() => setFam("all")} className={`w-full text-left px-2.5 py-2 rounded-md text-sm ${fam === "all" ? "bg-brand/10 text-brand font-medium" : "hover:bg-raised"}`}>
            All families <span className="float-right text-ink-muted">{feats.length}</span></button>
          {fams.map(([k, n]) => (
            <button key={k} onClick={() => setFam(k)} title={d?.families?.[k]?.about}
              className={`w-full text-left px-2.5 py-2 rounded-md text-sm mt-0.5 ${fam === k ? "bg-raised font-medium" : "hover:bg-raised/60"}`}>
              <span className="inline-block w-2 h-2 rounded-full mr-2" style={{ background: FAM_COLOR[k] ?? "#999" }} />
              {d?.families?.[k]?.title ?? k}<span className="float-right text-ink-muted">{n}</span>
              <div className="mt-1 h-1 rounded-full bg-raised overflow-hidden"><div className="h-full rounded-full" style={{ width: `${(n / feats.length) * 100}%`, background: FAM_COLOR[k] ?? "#999", transition: "width .6s" }} /></div>
            </button>
          ))}
          {fam !== "all" && <p className="text-[11px] text-ink-muted px-2.5 mt-3 leading-snug">{d?.families?.[fam]?.about}</p>}
        </div>

        {/* list */}
        <div className="card flex flex-col min-h-0 overflow-hidden">
          <div className="px-3 py-2 border-b border-line text-[11px] text-ink-muted flex">
            <span>{list.length} shown</span><span className="ml-auto">{sort === "separation" ? "separates mules" : "importance"}</span>
          </div>
          <ul className="flex-1 overflow-y-auto min-h-0">
            {!d && <li className="p-6 text-sm text-ink-muted text-center">Loading…</li>}
            {list.map((f) => {
              const v = sort === "separation" ? f.stats?.separation ?? 0 : f.importance ?? f.stats?.separation ?? 0;
              const max = sort === "separation" ? 1 : Math.max(...list.map((x) => x.importance ?? 0), 0.001);
              return (
                <li key={f.name}>
                  <button onClick={() => { setSel(f.name); setTab("feature"); }}
                    className={`w-full text-left px-3 py-2 border-b border-line border-l-2 ${cur?.name === f.name ? "bg-raised border-l-brand" : "border-l-transparent hover:bg-raised/60"}`}>
                    <div className="flex items-center gap-1.5">
                      <span className="w-1.5 h-1.5 rounded-full shrink-0" style={{ background: FAM_COLOR[f.family] ?? "#999" }} />
                      <span className="text-sm truncate">{f.title}</span>
                      {f.defined && <span className="ml-auto text-[9px] px-1 rounded bg-good/10 text-good shrink-0" title="Written as a formula in the feature store">ƒ</span>}
                    </div>
                    <div className="flex items-center gap-2 mt-1">
                      <span className="font-mono text-[10px] text-ink-muted truncate flex-1">{f.name}</span>
                      <div className="w-16 h-1 rounded-full bg-raised overflow-hidden"><div className="h-full bg-brand" style={{ width: `${Math.min(100, (v / max) * 100)}%` }} /></div>
                    </div>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>

        {/* detail */}
        <div className="card flex flex-col min-h-0 overflow-hidden">
          <div className="px-4"><Tabs value={tab} onChange={setTab} tabs={[{ key: "feature", label: "Feature" }, { key: "health", label: "Store health" }, { key: "how", label: "How the store works" }]} /></div>
          <div className="flex-1 min-h-0 overflow-y-auto p-4">
            {tab === "feature" && cur && <Detail f={cur} fams={d.families} ds={ds} />}
            {tab === "health" && <Health m={d?.materialised} feats={feats} ds={ds} src={d?.source} />}
            {tab === "how" && <How />}
          </div>
        </div>
      </div>}
    </div>
  );
}

function Chip({ n, l, good }: { n: any; l: string; good?: boolean }) {
  return <span className="text-xs text-ink-2"><b className={`text-base ${good ? "text-good" : "text-ink"}`}>{n}</b> {l}</span>;
}

function Detail({ f, fams, ds }: { f: F; fams: any; ds: string }) {
  const s = f.stats ?? {};
  const banks = Object.keys(s.per_bank ?? {});
  return (
    <div key={f.name} style={{ animation: "fadein .3s ease both" }} className="space-y-4">
      <div className="flex items-start gap-3">
        <div className="min-w-0">
          <div className="text-[11px] uppercase tracking-wider" style={{ color: FAM_COLOR[f.family] }}>{fams?.[f.family]?.title ?? f.family}</div>
          <h3 className="text-lg font-semibold leading-tight">{f.title}</h3>
          <div className="font-mono text-xs text-ink-muted">{f.name}</div>
        </div>
        <div className="ml-auto flex gap-1.5 flex-wrap justify-end">
          {f.defined ? <Badge c="good">Store definition</Badge> : <Badge>{f.code ? "Production code" : "Dataset field"}</Badge>}
          {f.in_model && <Badge c="brand">Used by the model</Badge>}
          {f.online && <Badge c="warn">Online store · {f.window} window</Badge>}
          {f.production_parity != null && <Badge c={f.production_parity >= 0.99 ? "good" : "warn"}>Matches production {(f.production_parity * 100).toFixed(0)}%</Badge>}
          {f.online_parity != null && <Badge c={f.online_parity >= 0.99 ? "good" : "warn"}>Online = offline {(f.online_parity * 100).toFixed(0)}%</Badge>}
        </div>
      </div>
      <div className="rounded-lg bg-raised/60 border border-line p-3">
        <div className="label mb-1">What this feature is</div>
        <p className="text-[15px] leading-relaxed">{f.about || f.meaning || "—"}</p>
        {f.about && f.meaning && f.meaning.toLowerCase() !== f.title.toLowerCase() && f.meaning !== f.about && <p className="text-xs text-ink-muted mt-1">Definition: {f.meaning}</p>}
      </div>

      <div className="grid grid-cols-1 2xl:grid-cols-2 gap-3">
        <div className="rounded-lg border border-line p-3">
          <div className="flex items-center mb-1.5"><span className="label">Formula</span>
            <span className="ml-auto text-[10px] text-ink-muted">{f.defined ? "compiled from the store definition" : f.code ? "computed in production code (below)" : "field supplied by the dataset"}</span></div>
          <div className="font-serif text-[17px] tracking-wide break-words">{f.formula ?? "—"}</div>
          {f.spec && (
            <pre className="mt-2 text-[11px] bg-raised rounded-md p-2 overflow-x-auto leading-relaxed">{Object.entries(f.spec).map(([k, v]) => `${k}: ${v}`).join("\n")}</pre>
          )}
          {f.sql && <><div className="label mt-2 mb-1">Compiled SQL</div><pre className="text-[10.5px] bg-raised rounded-md p-2 overflow-x-auto whitespace-pre-wrap">{f.sql}</pre></>}
          {f.code && <pre className="mt-2 text-[10.5px] bg-raised rounded-md p-2 overflow-x-auto whitespace-pre-wrap">{f.code.code}<span className="block text-ink-muted mt-1">{f.code.file}:{f.code.line}</span></pre>}
        </div>
        <div className="rounded-lg border border-line p-3">
          <div className="flex items-center mb-1.5"><span className="label">{POS[ds] === "mules" ? "Mules" : POS[ds] === "launderers" ? "Launderers" : "Fraud"} vs legitimate</span>
            <span className="ml-auto text-[11px] text-ink-2">{s.separation != null ? <>separation <b>{(s.separation * 100).toFixed(0)}%</b> (AUC {s.auc?.toFixed(2)})</> : "—"}</span></div>
          {s.hist && <Hist h={s.hist} pos={POS[ds] ?? "mules"} />}
          <div className="grid grid-cols-2 gap-2 mt-2 text-xs">
            <div><span className="inline-block w-2 h-2 rounded-sm bg-critical mr-1" />median, {POS[ds] ?? "mules"}: <b>{fmt(s.median_pos)}</b></div>
            <div><span className="inline-block w-2 h-2 rounded-sm bg-[#3987e5] mr-1" />median, legitimate: <b>{fmt(s.median_neg)}</b></div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 2xl:grid-cols-[1.3fr_1fr] gap-3">
        <div className="rounded-lg border border-line p-3">
          <div className="label mb-2">Per bank (computed inside each bank; only these aggregates leave it)</div>
          <table className="data w-full"><thead><tr><th>Bank</th><th className="text-right">Mean</th><th className="text-right">Median</th><th className="text-right">95th pct</th><th className="text-right">Missing</th></tr></thead>
            <tbody>{banks.map((b) => { const p = s.per_bank[b]; return (
              <tr key={b}><td><span className="inline-block w-2 h-2 rounded-full mr-1.5" style={{ background: BANK_COLOR[b] ?? "#999" }} />{bn(b, true)}</td>
                <td className="text-right tabular-nums">{fmt(p.mean)}</td><td className="text-right tabular-nums">{fmt(p.p50)}</td><td className="text-right tabular-nums">{fmt(p.p95)}</td><td className="text-right tabular-nums">{(p.missing * 100).toFixed(1)}%</td></tr>); })}</tbody></table>
        </div>
        <div className="rounded-lg border border-line p-3 space-y-2 text-sm">
          <div className="label">Contract and use</div>
          <Row k="Unit" v={f.unit ?? "—"} />
          <Row k="Valid range" v={f.valid_range ? `${fmt(f.valid_range[0])} – ${fmt(f.valid_range[1])}` : "—"} />
          <Row k="Expected missing" v={f.expected_missing != null ? `${(f.expected_missing * 100).toFixed(1)}%` : "—"} />
          {f.importance != null && <div><div className="flex text-xs"><span className="text-ink-muted">Share of the model's attributions</span><span className="ml-auto font-medium">{(f.importance * 100).toFixed(2)}%</span></div>
            <div className="mt-1"><GrowBar value={f.importance} max={0.08} color="#1e40af" height={6} /></div></div>}
        </div>
      </div>
    </div>
  );
}

function Row({ k, v }: { k: string; v: any }) { return <div className="flex gap-3 text-xs"><span className="text-ink-muted shrink-0">{k}</span><span className="ml-auto text-right">{v}</span></div>; }
function Badge({ children, c }: { children: any; c?: string }) {
  const cls = c === "good" ? "bg-good/10 text-good" : c === "warn" ? "bg-warn/15 text-warn" : c === "brand" ? "bg-brand/10 text-brand" : "bg-raised text-ink-2";
  return <span className={`text-[10px] px-1.5 py-0.5 rounded ${cls}`}>{children}</span>;
}

function Hist({ h, pos }: { h: any; pos: string }) {
  const W = 420, H = 110, n = h.pos.length, bw = W / n;
  const m = Math.max(...h.pos, ...h.neg, 0.001);
  return (
    <svg viewBox={`0 0 ${W} ${H + 16}`} className="w-full h-auto" role="img" aria-label={`Distribution for ${pos} and legitimate`}>
      {h.neg.map((v: number, i: number) => <rect key={`n${i}`} x={i * bw + 1} width={bw / 2 - 1} y={H - (v / m) * H} height={(v / m) * H} fill="#3987e5" opacity={0.8} className="hover:opacity-100" style={{ transition: "all .5s" }}><title>{`${fmt(h.edges[i])}–${fmt(h.edges[i + 1])}: ${(v * 100).toFixed(1)}% of legitimate accounts`}</title></rect>)}
      {h.pos.map((v: number, i: number) => <rect key={`p${i}`} x={i * bw + bw / 2} width={bw / 2 - 1} y={H - (v / m) * H} height={(v / m) * H} fill="#d03b3b" opacity={0.85} className="hover:opacity-100" style={{ transition: "all .5s" }}><title>{`${fmt(h.edges[i])}–${fmt(h.edges[i + 1])}: ${(h.pos[i] * 100).toFixed(1)}% of ${pos}`}</title></rect>)}
      <line x1={0} x2={W} y1={H} y2={H} stroke="var(--c-axis)" />
      <text x={0} y={H + 12} fontSize={10} fill="var(--c-muted)">{fmt(h.edges[0])}</text>
      <text x={W} y={H + 12} fontSize={10} fill="var(--c-muted)" textAnchor="end">{fmt(h.edges[h.edges.length - 1])}</text>
    </svg>
  );
}

function Health({ m, feats, ds, src }: { m: any; feats: F[]; ds: string; src?: any }) {
  if (!m) return <p className="text-sm text-ink-muted">This dataset's fields are catalogued as-is (one row per application); nothing to materialise from events.</p>;
  const mans: any[] = m.manifests ?? [];
  const par = feats.filter((f) => f.production_parity != null);
  const onl = feats.filter((f) => f.online_parity != null);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-3">
        {mans.map((x) => {
          const ch = Object.values(x.checks ?? {}) as any[];
          const pass = ch.filter((c) => c.pass).length;
          return (
            <div key={x.bank} className="rounded-lg border border-line p-3" style={{ borderTop: `3px solid ${BANK_COLOR[x.bank] ?? "#999"}` }}>
              <div className="font-medium">{bn(x.bank)}</div>
              <div className="text-[11px] text-ink-muted">offline store · v{x.version}</div>
              <div className="text-2xl font-semibold mt-1 tabular-nums">{x.rows.toLocaleString("en-IN")}</div>
              <div className="text-[11px] text-ink-muted">rows ({x.as_of}) · {x.features.length} features</div>
              {ch.length > 0 && <div className="text-xs mt-2"><span className={pass === ch.length ? "text-good" : "text-warn"}>{pass}/{ch.length}</span> contract checks passed</div>}
              <div className="text-[10px] text-ink-muted mt-1">computed {x.computed_at.replace("T", " ")}</div>
            </div>
          );
        })}
      </div>
      {par.length > 0 && (
        <div className="rounded-lg border border-line p-3">
          <div className="label mb-1">Parity</div>
          <p className="text-xs text-ink-2">Each definition is compiled to SQL and compared with the production feature table on {m.accounts?.toLocaleString("en-IN")} accounts (shards {m.shards?.join(", ")}). The online store replays {m.online_events?.toLocaleString("en-IN")} events for {m.online_sample} accounts one at a time and is compared with the offline values.</p>
          <div className="grid grid-cols-2 gap-3 mt-2">
            <Meter l="Definitions that reproduce production exactly" a={par.filter((f) => f.production_parity >= 0.99).length} b={par.length} />
            <Meter l="Online values equal offline values" a={onl.filter((f) => f.online_parity >= 0.99).length} b={onl.length} />
          </div>
        </div>
      )}
    </div>
  );
}

function Meter({ l, a, b }: { l: string; a: number; b: number }) {
  return <div><div className="flex text-xs"><span className="text-ink-2">{l}</span><span className="ml-auto font-semibold">{a}/{b}</span></div><div className="mt-1"><GrowBar value={a} max={Math.max(b, 1)} color="#12a150" height={8} /></div></div>;
}

function How() {
  const steps = [
    ["Define once", "Each feature is a definition: family, meaning, formula and a machine spec (aggregate, rolling peak, daily, derived)."],
    ["Compile", "The compiler turns definitions into one DuckDB query over the canonical event table. The same definition runs on NFPC and AMLworld."],
    ["Offline store", "Each bank materialises its own features, point-in-time (as-of) when training, with a manifest: version, rows, time, contract checks."],
    ["Online store", "The same definitions update per event for live scoring. Parity checks prove online equals offline."],
    ["Contract", "The shared contract is generated from the definitions. A joining bank gets formulas, never data."],
    ["Explain", "Alert reasons read each feature's meaning, so the explanation always matches the formula."],
  ];
  return (
    <div className="space-y-4">
      <ol className="grid grid-cols-1 xl:grid-cols-3 gap-3">
        {steps.map(([h, t], i) => (
          <li key={h} className="rounded-lg border border-line p-3" style={{ animation: `fadein .4s ease ${i * 90}ms both` }}>
            <div className="flex items-center gap-2"><span className="w-6 h-6 rounded-full bg-brand text-white text-xs grid place-items-center">{i + 1}</span><span className="font-medium text-sm">{h}</span></div>
            <p className="text-xs text-ink-2 mt-1.5 leading-relaxed">{t}</p>
          </li>
        ))}
      </ol>
      <div className="rounded-lg bg-raised p-3 text-xs text-ink-2">
        <b className="text-ink">Where it runs.</b> One store per member bank, on the bank's own infrastructure. Feature values never leave the bank: the network sees only masked training summaries, and this page shows only aggregate statistics.
        Feature definitions live in <code>fedshield/fstore/specs.py</code>; build with <code>python -m fedshield.fstore.build</code>.
      </div>
    </div>
  );
}

function Overview({ d, open }: { d: any; open: (k: string) => void }) {
  const [q, setQ] = useState("");
  if (!d || typeof d.datasets?.[0] !== "object") return <div className="card p-6 text-sm text-ink-muted text-center">Loading…</div>;
  const sets: any[] = d.datasets ?? [];
  const famKeys = Object.keys(d.families ?? {}).filter((k) => sets.some((x) => x.families[k]));
  const hits = q.length < 2 ? [] : Array.from(new Set(sets.flatMap((x) => x.names as string[]).filter((n) => n.toLowerCase().includes(q.toLowerCase())))).sort().slice(0, 40);
  return (
    <div className="flex-1 min-h-0 overflow-y-auto space-y-3 pr-1">
      <div className="grid grid-cols-1 lg:grid-cols-2 2xl:grid-cols-4 gap-3">
        {sets.map((x, i) => (
          <div key={x.key} className="card p-4 flex flex-col" style={{ animation: `fadein .35s ease ${i * 70}ms both` }}>
            <div className="flex items-start gap-2">
              <div className="min-w-0"><div className="font-semibold text-base">{x.name}</div><div className="text-[11px] text-ink-muted">{x.kind}</div></div>
              <span className="ml-auto text-[10px] px-1.5 py-0.5 rounded bg-brand/10 text-brand whitespace-nowrap">{DS[x.key] ?? x.key}</span>
            </div>
            <div className="grid grid-cols-3 gap-2 mt-3 text-center">
              <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none tabular-nums">{x.n_features}</div><div className="text-[10px] text-ink-muted mt-1">features</div></div>
              <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none tabular-nums">{fmt(x.rows)}</div><div className="text-[10px] text-ink-muted mt-1">rows</div></div>
              <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none tabular-nums">{x.banks}</div><div className="text-[10px] text-ink-muted mt-1">banks</div></div>
            </div>
            <div className="mt-3 space-y-1">
              <Row k="One row is" v={x.row} />
              <Row k="Label" v={x.label} />
              <Row k="Model" v={x.model} />
              <Row k="Used on" v={x.used_by} />
              <Row k="Store definitions" v={`${x.defined} of ${x.n_features}`} />
              {x.online > 0 && <Row k="Online (24h window)" v={x.online} />}
            </div>
            <div className="label mt-3 mb-1">Families</div>
            <div className="flex h-2.5 rounded-full overflow-hidden bg-raised">
              {Object.entries(x.families).sort((a: any, b: any) => b[1] - a[1]).map(([k, n]: any) => (
                <div key={k} title={`${d.families?.[k]?.title ?? k}: ${n}`} style={{ width: `${(n / x.n_features) * 100}%`, background: FAM_COLOR[k] ?? "#999" }} />))}
            </div>
            <div className="label mt-3 mb-1">Strongest features</div>
            <ol className="text-xs space-y-0.5 flex-1">
              {x.top.map((t: any) => <li key={t.name} className="flex gap-2"><span className="truncate">{t.title}</span><span className="ml-auto font-mono text-ink-muted shrink-0">{t.importance != null ? `${(t.importance * 100).toFixed(1)}%` : t.separation != null ? `sep ${(t.separation * 100).toFixed(0)}%` : ""}</span></li>)}
            </ol>
            <button className="btn mt-3 text-sm" onClick={() => open(x.key)}>Open {DS[x.key] ?? x.key} features →</button>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[1.4fr_1fr] gap-3">
        <div className="card p-4">
          <div className="label mb-2">Feature families by dataset (number of features)</div>
          <table className="data w-full">
            <thead><tr><th>Family</th>{sets.map((x) => <th key={x.key} className="text-right">{DS[x.key] ?? x.key}</th>)}</tr></thead>
            <tbody>{famKeys.map((k) => (
              <tr key={k} title={d.families[k]?.about}>
                <td><span className="inline-block w-2 h-2 rounded-full mr-2" style={{ background: FAM_COLOR[k] ?? "#999" }} />{d.families[k]?.title ?? k}</td>
                {sets.map((x) => { const n = x.families[k] ?? 0; return (
                  <td key={x.key} className="text-right tabular-nums">{n ? <span className="inline-block min-w-[2.2rem] px-1.5 rounded" style={{ background: `${FAM_COLOR[k] ?? "#999999"}${Math.round(Math.min(1, 0.12 + n / 40) * 255).toString(16).padStart(2, "0")}`, color: n > 18 ? "white" : undefined }}>{n}</span> : <span className="text-ink-muted">·</span>}</td>); })}
              </tr>))}
              <tr className="font-semibold"><td>Total</td>{sets.map((x) => <td key={x.key} className="text-right tabular-nums">{x.n_features}</td>)}</tr>
            </tbody>
          </table>
        </div>
        <div className="card p-4 flex flex-col min-h-0">
          <div className="label mb-2">Which dataset has a feature?</div>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Type part of a name, e.g. amount, night, fan" className="sel w-full" aria-label="Search all datasets" />
          <ul className="mt-2 text-xs space-y-1 max-h-80 overflow-y-auto">
            {q.length >= 2 && hits.length === 0 && <li className="text-ink-muted">No feature matches.</li>}
            {hits.map((n) => (
              <li key={n} className="flex items-center gap-2 border-b border-line pb-1">
                <span className="font-mono truncate">{n}</span>
                <span className="ml-auto flex gap-1 shrink-0">{sets.filter((x) => x.names.includes(n)).map((x) => (
                  <button key={x.key} onClick={() => open(x.key)} className="text-[10px] px-1.5 py-0.5 rounded bg-brand/10 text-brand hover:bg-brand/20">{DS[x.key] ?? x.key}</button>))}</span>
              </li>))}
          </ul>
          {q.length < 2 && <p className="text-[11px] text-ink-muted mt-2">Search across all four datasets at once. Click a dataset tag to open its features.</p>}
        </div>
      </div>
    </div>
  );
}
