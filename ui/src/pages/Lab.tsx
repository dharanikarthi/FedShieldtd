import { useEffect, useState } from "react";
import { BANKS, BANK_COLOR, bn } from "../api";
import { Section } from "../components/ui";
import { BankMark, CountUp, useStepper } from "../components/motion";
import { Icon } from "../components/icons";

// Every number below is replayed from a real run: results/nfpc_full.json (byzantine),
// results/trust.json (polarity, gates, flip) and results/bankops.json (prior shift, ladder).
type St = "ok" | "bad" | "out" | "warn" | "fix";
type Step = { t: string; c: string; s: Record<string, St>; m: { label: string; v: number; fmt: "auprc" | "pct" | "x" }; side?: [string, string][]; packets?: boolean };
type Scenario = { key: string; title: string; icon: string; q: string; steps: Step[]; takeaway: string };
const B = ["Bank-A", "Bank-B", "Bank-C"];
const OK = { "Bank-A": "ok", "Bank-B": "ok", "Bank-C": "ok" } as Record<string, St>;

const SCENARIOS: Scenario[] = [
  {
    key: "poison", title: "A member bank turns malicious", icon: "shield",
    q: "What happens when one bank deliberately sends poisoned updates?",
    takeaway: "Without the gates one bad member drags the network down to 0.698. With them it is excluded in the same round and the model stays at 0.776.",
    steps: [
      { t: "Normal round", c: "Three banks send masked histograms. The shared model scores 0.779 AUC-PR on held-out accounts.", s: OK, m: { label: "Network AUC-PR", v: 0.779, fmt: "auprc" }, packets: true },
      { t: `${BANKS["Bank-C"].short} flips its labels`, c: "Its mules are reported as legitimate and vice versa: the classic label-flipping attack. The masks hide whose update is whose, so the server cannot simply look.", s: { ...OK, "Bank-C": "bad" }, m: { label: "Network AUC-PR", v: 0.779, fmt: "auprc" }, packets: true },
      { t: "Gates off: the network is poisoned", c: "The poisoned update is summed in. AUC-PR falls to 0.698 at every bank, including the honest ones.", s: { ...OK, "Bank-C": "bad" }, m: { label: "Network AUC-PR, gates off", v: 0.698, fmt: "auprc" },
        side: [["Aster", "0.702"], ["Banyan", "0.688"], ["Cedar Co-op", "0.720"]] },
      { t: "Gate 2: peer probe", c: "Each update is tried on the other members' validation data. Honest banks score 0.73 and 0.70; the attacker's update scores 0.016, 15 robust deviations below.", s: { ...OK, "Bank-C": "warn" }, m: { label: "Attacker's peer AUC-PR", v: 0.016, fmt: "auprc" },
        side: [["Aster", "0.735"], ["Banyan", "0.705"], ["Cedar Co-op", "0.016 ✕"]] },
      { t: "Excluded, model protected", c: "The update is dropped for this round. The network keeps 0.776, and the scaled-gradient attack (0.028 without gates) is stopped the same way.", s: { ...OK, "Bank-C": "out" }, m: { label: "Network AUC-PR, gates on", v: 0.776, fmt: "auprc" }, packets: true },
    ],
  },
  {
    key: "wave", title: "A scam wave hits one bank", icon: "pulse",
    q: "Can a bank see a surge in mules before anyone confirms a single case?",
    takeaway: "The unlabelled-score estimate (8.6%) tracks the true rate (7.9%) with zero confirmations, so the response can start before any case is confirmed.",
    steps: [
      { t: "Steady state", c: `${BANKS["Bank-C"].name}'s mule rate on validation is 2.85%. Drift indicators are flat (PSI 0.006).`, s: OK, m: { label: "Estimated mule rate", v: 0.033, fmt: "pct" } },
      { t: "The wave starts", c: "A new scam recruits mules at three times the usual rate. True rate: 7.94%. Confirmed cases arrive much later.", s: { ...OK, "Bank-C": "warn" }, m: { label: "True mule rate (unknown to the bank)", v: 0.0794, fmt: "pct" } },
      { t: "Detected without labels", c: "An EM estimate of the mule rate from the scores alone reads 8.62%: 3.0× validation. The ladder moves Cedar from stable to act.", s: { ...OK, "Bank-C": "bad" }, m: { label: "Estimated mule rate (no labels)", v: 0.0862, fmt: "pct" },
        side: [["Aster if hit", "2.4× → act"], ["Banyan if hit", "2.7× → act"], ["Cedar Co-op", "3.0× → act"]] },
      { t: "Step 1: recalibrate (minutes)", c: "Probabilities are refitted to the new rate. Ranking is unchanged, so no retraining is needed for the alert queue to stay meaningful.", s: { ...OK, "Bank-C": "fix" }, m: { label: "Calibration error after refit", v: 0.004, fmt: "auprc" } },
      { t: "Step 2: a gated federated round", c: "A new round is trained with the network. It is released only if no bank's validation AUC-PR drops (the rollback rule).", s: OK, m: { label: "Release rule", v: 1, fmt: "x" }, packets: true },
    ],
  },
  {
    key: "join", title: "A bank joins with mis-coded labels", icon: "bank",
    q: "What if a new member's core system writes Y/N the other way round?",
    takeaway: "The mistake is caught before training, the bank is never flipped silently, and after it confirms, Cedar's own AUC-PR rises to 0.817.",
    steps: [
      { t: "Onboarding check", c: "Before joining, the network model scores the new bank's labelled accounts. Honest labels give AUC 0.94.", s: { ...OK, "Bank-C": "warn" }, m: { label: "Polarity AUC (honest file)", v: 0.942, fmt: "auprc" } },
      { t: "Inverted labels found", c: "This file scores AUC 0.058 (95% CI 0.042–0.078): far below chance, the signature of reversed coding.", s: { ...OK, "Bank-C": "bad" }, m: { label: "Polarity AUC (mis-coded file)", v: 0.058, fmt: "auprc" } },
      { t: "Not flipped automatically", c: "A deliberate attacker looks the same, so the bank must confirm. Until then the gates keep it out (peer AUC-PR 0.016).", s: { ...OK, "Bank-C": "out" }, m: { label: "Network AUC-PR without Cedar", v: 0.7775, fmt: "auprc" }, packets: true },
      { t: "Bank confirms, flip applied", c: "The flipped labels still go through every gate. They pass: peer AUC-PR 0.776.", s: { ...OK, "Bank-C": "fix" }, m: { label: "Cedar's peer AUC-PR after flip", v: 0.776, fmt: "auprc" } },
      { t: "Rejoined", c: "Cedar's own accounts: 0.787 → 0.817 AUC-PR. Network: 0.783.", s: OK, m: { label: "Cedar Co-op's own AUC-PR", v: 0.817, fmt: "auprc" }, packets: true },
    ],
  },
];

