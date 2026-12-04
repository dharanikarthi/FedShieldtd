import { DETAIL, type Detail } from "./processingDetail";
import { session as fihSession } from "../api";
import { FihProcessing } from "./FihHow";
import { useEffect, useState } from "react";
import { BANK_COLOR, bn, get } from "../api";
import { CountUp } from "../components/motion";

const DS: { k: string; label: string; color: string }[] = [
  { k: "nfpc", label: "NFPC Phase-2", color: "#3987e5" },
  { k: "aml", label: "IBM AMLworld", color: "#199e70" },
  { k: "baf", label: "BAF", color: "#d95926" },
];
const LABEL: Record<string, string> = {
  transactions: "Transactions", transaction_files: "Transaction files", transactions_additional: "transactions_additional rows (1:1)",
  rows: "Rows", shards: "Shards", files: "Files", columns: "Columns", accounts: "Accounts", blocked: "Columns blocked",
  mules: "Labelled mules", features: "Features", result_auprc: "Shared model AUC-PR", bank_ids: "AMLworld bank IDs",
  entities: "Customers (entities)", events: "Events", applications: "Applications", fraud: "Fraudulent",
  train: "Train", validate: "Validate", test: "Test", val: "Validation", fed_recall_5fpr: "Fraud caught at 5% FPR",
  chains_total: "Laundering chains", spanning_3plus_banks: "Cross ≥3 banks", evaluated: "Evaluated",
};

function StepDetail({ det, color }: { det?: Detail; color: string }) {
  if (!det) return null;
  return (
    <div className="mt-4 space-y-4 text-sm">
      <div><div className="label mb-1.5">How it works</div>
        <ol className="space-y-1.5">{det.how.map((h, i) => <li key={i} className="flex gap-2 text-ink-2 leading-relaxed" style={{ animation: `fadein .4s ease ${i * 0.12}s both` }}>
          <span className="w-5 h-5 shrink-0 rounded-full grid place-items-center text-[10px] font-semibold text-white mt-0.5" style={{ background: color }}>{i + 1}</span>{h}</li>)}</ol></div>
      {det.checks && <div><div className="label mb-1.5">Checks</div>
        <ul className="space-y-1">{det.checks.map((c) => <li key={c} className="text-xs text-ink-2">✓ {c}</li>)}</ul></div>}
    </div>
  );
}

function Example({ det }: { det?: Detail }) {
  if (!det?.example) return null;
  return <div><div className="label mb-1.5">{det.example.cap}</div>
    <div className="rounded-lg border border-line overflow-hidden"><table className="w-full text-xs">
      <thead className="bg-raised"><tr>{det.example.head.map((h) => <th key={h} className="text-left px-2.5 py-1.5 font-medium text-ink-2">{h}</th>)}</tr></thead>
      <tbody>{det.example.rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className="px-2.5 py-1.5 tabular-nums">{c}</td>)}</tr>)}</tbody>
    </table></div></div>;
}

