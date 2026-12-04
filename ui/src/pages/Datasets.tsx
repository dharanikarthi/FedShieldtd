import { useEffect, useState } from "react";
import { session as fihSession } from "../api";
import { FihDatasetsLead } from "./FihHow";
import { get } from "../api";
import { Section } from "../components/ui";
import { CountUp, GrowBar, Reveal } from "../components/motion";

// Figures copied from results/nfpc_full.json, results/aml_HI-Small.json and results/aml_chains.json.
type DS = {
  key: string; name: string; unit: string; source: string; licence: string; rows: string; positives: string;
  banks: number; split: string; features: string; status: "headline" | "validated" | "adapter";
  what: string; results?: { label: string; local: number; fed: number; pooled?: number; extra?: [string, number]; pct?: boolean }[];
  note: string; color: string;
};
const DATA: DS[] = [
  {
    key: "nfpc", name: "NFPC Phase-2", unit: "bank account", source: "National Fraud Prevention Challenge, Phase-2", licence: "CC BY-NC-SA 4.0",
    rows: "96,091 labelled accounts · ~400M transactions", positives: "2,683 mules", banks: 3, split: "by customer state (each bank serves different states)",
    features: "181 behavioural features per account", status: "headline", color: "#3987e5",
    what: "Accounts, KYC, balances and five years of transactions. The main benchmark: account-level mule detection with suspicious-window dates.",
    results: [{ label: "AUC-PR on each bank's own test accounts", local: 0.755, fed: 0.779, pooled: 0.778 }],
    note: "FedShield matches pooling all data in one place, without moving any customer row.",
  },
  {
    key: "aml", name: "IBM AMLworld (HI-Small)", unit: "account in a transaction graph", source: "IBM synthetic AML transactions (NeurIPS 2023)", licence: "CDLA-Sharing 1.0",
    rows: "515,088 accounts · 5M transfers", positives: "6,357 laundering accounts", banks: 5, split: "by grouping AMLworld's bank IDs into 5 members",
    features: "Graph and flow features from each bank's own transfers", status: "validated", color: "#199e70",
    what: "Synthetic laundering with typologies (fan-in, fan-out, cycles, scatter-gather) that cross banks. Tests whether the network catches chains no single bank sees end-to-end.",
    results: [
      { label: "AUC-PR, behaviour only", local: 0.285, fed: 0.350, pooled: 0.348 },
      { label: "AUC-PR, with the hashed cross-bank registry", local: 0.537, fed: 0.589, pooled: 0.588, extra: ["+ live alerts", 0.627] },
      { label: "Laundering chains interrupted (≥3 banks)", local: 0.604, fed: 0.807, pct: true },
    ],
    note: "Same code, a second dataset with a different schema: the gain over each bank alone holds.",
  },
  {
    key: "baf", name: "Bank Account Fraud (BAF)", unit: "account-opening application", source: "Feedzai BAF suite (NeurIPS 2022)", licence: "CC BY-NC-SA 4.0",
    rows: "1M applications per variant", positives: "~1% fraudulent", banks: 3, split: "by payment type (product mix differs by institution)",
    features: "Application attributes (no transaction history)", status: "adapter", color: "#d95926",
    what: "Fraud at account opening, before any transaction exists. Shows the contract also accepts a non-transactional unit of analysis.",
    note: "Adapter and notebook included (notebooks/03_baf_adapter.ipynb). Not benchmarked in this release, so no numbers are claimed.",
  },
];
const STATUS = { headline: "Headline benchmark", validated: "Validated", adapter: "Adapter ready" };