const ST_STYLE: Record<St, { ring: string; label: string }> = {
  ok: { ring: "var(--c-line)", label: "honest" }, bad: { ring: "#d03b3b", label: "attacking" },
  warn: { ring: "#c98a00", label: "under check" }, out: { ring: "#d03b3b", label: "excluded" }, fix: { ring: "#199e70", label: "corrected" },
};

export default function Lab() {
  const [k, setK] = useState(0);
  const sc = SCENARIOS[k];
  const st = useStepper(sc.steps.length, 3200);
  useEffect(() => { st.reset(); }, [k]);
  const step = sc.steps[st.i];
  return (
    <div className="space-y-5">
      <div className="grid md:grid-cols-3 gap-3">
        {SCENARIOS.map((s, i) => (
          <button key={s.key} onClick={() => setK(i)} aria-pressed={i === k}
            className={`card text-left p-4 transition-all hover:-translate-y-0.5 hover:shadow-md ${i === k ? "ring-2 ring-brand border-brand" : ""}`}>
            <div className="flex items-center gap-2"><Icon name={s.icon} className="text-brand" /><span className="font-semibold text-sm">{s.title}</span></div>
            <div className="text-xs text-ink-2 mt-1.5">{s.q}</div>
          </button>
        ))}
      </div>

      <Section title={sc.title} sub="Replayed step by step from a real experiment run. Nothing here is mocked."
        right={
          <div className="flex items-center gap-2">
            <button className="btn text-xs" onClick={() => st.go(st.i - 1)} disabled={st.i === 0} aria-label="Previous step">←</button>
            <button className="btn-primary text-xs inline-flex items-center gap-1" onClick={st.playing ? st.pause : st.play}>
              <Icon name="play" size={12} />{st.playing ? "Pause" : st.i === sc.steps.length - 1 ? "Replay" : "Play"}
            </button>
            <button className="btn text-xs" onClick={() => st.go(st.i + 1)} disabled={st.i === sc.steps.length - 1} aria-label="Next step">→</button>
          </div>
        }>
        <ol className="flex gap-1 mb-5" aria-label="Steps">
          {sc.steps.map((s, i) => (
            <li key={i} className="flex-1">
              <button onClick={() => st.go(i)} className="w-full text-left group" aria-current={i === st.i}>
                <div className="h-1 rounded-full bg-raised overflow-hidden">
                  <div className="h-full bg-brand" style={{ width: i < st.i ? "100%" : i === st.i ? "100%" : "0%", transition: "width .5s" }} />
                </div>
                <div className={`text-[11px] mt-1.5 truncate ${i === st.i ? "text-ink font-medium" : "text-ink-muted group-hover:text-ink-2"}`}>{i + 1}. {s.t}</div>
              </button>
            </li>
          ))}
        </ol>
        <div className="grid grid-cols-12 gap-5 items-center">
          <div className="col-span-12 lg:col-span-7"><Network step={step} id={`${sc.key}-${st.i}`} /></div>
          <div className="col-span-12 lg:col-span-5 space-y-4">
            <div key={`${sc.key}-${st.i}`} className="animate-[fadein_.5s_ease-out]">
              <div className="label">Step {st.i + 1} of {sc.steps.length}</div>
              <h3 className="text-lg font-semibold mt-0.5">{step.t}</h3>
              <p className="text-sm text-ink-2 mt-1.5 leading-relaxed">{step.c}</p>
            </div>
            <Metric key={`m-${sc.key}-${st.i}`} m={step.m} />
            {step.side && (
              <div className="grid grid-cols-3 gap-2">
                {step.side.map(([a, b]) => <div key={a} className="rounded-md bg-raised px-2 py-1.5"><div className="text-[11px] text-ink-muted truncate">{a}</div><div className="text-sm font-medium tabular-nums">{b}</div></div>)}
              </div>
            )}
          </div>
        </div>
        {st.i === sc.steps.length - 1 && (
          <div className="mt-5 rounded-lg border border-good/40 bg-good/5 p-3 text-sm flex gap-2"><Icon name="check" className="text-good mt-0.5" />{sc.takeaway}</div>
        )}
      </Section>
    </div>
  );
}