function ProcessingNfpc() {
  const [d, setD] = useState<any>(null);
  const [ds, setDs] = useState("nfpc");
  const [i, setI] = useState(0);
  const [play, setPlay] = useState(false);
  useEffect(() => { get("/lineage").then(setD).catch(() => setD({ error: true })); }, []);
  const L = d?.[ds];
  const steps: any[] = L?.steps ?? [];
  useEffect(() => { setI(0); }, [ds]);
  useEffect(() => {
    if (!play) return;
    if (i >= steps.length - 1) { setPlay(false); return; }
    const h = setTimeout(() => setI(i + 1), 2600);
    return () => clearTimeout(h);
  }, [play, i, steps.length]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight") setI((x) => Math.min(steps.length - 1, x + 1));
      if (e.key === "ArrowLeft") setI((x) => Math.max(0, x - 1));
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [steps.length]);
  if (d?.error) return <div className="card p-6 text-sm">Lineage not built: run <code>python -m fedshield.fstore.build</code>.</div>;
  if (!d) return <div className="card p-10 text-center text-ink-muted">Loading…</div>;
  const color = DS.find((x) => x.k === ds)!.color;
  const s = steps[i];

  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
      <div className="card px-4 py-3 flex items-center gap-3 flex-wrap">
        <div className="inline-flex rounded-lg border border-line overflow-hidden" role="tablist">
          {DS.filter((x) => d[x.k]).map((x) => (
            <button key={x.k} onClick={() => setDs(x.k)} className={`px-3 py-1.5 text-sm ${ds === x.k ? "text-white" : "hover:bg-raised"}`} style={ds === x.k ? { background: x.color } : undefined}>{x.label}</button>
          ))}
        </div>
        <span className="text-xs text-ink-2">One row per <b>{L?.unit}</b> · licence {L?.licence}</span>
        <div className="ml-auto flex items-center gap-2">
          <span className="text-[11px] text-ink-muted">← → to step</span>
          <button className="btn text-xs" onClick={() => setI(Math.max(0, i - 1))} disabled={i === 0}>Back</button>
          <button className="btn-primary text-xs" onClick={() => { if (i >= steps.length - 1) setI(0); setPlay(!play); }}>{play ? "Pause" : "▶ Play the pipeline"}</button>
          <button className="btn text-xs" onClick={() => setI(Math.min(steps.length - 1, i + 1))} disabled={i >= steps.length - 1}>Next</button>
        </div>
      </div>

      {/* pipeline strip */}
      <div className="card px-4 py-4">
        <div className="relative">
          <div className="absolute left-4 right-4 top-[15px] h-0.5 bg-line" />
          <div className="absolute left-4 top-[15px] h-0.5 transition-all duration-700" style={{ width: `calc((100% - 2rem) * ${steps.length > 1 ? i / (steps.length - 1) : 0})`, background: color }} />
          <div className="relative flex justify-between">
            {steps.map((x, j) => (
              <button key={x.k} onClick={() => { setI(j); setPlay(false); }} className="flex flex-col items-center gap-1.5 w-24 group">
                <span className={`w-8 h-8 rounded-full grid place-items-center text-xs font-semibold border-2 transition-all duration-500 ${j === i ? "scale-110 text-white" : j < i ? "text-white" : "bg-surface text-ink-muted border-line"}`}
                  style={j <= i ? { background: color, borderColor: color, boxShadow: j === i ? `0 0 0 6px ${color}22` : undefined } : undefined}>{j < i ? "✓" : j + 1}</span>
                <span className={`text-[11px] text-center leading-tight ${j === i ? "font-semibold text-ink" : "text-ink-muted group-hover:text-ink"}`}>{x.title}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* step detail */}
      {s && (
        <div key={ds + s.k} className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[1fr_1.3fr] gap-3" style={{ animation: "fadein .35s ease both" }}>
          <div className="card p-5 flex flex-col min-h-0 overflow-hidden">
            <div className="text-[11px] uppercase tracking-wider" style={{ color }}>Step {i + 1} of {steps.length}</div>
            <h2 className="text-xl font-semibold mt-1">{s.title}</h2>
            <p className="text-sm text-ink-2 mt-2 leading-relaxed">{s.what}</p>
            <StepDetail det={DETAIL[ds]?.[s.k]} color={color} />
            {s.code && <div className="mt-auto pt-4 text-xs"><span className="label">Code</span> <code className="text-ink-2">{s.code}</code></div>}
          </div>
          <div className="card p-5 min-h-0 overflow-hidden flex flex-col gap-4">
            <div className="flex items-stretch gap-2 text-[11px]">
              <div className="flex-1 rounded-lg border border-line px-3 py-2"><div className="text-ink-muted">Comes from</div><div className="font-medium truncate">{i > 0 ? `${i}. ${steps[i - 1].title}` : "the dataset as published"}</div></div>
              <div className="self-center text-ink-muted">→</div>
              <div className="flex-1 rounded-lg px-3 py-2 text-white" style={{ background: color }}><div className="opacity-80">This step</div><div className="font-semibold truncate">{i + 1}. {s.title}</div></div>
              <div className="self-center text-ink-muted">→</div>
              <div className="flex-1 rounded-lg border border-line px-3 py-2"><div className="text-ink-muted">Feeds</div><div className="font-medium truncate">{i < steps.length - 1 ? `${i + 2}. ${steps[i + 1].title}` : "the live model"}</div></div>
            </div>
            <div><div className="label mb-2">Real counts from this run</div>
              <Counts c={s.counts} color={color} /></div>
            <Example det={DETAIL[ds]?.[s.k]} />
          </div>
        </div>
      )}
    </div>
  );
}

function Counts({ c, color }: { c: any; color: string }) {
  const entries = Object.entries(c ?? {}).filter(([, v]) => v != null);
  if (!entries.length) return <p className="text-sm text-ink-muted">Computed per account from the steps before; see the feature store for every feature.</p>;
  const flat = entries.filter(([, v]) => typeof v !== "object");
  const nested = entries.filter(([, v]) => typeof v === "object");
  return (
    <div className="space-y-4">
      {flat.length > 0 && (
        <div className="grid grid-cols-2 xl:grid-cols-3 gap-3">
          {flat.map(([k, v]: any) => (
            <div key={k} className="rounded-lg bg-raised p-3">
              <div className="text-[11px] text-ink-muted">{LABEL[k] ?? k.replace(/_/g, " ")}</div>
              <div className="text-2xl font-semibold tabular-nums mt-0.5">{typeof v === "number" ? (v < 1 && v > 0 ? <CountUp to={v * 100} decimals={1} suffix="%" /> : <CountUp to={v} />) : String(v)}</div>
            </div>
          ))}
        </div>
      )}
      {nested.map(([k, v]: any) => {
        const rows = Object.entries(v);
        const isBanks = rows.some(([r]) => r.startsWith("Bank-"));
        const allNum = rows.every(([, x]) => typeof x === "number");
        if (allNum) {
          const max = Math.max(...rows.map(([, x]: any) => x), 1);
          return (
            <div key={k}>
              <div className="text-xs font-medium mb-2">{LABEL[k] ?? k.replace(/_/g, " ")}</div>
              <div className="space-y-1.5">
                {rows.sort((a: any, b: any) => b[1] - a[1]).map(([r, x]: any, j) => (
                  <div key={r} className="grid grid-cols-[9rem_1fr_5rem] items-center gap-2 text-xs">
                    <span className="truncate text-ink-2">{r}</span>
                    <div className="h-2 rounded-full bg-raised overflow-hidden"><div className="h-full rounded-full" style={{ width: `${(x / max) * 100}%`, background: color, transition: `width .8s ease ${j * 60}ms` }} /></div>
                    <span className="text-right tabular-nums">{x > 0 && x < 1 ? `${(x * 100).toFixed(0)}%` : x.toLocaleString("en-IN")}</span>
                  </div>
                ))}
              </div>
            </div>
          );
        }
        const cols = Array.from(new Set(rows.flatMap(([, x]: any) => Object.keys(x ?? {}))));
        return (
          <div key={k}>
            {!isBanks && <div className="text-xs font-medium mb-2">{LABEL[k] ?? k.replace(/_/g, " ")}</div>}
            <table className="data w-full">
              <thead><tr><th>{isBanks ? "Member bank" : "Table"}</th>{cols.map((x) => <th key={x} className="text-right">{LABEL[x] ?? x}</th>)}</tr></thead>
              <tbody>{rows.map(([r, x]: any) => (
                <tr key={r}><td>{isBanks ? <><span className="inline-block w-2 h-2 rounded-full mr-1.5" style={{ background: BANK_COLOR[r] ?? color }} />{bn(r, true)}</> : <code className="text-xs">{r}</code>}</td>
                  {cols.map((cc) => <td key={cc} className="text-right tabular-nums">{typeof x?.[cc] === "number" ? (x[cc] < 1 && x[cc] > 0 ? `${(x[cc] * 100).toFixed(1)}%` : x[cc].toLocaleString("en-IN")) : x?.[cc] ?? "—"}</td>)}</tr>))}</tbody>
            </table>
          </div>
        );
      })}
    </div>
  );
}

/** FIH26 sessions see the FIH26 feature build; NFPC sessions the original page. */
export default function Processing() { return fihSession()?.dataset === "fih26" ? <FihProcessing /> : <ProcessingNfpc />; }