function DatasetsNfpc() {
  const [k, setK] = useState(0);
  const [tick, setTick] = useState(0);
  useEffect(() => { const h = setInterval(() => setTick((t) => t + 1), 2200); return () => clearInterval(h); }, []);
  const [baf, setBaf] = useState<any>(null);
  useEffect(() => { get("/experiments").then((r) => setBaf(r.baf ?? null)).catch(() => {}); }, []);
  const data = DATA.map((x) => {
    if (x.key !== "baf" || !baf) return x;
    const loc = Object.values(baf.base.local).map((v: any) => v.recall_at_5fpr);
    return { ...x, status: "validated" as const,
      results: [{ label: "Fraud caught at a 5% false-positive rate", local: loc.reduce((a, b) => a + b, 0) / loc.length,
        fed: Object.keys(baf.base.local).reduce((a, k) => a + baf.base.fed[k].recall_at_5fpr, 0) / loc.length, pooled: baf.base.central.overall.recall_at_5fpr, pct: true,
        extra: ["+ simulated outside feed", Object.keys(baf.base.local).reduce((a, k) => a + baf.external_feed.results.fed[k].recall_at_5fpr, 0) / loc.length] as [string, number] }],
      note: "Benchmarked on BAF Base (train months 0–4, validate 5, test 6–7). Honest result: the shared model roughly matches each bank alone on application data (within about one point), so the gain here is reach (small banks get it without their own model), not accuracy. A simulated outside feed adds about 1.5 points." };
  });
  return (
    <div className="h-full flex flex-col gap-3 min-h-0 overflow-y-auto">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        {data.map((d, i) => (
          <button key={d.key} onClick={() => setK(i)} className={`card p-4 text-left flex flex-col transition-all ${i === k ? "ring-2" : "hover:-translate-y-0.5"}`}
            style={{ borderTop: `4px solid ${d.color}`, ...(i === k ? { boxShadow: `0 0 0 2px ${d.color}55` } : {}) }}>
            <div className="flex items-start gap-2">
              <div><div className="font-semibold">{d.name}</div><div className="text-[11px] text-ink-muted">{d.source} · {d.licence}</div></div>
              <span className="ml-auto shrink-0 text-[10px] px-2 py-0.5 rounded-full border" style={{ borderColor: d.color, color: d.color }}>{STATUS[d.status]}</span>
            </div>
            <p className="text-xs text-ink-2 mt-2 leading-relaxed">{d.what}</p>
            <div className="grid grid-cols-2 gap-1.5 mt-3 text-[11px]">
              {[["One row", d.unit], ["Size", d.rows], ["Positives", d.positives], ["Members", `${d.banks} banks, ${d.split}`]].map(([l, v]) => (
                <div key={l} className="rounded-md bg-raised px-2 py-1.5"><div className="text-ink-muted">{l}</div><div className="font-medium leading-snug">{v}</div></div>))}
            </div>
            <div className="mt-3 space-y-2">
              {(d.results ?? []).map((r, j) => (
                <div key={r.label}><div className="text-[11px] font-medium mb-0.5">{r.label}</div>
                  <Row name="Each bank alone" v={r.local} pct={r.pct} color="var(--c-muted)" delay={j * 150} />
                  <Row name="FedShield" v={r.fed} pct={r.pct} color={d.color} delay={j * 150 + 100} strong />
                  {r.pooled != null && <Row name="All data pooled" v={r.pooled} pct={r.pct} color="var(--c-axis)" delay={j * 150 + 200} dashed />}
                  {r.extra && <Row name={r.extra[0]} v={r.extra[1]} pct={r.pct} color={d.color} delay={j * 150 + 300} />}
                </div>))}
            </div>
            <p className="text-[11px] text-ink-muted mt-auto pt-3 leading-relaxed">{d.note}</p>
          </button>))}
      </div>
      <div className="grid grid-cols-1 xl:grid-cols-[1.6fr_1fr] gap-3">
        <Section title="One contract, any dataset" sub="Each dataset gets one adapter that turns its schema into the same table; everything after it is shared code. Click a card above to follow its path.">
          <Pipeline active={k} tick={tick} onPick={setK} />
        </Section>
        <Section title="Adding a new dataset" sub="fedshield/adapters.py">
          <ol className="space-y-2">
            {[["Map the schema", "One function returns features, a 0/1 label, a bank and a train/test split."],
              ["Register it", "Decorate it with @adapter(\"name\"). Label proxies (freeze dates, alert reasons) are blocked for every dataset."],
              ["Check the contract", "The quality gate compares every bank's table with the feature contract before its histograms are used."],
              ["Federate", "Training, gates, registry and evaluation run unchanged; Run federation can train on it."]].map(([h, t], i) => (
              <li key={h} className="flex gap-2.5"><span className="w-6 h-6 shrink-0 rounded-full grid place-items-center text-[11px] font-semibold text-white" style={{ background: data[k].color }}>{i + 1}</span>
                <div><div className="text-sm font-medium">{h}</div><div className="text-xs text-ink-2 leading-relaxed">{t}</div></div></li>))}
          </ol>
        </Section>
      </div>
    </div>
  );
}

