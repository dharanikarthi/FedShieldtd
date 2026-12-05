import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BANKS, BANK_COLOR, FIH_BANKS, FIH_METRIC_KEY, get, num, pct } from "../api";
import { axis, tooltipStyle } from "../components/ui";

/* FIH26 versions of the four "How it works" pages (Training together, Data sources, Data processing,
   What it achieves). Every number comes from /api/fih26/how (the FIH26 full run: summary.json,
   federation.json, the frozen contract's manifest / build log / split stats) or /api/fstore?dataset=fih26. */

const short = (b: string) => BANKS[b]?.short ?? b;
const MK = (b: string) => FIH_METRIC_KEY[b];
const LOCAL = "#9aa4b2", FED = "#3987e5", PSI = "#199e70", POOL = "#d95926", GOOD = "#12a150", BAD = "#d03b3b";
const DECCAN = "BNK_0D317PCJEW";

function useHow() {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string>();
  useEffect(() => { get("/fih26/how").then(setD).catch((e) => setErr(e.message)); }, []);
  return [d, err] as const;
}
const Loading = ({ err }: { err?: string }) => err ? <div className="card p-4 text-sm text-critical">{err}</div> : <div className="text-ink-muted">Loading…</div>;

function Card({ title, sub, children, className = "", accent }: { title: string; sub?: string; children: React.ReactNode; className?: string; accent?: string }) {
  return (
    <div className={`card p-4 flex flex-col min-h-0 ${className}`} style={accent ? { borderTop: `3px solid ${accent}` } : undefined}>
      <div className="font-semibold text-sm">{title}</div>
      {sub && <div className="text-xs text-ink-muted mt-0.5 mb-2">{sub}</div>}
      {children}
    </div>
  );
}
function HBar({ v, max, color, label, ci }: { v?: number | null; max: number; color: string; label: string; ci?: string }) {
  const w = v == null ? 0 : Math.max(0, Math.min(1, v / max));
  return (
    <div className="flex items-center gap-2 text-[11px]">
      <span className="w-28 text-ink-muted shrink-0">{label}</span>
      <div className="flex-1 h-3.5 rounded bg-raised overflow-hidden"><div className="h-3.5 rounded" style={{ width: `${w * 100}%`, background: color, transition: "width .8s ease" }} /></div>
      <span className="w-12 text-right tabular-nums">{num(v)}</span>
      {ci !== undefined && <span className="w-28 text-right text-ink-muted tabular-nums">{ci}</span>}
    </div>
  );
}

/** 0→1 clock that restarts whenever `key` changes; frozen at 1 when `run` is false. */
function useT(key: string, dur: number, run = true) {
  const [t, setT] = useState(0);
  useEffect(() => {
    if (!run) { setT(1); return; }
    let r = 0; const s = performance.now();
    const f = (n: number) => { const u = Math.min(1, (n - s) / dur); setT(u); if (u < 1) r = requestAnimationFrame(f); };
    setT(0); r = requestAnimationFrame(f);
    return () => cancelAnimationFrame(r);
  }, [key, dur, run]);
  return t;
}
const ease = (u: number) => (u < 0 ? 0 : u > 1 ? 1 : u * u * (3 - 2 * u));
const seg = (t: number, a: number, b: number) => ease((t - a) / (b - a));
/** Left/Right arrows step, ignored while typing in a field. */
function useArrows(n: number, set: (f: (x: number) => number) => void, onKey?: () => void) {
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable)) return;
      if (e.key === "ArrowRight") { onKey?.(); set((x) => Math.min(n - 1, x + 1)); }
      if (e.key === "ArrowLeft") { onKey?.(); set((x) => Math.max(0, x - 1)); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [n]);
}
/** NFPC-style numbered step rail. */
function Rail({ steps, i, color, onPick }: { steps: { t: string; c?: string }[]; i: number; color: string; onPick: (j: number) => void }) {
  return (
    <div className="card px-4 py-4">
      <div className="relative">
        <div className="absolute left-4 right-4 top-[15px] h-0.5 bg-line" />
        <div className="absolute left-4 top-[15px] h-0.5 transition-all duration-700" style={{ width: `calc((100% - 2rem) * ${steps.length > 1 ? i / (steps.length - 1) : 0})`, background: color }} />
        <div className="relative flex justify-between">
          {steps.map((x, j) => {
            const c = x.c ?? color;
            return (
              <button key={j} onClick={() => onPick(j)} className="flex flex-col items-center gap-1.5 w-24 group">
                <span className={`w-8 h-8 rounded-full grid place-items-center text-xs font-semibold border-2 transition-all duration-500 ${j === i ? "scale-110 text-white" : j < i ? "text-white" : "bg-surface text-ink-muted border-line"}`}
                  style={j <= i ? { background: c, borderColor: c, boxShadow: j === i ? `0 0 0 6px ${c}22` : undefined } : undefined}>{j < i ? "✓" : j + 1}</span>
                <span className={`text-[11px] text-center leading-tight ${j === i ? "font-semibold text-ink" : "text-ink-muted group-hover:text-ink"}`}>{x.t}</span>
              </button>);
          })}
        </div>
      </div>
    </div>
  );
}

const TSTEPS = [
  { t: "Compute locally", c: "#3987e5", dur: 3200, d: "Each bank scores its own accounts with the current model and sums its errors (gradients) per feature bin. Only these sums leave the bank, never rows." },
  { t: "Mask and send up", c: "#9b59d0", dur: 3200, d: "Every bank adds a random mask to its sums before sending. The masks are built so they cancel out when all the pieces are added together." },
  { t: "Aggregate · Gate 2", c: "#d95926", dur: 3600, d: "The aggregator adds the masked sums: the masks cancel and only the total remains. Gate 2 (a one-off peer check) left Deccan's updates out, because its probe model scored 0.004 on the other banks' data." },
  { t: "Tree to all 5", c: "#12a150", dur: 3200, d: "The aggregator picks the best split from the totals and sends one new tree back to every bank, Deccan included. Every bank now holds the same model." },
  { t: "Repeat × 300", c: "#1e40af", dur: 9000, d: "Repeat for 300 trees. After each round every bank checks the shared model on its own validation accounts and reports only the score: the real curves are on the right." },
];

