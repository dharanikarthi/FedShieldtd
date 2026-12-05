import { useEffect, useState } from "react";
import { session } from "../api";
import { LogoSlot, RbiLogo } from "../components/Brand";

// "Running it in India": how FedShield would be deployed over INFINET (deployment proposal; the prototype runs
// every node on one machine). Banks train locally; only masked bucket totals, sketches, peer scores and trees travel.
const FIH = ["Sahyadri National", "Meridian", "Unnati SFB", "Deccan Urban Co-op", "Swift Payments"];
const NFPC = ["Bank A", "Bank B", "Bank C"];
const COLORS = ["#3987e5", "#d95926", "#199e70", "#9b59d0", "#c2a000"];

const STEPS = [
  { k: "local", t: "Each bank trains inside its own data centre", d: "The FedShield node sits behind the bank's firewall, reads the bank's own data, and computes per-bucket error totals for the current tree. Customer data never leaves." },
  { k: "up", t: "Only masked totals go up, over INFINET", d: "Each bank adds pairwise random masks that cancel only when every bank's numbers are added, then sends the table over INFINET (encrypted, closed to the public internet)." },
  { k: "sum", t: "The coordinator adds them, and sees only the network total", d: "Masks cancel, leaving network-wide bucket totals. Gate 2 has already left out any bank whose update fails on the others' data. The coordinator picks the best split and builds the tree." },
  { k: "down", t: "The same tree goes back to every bank", d: "The finished tree (questions and leaf values, no data) is sent back over INFINET. All banks now hold the same model; repeat for the next tree (300 in total)." },
];

const TRAVELS = [
  ["Masked bucket totals (gradient / hessian per feature bin)", "a few hundred KB per tree"],
  ["Quantile sketches (to agree bucket edges), once", "per feature, no rows"],
  ["Peer-check scores (Gate 2), once", "one number per bank"],
  ["The finished trees (split questions + leaf values)", "the shared model"],
];
const NEVER = ["Customer names, ids, KYC", "Account numbers", "Transactions or balances", "Mule labels or case files", "Any one bank's own totals"];