function Metric({ m }: { m: Step["m"] }) {
  const big = m.fmt === "x"
    ? <span className="text-good">Held until no bank regresses</span>
    : m.fmt === "pct" ? <CountUp to={m.v * 100} decimals={2} suffix="%" ms={900} /> : <CountUp to={m.v} decimals={3} ms={900} />;
  const w = m.fmt === "pct" ? Math.min(1, m.v / 0.1) : m.fmt === "auprc" ? m.v : 1;
  return (
    <div className="rounded-lg border border-line p-3">
      <div className="label">{m.label}</div>
      <div className="text-3xl font-semibold mt-1">{big}</div>
      {m.fmt !== "x" && <div className="mt-2 h-2 rounded-full bg-raised overflow-hidden"><div className="h-full rounded-full bg-brand" style={{ width: `${w * 100}%`, transition: "width .9s cubic-bezier(.2,.7,.2,1)" }} /></div>}
    </div>
  );
}

function Network({ step, id }: { step: Step; id: string }) {
  const pos: Record<string, [number, number]> = { "Bank-A": [100, 60], "Bank-B": [100, 200], "Bank-C": [440, 130] };
  const agg: [number, number] = [270, 130];
  return (
    <svg viewBox="0 0 520 260" className="w-full" role="img" aria-label="Network state">
      {B.map((b) => {
        const s = step.s[b]; const [x, y] = pos[b];
        const out = s === "out";
        return (
          <g key={b}>
            <path id={`ln-${id}-${b}`} d={`M${x},${y} L${agg[0]},${agg[1]}`} stroke={out ? "#d03b3b" : "var(--c-axis)"} strokeWidth={1.5} strokeDasharray={out ? "5 5" : undefined} opacity={out ? 0.6 : 1} />
            {step.packets && !out && [0, 1].map((j) => (
              <circle key={j} r={5} fill={s === "bad" ? "#d03b3b" : BANK_COLOR[b]}>
                <animateMotion dur="1.2s" begin={`${j * 0.6}s`} repeatCount="indefinite"><mpath href={`#ln-${id}-${b}`} /></animateMotion>
              </circle>
            ))}
            {out && <text x={(x + agg[0]) / 2} y={(y + agg[1]) / 2 - 8} textAnchor="middle" fontSize={18} fill="#d03b3b" fontWeight={700}>✕</text>}
          </g>
        );
      })}
      <circle cx={agg[0]} cy={agg[1]} r={42} fill="var(--c-surface)" stroke="var(--c-ink)" strokeWidth={1.5} />
      <text x={agg[0]} y={agg[1] - 3} textAnchor="middle" fontSize={11} fontWeight={600} fill="var(--c-ink)">Secure</text>
      <text x={agg[0]} y={agg[1] + 12} textAnchor="middle" fontSize={11} fontWeight={600} fill="var(--c-ink)">aggregator</text>
      {B.map((b) => {
        const s = step.s[b]; const [x, y] = pos[b];
        const ring = ST_STYLE[s].ring;
        return (
          <g key={`n${b}`} transform={`translate(${x - 64},${y - 32})`} style={{ transition: "opacity .4s" }} opacity={s === "out" ? 0.55 : 1}>
            <rect width={128} height={64} rx={12} fill="var(--c-surface)" stroke={ring} strokeWidth={s === "ok" ? 1 : 2.5} style={{ transition: "stroke .4s" }} />
            {s !== "ok" && <rect width={128} height={64} rx={12} fill="none" stroke={ring} strokeWidth={2} opacity={0.5}><animate attributeName="opacity" values="0.6;0;0.6" dur="1.6s" repeatCount="indefinite" /></rect>}
            <g transform="translate(8,14)"><BankMark mono={BANKS[b].mono} color={BANK_COLOR[b]} size={30} /></g>
            <text x={44} y={28} fontSize={11.5} fontWeight={600} fill="var(--c-ink)">{bn(b, true)}</text>
            <text x={44} y={43} fontSize={9.5} fill={s === "ok" ? "var(--c-muted)" : ring}>{ST_STYLE[s].label}</text>
          </g>
        );
      })}
    </svg>
  );
}