// =====================================================================================================
// 1 · Training together (step-by-step): 5 banks, one shared model, the real learning curve
// =====================================================================================================
export function FihTheatre() {
  const [d, err] = useHow();
  const [i, setI] = useState(0);
  const [play, setPlay] = useState(true);
  const rounds: any[] = d?.rounds ?? [];
  const s = TSTEPS[i];
  const t = useT(`${i}`, s.dur, !!d);
  useArrows(TSTEPS.length, setI, () => setPlay(false));
  useEffect(() => {
    if (!play || !d || t < 1) return;
    if (i >= TSTEPS.length - 1) { setPlay(false); return; }
    const h = window.setTimeout(() => setI(i + 1), 1100);
    return () => window.clearTimeout(h);
  }, [play, t, i, d]);
  if (!d) return <Loading err={err} />;
  const g2 = d.gate2 ?? {}, w = d.weights ?? {};
  const out = (b: string) => !!g2[b]?.rejected;
  const k = i < 4 ? 0 : Math.round(seg(t, 0.05, 0.95) * Math.max(0, rounds.length - 1));
  const cur = i < 4 ? {} : rounds[k] ?? {};
  const shown = i < 4 ? [] : rounds.slice(0, k + 1);
  const last = rounds[rounds.length - 1] ?? {};

  // stage geometry: generous padding inside the viewBox so nothing touches the edge
  const W = 900, H = 460, AX = W / 2, AY = 92, BY = 340;
  const pos = FIH_BANKS.map((_, j) => ({ x: 110 + j * 170, y: BY }));
  type P = { x: number; y: number };
  const lerp = (a: P, z: P, u: number) => ({ x: a.x + (z.x - a.x) * u, y: a.y + (z.y - a.y) * u });
  const top = (p: P) => ({ x: p.x, y: p.y - 44 });
  const agg = { x: AX, y: AY + 36 };
  const aggTxt = i === 0 ? "waiting for sums" : i === 1 ? (t < 0.9 ? "receiving masked sums…" : "5 masked sums in") : i === 2 ? (t < 0.5 ? "adding: masks cancel" : "Σ ready · Deccan left out") : i === 3 ? "new tree → all 5 banks" : `tree ${cur.round ?? 1} of 300`;

  return (
    <div className="h-full flex flex-col gap-3 min-h-0 overflow-y-auto">
      <div className="card px-4 py-3 flex items-center gap-3 flex-wrap">
        <span className="text-sm font-semibold">Five banks train one model, tree by tree</span>
        <span className="text-xs text-ink-2">Rows never move · real FIH26 run ({d.fit_minutes} min on one PC)</span>
        <div className="ml-auto flex items-center gap-2">
          <span className="text-[11px] text-ink-muted">← → to step</span>
          <button className="btn text-xs" onClick={() => { setPlay(false); setI(Math.max(0, i - 1)); }} disabled={i === 0}>Back</button>
          <button className="btn-primary text-xs" onClick={() => { if (i >= TSTEPS.length - 1 && t >= 1) setI(0); setPlay(!play); }}>{play ? "❚❚ Pause" : "▶ Play"}</button>
          <button className="btn text-xs" onClick={() => { setPlay(false); setI(Math.min(TSTEPS.length - 1, i + 1)); }} disabled={i >= TSTEPS.length - 1}>Next</button>
        </div>
      </div>
      <Rail steps={TSTEPS} i={i} color={s.c} onPick={(j) => { setPlay(false); setI(j); }} />

      <div className="grid grid-cols-1 xl:grid-cols-[1.5fr_1fr] gap-3 flex-1 min-h-[420px]">
        <div className="card p-4 flex flex-col min-h-[380px]">
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" className="w-full h-full flex-1 min-h-0" style={{ maxHeight: "62vh" }} role="img" aria-label={`Step ${i + 1}: ${s.t}`}>
            {pos.map((p, j) => {
              const b = FIH_BANKS[j], red = out(b) && i >= 2;
              return <line key={b} x1={p.x} y1={p.y - 44} x2={agg.x} y2={agg.y} stroke={red ? BAD : i === 3 ? GOOD : "var(--c-line)"} strokeWidth={2} strokeDasharray={red ? "2 7" : "6 7"} opacity={red ? 0.6 : 1} />;
            })}
            <rect x={AX - 150} y={AY - 36} width={300} height={72} rx={14} fill="var(--c-surface)" stroke={i >= 1 && i <= 3 ? s.c : "var(--c-axis)"} strokeWidth={i >= 1 && i <= 3 ? 3 : 2} />
            <text x={AX} y={AY - 8} textAnchor="middle" fontSize={17} fontWeight={700} fill="var(--c-ink)">Aggregator</text>
            <text x={AX} y={AY + 18} textAnchor="middle" fontSize={13} fill={i === 3 ? GOOD : "var(--c-muted)"}>{aggTxt}</text>
            {i === 2 && <text x={AX + 168} y={AY + 9} fontSize={28} fontWeight={700} fill={s.c} opacity={seg(t, 0.1, 0.4)}>Σ</text>}
            {pos.map((p, j) => {
              const b = FIH_BANKS[j], o = out(b), col = BANK_COLOR[b];
              const st = j * 0.08;
              const upU = i === 1 ? seg(t, 0.05 + st, 0.6 + st) : i === 2 ? 1 : 0;
              const env = lerp(top(p), agg, upU * 0.92);
              const showEnv = i === 1 || (i === 2 && o && t < 0.75);
              const downU = i === 3 ? seg(t, 0.1 + st, 0.7 + st) : 0;
              const tree = lerp(agg, top(p), downU);
              const v = cur[`val_auprc_${b}`];
              return <g key={b}>
                {showEnv && <g transform={`translate(${env.x},${env.y})`} opacity={i === 2 ? 1 - seg(t, 0.4, 0.75) : 1}>
                  <rect x={-14} y={-10} width={28} height={20} rx={4} fill={col} />
                  <path d="M-13 -9L0 2L13 -9" fill="none" stroke="#fff" strokeWidth={1.6} />
                  {i === 2 && o && <path d="M-18 -14L18 14M18 -14L-18 14" stroke={BAD} strokeWidth={3} />}
                </g>}
                {i === 3 && downU > 0 && downU < 1 && <g transform={`translate(${tree.x},${tree.y})`}><circle r={10} fill={GOOD} stroke="#fff" strokeWidth={2} /></g>}
                <g transform={`translate(${p.x},${p.y})`}>
                  <rect x={-74} y={-44} width={148} height={98} rx={13} fill="var(--c-surface)" stroke={o && i >= 2 ? BAD : col} strokeWidth={i === 0 || (i === 3 && downU >= 1) ? 3.5 : 2.5} />
                  <text y={-22} textAnchor="middle" fontSize={15} fontWeight={700} fill={col}>{short(b)}</text>
                  {i <= 1 && [0, 1, 2, 3, 4, 5].map((q) => {
                    const hgt = (8 + ((j * 7 + q * 5) % 17)) * (i === 0 ? seg(t, 0.1 + q * 0.07, 0.5 + q * 0.07) : 1);
                    return <rect key={q} x={-45 + q * 15} y={32 - hgt} width={10} height={hgt} rx={2} fill={col} opacity={i === 1 ? 0.35 : 0.75} />;
                  })}
                  {i <= 1 && <text y={47} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)">{i === 0 ? "error sums per bin" : "masked before sending"}</text>}
                  {(i === 2 || i === 3) && <>
                    <text y={6} textAnchor="middle" fontSize={12.5} fill={o ? BAD : "var(--c-ink)"}>{o ? "update left out" : `weight ×${(w[b] ?? 1).toFixed(2)}`}</text>
                    <text y={28} textAnchor="middle" fontSize={11} fill={i === 3 && downU >= 1 ? GOOD : "var(--c-muted)"}>{i === 3 ? (downU >= 1 ? "✓ tree received" : "waiting for tree") : o ? "Gate 2: left out" : "✓ counted"}</text>
                  </>}
                  {i === 4 && <>
                    <text y={4} textAnchor="middle" fontSize={11} fill="var(--c-muted)">val AUC-PR</text>
                    <text y={30} textAnchor="middle" fontSize={22} fontWeight={700} fill="var(--c-ink)" style={{ fontVariantNumeric: "tabular-nums" }}>{v != null ? v.toFixed(3) : "—"}</text>
                  </>}
                </g>
              </g>;
            })}
            {i === 4 && <g>
              <rect x={AX - 150} y={AY + 50} width={300} height={10} rx={5} fill="var(--c-raised)" />
              <rect x={AX - 150} y={AY + 50} width={300 * ((cur.round ?? 0) / 300)} height={10} rx={5} fill={s.c} />
            </g>}
            <text x={AX} y={H - 22} textAnchor="middle" fontSize={12.5} fill="var(--c-muted)">■ masked sums go up · ● one shared tree comes down · Deccan still receives every tree</text>
          </svg>
        </div>

        <div className="flex flex-col gap-3 min-h-0">
          <div key={i} className="card p-5" style={{ borderTop: `4px solid ${s.c}`, animation: "fadein .35s ease both" }}>
            <div className="text-[11px] uppercase tracking-wider" style={{ color: s.c }}>Step {i + 1} of {TSTEPS.length}</div>
            <h2 className="text-xl font-semibold mt-1">{s.t}</h2>
            <p className="text-sm text-ink-2 mt-2 leading-relaxed">{s.d}</p>
          </div>
          {i === 4 ? (
            <Card title="Is the shared model learning? (real run)" sub="Validation AUC-PR per bank after k trees (fold 4 of T1+T2)">
              <div className="h-52">
                <ResponsiveContainer>
                  <LineChart data={shown} margin={{ left: -10, right: 8, top: 6 }}>
                    <CartesianGrid stroke="var(--c-line)" vertical={false} />
                    <XAxis dataKey="round" type="number" domain={[0, 300]} {...axis} />
                    <YAxis {...axis} domain={[0, "auto"]} tickFormatter={(v) => v.toFixed(2)} />
                    <Tooltip {...tooltipStyle} formatter={(v: number) => v.toFixed(3)} labelFormatter={(l) => `after ${l} trees`} />
                    {FIH_BANKS.map((b) => <Line key={b} dataKey={`val_auprc_${b}`} name={short(b)} stroke={BANK_COLOR[b]} strokeWidth={2} dot={false} isAnimationActive={false} strokeDasharray={out(b) ? "4 3" : undefined} />)}
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="text-[11px] text-ink-2 mt-1">After 300 trees: {FIH_BANKS.map((b) => `${short(b)} ${num(last[`val_auprc_${b}`])}`).join(" · ")}.</div>
            </Card>
          ) : (
            <Card title="Who counted, and how much" sub="Gate 2 (peer check, once) and contribution weights from the real run">
              <table className="w-full text-xs">
                <thead className="text-ink-muted"><tr><th className="text-left font-normal py-1">Bank</th><th className="text-right font-normal">Peer AUC-PR</th><th className="text-right font-normal">Weight</th><th className="text-right font-normal">Status</th></tr></thead>
                <tbody>{FIH_BANKS.map((b) => (
                  <tr key={b} className="border-t border-line">
                    <td className="py-1" style={{ color: BANK_COLOR[b] }}>{BANKS[b]?.name}</td>
                    <td className="text-right tabular-nums">{g2[b]?.peer_auprc != null ? g2[b].peer_auprc.toFixed(3) : "—"}</td>
                    <td className="text-right tabular-nums">{w[b] != null ? `×${w[b].toFixed(2)}` : "—"}</td>
                    <td className={`text-right ${out(b) ? "text-critical" : "text-good"}`}>{out(b) ? "✕ left out" : "✓ trained"}</td>
                  </tr>))}</tbody>
              </table>
              <p className="text-[11px] text-ink-muted mt-2">Deccan was left out of training but still received the shared model, and still gains on PR-AUC (0.034 → 0.037; 0.042 with PSI), though its ROC-AUC falls (0.772 → 0.737). "—" = not kept in the run log.</p>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

// =====================================================================================================
// 2 · Data sources: FIH26 as the lead dataset (the NFPC / AML / BAF cards follow below)
// =====================================================================================================
const SOURCES = [
  { k: "D1", t: "Core banking", c: "#3987e5", items: ["Transactions (monthly, per bank): amount, debit/credit, channel, status, counterparty, balance", "Customers and accounts snapshots, account–customer links", "Labels: mule flags, alerts, complaints, liens", "Reference: branches (with location), products, status codes"] },
  { k: "D3", t: "Digital", c: "#9b59d0", items: ["App/web sessions: devices, IPs, active call, screen share, new payees", "Device bindings, mobile-number changes", "Payee network (who pays whom, monthly) and payee registry"], note: "Deccan and Swift have no session feed: declared missing (has_sessions = 0)" },
  { k: "D4", t: "Lending & deposits", c: "#c2a000", items: ["Loans, repayments (EMI bounces), loan applications", "Fixed deposits, mandates"] },
];
export function FihDatasetsLead() {
  const [d, err] = useHow();
  if (!d) return <Loading err={err} />;
  const m = d.manifest ?? {}, rows = m.rows ?? {};
  const labels: any[] = d.splits?.labels ?? [];
  const pos = (snap: string) => labels.filter((x) => x.snap === snap).reduce((a, x) => a + (x.pos ?? 0), 0);
  return (
    <div className="card p-4" style={{ borderTop: "3px solid #3987e5" }}>
      <div className="flex flex-wrap items-baseline gap-2">
        <span className="font-semibold">FIH26 network</span>
        <span className="text-xs text-ink-muted">RBIH FinTech Hackathon 2026 · synthetic · 5 fictional member banks · this login's network</span>
        <span className="ml-auto text-[11px] px-2 py-0.5 rounded bg-brand/10 text-brand">Task: is the account a mule, first flagged from 90 days before to 120 days after date T?</span>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-6 gap-2 mt-3">
        {[["Account × date rows", (rows.features ?? 0).toLocaleString("en-IN")], ["Features", `${m.n_features ?? 147} label-free`], ["Member banks", "5"],
          ["Holdout mules (T3)", pos("T3").toLocaleString("en-IN")], ["Training mules (T1+T2)", (pos("T1") + pos("T2")).toLocaleString("en-IN")], ["Mule rate", "≈ 0.2%"]].map(([a, b]) => (
          <div key={a} className="rounded-lg border border-line px-3 py-2"><div className="text-[11px] text-ink-muted">{a}</div><div className="font-semibold tabular-nums">{b}</div></div>))}
      </div>
      <div className="grid md:grid-cols-3 gap-2 mt-3">
        {SOURCES.map((s) => (
          <div key={s.k} className="rounded-lg border border-line p-3" style={{ borderLeft: `4px solid ${s.c}` }}>
            <div className="text-sm font-medium">{s.k} · {s.t}</div>
            <ul className="text-[11.5px] text-ink-2 mt-1 space-y-0.5 list-disc pl-4">{s.items.map((x) => <li key={x}>{x}</li>)}</ul>
            {s.note && <div className="text-[11px] text-ink-muted mt-1">{s.note}</div>}
          </div>))}
      </div>
      <div className="grid md:grid-cols-[1.2fr_1fr] gap-3 mt-3">
        <div>
          <div className="label mb-1">Dates (one row per account per date)</div>
          <div className="grid grid-cols-4 gap-1.5 text-[11.5px]">
            {[["T1 · 30 Sep 2024", "train", "#3987e5"], ["T2 · 30 Nov 2024", "train", "#3987e5"], ["T3 · 31 May 2025", "holdout (scored once)", "#d95926"], ["T4 · 31 Dec 2025", "test (no labels)", "#9aa4b2"]].map(([a, b, c]) => (
              <div key={a} className="rounded-md px-2 py-1.5" style={{ background: `${c}18`, borderLeft: `3px solid ${c}` }}><div className="font-medium">{a}</div><div className="text-ink-muted">{b}</div></div>))}
          </div>
          <p className="text-[11px] text-ink-muted mt-2">Features use only data before T; the label is a first mule flag from 90 days before to 120 days after T. Folds are grouped by mule ring so one ring never sits in both training and validation.</p>
        </div>
        <div>
          <div className="label mb-1">Holdout result per bank (PR-AUC: alone → FedShield)</div>
          {FIH_BANKS.map((b) => { const x = d.metrics[MK(b)] ?? {}; return (
            <div key={b} className="flex items-center gap-2 text-[11.5px] py-0.5"><span className="w-20" style={{ color: BANK_COLOR[b] }}>{short(b)}</span>
              <span className="tabular-nums text-ink-muted">{num(x.L?.auprc)}</span><span>→</span><span className="tabular-nums font-semibold">{num(x.F?.auprc)}</span>
              <span className="ml-auto text-ink-muted tabular-nums">ROC-AUC {num(x.F?.auc)}</span></div>); })}
        </div>
      </div>
    </div>
  );
}

// =====================================================================================================
// 3 · Data processing: the FIH26 pipeline as built (nb0_features.py → contract v1)
// =====================================================================================================
const STEPS = [
  { k: "raw", t: "Raw tables", c: "#3987e5", build: [] as string[],
    d: "Each bank's own D1 core, D3 digital and D4 lending tables. Nothing is pooled: every step below runs per bank (and per date) on that bank's rows.",
    ex: "transactions_{bank}/month=YYYY-MM/*.parquet → txn_id, account_id, txn_ts, amount, dc, channel_std, status_std, cp_identifier, balance_after" },
  { k: "asof", t: "As-of windows", c: "#7a5af5", build: [],
    d: "For each date T, keep only data strictly before T: transactions in the 180 days before T, flags before T, sessions before T. 30/90/180-day windows are cut from that.",
    ex: "where txn_ts < T and txn_ts >= T − 180 days   ·   ago = date_diff('day', txn_ts, T)" },
  { k: "tx", t: "Transaction features", c: "#d95926", build: ["tx_chunks"],
    d: "One DuckDB query per (date, bank) chunk, checkpointed, so a crash resumes. Counts, sums, counterparties, active days per window; shares (round amounts, night, cash, UPI…); pass-through within 24/48 h; balances.",
    ex: "passthrough_48h_share = Σ min(credit_day, debit_day + debit_next_day) / Σ credits" },
  { k: "ctx", t: "Profile, digital, history", c: "#199e70", build: ["static", "roles", "sessions", "devices", "mobile_changes", "alerts_liens", "d4"],
    d: "Account and customer profile at T; sessions and devices (NaN + has_sessions = 0 where a bank has no feed); alerts, complaints and liens before T (existence only); loans, FDs, mandates, EMI bounces.",
    ex: "active_call_share = avg(active_call_flag) over sessions in [T−180d, T)" },
  { k: "graph", t: "Own-bank graph + flag history", c: "#c98500", build: ["flag_history", "payee_local"],
    d: "Time-gated: payees and devices shared with accounts flagged as mules in the 6 months before T; branch prior mule rate; how many own-bank payers each payee has.",
    ex: "n_payees_shared_with_prior_mules = |payees(account) ∩ payees(mules flagged in [T−6m, T))|" },
  { k: "net", t: "Cross-bank (PSI) features", c: "#1e40af", build: ["network_identity", "network_payee"],
    d: "Only 5 network-scope features, used only in R2 and the FedShield + PSI arm: in how many other banks the same hashed PAN / Aadhaar / mobile appears, and how many banks pay the same payee. In production these come from private set intersection.",
    ex: "net_n_other_banks_pan = count(distinct bank_id) with the same pan_hash − 1" },
  { k: "contract", t: "Assemble, split, contract", c: "#d55181", build: ["assemble", "write"],
    d: "One row per account × date (138 features + derived ratios), then splits (T1/T2 train with 5 ring-grouped folds, fold 4 = validation; T3 holdout; T4 test), a frozen contract with hashes, and 11 checks.",
    ex: "recent_vs_base_amt = (sum_cr_30 + sum_dr_30) / ((sum_cr_180 + sum_dr_180) / 6 + 1)" },
];
const CHECKS = ["y binary, no nulls on eligible rows", "y null on the test date", "no label or fold columns among features", "one row per (account, date)",
  "splits cover every feature row", "every feature has a scope", "each ring in a single fold", "each customer in one bank", "positives in every bank × fold", "positives in validation", "positives in the holdout"];
const HOW: Record<string, string[]> = {
  raw: ["Five banks each hold their own D1 core banking, D3 digital and D4 lending tables, partitioned by month.", "Nothing is pooled: every later step runs per bank, and per snapshot date, on that bank's rows only.", "Deccan and Swift have no session feed; that is declared, not imputed."],
  asof: ["Pick a snapshot date T (T1, T2, T3 for training and holdout, T4 for test).", "Keep only what was known strictly before T: transactions in the 180 days before T, flags and sessions before T.", "30, 90 and 180-day windows are cut from that slice, so the same account gets fresh features at every T."],
  tx: ["One DuckDB query per (date, bank) chunk, checkpointed so a crash resumes where it stopped.", "Counts, sums, distinct counterparties and active days per window; shares of round amounts, night, cash, UPI.", "Pass-through: how much money that came in left again within 24 or 48 hours."],
  ctx: ["Account and customer profile as of T.", "Sessions and devices: active calls, screen share, new payees; NaN plus has_sessions = 0 where a bank has no feed.", "Alerts, complaints and liens before T (existence only); loans, FDs, mandates, EMI bounces."],
  graph: ["Within one bank only: payees and devices shared with accounts flagged as mules in the 6 months before T.", "Branch prior mule rate, and how many own-bank payers each payee has.", "Strictly time-gated, so a later flag never leaks into an earlier row."],
  net: ["Five network-scope features: in how many other banks the same hashed PAN, Aadhaar or mobile appears, and how many banks pay the same payee.", "Used only in R2 and the FedShield + PSI arm.", "In production these counts come from private set intersection: no bank sees another bank's identifiers."],
  contract: ["Join everything into one row per account × snapshot (138 features plus derived ratios).", "Split: T1/T2 train in 5 ring-grouped folds (fold 4 = validation), T3 holdout, T4 test.", "Freeze a contract with hashes and run 11 checks; the build fails if any one fails."],
};

/** Rows from 5 bank tables flow into one account × snapshot row; the current step's segment fills. */
function ProcAnim({ i, color }: { i: number; color: string }) {
  const t = useT(`p${i}`, 2600);
  const W = 640, H = 250, RX = 400, RW = 210;
  const ys = FIH_BANKS.map((_, j) => 22 + j * 42);
  const segW = RW / STEPS.length;
  const k = STEPS[i].k;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" className="w-full" style={{ maxHeight: 250 }} role="img" aria-label="Bank tables feeding one account by snapshot row">
      {FIH_BANKS.map((b, j) => {
        const c = BANK_COLOR[b], y = ys[j];
        return <g key={b}>
          <text x={18} y={y + 19} fontSize={11} fontWeight={600} fill={c}>{short(b)}</text>
          {[0, 1, 2, 3].map((q) => <rect key={q} x={90 + q * 34} y={y + 4} width={30} height={22} rx={3} fill={c} opacity={i === 0 ? 0.15 + 0.6 * seg(t, q * 0.15, q * 0.15 + 0.4) : 0.35} />)}
          {k === "asof" && <rect x={88 + seg(t, 0, 1) * 68} y={y + 1} width={70} height={28} rx={4} fill="none" stroke={color} strokeWidth={2.5} />}
          {k === "net" && j < 4 && <path d={`M232 ${y + 15} C256 ${y + 15} 256 ${ys[j + 1] + 15} 232 ${ys[j + 1] + 15}`} fill="none" stroke={color} strokeWidth={2} strokeDasharray="3 4" opacity={seg(t, j * 0.15, j * 0.15 + 0.4)} />}
          {i > 0 && [0, 1, 2].map((q) => {
            const u = seg(t, q * 0.2 + j * 0.04, q * 0.2 + j * 0.04 + 0.5);
            if (u <= 0 || u >= 1) return null;
            const x = 240 + (RX + segW * (i + 0.5) - 240) * u, yy = y + 15 + (H / 2 - (y + 15)) * u;
            return <circle key={q} cx={x} cy={yy} r={4.5} fill={c} />;
          })}
        </g>;
      })}
      {k === "asof" && <text x={160} y={H - 6} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)">window [T − 180d, T) slides with each snapshot</text>}
      {k === "net" && <text x={160} y={H - 6} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)">hashed ids matched across banks (PSI)</text>}
      <text x={RX + RW / 2} y={H / 2 - 26} textAnchor="middle" fontSize={11.5} fontWeight={600} fill="var(--c-ink)">one row · account × snapshot</text>
      {STEPS.map((x, j) => (
        <rect key={x.k} x={RX + j * segW} y={H / 2 - 14} width={segW - 2} height={28} rx={3} fill={j <= i ? x.c : "var(--c-raised)"} opacity={j === i ? 0.3 + 0.7 * t : j < i ? 0.85 : 1} />
      ))}
      <text x={RX + RW / 2} y={H / 2 + 34} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)">{i === STEPS.length - 1 ? "138 features + y, split and frozen" : `${i + 1} of ${STEPS.length} parts built`}</text>
    </svg>
  );
}

export function FihProcessing() {
  const [d, err] = useHow();
  const [fs, setFs] = useState<any>(null);
  const [i, setI] = useState(0);
  const [play, setPlay] = useState(false);
  useEffect(() => { get("/fstore?dataset=fih26").then(setFs).catch(() => {}); }, []);
  useEffect(() => {
    if (!play) return;
    if (i >= STEPS.length - 1) { setPlay(false); return; }
    const h = window.setTimeout(() => setI(i + 1), 3200);
    return () => window.clearTimeout(h);
  }, [play, i]);
  useArrows(STEPS.length, setI, () => setPlay(false));
  const fam = useMemo(() => { const m: Record<string, number> = {}; for (const f of fs?.features ?? []) m[f.family] = (m[f.family] ?? 0) + 1; return Object.entries(m).sort((a, b) => b[1] - a[1]); }, [fs]);
  if (!d) return <Loading err={err} />;
  const steps = d.build?.steps ?? {};
  const s = STEPS[i], color = s.c;
  const secs = s.build.reduce((a, k) => a + (steps[k] ?? 0), 0);
  const fmt = (x: number) => x >= 60 ? `${(x / 60).toFixed(1)} min` : `${Math.round(x)} s`;
  const lab: any[] = d.splits?.labels ?? [];
  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
      <div className="card px-4 py-3 flex items-center gap-3 flex-wrap">
        <span className="px-3 py-1.5 text-sm rounded-lg text-white" style={{ background: "#3987e5" }}>FIH26</span>
        <span className="text-xs text-ink-2">One row per <b>account × snapshot</b> · {(d.build?.rows ?? 0).toLocaleString("en-IN")} rows × {d.build?.cols ?? 150} columns · built in {Math.round((d.build?.runtime_s ?? 0) / 360) / 10} h on one PC</span>
        <div className="ml-auto flex items-center gap-2">
          <span className="text-[11px] text-ink-muted">← → to step</span>
          <button className="btn text-xs" onClick={() => setI(Math.max(0, i - 1))} disabled={i === 0}>Back</button>
          <button className="btn-primary text-xs" onClick={() => { if (i >= STEPS.length - 1) setI(0); setPlay(!play); }}>{play ? "Pause" : "▶ Play the pipeline"}</button>
          <button className="btn text-xs" onClick={() => setI(Math.min(STEPS.length - 1, i + 1))} disabled={i >= STEPS.length - 1}>Next</button>
        </div>
      </div>
      <Rail steps={STEPS} i={i} color={color} onPick={(j) => { setI(j); setPlay(false); }} />
      <div key={s.k} className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[1fr_1.3fr] gap-3 overflow-y-auto" style={{ animation: "fadein .35s ease both" }}>
        <div className="card p-5 flex flex-col min-h-0">
          <div className="text-[11px] uppercase tracking-wider" style={{ color }}>Step {i + 1} of {STEPS.length}</div>
          <h2 className="text-xl font-semibold mt-1">{s.t}</h2>
          <p className="text-sm text-ink-2 mt-2 leading-relaxed">{s.d}</p>
          <div className="mt-4 text-sm"><div className="label mb-1.5">How it works</div>
            <ol className="space-y-1.5">{HOW[s.k].map((h, j) => <li key={j} className="flex gap-2 text-ink-2 leading-relaxed" style={{ animation: `fadein .4s ease ${j * 0.12}s both` }}>
              <span className="w-5 h-5 shrink-0 rounded-full grid place-items-center text-[10px] font-semibold text-white mt-0.5" style={{ background: color }}>{j + 1}</span>{h}</li>)}</ol></div>
          {s.k === "contract" && <div className="mt-4"><div className="label mb-1.5">Checks (all passed)</div>
            <ul className="grid grid-cols-1 xl:grid-cols-2 gap-x-3 gap-y-1">{CHECKS.map((c) => <li key={c} className="text-xs text-ink-2">✓ {c}</li>)}</ul></div>}
          <div className="mt-auto pt-4 text-xs"><span className="label">Formula (fedshield/fih26/formulas.py)</span>
            <pre className="mt-1 text-[11px] bg-raised rounded-md p-2 whitespace-pre-wrap">{s.ex}</pre></div>
        </div>
        <div className="card p-5 min-h-0 flex flex-col gap-4">
          <div className="flex items-stretch gap-2 text-[11px]">
            <div className="flex-1 rounded-lg border border-line px-3 py-2"><div className="text-ink-muted">Comes from</div><div className="font-medium truncate">{i > 0 ? `${i}. ${STEPS[i - 1].t}` : "each bank's own tables"}</div></div>
            <div className="self-center text-ink-muted">→</div>
            <div className="flex-1 rounded-lg px-3 py-2 text-white" style={{ background: color }}><div className="opacity-80">This step</div><div className="font-semibold truncate">{i + 1}. {s.t}</div></div>
            <div className="self-center text-ink-muted">→</div>
            <div className="flex-1 rounded-lg border border-line px-3 py-2"><div className="text-ink-muted">Feeds</div><div className="font-medium truncate">{i < STEPS.length - 1 ? `${i + 2}. ${STEPS[i + 1].t}` : "federated training"}</div></div>
          </div>
          <ProcAnim i={i} color={color} />
          <div><div className="label mb-2">Real timings from this run</div>
            {s.build.length ? <div className="grid grid-cols-2 xl:grid-cols-3 gap-3">
              <div className="rounded-lg bg-raised p-3"><div className="text-[11px] text-ink-muted">Step total</div><div className="text-2xl font-semibold tabular-nums mt-0.5">{fmt(secs)}</div></div>
              {s.build.map((k) => <div key={k} className="rounded-lg bg-raised p-3"><div className="text-[11px] text-ink-muted">{k.replace(/_/g, " ")}</div><div className="text-xl font-semibold tabular-nums mt-0.5">{steps[k] != null ? fmt(steps[k]) : "—"}</div></div>)}
            </div> : <p className="text-sm text-ink-muted">No compute of its own: this step defines what the next ones read.</p>}
          </div>
          {s.k === "tx" && fam.length > 0 && <div><div className="label mb-1.5">138 features by family</div>
            <div className="flex flex-wrap gap-1.5">{fam.map(([k, v]) => <span key={k} className="text-[11px] px-2 py-0.5 rounded-full border border-line">{k} · <b>{v}</b></span>)}</div></div>}
          {s.k === "contract" && <div><div className="label mb-1.5">Rows and mules per date and bank (mules / rows)</div>
            <table className="data w-full"><thead><tr><th>Bank</th>{["T1", "T2", "T3"].map((x) => <th key={x} className="text-right">{x}</th>)}</tr></thead>
              <tbody>{FIH_BANKS.map((b) => (
                <tr key={b}><td><span className="inline-block w-2 h-2 rounded-full mr-1.5" style={{ background: BANK_COLOR[b] }} />{short(b)}</td>
                  {["T1", "T2", "T3"].map((x) => { const r = lab.find((z) => z.snap === x && z.bank_id === b); return <td key={x} className="text-right tabular-nums">{r ? `${r.pos} / ${(r.n / 1000).toFixed(0)}k` : "—"}</td>; })}</tr>))}</tbody></table>
            <div className="text-[11px] text-ink-muted mt-1">{d.splits?.n_rings ? `Folds grouped by ring (${d.splits.n_rings.toLocaleString("en-IN")} groups; largest ${d.splits.largest_ring} accounts); ${pct(d.splits.pos_share_multi_bank_rings, 0)} of training mules sit in rings spanning 2+ banks. Hashes: holdout ${d.manifest?.holdout_hash} · val ${d.manifest?.val_hash}` : ""}</div></div>}
        </div>
      </div>
    </div>
  );
}

// =====================================================================================================
// 4 · What it achieves: honest wins and losses on the FIH26 holdout
// =====================================================================================================
export function FihProof() {
  const [d, err] = useHow();
  const [sim, setSim] = useState<any>(null);
  useEffect(() => { get("/simulator?scenario=arrest&seed=0").then((x) => setSim(x.summary)).catch(() => {}); }, []);
  if (!d) return <Loading err={err} />;
  const comp: any[] = d.comparison ?? [];
  const row = (b: string) => comp.find((r) => r.bank === MK(b)) ?? {};
  const sig = (ci?: string) => { const m = (ci ?? "").match(/\[(-?[\d.]+),\s*(-?[\d.]+)\]/); return m ? (+m[1] > 0 ? 1 : +m[2] < 0 ? -1 : 0) : 0; };
  const maxPR = Math.max(...FIH_BANKS.map((b) => Math.max(...["L", "F", "FP", "R1"].map((k) => d.metrics[MK(b)]?.[k]?.auprc ?? 0))));
  const all = d.metrics.ALL ?? {};
  const pools = sim ? [
    { k: "Caught by both", v: sim.both, c: GOOD }, { k: "Only with FedShield", v: sim.rescued, c: FED },
    { k: "Only by the bank alone", v: sim.local_only, c: LOCAL }, { k: "Missed by both", v: sim.neither, c: "var(--c-axis)" }] : [];
  const tot = pools.reduce((a, x) => a + x.v, 0) || 1;
  return (
    <div className="h-full overflow-y-auto pr-1 grid grid-cols-1 xl:grid-cols-2 gap-3 content-start">
      <Card title="1 · Ahead of working alone at all 5 banks, clearly at 2" sub="Holdout PR-AUC per bank (31 May 2025 → mules flagged Mar–Sep 2025), with the 95% bootstrap interval of the gain F − L. Random guessing scores the mule rate (~0.2%).">
        <div className="space-y-3">
          {FIH_BANKS.map((b) => { const m = d.metrics[MK(b)] ?? {}, r = row(b), s = sig(r["F-L_ci"]); return (
            <div key={b}>
              <div className="text-sm font-medium mb-1 flex items-center gap-2" style={{ color: BANK_COLOR[b] }}>{BANKS[b]?.name}
                <span className={`text-xs ${s > 0 ? "text-good" : s < 0 ? "text-critical" : "text-ink-muted"}`}>{r["F-L"] != null ? `${r["F-L"] >= 0 ? "+" : ""}${r["F-L"].toFixed(3)} ${r["F-L_ci"]}` : ""} · {s > 0 ? "clear gain" : s < 0 ? "clear loss" : "not significant"}</span></div>
              <div className="space-y-0.5"><HBar v={m.L?.auprc} max={maxPR} color={LOCAL} label="Bank alone" /><HBar v={m.F?.auprc} max={maxPR} color={FED} label="FedShield" /><HBar v={m.FP?.auprc} max={maxPR} color={PSI} label="FedShield + PSI" /><HBar v={m.R1?.auprc} max={maxPR} color={POOL} label="Pooled (reference)" /></div>
            </div>); })}
        </div>
      </Card>
      <div className="grid gap-3 content-start">
        <Card title="2 · It ranks mules well" sub="ROC-AUC (1.0 perfect, 0.5 random; independent of how rare mules are) and the share of a bank's mules in its riskiest 5% of accounts">
          <table className="w-full text-xs"><thead className="text-ink-muted"><tr><th className="text-left font-normal py-1">Bank</th><th className="text-right font-normal">Alone</th><th className="text-right font-normal">FedShield</th><th className="text-right font-normal">Pooled</th><th className="text-right font-normal">Top 5%: alone → FedShield</th></tr></thead>
            <tbody>{FIH_BANKS.map((b) => { const m = d.metrics[MK(b)] ?? {}; return (
              <tr key={b} className="border-t border-line"><td className="py-1" style={{ color: BANK_COLOR[b] }}>{short(b)}</td>
                <td className="text-right tabular-nums">{num(m.L?.auc)}</td><td className="text-right tabular-nums font-semibold">{num(m.F?.auc)}</td><td className="text-right tabular-nums">{num(m.R1?.auc)}</td>
                <td className="text-right tabular-nums">{pct(m.L?.recall_at_5pct, 0)} → <b>{pct(m.F?.recall_at_5pct, 0)}</b></td></tr>); })}</tbody></table>
          {all.R1 && <div className="text-[11px] text-ink-muted mt-1">All banks pooled: ROC-AUC {num(all.R1.auc)}, PR-AUC {num(all.R1.auprc)}; logistic baseline PR-AUC {num(all.LR?.auprc)}.</div>}
        </Card>
        <Card title="3 · Where it does not win (stated plainly)" accent={BAD}>
          <ul className="text-[12px] text-ink-2 space-y-1.5 list-disc pl-4">
            <li><b>Sahyadri and Unnati</b>: ahead of working alone (+0.010 and +0.022 PR-AUC, Unnati +38%), but both 95% intervals just touch 0, so neither is a statistically clear gain.</li>
            <li><b>Deccan</b>: 0.034 → 0.037 (0.042 with PSI) but only 49 holdout mules; the interval includes 0 and its ROC-AUC falls 0.772 → 0.737. Its updates were left out by Gate 2; it still uses the shared model.</li>
            <li><b>PSI cross-bank features add nothing measurable</b> on top of FedShield: every FP − F interval contains 0 (best case Deccan +0.005, worst Unnati −0.008), although 89–97% of accounts carry some cross-bank signal.</li>
          </ul>
        </Card>
        <Card title="4 · Privacy and cost" accent={GOOD}>
          <div className="grid grid-cols-2 gap-2 text-[12px]">
            <div className="rounded-lg border border-line p-2"><div className="text-ink-muted text-[11px]">Customer rows shared</div><div className="font-semibold text-lg">0</div><div className="text-[11px] text-ink-muted">only masked sums per round</div></div>
            <div className="rounded-lg border border-line p-2"><div className="text-ink-muted text-[11px]">PSI check (real DH-PSI)</div><div className="font-semibold text-lg">{d.psi_cost?.identical ? "identical" : "differs"}</div><div className="text-[11px] text-ink-muted">{d.psi_cost?.pairs} bank-pair × identifier runs vs hashed join</div></div>
            <div className="rounded-lg border border-line p-2"><div className="text-ink-muted text-[11px]">PSI cost per identifier</div><div className="font-semibold text-lg">{d.psi_cost?.bytes_per_id} B</div><div className="text-[11px] text-ink-muted">{d.psi_cost?.seconds_per_id} s, pure Python</div></div>
            <div className="rounded-lg border border-line p-2"><div className="text-ink-muted text-[11px]">Federated training</div><div className="font-semibold text-lg">{d.fit_minutes} min</div><div className="text-[11px] text-ink-muted">300 trees, secure aggregation on</div></div>
          </div>
        </Card>
        {sim && <Card title="5 · Every holdout mule, honestly counted" sub={`All ${tot.toLocaleString("en-IN")} holdout mules, at each bank's own alert line (FedShield vs the bank alone)`}>
          <div className="flex h-4 rounded-full overflow-hidden">{pools.map((p) => <div key={p.k} title={`${p.k}: ${p.v}`} style={{ width: `${(p.v / tot) * 100}%`, background: p.c }} />)}</div>
          <div className="grid grid-cols-2 gap-x-3 gap-y-0.5 mt-2 text-[11.5px]">{pools.map((p) => <div key={p.k} className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-sm" style={{ background: p.c }} />{p.k}<span className="ml-auto tabular-nums">{p.v.toLocaleString("en-IN")}</span></div>)}</div>
          <p className="text-[11px] text-ink-muted mt-1.5">Alert lines are set on each bank's validation slice for the best F1, so most mules sit below them; the ranking measures above count every mule.</p>
        </Card>}
      </div>
    </div>
  );
}