function Diagram({ banks, step, tick }: { banks: string[]; step: number; tick: number }) {
  const W = 980, H = 400, n = banks.length;
  const bx = 30, bw = 230, gap = (H - 40) / n, bh = Math.min(56, gap - 10);
  const netX = 330, netW = 300, cx = 740, cw = 210, cy = H / 2 - 70, ch = 140;
  const y = (i: number) => 20 + i * gap + (gap - bh) / 2;
  const phase = (tick % 40) / 40;  // packet position 0..1
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-full" role="img" aria-label="Banks train locally; only masked totals and trees travel over INFINET">
      <defs>
        <linearGradient id="net" x1="0" x2="1"><stop offset="0" stopColor="#1f3b7a" /><stop offset="1" stopColor="#274b96" /></linearGradient>
        <pattern id="grid" width="16" height="16" patternUnits="userSpaceOnUse"><path d="M16 0H0V16" fill="none" stroke="rgba(255,255,255,.08)" strokeWidth="1" /></pattern>
      </defs>
      {/* INFINET band */}
      <rect x={netX} y={10} width={netW} height={H - 20} rx={18} fill="url(#net)" />
      <rect x={netX} y={10} width={netW} height={H - 20} rx={18} fill="url(#grid)" />
      <text x={netX + netW / 2} y={36} textAnchor="middle" fill="#fff" fontSize="17" fontWeight="700">INFINET</text>
      <text x={netX + netW / 2} y={54} textAnchor="middle" fill="rgba(255,255,255,.75)" fontSize="11">closed banking network · run by IFTAS for RBI</text>
      <text x={netX + netW / 2} y={H - 24} textAnchor="middle" fill="rgba(255,255,255,.7)" fontSize="10.5">encrypted (mutual TLS) · not the public internet</text>
      {/* coordinator */}
      <rect x={cx} y={cy} width={cw} height={ch} rx={14} fill="var(--c-surface)" stroke={step === 2 ? "#3987e5" : "var(--c-line)"} strokeWidth={step === 2 ? 3 : 1.5} />
      <text x={cx + cw / 2} y={cy + 28} textAnchor="middle" fontSize="14" fontWeight="700" fill="var(--c-ink)">FedShield coordinator</text>
      <text x={cx + cw / 2} y={cy + 46} textAnchor="middle" fontSize="10.5" fill="var(--c-ink-2)">hosted by RBIH / IFTAS</text>
      <text x={cx + cw / 2} y={cy + 74} textAnchor="middle" fontSize="11" fill="var(--c-ink)">Σ masked totals → masks cancel</text>
      <text x={cx + cw / 2} y={cy + 92} textAnchor="middle" fontSize="11" fill="var(--c-ink)">Gate 2 · quorum ≥ 3 banks</text>
      <text x={cx + cw / 2} y={cy + 110} textAnchor="middle" fontSize="11" fill="var(--c-ink)">best split → next tree</text>
      <text x={cx + cw / 2} y={cy + 128} textAnchor="middle" fontSize="10" fill="var(--c-ink-muted)">sees no bank's own numbers</text>
      {/* banks */}
      {banks.map((b, i) => {
        const yy = y(i), mid = yy + bh / 2, c = COLORS[i % COLORS.length];
        const active = step === 0;
        // links: bank -> coordinator through the band
        const path = `M${bx + bw},${mid} C${netX + 40},${mid} ${netX + netW - 40},${cy + ch / 2} ${cx},${cy + ch / 2}`;
        const up = step === 1, down = step === 3;
        const t = down ? 1 - phase : phase;
        const px = (1 - t) ** 3 * (bx + bw) + 3 * (1 - t) ** 2 * t * (netX + 40) + 3 * (1 - t) * t * t * (netX + netW - 40) + t ** 3 * cx;
        const py = (1 - t) ** 3 * mid + 3 * (1 - t) ** 2 * t * mid + 3 * (1 - t) * t * t * (cy + ch / 2) + t ** 3 * (cy + ch / 2);
        return (
          <g key={b}>
            <path d={path} fill="none" stroke="rgba(255,255,255,.35)" strokeWidth="1.5" strokeDasharray="4 4" />
            <rect x={bx} y={yy} width={bw} height={bh} rx={10} fill="var(--c-surface)" stroke={active ? c : "var(--c-line)"} strokeWidth={active ? 2.5 : 1.2} />
            <rect x={bx} y={yy} width={6} height={bh} rx={3} fill={c} />
            <text x={bx + 16} y={yy + 20} fontSize="12.5" fontWeight="700" fill="var(--c-ink)">{b}</text>
            <text x={bx + 16} y={yy + 37} fontSize="10.5" fill="var(--c-ink-2)">🔒 data stays · local training{active ? " ●" : ""}</text>
            {(up || down) && (
              <g transform={`translate(${px},${py})`}>
                <rect x={-30} y={-9} width={60} height={18} rx={9} fill={up ? "#f2b632" : "#3ec28f"} />
                <text y={4} textAnchor="middle" fontSize="9.5" fontWeight="700" fill="#10213f">{up ? "masked Σ" : "tree #k"}</text>
              </g>
            )}
            {i === 0 && (
              <g opacity={step === 1 ? 1 : 0.45}>
                <text x={bx + bw + 8} y={yy - 2} fontSize="10" fill="#d03b3b" fontWeight="700">✕ customer data</text>
              </g>
            )}
          </g>
        );
      })}
    </svg>
  );
}