function Row({ name, v, color, delay, strong, dashed, pct }: { name: string; v: number; color: string; delay: number; strong?: boolean; dashed?: boolean; pct?: boolean }) {
  return (
    <div className="grid grid-cols-[7.5rem_1fr_3rem] items-center gap-2 py-0.5">
      <span className={`text-xs ${strong ? "font-semibold text-ink" : "text-ink-2"}`}>{name}</span>
      <div className={dashed ? "opacity-70" : ""}><GrowBar value={v} color={color} delay={delay} label={`${name} ${v}`} /></div>
      <span className={`text-xs text-right ${strong ? "font-semibold" : ""}`}>{pct ? <CountUp to={v * 100} suffix="%" /> : <CountUp to={v} decimals={3} />}</span>
    </div>
  );
}

/** Animated flow: datasets → adapters → one contract → member banks → secure aggregation → shared model. */
function Pipeline({ active, tick, onPick }: { active: number; tick: number; onPick: (i: number) => void }) {
  const W = 940, H = 250;
  const ys = [50, 125, 200];
  const col = DATA[active].color;
  const contract = { x: 400, y: 125 };
  const banks = [70, 125, 180];
  const agg = { x: 760, y: 125 };
  return (
    <div className="overflow-x-auto">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[720px]" role="img" aria-label="Dataset to federation flow">
        <defs>
          <marker id="ds-arr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="var(--c-axis)" /></marker>
        </defs>
        {DATA.map((d, i) => {
          const on = i === active;
          const path = `M175,${ys[i]} C260,${ys[i]} 300,${contract.y} ${contract.x - 75},${contract.y}`;
          return (
            <g key={d.key} className="cursor-pointer" onClick={() => onPick(i)} opacity={on ? 1 : 0.45} style={{ transition: "opacity .4s" }}>
              <path id={`ds-p${i}`} d={path} fill="none" stroke={on ? d.color : "var(--c-axis)"} strokeWidth={on ? 2.5 : 1.5} markerEnd="url(#ds-arr)" />
              <rect x={15} y={ys[i] - 24} width={160} height={48} rx={10} fill="var(--c-surface)" stroke={on ? d.color : "var(--c-line)"} strokeWidth={on ? 2 : 1} />
              <text x={30} y={ys[i] - 3} fontSize={13} fontWeight={600} fill="var(--c-ink)">{d.name.split(" (")[0]}</text>
              <text x={30} y={ys[i] + 14} fontSize={11} fill="var(--c-muted)">unit: {d.unit.split(" in ")[0]}</text>
              {on && [0, 1, 2].map((j) => (
                <circle key={`${tick}-${j}`} r={4} fill={d.color}>
                  <animateMotion dur="1.4s" begin={`${j * 0.35}s`} fill="freeze"><mpath href={`#ds-p${i}`} /></animateMotion>
                  <animate attributeName="opacity" values="0;1;1;0" dur="1.4s" begin={`${j * 0.35}s`} fill="freeze" />
                </circle>
              ))}
            </g>
          );
        })}
        {/* contract */}
        <rect x={contract.x - 75} y={contract.y - 42} width={150} height={84} rx={12} fill="var(--c-raised)" stroke={col} strokeWidth={2} style={{ transition: "stroke .4s" }} />
        <text x={contract.x} y={contract.y - 18} textAnchor="middle" fontSize={11} fill="var(--c-muted)">adapter → contract</text>
        <text x={contract.x} y={contract.y + 2} textAnchor="middle" fontSize={13} fontWeight={600} fill="var(--c-ink)">features · y · bank</text>
        <text x={contract.x} y={contract.y + 20} textAnchor="middle" fontSize={13} fontWeight={600} fill="var(--c-ink)">split · entity</text>
        {/* banks */}
        {banks.map((y, j) => {
          const p = `M${contract.x + 75},${contract.y} C${contract.x + 110},${contract.y} ${510},${y} ${545},${y}`;
          const q = `M${625},${y} C${670},${y} ${690},${agg.y} ${agg.x - 55},${agg.y}`;
          return (
            <g key={j}>
              <path id={`ds-b${j}`} d={p} fill="none" stroke="var(--c-axis)" strokeWidth={1.5} />
              <path id={`ds-q${j}`} d={q} fill="none" stroke="var(--c-axis)" strokeWidth={1.5} strokeDasharray="4 4" markerEnd="url(#ds-arr)" />
              <rect x={545} y={y - 18} width={80} height={36} rx={8} fill="var(--c-surface)" stroke="var(--c-line)" />
              <text x={585} y={y - 1} textAnchor="middle" fontSize={11} fontWeight={600} fill="var(--c-ink)">Bank {j + 1}</text>
              <text x={585} y={y + 12} textAnchor="middle" fontSize={9.5} fill="var(--c-muted)">data stays here</text>
              <circle key={`h${tick}-${j}`} r={3.5} fill={col}>
                <animateMotion dur="0.9s" begin="1.3s" fill="freeze"><mpath href={`#ds-q${j}`} /></animateMotion>
                <animate attributeName="opacity" values="0;1;1;0" dur="0.9s" begin="1.3s" fill="freeze" />
              </circle>
            </g>
          );
        })}
        <text x={585} y={238} textAnchor="middle" fontSize={10} fill="var(--c-muted)">only masked histograms leave</text>
        {/* aggregator */}
        <circle cx={agg.x} cy={agg.y} r={55} fill="var(--c-surface)" stroke={col} strokeWidth={2} />
        <text x={agg.x} y={agg.y - 6} textAnchor="middle" fontSize={12} fontWeight={600} fill="var(--c-ink)">Secure</text>
        <text x={agg.x} y={agg.y + 10} textAnchor="middle" fontSize={12} fontWeight={600} fill="var(--c-ink)">aggregation</text>
        <path d={`M${agg.x + 55},${agg.y} L${W - 30},${agg.y}`} stroke={col} strokeWidth={2} markerEnd="url(#ds-arr)" />
        <text x={W - 25} y={agg.y - 12} textAnchor="end" fontSize={11} fontWeight={600} fill="var(--c-ink)">shared</text>
        <text x={W - 25} y={agg.y + 22} textAnchor="end" fontSize={11} fontWeight={600} fill="var(--c-ink)">model</text>
      </svg>
      
    </div>
  );
}

/** FIH26 sessions: the FIH26 network leads, then the other datasets FedShield runs on (unchanged). */
export default function Datasets() {
  if (fihSession()?.dataset !== "fih26") return <DatasetsNfpc />;
  return (
    <div className="h-full overflow-y-auto space-y-3 pr-1">
      <FihDatasetsLead />
      <div className="label px-1">Other datasets the same federation runs on</div>
      <div className="h-[86vh] min-h-[620px]"><DatasetsNfpc /></div>
    </div>
  );
}