export default function Deployment() {
  const s = session();
  const fih = s?.dataset === "fih26";
  const banks = fih ? FIH : NFPC;
  const [step, setStep] = useState(0);
  const [play, setPlay] = useState(true);
  const [tick, setTick] = useState(0);
  useEffect(() => { const t = setInterval(() => setTick((x) => x + 1), 60); return () => clearInterval(t); }, []);
  useEffect(() => { if (!play) return; const t = setTimeout(() => setStep((x) => (x + 1) % STEPS.length), 4200); return () => clearTimeout(t); }, [step, play]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.closest?.("input,textarea,select")) return;
      if (e.key === "ArrowRight") { setPlay(false); setStep((x) => Math.min(x + 1, STEPS.length - 1)); }
      if (e.key === "ArrowLeft") { setPlay(false); setStep((x) => Math.max(x - 1, 0)); }
      if (e.key === " ") { e.preventDefault(); setPlay((p) => !p); }
    };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  }, []);
  const S = STEPS[step];
  return (
    <div className="h-full overflow-auto p-1">
      <div className="flex flex-wrap items-end gap-3 mb-3">
        <div>
          <h1 className="text-xl font-semibold">Running it in India: banks train at home, only the model travels over INFINET</h1>
          <p className="text-sm text-ink-2">No new network, no data lake: FedShield uses the closed banking network that already carries RTGS and NEFT messages.</p>
        </div>
        <span className="ml-auto text-[11px] px-2 py-1 rounded bg-raised text-ink-muted" title="In the prototype every bank node runs on one machine">Deployment proposal · prototype runs all nodes on one machine</span>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[1fr_330px] gap-3">
        <section className="card p-3">
          <div className="flex items-center gap-2 mb-2">
            {STEPS.map((x, i) => (
              <button key={x.k} onClick={() => { setPlay(false); setStep(i); }} className={`text-xs px-2.5 py-1 rounded-full border ${i === step ? "bg-brand text-white border-brand" : "border-line text-ink-2 hover:bg-raised"}`}>{i + 1}. {["Train locally", "Masked totals up", "Add up", "Tree down"][i]}</button>
            ))}
            <button onClick={() => setPlay((p) => !p)} className="ml-auto text-xs px-2.5 py-1 rounded border border-line hover:bg-raised">{play ? "Pause" : "Play"}</button>
            <span className="text-[10.5px] text-ink-muted">← → keys</span>
          </div>
          <div className="h-[360px]"><Diagram banks={banks} step={step} tick={tick} /></div>
          <div className="mt-2 rounded-lg bg-raised px-3 py-2"><div className="text-sm font-semibold">{step + 1}. {S.t}</div><div className="text-xs text-ink-2 mt-0.5">{S.d}</div></div>
        </section>

        <section className="card p-4 text-sm">
          <h2 className="font-semibold mb-2">What travels over INFINET</h2>
          <ul className="space-y-1.5">{TRAVELS.map(([a, b]) => <li key={a} className="flex gap-2"><span className="text-good">✓</span><span>{a}<span className="block text-[11px] text-ink-muted">{b}</span></span></li>)}</ul>
          <h2 className="font-semibold mt-4 mb-2">What never leaves the bank</h2>
          <ul className="space-y-1">{NEVER.map((a) => <li key={a} className="flex gap-2"><span className="text-critical">✕</span>{a}</li>)}</ul>
          <p className="text-[11px] text-ink-muted mt-3">Each bank's table is masked so that only the sum over all banks is readable. Scoring is local too: about 12 ms per transaction on one CPU core.</p>
        </section>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 mt-3">
        <section className="card p-4">
          <h2 className="font-semibold mb-3">Why INFINET</h2>
          <div className="flex flex-wrap items-center gap-3 mb-3">
            <LogoSlot file="infinet.png" label="INFINET" color="#1f3b7a" />
            <LogoSlot file="iftas.png" label="IFTAS" color="#0b6e6e" />
            <RbiLogo height={26} />
          </div>
          <ul className="text-sm space-y-1.5 list-disc pl-4">
            <li><b>Already there:</b> the Indian Financial Network is the closed network banks and RBI use for financial messaging.</li>
            <li><b>Run for RBI by IFTAS</b> (Indian Financial Technology &amp; Allied Services, an RBI subsidiary).</li>
            <li><b>Most public and private sector banks are already connected</b>: no new links, approvals or vendors.</li>
            <li><b>Closed and secured:</b> not the public internet, so FedShield traffic stays inside regulated infrastructure.</li>
          </ul>
        </section>
        <section className="card p-4">
          <h2 className="font-semibold mb-3">Existing systems on the same rails</h2>
          <div className="space-y-2.5">
            <LogoSlot file="sfms.png" label="SFMS" color="#5a4fcf" sub="Structured Financial Messaging System: the messaging layer banks use on INFINET" />
            <LogoSlot file="rtgs.png" label="RTGS" color="#b5422d" sub="Real-time gross settlement: high-value payments" />
            <LogoSlot file="neft.png" label="NEFT" color="#2f7d32" sub="National electronic funds transfer" />
          </div>
          <p className="text-[11px] text-ink-muted mt-3">FedShield adds one more application on the same network: a few hundred KB per tree, a few training runs a month.</p>
        </section>
        <section className="card p-4">
          <h2 className="font-semibold mb-3">Proof it works elsewhere</h2>
          <div className="flex items-center gap-3 mb-2"><LogoSlot file="swift.png" label="Swift" color="#e0312b" /><span className="text-[11px] text-ink-2">the global interbank messaging network (not the FIH26 payments bank)</span></div>
          <div className="grid grid-cols-3 gap-2 text-center my-2">
            {[["13", "global banks"], ["10M", "test transactions"], ["2×", "real-time fraud detection"]].map(([v, l]) => <div key={l} className="rounded-lg bg-raised py-2"><div className="text-lg font-bold">{v}</div><div className="text-[10.5px] text-ink-muted">{l}</div></div>)}
          </div>
          <p className="text-xs text-ink-2">Swift's 2025 trial with Google Cloud combined privacy-enhancing tech with federated learning: each bank trained locally and no customer data was shared. The collaborative model was twice as effective as single-bank models.</p>
          <p className="text-xs mt-2"><b>The gap FedShield fills:</b> those trials were cross-border and on synthetic data. Nothing equivalent exists for India's domestic banks, UPI and mule accounts, least of all for co-operative and small finance banks.</p>
        </section>
      </div>
    </div>
  );
}
