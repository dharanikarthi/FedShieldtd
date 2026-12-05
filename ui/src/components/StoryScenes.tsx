import { CSSProperties, ReactNode, useEffect, useState } from "react";
import { useStepper } from "./motion";

/* ------------------------------------------------------------------ primitives */

export type SceneStep = { t: string; d: string };

/** Animated stage with auto-play, step captions, ←/→ keys and a clickable progress bar. */
export function Scene({ steps, ms = 3200, vb, render }: { steps: SceneStep[]; ms?: number; vb: string; render: (i: number) => ReactNode }) {
  const s = useStepper(steps.length, ms);
  useEffect(() => { s.play(); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t && /INPUT|TEXTAREA|SELECT/.test(t.tagName)) return;
      if (e.key === "ArrowRight") { s.go(s.i + 1); e.preventDefault(); }
      if (e.key === "ArrowLeft") { s.go(s.i - 1); e.preventDefault(); }
      if (e.key === " ") { s.playing ? s.pause() : s.play(); e.preventDefault(); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [s.i, s.playing]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="flex flex-col gap-2.5">
      <div className="rounded-xl border border-line bg-surface overflow-hidden">
        <svg viewBox={vb} className="w-full block" style={{ maxHeight: "60vh" }} role="img" aria-label={steps[s.i].t}>{render(s.i)}</svg>
      </div>
      <div className="flex gap-1">
        {steps.map((st, k) => (
          <button key={k} onClick={() => s.go(k)} title={`${k + 1}. ${st.t}`} aria-label={`Step ${k + 1}: ${st.t}`}
            className="h-2 flex-1 rounded-full transition-all duration-500" style={{ background: k < s.i ? "var(--c-brand)" : k === s.i ? "var(--c-brand)" : "var(--c-line)", opacity: k === s.i ? 1 : k < s.i ? 0.55 : 1 }} />
        ))}
      </div>
      <div className="flex items-start gap-3">
        <div className="flex items-center gap-1 shrink-0">
          <button className="btn text-xs px-2" onClick={() => s.go(s.i - 1)} aria-label="Previous step">◀</button>
          <button className="btn-primary text-xs px-3 w-16" onClick={s.playing ? s.pause : s.play}>{s.playing ? "Pause" : s.i >= steps.length - 1 ? "Replay" : "Play"}</button>
          <button className="btn text-xs px-2" onClick={() => s.go(s.i + 1)} aria-label="Next step">▶</button>
        </div>
        <div key={s.i} className="flex-1 min-w-0" style={{ animation: "fadein .45s ease both" }}>
          <div className="text-[15px] font-semibold"><span className="text-brand tabular-nums mr-2">{s.i + 1}/{steps.length}</span>{steps[s.i].t}</div>
          <div className="text-[13px] text-ink-2 leading-relaxed mt-0.5">{steps[s.i].d}</div>
        </div>
      </div>
    </div>
  );
}

const v = (o: Record<string, string | number>) => o as unknown as CSSProperties;

/** Moves its children from one point to another (restart by changing `key`). */
function Mv({ from, to, dur = 1.1, delay = 0, loop = false, children }: { from: number[]; to: number[]; dur?: number; delay?: number; loop?: boolean; children: ReactNode }) {
  return <g style={v({ "--x0": `${from[0]}px`, "--y0": `${from[1]}px`, "--x1": `${to[0]}px`, "--y1": `${to[1]}px`, animation: `fs-move ${dur}s cubic-bezier(.5,0,.3,1) ${delay}s ${loop ? "infinite" : "1"} both` })}>{children}</g>;
}
/** Pops children in at (x, y). */
function Pop({ x = 0, y = 0, delay = 0, children }: { x?: number; y?: number; delay?: number; children: ReactNode }) {
  return <g transform={`translate(${x},${y})`}><g className="fs-box" style={{ animation: `fs-pop .55s ease-out ${delay}s both` }}>{children}</g></g>;
}
function Fade({ on, children, ms = 600 }: { on: boolean; children: ReactNode; ms?: number }) {
  return <g style={{ opacity: on ? 1 : 0, transition: `opacity ${ms}ms ease`, pointerEvents: on ? "auto" : "none" }}>{children}</g>;
}
function useTick(ms: number, on: boolean) {
  const [t, setT] = useState(0);
  useEffect(() => {
    if (!on) { setT(0); return; }
    const h = window.setInterval(() => setT((x) => x + 1), ms);
    return () => window.clearInterval(h);
  }, [on, ms]);
  return t;
}
function T({ x, y, s = 13, w = 400, a = "start", c = "var(--c-ink)", children }: { x: number; y: number; s?: number; w?: number; a?: "start" | "middle" | "end"; c?: string; children: ReactNode }) {
  return <text x={x} y={y} fontSize={s} fontWeight={w} textAnchor={a} fill={c} fontFamily="Inter, system-ui, sans-serif">{children}</text>;
}
// deterministic pseudo-random numbers so histograms look the same on every play
function rnd(seed: number) { let x = seed; return () => ((x = (x * 16807) % 2147483647) / 2147483647); }

const C = { A: "#2f6fd6", B: "#d95926", Cc: "#1f9d74", red: "#d03b3b", good: "#1f9d74", brand: "var(--c-brand)", muted: "var(--c-muted)", line: "var(--c-line)", ink: "var(--c-ink)", raised: "var(--c-raised)", surface: "var(--c-surface)" };
const BANKS = [{ n: "Bank A", c: C.A }, { n: "Bank B", c: C.B }, { n: "Bank C", c: C.Cc }];

function Coin({ r = 11 }: { r?: number }) {
  return <g><circle r={r} fill="#f2b632" stroke="#b8860b" strokeWidth={1.5} /><T x={0} y={4} s={r} w={700} a="middle" c="#6b4a00">₹</T></g>;
}
function Person({ c = C.muted, s = 1 }: { c?: string; s?: number }) {
  return <g transform={`scale(${s})`}><circle cy={-10} r={7} fill={c} /><path d="M-11 12 Q-11 -1 0 -1 Q11 -1 11 12 Z" fill={c} /></g>;
}
function Lock({ c = C.ink, s = 1 }: { c?: string; s?: number }) {
  return <g transform={`scale(${s})`}><rect x={-8} y={-3} width={16} height={12} rx={2} fill={c} /><path d="M-5 -3 V-7 a5 5 0 0 1 10 0 V-3" fill="none" stroke={c} strokeWidth={2.2} /></g>;
}
function Db({ c, s = 1 }: { c: string; s?: number }) {
  return <g transform={`scale(${s})`}><ellipse cx={0} cy={-12} rx={16} ry={5} fill={c} /><path d="M-16 -12 V12 a16 5 0 0 0 32 0 V-12" fill={c} opacity={0.75} /><ellipse cx={0} cy={0} rx={16} ry={5} fill="none" stroke="#fff" strokeOpacity={0.5} /></g>;
}
/** A small tree glyph that can grow level by level. */
function TreeGlyph({ x, y, w = 120, levels = 3, shown = 99, c = C.brand, delay = 0 }: { x: number; y: number; w?: number; levels?: number; shown?: number; c?: string; delay?: number }) {
  const out: ReactNode[] = [];
  const dy = 26;
  for (let d = 0; d < Math.min(levels, shown); d++) {
    const n = 2 ** d;
    for (let k = 0; k < n; k++) {
      const cx = x + ((k + 0.5) / n - 0.5) * w, cy = y + d * dy;
      if (d > 0) {
        const px = x + ((Math.floor(k / 2) + 0.5) / (n / 2) - 0.5) * w;
        out.push(<line key={`l${d}${k}`} x1={px} y1={cy - dy} x2={cx} y2={cy} stroke={c} strokeWidth={1.6} opacity={0.6} className="fs-box" style={{ animation: `fsin .4s ${delay + d * 0.35}s both` }} />);
      }
      out.push(<circle key={`n${d}${k}`} cx={cx} cy={cy} r={d === levels - 1 ? 3.5 : 5} fill={d === levels - 1 ? C.surface : c} stroke={c} strokeWidth={1.6} className="fs-box" style={{ animation: `fs-pop .45s ${delay + d * 0.35}s both` }} />);
    }
  }
  return <g>{out}</g>;
}

/* ------------------------------------------------------------------ 1 · problem */

export const PROBLEM_STEPS: SceneStep[] = [
  { t: "A victim is tricked into paying", d: "A fake job, investment or 'KYC update' scam: the victim sends money to an account at Bank A that a mule controls." },
  { t: "The money hops to Bank B", d: "Within minutes the mule forwards it to another mule at a different bank. To Bank A it looks like one credit and one debit." },
  { t: "…and splits across Bank C", d: "The amount is split into smaller transfers across more mule accounts, so it stays under rule thresholds." },
  { t: "Cash-out within hours", d: "The last mule withdraws cash or buys crypto. The whole chain took about six hours." },
  { t: "Each bank saw only its own hop", d: "Bank A, B and C each see one or two ordinary-looking transactions. No one sees the chain." },
  { t: "The flag comes months later", d: "A complaint eventually reaches the bank and the mule is confirmed, usually months after the money is gone." },
];

export function ProblemScene({ i }: { i: number }) {
  const nodes: [number, number][] = [[200, 200], [455, 165], [450, 255], [700, 150], [740, 230], [700, 300]];
  const edges = [[0, 1, 1], [1, 2, 1], [1, 3, 2], [2, 4, 2], [2, 5, 2]] as const;
  const bankOf = [0, 1, 1, 2, 2, 2];
  const bx = [70, 335, 600];
  const clock = ["0 min", "12 min", "45 min", "6 h", "6 h", "5 months"][i];
  return (
    <g>
      {BANKS.map((b, k) => (
        <g key={b.n} style={{ opacity: i >= 4 ? 1 : 0.95, transition: "opacity .6s" }}>
          <rect x={bx[k]} y={70} width={240} height={290} rx={16} fill={b.c} fillOpacity={0.05} stroke={b.c} strokeWidth={2} />
          <T x={bx[k] + 120} y={96} s={16} w={700} a="middle" c={b.c}>{b.n}</T>
        </g>
      ))}
      {/* victim */}
      <g transform="translate(40,200)"><Person c="#7a8aa8" s={1.4} /></g>
      <T x={40} y={245} s={12} a="middle" c={C.muted}>victim</T>
      {/* chain edges */}
      <line x1={58} y1={200} x2={nodes[0][0]} y2={nodes[0][1]} stroke={C.red} strokeWidth={2.5} className="fs-flow" />
      {edges.map(([a, b, step], k) => (
        <Fade key={k} on={i >= step}>
          <line x1={nodes[a][0]} y1={nodes[a][1]} x2={nodes[b][0]} y2={nodes[b][1]} stroke={C.red} strokeWidth={2.5} className="fs-flow" opacity={i >= 4 && bankOf[a] !== bankOf[b] ? 0.25 : 1} />
        </Fade>
      ))}
      {nodes.map(([x, y], k) => (
        <Fade key={k} on={k === 0 || i >= (k <= 2 ? 1 : 2)}>
          <g transform={`translate(${x},${y})`}>
            <circle r={16} fill={C.surface} stroke={C.red} strokeWidth={2.5} />
            <Person c={C.red} s={0.7} />
          </g>
        </Fade>
      ))}
      {/* moving money */}
      {i === 0 && <Mv key="m0" from={[58, 200]} to={nodes[0]} dur={1.4} loop><Coin /></Mv>}
      {i === 1 && <Mv key="m1" from={nodes[0]} to={nodes[1]} dur={1.3} loop><Coin /></Mv>}
      {i === 2 && <>
        <Mv key="m2" from={nodes[1]} to={nodes[3]} dur={1.3} loop><Coin r={9} /></Mv>
        <Mv key="m3" from={nodes[2]} to={nodes[4]} dur={1.3} delay={0.3} loop><Coin r={8} /></Mv>
        <Mv key="m4" from={nodes[2]} to={nodes[5]} dur={1.3} delay={0.6} loop><Coin r={8} /></Mv>
      </>}
      {/* cash out */}
      <Fade on={i >= 3}>
        <g transform="translate(900,230)">
          <rect x={-34} y={-44} width={68} height={88} rx={8} fill={C.raised} stroke={C.ink} strokeWidth={1.5} />
          <rect x={-24} y={-34} width={48} height={26} rx={3} fill="#0f1f4b" />
          <T x={0} y={-16} s={11} w={700} a="middle" c="#fff">ATM</T>
          <rect x={-18} y={10} width={36} height={6} rx={2} fill={C.ink} />
        </g>
        {[nodes[3], nodes[4], nodes[5]].map((n, k) => <line key={k} x1={n[0]} y1={n[1]} x2={866} y2={230} stroke={C.red} strokeWidth={2} className="fs-flow" opacity={i >= 4 ? 0.25 : 1} />)}
        {i === 3 && [nodes[3], nodes[4], nodes[5]].map((n, k) => <Mv key={`c${k}`} from={n} to={[900, 240]} dur={1.1} delay={k * 0.25} loop><Coin r={8} /></Mv>)}
      </Fade>
      {/* per-bank view */}
      {i === 4 && BANKS.map((b, k) => (
        <Pop key={b.n} x={bx[k] + 120} y={335} delay={k * 0.35}>
          <rect x={-108} y={-18} width={216} height={30} rx={8} fill={C.surface} stroke={b.c} />
          <T x={0} y={2} s={12} a="middle" c={b.c}>sees {k === 0 ? "1 credit, 1 debit" : k === 1 ? "2 transfers" : "3 transfers, cash-out"}: looks normal</T>
        </Pop>
      ))}
      {/* timeline */}
      <g transform="translate(70,400)">
        <line x1={0} y1={0} x2={860} y2={0} stroke={C.line} strokeWidth={4} strokeLinecap="round" />
        <line x1={0} y1={0} x2={[60, 140, 230, 330, 330, 860][i]} y2={0} stroke={i === 5 ? C.red : C.brand} strokeWidth={4} strokeLinecap="round" style={{ transition: "all 1s ease" }} />
        <circle cx={[60, 140, 230, 330, 330, 860][i]} cy={0} r={8} fill={i === 5 ? C.red : C.brand} style={{ transition: "all 1s ease" }} />
        <T x={0} y={24} s={11} c={C.muted}>payment</T>
        <T x={330} y={24} s={11} a="middle" c={C.muted}>money gone (6 h)</T>
        <T x={860} y={24} s={11} a="end" c={C.muted}>mule flagged</T>
        <T x={860} y={-14} s={15} w={700} a="end" c={i === 5 ? C.red : C.ink}>{clock}</T>
      </g>
      {i === 5 && <Pop x={500} y={40}><rect x={-230} y={-20} width={460} height={34} rx={10} fill={C.red} /><T x={0} y={3} s={14} w={600} a="middle" c="#fff">Flagged long after the money left: the loss is already final</T></Pop>}
    </g>
  );
}

/* ------------------------------------------------------------------ 2 · today */

export const TODAY_STEPS: SceneStep[] = [
  { t: "Defence 1: rules", d: "Fixed thresholds on amount and velocity. Mules learn the limits and keep every transfer just under them." },
  { t: "Defence 2: each bank's own model", d: "A model trained only on that bank's confirmed mules. A small bank has a few dozen examples: the boundary it learns is weak." },
  { t: "Defence 3: reporting after the fact", d: "Complaints and registry reports arrive weeks or months after the money moved." },
  { t: "The gap", d: "Bank C could learn from the mules Bank A and B have already seen, but sharing customer data is not allowed. That wall is what FedShield removes." },
];

export function TodayScene({ i }: { i: number }) {
  const panel = (k: number) => ({ opacity: i === 3 || i === k ? 1 : 0.28, transition: "opacity .6s" });
  const r = rnd(7);
  const dots = Array.from({ length: 90 }, () => [r() * 250, r() * 170]);
  const mules = [[200, 30], [215, 55], [185, 40], [225, 20]];
  return (
    <g>
      {/* rules */}
      <g transform="translate(30,40)" style={panel(0)}>
        <T x={0} y={0} s={16} w={700}>Rules</T>
        <rect x={0} y={20} width={280} height={240} rx={12} fill={C.raised} />
        <line x1={14} y1={80} x2={266} y2={80} stroke={C.red} strokeWidth={2} strokeDasharray="6 4" />
        <T x={266} y={72} s={11} a="end" c={C.red}>alert above ₹50,000</T>
        {[0.96, 0.98, 0.94, 0.97, 0.99, 0.95, 0.93].map((h, k) => (
          <g key={`${k}-${i}`}>
            <rect x={24 + k * 35} y={250 - h * 170} width={24} height={h * 170} rx={3} fill="#e2a33d" className="fs-bottom" style={{ animation: `fs-grow .6s ${k * 0.18}s both` }} />
            <T x={36 + k * 35} y={244 - h * 170} s={10} a="middle" c={C.good}>✓</T>
          </g>
        ))}
        <T x={140} y={285} s={12} a="middle" c={C.muted}>every mule transfer passes</T>
      </g>
      {/* own model */}
      <g transform="translate(340,40)" style={panel(1)}>
        <T x={0} y={0} s={16} w={700}>Each bank's own model</T>
        <rect x={0} y={20} width={280} height={240} rx={12} fill={C.raised} />
        <g transform="translate(15,50)">
          {dots.map(([x, y], k) => <circle key={k} cx={x} cy={y} r={3} fill={C.muted} opacity={0.5} />)}
          {mules.map(([x, y], k) => <circle key={`m${k}${i}`} cx={x} cy={y} r={5} fill={C.red} className="fs-box" style={{ animation: `fs-pop .5s ${0.3 + k * 0.2}s both` }} />)}
          <path d="M150 0 Q170 60 120 90 T190 170" fill="none" stroke={C.Cc} strokeWidth={2.5} strokeDasharray="5 4" style={{ animation: "fs-pulse 1.4s infinite" }} />
          {[[60, 120], [90, 30], [30, 70]].map(([x, y], k) => <g key={`h${k}`} transform={`translate(${x},${y})`}><circle r={5} fill="none" stroke={C.red} strokeWidth={2} strokeDasharray="2 2" /><T x={0} y={18} s={9} a="middle" c={C.red}>missed</T></g>)}
        </g>
        <T x={140} y={285} s={12} a="middle" c={C.muted}>too few mules to learn from</T>
      </g>
      {/* reporting */}
      <g transform="translate(650,40)" style={panel(2)}>
        <T x={0} y={0} s={16} w={700}>Reporting</T>
        <rect x={0} y={20} width={300} height={240} rx={12} fill={C.raised} />
        <line x1={20} y1={150} x2={280} y2={150} stroke={C.line} strokeWidth={4} />
        {[[20, "money gone", "day 0", C.red], [110, "complaint", "day 20", "#e2a33d"], [270, "mule reported", "day 150", C.muted]].map(([x, a, b, c], k) => (
          <g key={`${k}${i}`} className="fs-box" style={{ animation: `fs-pop .5s ${k * 0.5}s both` }}>
            <circle cx={x as number} cy={150} r={8} fill={c as string} />
            <T x={x as number} y={128} s={11} a="middle" w={600}>{a}</T>
            <T x={x as number} y={175} s={10} a="middle" c={C.muted}>{b}</T>
          </g>
        ))}
        <T x={150} y={285} s={12} a="middle" c={C.muted}>reaction comes after the loss</T>
      </g>
      {/* the wall */}
      <Fade on={i === 3}>
        <rect x={20} y={340} width={960} height={70} rx={14} fill={C.red} fillOpacity={0.08} stroke={C.red} />
        {BANKS.map((b, k) => <g key={b.n} transform={`translate(${120 + k * 330},375)`}><rect x={-60} y={-18} width={120} height={36} rx={8} fill={b.c} /><T x={0} y={5} s={13} w={600} a="middle" c="#fff">{b.n}</T></g>)}
        {[0, 1].map((k) => <g key={k} transform={`translate(${285 + k * 330},375)`}>
          <rect x={-8} y={-26} width={16} height={52} fill={C.ink} />
          <T x={0} y={-32} s={11} a="middle" c={C.red}>no data sharing</T>
          <Mv key={`w${k}${i}`} from={[-110, 0]} to={[-14, 0]} dur={1.2} loop><circle r={6} fill={C.red} /></Mv>
        </g>)}
      </Fade>
    </g>
  );
}

/* ------------------------------------------------------------------ 3 · what FedShield does */

export const WHAT_STEPS: SceneStep[] = [
  { t: "Customer data stays inside each bank", d: "Transactions, KYC and mule labels never leave the bank's own systems." },
  { t: "Banks send masked summaries", d: "Each bank sends small tables of numbers, scrambled with masks so that no single table can be read." },
  { t: "The masks cancel in the sum", d: "The aggregator adds the tables. The masks are built to cancel, so only the network-wide total appears." },
  { t: "One shared model is built from the totals", d: "Trees are grown from the totals alone: the aggregator never sees an account." },
  { t: "Every bank receives the shared model", d: "The finished model is sent back and runs inside each bank." },
  { t: "Better scores, earlier action", d: "Each bank scores its own accounts with reasons; the supervisor sees rings that cross banks." },
];

function Noise({ x, y, w = 80, h = 40, n = 8, live = true, c = C.muted }: { x: number; y: number; w?: number; h?: number; n?: number; live?: boolean; c?: string }) {
  const t = useTick(140, live);
  const r = rnd(t * 31 + x * 7 + y + 1);
  return <g>{Array.from({ length: n }, (_, k) => { const hh = 4 + r() * (h - 4); return <rect key={k} x={x + (k * w) / n} y={y + h - hh} width={w / n - 2} height={hh} fill={c} opacity={0.75} />; })}</g>;
}
function Bars({ x, y, vals, w = 80, h = 40, c = C.brand, delay = 0, grow = true }: { x: number; y: number; vals: number[]; w?: number; h?: number; c?: string; delay?: number; grow?: boolean }) {
  const m = Math.max(...vals);
  return <g>{vals.map((val, k) => { const hh = (val / m) * h; return <rect key={k} x={x + (k * w) / vals.length} y={y + h - hh} width={w / vals.length - 2} height={hh} fill={c} className="fs-bottom" style={grow ? { animation: `fs-grow .5s ${delay + k * 0.04}s both` } : undefined} />; })}</g>;
}

export function WhatScene({ i }: { i: number }) {
  const by = [80, 210, 340];
  const box = [500, 210];
  return (
    <g>
      {BANKS.map((b, k) => (
        <g key={b.n}>
          <rect x={40} y={by[k] - 50} width={230} height={100} rx={14} fill={b.c} fillOpacity={0.06} stroke={b.c} strokeWidth={2} />
          <T x={60} y={by[k] - 25} s={15} w={700} c={b.c}>{b.n}</T>
          <g transform={`translate(85,${by[k] + 12})`}><Db c={b.c} /></g>
          <g transform={`translate(85,${by[k] + 18})`} style={{ opacity: i === 0 ? 1 : 0.8 }}><Lock c={C.ink} s={0.9} /></g>
          {i === 0 && <circle cx={85} cy={by[k] + 10} r={30} fill="none" stroke={b.c} strokeWidth={2} className="fs-box" style={{ animation: "fs-ring 1.6s infinite" }} />}
          <Fade on={i >= 1 && i <= 2}><Noise x={140} y={by[k] - 10} w={110} h={42} live={i >= 1 && i <= 2} c={b.c} /></Fade>
          <Fade on={i >= 4}><g transform={`translate(195,${by[k] + 20})`}><TreeGlyph x={0} y={-30} w={70} levels={3} c={b.c} delay={0.2 + k * 0.2} /></g></Fade>
          <Fade on={i === 5}><Pop x={330} y={by[k]} delay={0.2 + k * 0.25}><rect x={-38} y={-15} width={76} height={30} rx={8} fill={C.surface} stroke={b.c} /><T x={0} y={5} s={12} w={600} a="middle" c={b.c}>score + why</T></Pop></Fade>
        </g>
      ))}
      {/* packets */}
      {i === 1 && by.map((y, k) => <Mv key={`p${k}`} from={[270, y]} to={[box[0] - 70, box[1]]} dur={1.4} delay={k * 0.3} loop><rect x={-16} y={-11} width={32} height={22} rx={4} fill={BANKS[k].c} /><Lock c="#fff" s={0.6} /></Mv>)}
      {i === 4 && by.map((y, k) => <Mv key={`b${k}`} from={[box[0] + 220, box[1]]} to={[290, y]} dur={1.5} delay={k * 0.25} loop><g transform="translate(0,-10)"><TreeGlyph x={0} y={0} w={30} levels={2} c={C.brand} /></g></Mv>)}
      {/* box */}
      <g transform={`translate(${box[0] - 60},${box[1] - 100})`}>
        <rect width={200} height={200} rx={18} fill={C.raised} stroke={C.ink} strokeWidth={2} />
        <T x={100} y={28} s={14} w={700} a="middle">Aggregator</T>
        <T x={100} y={46} s={11} a="middle" c={C.muted}>sees only sums</T>
        <Fade on={i === 1}><Noise x={30} y={70} w={140} h={70} n={12} live={i === 1} /></Fade>
        <Fade on={i >= 2}><Bars key={`s${i >= 2}`} x={30} y={70} w={140} h={70} vals={[3, 5, 9, 14, 11, 7, 5, 4, 6, 9, 12, 8]} c={C.brand} /></Fade>
        <Fade on={i === 2}><T x={100} y={170} s={12} w={600} a="middle" c={C.good}>masks cancelled ✓</T></Fade>
        <g transform="translate(100,100)" style={{ opacity: i === 0 ? 1 : 0, transition: "opacity .5s" }}><T x={0} y={4} s={12} a="middle" c={C.muted}>nothing received yet</T></g>
      </g>
      {/* model */}
      <Fade on={i >= 3}>
        <g transform="translate(800,120)">
          <rect x={-100} y={-20} width={200} height={180} rx={18} fill={C.brand} fillOpacity={0.06} stroke={C.brand} strokeWidth={2} />
          <T x={0} y={6} s={14} w={700} a="middle" c={C.brand}>Shared model</T>
          {i >= 3 && <TreeGlyph key={`t${i >= 3}`} x={0} y={40} w={150} levels={4} c={C.brand} />}
        </g>
        <line x1={640} y1={210} x2={700} y2={210} stroke={C.brand} strokeWidth={2.5} className="fs-flow" />
      </Fade>
      <Fade on={i === 5}>
        <g transform="translate(800,360)">
          <rect x={-110} y={-36} width={220} height={72} rx={14} fill="#d55181" fillOpacity={0.08} stroke="#d55181" />
          <T x={0} y={-10} s={13} w={700} a="middle" c="#d55181">Supervisor</T>
          {[[-60, 12], [-20, 22], [20, 8], [60, 18]].map(([x, y], k) => <circle key={k} cx={x} cy={y} r={5} fill={BANKS[k % 3].c} />)}
          <path d="M-60 12 L-20 22 L20 8 L60 18" fill="none" stroke={C.red} strokeWidth={1.6} className="fs-flow" />
        </g>
      </Fade>
    </g>
  );
}

/* ------------------------------------------------------------------ 4 · local training */

export const LOCAL_STEPS: SceneStep[] = [
  { t: "Raw export, in the bank's own format", d: "Every bank exports transactions with its own column names, codes and quirks." },
  { t: "Map to one common schema", d: "Columns are renamed and codes translated: amount, time, direction, channel, counterparty. Every bank now speaks the same language." },
  { t: "Clean the labels (Label Shield)", d: "Flags that cannot be right are removed or down-weighted: flagged before the account opened, flagged with no activity, routine investigations. A cross-validated check then catches flags the data strongly contradicts." },
  { t: "Turn transactions into account features", d: "Each account's history becomes one row of about 180 numbers: pass-through speed, counterparties, in/out balance, channels, night and burst activity." },
  { t: "Train gradient-boosted trees", d: "Trees are added one at a time, each fixing the errors of the ones before. Tested on later accounts, never on training ones." },
  { t: "A risk score with reasons", d: "Each account gets a score and the features that pushed it up: what the investigator reads." },
  { t: "But alone, each bank hits a ceiling", d: "Bank C trained on just 509 mules. Averaged over banks, local models reach 0.764 average precision. This is where federation starts." },
];

export function LocalScene({ i }: { i: number }) {
  const stages = ["Raw", "Schema", "Labels", "Features", "Model", "Score"];
  const raw = ["TRN_DT", "CR_AMT", "DR_AMT", "MOV_DESC", "TRAN_CD"];
  const clean = ["time", "amount", "direction", "counterparty", "channel"];
  const flags = [
    { ok: true, why: "" }, { ok: false, why: "flagged before account opened" }, { ok: true, why: "" },
    { ok: false, why: "no activity near the flag" }, { ok: "half", why: "routine investigation → weight 0.3" }, { ok: true, why: "" },
  ];
  const feats = [["pass-through time", "38 min", 0.92], ["counterparties (7 days)", "62", 0.84], ["money out / money in", "0.98", 0.88], ["night-time share", "46%", 0.6], ["UPI share", "81%", 0.52]] as const;
  return (
    <g>
      {/* pipeline rail */}
      {stages.map((s, k) => (
        <g key={s} transform={`translate(${90 + k * 165},40)`}>
          {k > 0 && <line x1={-140} y1={0} x2={-25} y2={0} stroke={i >= k ? C.brand : C.line} strokeWidth={3} className={i === k ? "fs-flow" : ""} style={{ transition: "stroke .5s" }} />}
          <circle r={18} fill={i > k ? C.brand : i === k ? C.surface : C.raised} stroke={i >= k ? C.brand : C.line} strokeWidth={3} style={{ transition: "all .5s" }} />
          <T x={0} y={5} s={12} w={700} a="middle" c={i > k ? "#fff" : C.ink}>{i > k ? "✓" : k + 1}</T>
          <T x={0} y={38} s={12} w={i === k ? 700 : 400} a="middle" c={i === k ? C.brand : C.muted}>{s}</T>
          {i === k && <circle r={18} fill="none" stroke={C.brand} strokeWidth={2} className="fs-box" style={{ animation: "fs-ring 1.4s infinite" }} />}
        </g>
      ))}
      <g transform="translate(40,110)">
        {/* 0 + 1: schema */}
        <Fade on={i <= 1}>
          <rect width={920} height={300} rx={14} fill={C.raised} />
          {raw.map((c, k) => (
            <g key={c} transform={`translate(${30 + k * 178},30)`}>
              <rect width={160} height={34} rx={6} fill={i >= 1 ? C.brand : "#8a6d3b"} style={{ transition: "fill .6s" }} />
              <g key={`h${i}`} style={{ animation: "fadein .5s both", animationDelay: `${k * 0.15}s` }}><T x={80} y={22} s={13} w={700} a="middle" c="#fff">{i >= 1 ? clean[k] : c}</T></g>
            </g>
          ))}
          {Array.from({ length: 6 }, (_, r) => (
            <g key={`r${r}${i}`} transform={`translate(30,${85 + r * 34})`}><g style={{ animation: `fsin .4s ${r * 0.15}s both` }}>
              {raw.map((_, k) => <rect key={k} x={k * 178} width={160} height={26} rx={4} fill={C.surface} stroke={C.line} />)}
              <T x={10} y={18} s={11} c={C.muted}>{i >= 1 ? `2025-0${(r % 9) + 1}-1${r} 10:2${r}` : `1${r}0525`}</T>
              <T x={188} y={18} s={11} c={C.muted}>{i >= 1 ? `₹${(r + 2) * 4_850}` : r % 2 ? "" : `${(r + 2) * 4850}.00`}</T>
              <T x={366} y={18} s={11} c={C.muted}>{i >= 1 ? (r % 2 ? "debit" : "credit") : r % 2 ? `${(r + 2) * 4850}` : ""}</T>
              <T x={544} y={18} s={11} c={C.muted}>{i >= 1 ? `party #${7_000 + r * 13}` : `UPI/P2A/${r}88/xx`}</T>
              <T x={722} y={18} s={11} c={C.muted}>{i >= 1 ? ["UPI", "IMPS", "UPI", "ATM", "NEFT", "UPI"][r] : ["UPC", "IPM", "UPD", "ATW", "NTD", "UPC"][r]}</T>
            </g></g>
          ))}
        </Fade>
        {/* 2: labels */}
        <Fade on={i === 2}>
          <rect width={920} height={300} rx={14} fill={C.raised} />
          <T x={30} y={34} s={14} w={700}>Accounts the bank flagged as mules</T>
          {flags.map((f, k) => (
            <g key={`f${k}${i}`} transform={`translate(${30 + (k % 3) * 295},${70 + Math.floor(k / 3) * 110})`}>
              <g style={f.ok === false ? { animation: `fs-fall .8s ${1.2 + k * 0.2}s both` } : undefined}>
                <rect width={270} height={84} rx={10} fill={C.surface} stroke={f.ok === true ? C.good : f.ok === "half" ? "#e2a33d" : C.red} strokeWidth={2} />
                <g transform="translate(30,42)"><Person c={C.red} s={0.9} /></g>
                <T x={60} y={30} s={13} w={600}>account {4100 + k * 37}</T>
                <g style={{ animation: `fsin .4s ${0.5 + k * 0.2}s both` }}>
                  <T x={60} y={54} s={12} w={600} c={f.ok === true ? C.good : f.ok === "half" ? "#b7791f" : C.red}>{f.ok === true ? "✓ clean: keep, weight 1.0" : f.ok === "half" ? "◐ keep at lower weight" : "✕ drop"}</T>
                  <T x={60} y={72} s={11} c={C.muted}>{f.why}</T>
                </g>
              </g>
            </g>
          ))}
        </Fade>
        {/* 3: features */}
        <Fade on={i === 3}>
          <rect width={920} height={300} rx={14} fill={C.raised} />
          <T x={30} y={34} s={14} w={700}>One account's 90 days</T>
          <line x1={30} y1={130} x2={400} y2={130} stroke={C.line} strokeWidth={2} />
          {Array.from({ length: 16 }, (_, k) => (
            <g key={`t${k}${i}`} style={{ animation: `fadein .3s ${k * 0.08}s both` }}>
              <rect x={40 + k * 22} y={k % 2 ? 130 : 80} width={8} height={50} rx={2} fill={k % 2 ? C.red : C.good} />
              {k % 2 === 1 && <path d={`M${44 + (k - 1) * 22} 78 q11 -16 22 0`} fill="none" stroke={C.muted} strokeWidth={1} />}
            </g>
          ))}
          <T x={30} y={205} s={11} c={C.good}>▲ money in</T><T x={130} y={205} s={11} c={C.red}>▼ money out, minutes later</T>
          <path d="M420 140 L470 140" stroke={C.brand} strokeWidth={3} markerEnd="url(#arrow)" className="fs-flow" />
          {feats.map(([n, val, w], k) => (
            <g key={`ft${k}${i}`} transform={`translate(500,${50 + k * 46})`}>
              <T x={0} y={14} s={12}>{n}</T>
              <rect x={170} y={2} width={180} height={16} rx={4} fill={C.surface} />
              <rect x={170} y={2} width={180 * w} height={16} rx={4} fill={w > 0.8 ? C.red : "#e2a33d"} className="fs-left" style={{ animation: `fs-growx .7s ${0.8 + k * 0.2}s both` }} />
              <T x={365} y={15} s={12} w={700}>{val}</T>
            </g>
          ))}
          <T x={500} y={290} s={11} c={C.muted}>5 of about 180 features shown; all are in the feature store with their formula</T>
        </Fade>
        {/* 4: train */}
        <Fade on={i === 4}>
          <rect width={920} height={300} rx={14} fill={C.raised} />
          {i === 4 && [0, 1, 2, 3].map((k) => <g key={k}><TreeGlyph x={90 + k * 130} y={60} w={100} levels={4} c={C.brand} delay={k * 0.9} /><T x={90 + k * 130} y={170} s={11} a="middle" c={C.muted}>tree {k + 1}</T></g>)}
          {i === 4 && <T x={620} y={110} s={22} w={700} c={C.muted}>…</T>}
          <g transform="translate(680,50)">
            <T x={0} y={0} s={12} w={600}>error on held-out accounts</T>
            <rect x={0} y={10} width={210} height={150} rx={6} fill={C.surface} />
            {i === 4 && <path d="M10 30 C40 90, 70 120, 110 135 S180 150, 200 152" fill="none" stroke={C.brand} strokeWidth={3} strokeDasharray="300" style={{ animation: "draw 3.5s ease both" }} />}
          </g>
          <T x={30} y={250} s={13} c={C.ink}>Gradient-boosted trees: each new tree corrects the mistakes of all previous trees.</T>
          <T x={30} y={272} s={12} c={C.muted}>Split by time: the model is always tested on accounts it never saw.</T>
        </Fade>
        {/* 5: score */}
        <Fade on={i === 5}>
          <rect width={920} height={300} rx={14} fill={C.raised} />
          <g transform="translate(180,170)">
            <path d="M-120 0 A120 120 0 0 1 120 0" fill="none" stroke={C.line} strokeWidth={20} />
            <path d="M-120 0 A120 120 0 0 1 120 0" fill="none" stroke={C.red} strokeWidth={20} strokeDasharray="377" strokeDashoffset={i === 5 ? 26 : 377} style={{ transition: "stroke-dashoffset 1.6s ease .2s" }} />
            <T x={0} y={-20} s={40} w={700} a="middle" c={C.red}>93%</T>
            <T x={0} y={20} s={12} a="middle" c={C.muted}>mule risk</T>
          </g>
          <T x={380} y={60} s={14} w={700}>Why this account scored high</T>
          {["Credits leave within 38 minutes", "62 different counterparties in 7 days", "Money out ≈ money in (98%)", "Activity concentrated at night"].map((s, k) => (
            <Pop key={`r${k}${i}`} x={380} y={95 + k * 46} delay={0.6 + k * 0.3}>
              <rect x={0} y={-16} width={420} height={34} rx={8} fill={C.surface} stroke={C.red} strokeOpacity={0.5} />
              <T x={14} y={6} s={13}>▲ {s}</T>
            </Pop>
          ))}
        </Fade>
        {/* 6: ceiling */}
        <Fade on={i === 6}>
          <rect width={920} height={300} rx={14} fill={C.raised} />
          {[["Bank A", 844, C.A], ["Bank B", 794, C.B], ["Bank C", 509, C.Cc]].map(([n, m, c], k) => (
            <g key={`b${k}${i}`} transform={`translate(${80 + k * 200},40)`}>
              <T x={60} y={0} s={14} w={700} a="middle" c={c as string}>{n}</T>
              <rect x={20} y={20} width={80} height={200} rx={6} fill={C.surface} />
              <rect x={20} y={220 - (m as number) / 4.5} width={80} height={(m as number) / 4.5} rx={6} fill={c as string} className="fs-bottom" style={{ animation: `fs-grow .8s ${k * 0.2}s both` }} />
              <T x={60} y={240} s={12} a="middle">{m} mules</T>
            </g>
          ))}
          <line x1={60} y1={100} x2={680} y2={100} stroke={C.red} strokeWidth={2} strokeDasharray="6 5" />
          <T x={690} y={96} s={13} w={700} c={C.red}>ceiling: 0.764 alone</T>
          <T x={690} y={118} s={12} c={C.muted}>more mules exist across the network,</T>
          <T x={690} y={136} s={12} c={C.muted}>but each bank only sees its own</T>
        </Fade>
      </g>
      <defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill={C.brand} /></marker></defs>
    </g>
  );
}

/* ------------------------------------------------------------------ 5 · local → federated, every step */

export const FED_STEPS: SceneStep[] = [
  { t: "Start: three separate local models", d: "Each bank has trained alone on its own accounts. Now they join the network, but the data stays where it is." },
  { t: "Join check: same features, same meaning", d: "Each bank checks its feature table against the shared contract: same 181 features, units and ranges. A label check confirms its mule flags are coded the right way round." },
  { t: "Agree on shared buckets", d: "Trees compare features in buckets. Each bank sends only its 63 cut points per feature (not values), the aggregator averages them by bank size, and everyone gets the same 64 buckets." },
  { t: "Peer check before training", d: "Each bank's labels are scored by a model from the others. A bank whose labels look reversed or random is excluded. Shown: a stress test where Bank C's labels were flipped (score 0.02 → excluded)." },
  { t: "Common starting point", d: "Banks send only two numbers each (mule count and account count, masked). The network mule rate of 2.8% becomes every tree's starting score." },
  { t: "Exchange keys for masking", d: "Every pair of banks agrees on a secret. From it, each pair makes random masks: one adds the mask, the other subtracts it. Keys are split so the round survives a bank dropping out." },
  { t: "New tree: pick a feature sample", d: "For each tree the aggregator picks 70% of the features at random. Only those features' tables will leave the banks for this tree." },
  { t: "Each bank measures its own errors", d: "On its own accounts, each bank compares the current model's prediction with the label: the gradient (how wrong) and hessian (how sure). Computed locally, never sent per account." },
  { t: "Gate: is anyone pulling the wrong way?", d: "A bank's overall error direction is compared with the others. A bank pointing clearly against the consensus is left out of this tree." },
  { t: "Summarise errors into bucket tables", d: "Each bank adds up gradients and hessians per feature bucket for the current node. Thousands of accounts become one small table." },
  { t: "Mask the tables", d: "Each bank adds its pairwise masks. The table now looks like random noise: nobody, including the aggregator, can read it." },
  { t: "Send to the aggregator", d: "About 180 KB of masked numbers per bank per node. No rows, no labels, no account IDs." },
  { t: "Add up: the masks cancel", d: "+mask from one bank and −mask from its partner cancel in the sum. Only the network total remains. Buckets with fewer than 10 accounts are merged so no small group can be singled out." },
  { t: "Choose the best split", d: "The aggregator scans every bucket of every sampled feature and picks the split with the biggest gain, e.g. 'pass-through time ≤ bucket 17'." },
  { t: "Send the rule back; banks sort their own accounts", d: "Only the rule (feature and bucket) is sent back. Each bank routes its own accounts left or right, privately." },
  { t: "Repeat for every level, then set the leaves", d: "Steps 8–15 repeat for each open node down to depth 5. Leaf values come from the summed tables: −0.1 × G ÷ (H + λ)." },
  { t: "Add the tree; repeat 60 times", d: "Banks update their own predictions with the new tree, recompute errors and start the next tree. 60 trees later the shared model is done." },
  { t: "Personalise and deploy", d: "Each bank tests the shared model and a version tuned on its own data, and keeps the better one. Result: 0.764 alone → 0.787 federated, matching pooled data (0.780) without pooling." },
];

const HV = (seed: number) => { const r = rnd(seed); return Array.from({ length: 14 }, (_, k) => 2 + 8 * Math.exp(-((k - 4 - seed % 5) ** 2) / 10) + r() * 3); };
const HA = HV(3), HB = HV(11), HC = HV(17);
const HSUM = HA.map((a, k) => a + HB[k] + HC[k]);

export function FedScene({ i }: { i: number }) {
  const by = [20, 168, 316];         // bank box tops
  const BW = 400, BH = 136;
  const AX = 570, AY = 20, AW = 410, AH = 432;
  const hist = [HA, HB, HC];
  const trees = useTick(55, i === 16);
  const treeN = i < 6 ? 0 : i < 16 ? 1 : i === 16 ? Math.min(60, 1 + trees) : 60;
  const level = i < 9 ? 0 : i <= 14 ? 1 : 5;
  const out = (k: number) => [BW + 20, by[k] + BH / 2];
  const agg = [AX, AY + 150];
  const center = (k: number) => [BW + 20, by[k] + BH / 2];
  return (
    <g>
      {/* key exchange arcs */}
      <Fade on={i === 5}>
        {[[0, 1], [1, 2], [0, 2]].map(([a, b], k) => (
          <g key={k}>
            <path d={`M20 ${by[a] + 70} C${-30 - k * 25} ${by[a] + 70}, ${-30 - k * 25} ${by[b] + 70}, 20 ${by[b] + 70}`} fill="none" stroke="#b07ad8" strokeWidth={2.5} className="fs-flow" transform="translate(16,0)" />
          </g>
        ))}
      </Fade>
      {/* banks */}
      {BANKS.map((b, k) => (
        <g key={b.n} transform={`translate(30,${by[k]})`} style={{ opacity: i === 3 && k === 2 ? 0.9 : 1 }}>
          <rect width={BW} height={BH} rx={14} fill={b.c} fillOpacity={0.05} stroke={b.c} strokeWidth={2} />
          <T x={14} y={24} s={15} w={700} c={b.c}>{b.n}</T>
          <g transform="translate(40,82)"><Db c={b.c} s={1.05} /></g>
          <T x={40} y={124} s={10} a="middle" c={C.muted}>data stays</T>

          {/* 0: local model */}
          <Fade on={i === 0}><TreeGlyph key={`l${i === 0}`} x={250} y={50} w={120} levels={3} c={b.c} delay={k * 0.3} /><T x={250} y={124} s={11} a="middle" c={C.muted}>local model, trained alone</T></Fade>
          {/* 1: contract */}
          <Fade on={i === 1}>
            {["181 features, same names", "units and ranges valid", "label coding check ✓"].map((s, j) => <Pop key={`c${j}${i}`} x={100} y={48 + j * 26} delay={0.3 + k * 0.3 + j * 0.35}><T x={0} y={0} s={12}><tspan fill={C.good} fontWeight={700}>✓ </tspan>{s}</T></Pop>)}
          </Fade>
          {/* 2: cut points */}
          <Fade on={i === 2}>
            <line x1={100} y1={70} x2={380} y2={70} stroke={C.ink} strokeWidth={1.5} />
            {Array.from({ length: 14 }, (_, j) => <line key={j} x1={100 + 280 * ((j + 1) / 15) ** (1 + k * 0.25)} x2={100 + 280 * ((j + 1) / 15) ** (1 + k * 0.25)} y1={62} y2={78} stroke={b.c} strokeWidth={2} />)}
            <T x={100} y={100} s={11} c={C.muted}>my cut points for "amount"</T>
            <Fade on={i === 2}><line x1={100} y1={118} x2={380} y2={118} stroke={C.brand} strokeWidth={1.5} style={{ animation: "fsin .4s 2.2s both" }} />
              {Array.from({ length: 14 }, (_, j) => <line key={j} x1={100 + 280 * ((j + 1) / 15) ** 1.25} x2={100 + 280 * ((j + 1) / 15) ** 1.25} y1={111} y2={125} stroke={C.brand} strokeWidth={2} style={{ animation: `fsin .3s ${2.2 + j * 0.04}s both` }} />)}
            </Fade>
          </Fade>
          {/* 4: counts */}
          <Fade on={i === 4}><T x={110} y={60} s={13}>mules: <tspan fontWeight={700}>{[844, 794, 509][k]}</tspan></T><T x={110} y={84} s={13}>accounts: <tspan fontWeight={700}>{["30,554", "26,702", "19,618"][k]}</tspan></T><T x={110} y={108} s={11} c={C.muted}>sent masked, like everything else</T></Fade>
          {/* 5: masks */}
          <Fade on={i === 5}>
            <g transform="translate(110,58)"><Lock c="#b07ad8" /></g>
            <T x={130} y={64} s={13} w={600} c="#8a4fc0">{["+r(A,B)  +r(A,C)", "−r(A,B)  +r(B,C)", "−r(A,C)  −r(B,C)"][k]}</T>
            <T x={110} y={96} s={11} c={C.muted}>secret masks: sum over all banks = 0</T>
          </Fade>
          {/* 7: gradients */}
          <Fade on={i === 7}>
            {Array.from({ length: 24 }, (_, j) => { const r = rnd(j + k * 50)(); const y = j % 7 === 0; return (
              <circle key={`g${j}${i}`} cx={100 + (j % 12) * 22} cy={55 + Math.floor(j / 12) * 26} r={7} fill={y ? C.red : C.muted} fillOpacity={0.25 + (y ? 0.6 : r * 0.4)} stroke={y ? C.red : "none"} className="fs-box" style={{ animation: `fs-pop .4s ${j * 0.04}s both` }} />); })}
            <T x={100} y={118} s={12} c={C.ink}>g = prediction − label,  h = p(1 − p)</T>
          </Fade>
          {/* 8: direction */}
          <Fade on={i === 8}>
            <g transform="translate(240,70)"><line x1={-60} y1={0} x2={60} y2={0} stroke={b.c} strokeWidth={4} markerEnd="url(#fa)" style={{ transform: `rotate(${[-8, 4, -2][k]}deg)`, transformBox: "fill-box", transformOrigin: "center" }} /></g>
            <T x={240} y={110} s={11} a="middle" c={C.muted}>my error direction</T>
          </Fade>
          {/* 9-10: histogram → mask */}
          <Fade on={i === 9 || i === 10 || i === 11}>
            {i === 9 && <Bars key={`h${k}`} x={110} y={40} w={270} h={70} vals={hist[k]} c={b.c} delay={k * 0.2} />}
            {(i === 10 || i === 11) && <Noise x={110} y={40} w={270} h={70} n={14} live c={b.c} />}
            <T x={110} y={126} s={11} c={C.muted}>{i === 9 ? "errors summed per bucket (this node)" : "masked: looks like noise"}</T>
          </Fade>
          {/* 13-14: route accounts */}
          <Fade on={i === 14}>
            {Array.from({ length: 16 }, (_, j) => { const left = (j * 7 + k) % 3 !== 0; return (
              <Mv key={`a${j}${i}`} from={[240, 70]} to={[left ? 150 + (j % 4) * 14 : 300 + (j % 4) * 14, 55 + Math.floor(j / 4) * 14]} dur={0.9} delay={0.6 + j * 0.04}><circle r={5} fill={left ? C.muted : C.red} /></Mv>); })}
            <T x={150} y={124} s={11} c={C.muted}>≤ bucket 17</T><T x={300} y={124} s={11} c={C.red}>&gt; bucket 17</T>
          </Fade>
          {/* 16: predictions update */}
          <Fade on={i === 16}><T x={110} y={60} s={13}>prediction updated with tree {treeN}</T><rect x={110} y={76} width={260} height={10} rx={5} fill={C.raised} /><rect x={110} y={76} width={260 * treeN / 60} height={10} rx={5} fill={b.c} /></Fade>
          {/* 17: personalise */}
          <Fade on={i === 17}>
            <Pop x={110} y={56} delay={k * 0.3}><T x={0} y={0} s={13}>keeps: <tspan fontWeight={700} fill={b.c}>{["tuned version", "shared model", "shared model"][k]}</tspan></T></Pop>
            <Pop x={110} y={88} delay={0.4 + k * 0.3}><TreeGlyph x={130} y={-12} w={80} levels={3} c={C.brand} /><T x={0} y={4} s={12} c={C.good}>● federated model live</T></Pop>
          </Fade>
        </g>
      ))}
      {/* stress test: reversed labels */}
      <Fade on={i === 3}>
        <g transform={`translate(30,${by[2]})`}><rect width={BW} height={BH} rx={14} fill={C.red} fillOpacity={0.1} stroke={C.red} strokeWidth={2} strokeDasharray="6 4" style={{ animation: "fs-shake .5s 1.6s 2" }} />
          <T x={BW - 14} y={24} s={12} w={700} a="end" c={C.red}>stress test: labels flipped</T></g>
      </Fade>
      {/* packets bank → aggregator */}
      {[2, 4, 11].includes(i) && [0, 1, 2].map((k) => (
        <Mv key={`up${i}${k}`} from={out(k)} to={agg} dur={1.3} delay={0.4 + k * 0.3} loop={i === 11}>
          <rect x={-18} y={-12} width={36} height={24} rx={5} fill={BANKS[k].c} /><Lock c="#fff" s={0.6} />
        </Mv>
      ))}
      {[2, 6, 14].includes(i) && [0, 1, 2].map((k) => (
        <Mv key={`dn${i}${k}`} from={agg} to={center(k)} dur={1.2} delay={i === 2 ? 2.4 + k * 0.2 : 0.3 + k * 0.2}>
          <rect x={-22} y={-12} width={44} height={24} rx={5} fill={C.brand} /><T x={0} y={4} s={10} w={700} a="middle" c="#fff">{i === 2 ? "edges" : i === 6 ? "70%" : "rule"}</T>
        </Mv>
      ))}
      {/* channel */}
      {BANKS.map((_, k) => <line key={k} x1={BW + 32} y1={by[k] + BH / 2} x2={AX} y2={AY + 150} stroke={C.line} strokeWidth={1.5} strokeDasharray="4 5" />)}

      {/* aggregator */}
      <g transform={`translate(${AX},${AY})`}>
        <rect width={AW} height={AH} rx={16} fill={C.raised} stroke={C.ink} strokeWidth={2} />
        <T x={18} y={28} s={15} w={700}>Aggregator</T>
        <T x={18} y={46} s={11} c={C.muted}>never sees a row, a label or one bank's numbers</T>
        <T x={AW - 18} y={28} s={12} w={700} a="end" c={C.brand}>tree {treeN || "–"}/60 · level {level || "–"}/5</T>

        <Fade on={i === 0}><T x={AW / 2} y={200} s={13} a="middle" c={C.muted}>waiting for members to join</T></Fade>
        <Fade on={i === 1}><g transform="translate(205,150)"><rect x={-130} y={-28} width={260} height={150} rx={10} fill={C.surface} stroke={C.line} /><T x={0} y={-6} s={13} w={700} a="middle">Shared feature contract</T>
          {["181 features · fixed names", "units, ranges, missing-value rules", "label coding Y = mule"].map((s, j) => <T key={j} x={-112} y={24 + j * 26} s={12} c={C.ink}>• {s}</T>)}</g></Fade>
        <Fade on={i === 2}>
          <T x={30} y={110} s={12} w={600}>size-weighted average of cut points</T>
          <line x1={30} y1={160} x2={380} y2={160} stroke={C.ink} strokeWidth={1.5} />
          {Array.from({ length: 14 }, (_, j) => <line key={j} x1={30 + 350 * ((j + 1) / 15) ** 1.25} x2={30 + 350 * ((j + 1) / 15) ** 1.25} y1={150} y2={170} stroke={C.brand} strokeWidth={2.5} style={{ animation: `fsin .3s ${1.6 + j * 0.05}s both` }} />)}
          <T x={30} y={200} s={12} c={C.muted}>64 shared buckets × 181 features, sent back to all</T>
        </Fade>
        <Fade on={i === 3}>
          {[["Bank A", 0.83, false, C.A], ["Bank B", 0.82, false, C.B], ["Bank C (flipped)", 0.02, true, C.Cc]].map(([n, s, rej, c], j) => (
            <g key={`p${j}${i}`} transform={`translate(30,${100 + j * 60})`}>
              <T x={0} y={14} s={13} w={600} c={c as string}>{n}</T>
              <rect x={140} y={2} width={160} height={16} rx={4} fill={C.surface} />
              <rect x={140} y={2} width={160 * (s as number)} height={16} rx={4} fill={rej ? C.red : C.good} className="fs-left" style={{ animation: `fs-growx .8s ${0.3 + j * 0.3}s both` }} />
              <T x={310} y={15} s={13} w={700} c={rej ? C.red : C.ink}>{(s as number).toFixed(2)}</T>
              <g style={{ animation: `fsin .3s ${1.4 + j * 0.2}s both` }}><T x={350} y={15} s={14} w={700} c={rej ? C.red : C.good}>{rej ? "✕" : "✓"}</T></g>
            </g>))}
          <T x={30} y={300} s={12} c={C.muted}>peer score: how well others' model ranks this bank's labels</T>
          <T x={30} y={320} s={12} c={C.red}>a flipped bank is excluded until it fixes its coding</T>
        </Fade>
        <Fade on={i === 4}>
          <g style={{ animation: "fsin .5s 1.6s both" }}>
            <T x={AW / 2} y={150} s={14} a="middle">2,147 mules ÷ 76,874 accounts</T>
            <T x={AW / 2} y={196} s={34} w={700} a="middle" c={C.brand}>2.8%</T>
            <T x={AW / 2} y={226} s={12} a="middle" c={C.muted}>starting score for every tree = log(p / (1 − p))</T>
          </g>
        </Fade>
        <Fade on={i === 5}><T x={AW / 2} y={190} s={13} a="middle" c={C.muted}>holds no keys: cannot remove any mask</T><g transform={`translate(${AW / 2},150)`}><Lock c={C.muted} s={1.6} /></g></Fade>
        <Fade on={i === 6}>
          {Array.from({ length: 20 }, (_, j) => { const on = (j * 7) % 10 < 7; return (
            <g key={`fc${j}${i}`} transform={`translate(${28 + (j % 5) * 74},${100 + Math.floor(j / 5) * 40})`}>
              <rect width={66} height={28} rx={6} fill={on ? C.brand : C.surface} stroke={on ? C.brand : C.line} style={{ animation: `fsin .3s ${j * 0.06}s both` }} />
              <T x={33} y={18} s={10} a="middle" c={on ? "#fff" : C.muted}>{`f${j * 9 + 3}`}</T>
            </g>); })}
          <T x={28} y={290} s={12} c={C.muted}>70% of features sampled for this tree</T>
        </Fade>
        <Fade on={i === 7}><T x={AW / 2} y={200} s={13} a="middle" c={C.muted}>waiting: nothing per account is ever sent</T></Fade>
        <Fade on={i === 8}>
          {[-8, 4, -2].map((d, k) => <g key={k} transform={`translate(${AW / 2},${120 + k * 50})`}><line x1={-90} y1={0} x2={90} y2={0} stroke={BANKS[k].c} strokeWidth={4} markerEnd="url(#fa)" transform={`rotate(${d})`} /></g>)}
          <T x={AW / 2} y={290} s={13} w={600} a="middle" c={C.good}>all agree → all stay in this tree</T>
          <T x={AW / 2} y={312} s={12} a="middle" c={C.muted}>an opposite arrow would be dropped for this tree</T>
        </Fade>
        <Fade on={i === 9 || i === 10}><T x={AW / 2} y={200} s={13} a="middle" c={C.muted}>waiting for masked tables…</T></Fade>
        {/* 11-13: sum */}
        <Fade on={i === 11 || i === 12}>
          {[0, 1, 2].map((k) => <g key={k} style={{ opacity: i === 12 ? 0.25 : 1, transition: "opacity 1s" }}><Noise x={40} y={80 + k * 40} w={330} h={34} n={14} live={i === 11 || i === 12} c={BANKS[k].c} /></g>)}
          <Fade on={i === 12}>
            <T x={40} y={226} s={13} w={700}>sum = network total</T>
            <Bars key={`sum${i}`} x={40} y={236} w={330} h={120} vals={HSUM} c={C.brand} delay={0.8} />
            <rect x={40 + 12 * (330 / 14)} y={330} width={2 * 330 / 14 - 2} height={26} fill={C.muted} style={{ animation: "fsin .4s 2.2s both" }} />
            <g style={{ animation: "fsin .4s 2.4s both" }}><T x={370} y={380} s={11} a="end" c={C.muted}>grey: &lt; 10 accounts, merged into its neighbour</T></g>
          </Fade>
        </Fade>
        <Fade on={i === 13}>
          <Bars x={40} y={90} w={330} h={120} vals={HSUM} c={C.brand} grow={false} />
          <path d={`M40 330 ${HSUM.map((_, k) => `L${40 + (k + 0.5) * 330 / 14} ${330 - 90 * Math.sin(Math.PI * (k + 0.5) / 14) ** 2 * (k === 9 ? 1.15 : 1)}`).join(" ")}`} fill="none" stroke={C.good} strokeWidth={2.5} strokeDasharray="600" style={{ animation: "draw 2.4s ease both" }} />
          <T x={40} y={350} s={11} c={C.muted}>gain if we split here</T>
          <rect x={40} y={86} width={3} height={250} fill={C.red} style={v({ "--x0": "0px", "--y0": "0px", "--x1": `${(9.5 / 14) * 330}px`, "--y1": "0px", animation: "fs-move 2.4s ease both" })} />
          <Pop x={40 + (9.5 / 14) * 330} y={228} delay={2.5}><rect x={-90} y={-16} width={180} height={30} rx={8} fill={C.red} /><T x={0} y={4} s={12} w={700} a="middle" c="#fff">best split: bucket 17</T></Pop>
        </Fade>
        <Fade on={i >= 14}>
          <g transform={`translate(${AW / 2},110)`}>
            {i === 14 && <TreeGlyph key="t1" x={0} y={0} w={240} levels={2} c={C.brand} />}
            {i === 15 && <TreeGlyph key="t5" x={0} y={0} w={330} levels={6} c={C.brand} />}
            {i >= 16 && <TreeGlyph key="t6" x={0} y={0} w={330} levels={6} c={C.brand} delay={-5} />}
          </g>
          <Fade on={i === 14}><T x={AW / 2} y={190} s={12} a="middle" c={C.muted}>root: "pass-through time ≤ bucket 17"</T></Fade>
          <Fade on={i === 15}><T x={AW / 2} y={300} s={12} a="middle" c={C.muted}>leaf value = −0.1 × G ÷ (H + λ), from summed tables</T></Fade>
        </Fade>
        <Fade on={i === 16}>
          <g transform="translate(30,320)">
            {Array.from({ length: 60 }, (_, k) => <rect key={k} x={(k % 30) * 12} y={Math.floor(k / 30) * 14} width={9} height={10} rx={2} fill={k < treeN ? C.brand : C.surface} stroke={C.line} strokeWidth={0.5} />)}
          </g>
          <T x={30} y={370} s={12} c={C.muted}>each square: one tree, built by repeating steps 7–16</T>
        </Fade>
        <Fade on={i === 17}>
          <g transform="translate(30,320)">
            {[["Each bank alone", 0.764, "#d95926"], ["FedShield", 0.787, C.brand], ["Pooled (not allowed)", 0.780, C.muted]].map(([n, s, c], k) => (
              <g key={`r${k}${i}`} transform={`translate(0,${k * 30})`}>
                <T x={0} y={14} s={12}>{n}</T>
                <rect x={150} y={2} width={(((s as number) - 0.7) / 0.1) * 160} height={16} rx={4} fill={c as string} className="fs-left" style={{ animation: `fs-growx .8s ${k * 0.3}s both` }} />
                <T x={150 + (((s as number) - 0.7) / 0.1) * 160 + 8} y={15} s={12} w={700}>{(s as number).toFixed(3)}</T>
              </g>))}
          </g>
        </Fade>
      </g>
      <defs><marker id="fa" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="context-stroke" /></marker></defs>
    </g>
  );
}

/* ------------------------------------------------------------------ 6 · results */

export const RESULT_STEPS: SceneStep[] = [
  { t: "Better than any bank alone", d: "Average precision on each bank's own held-out accounts: 0.764 alone → 0.787 with FedShield. Pooling all data (not allowed) gives 0.780." },
  { t: "Every bank gains, the smallest most", d: "Bank C, with the fewest mules, gains the most: it borrows patterns it could not learn alone." },
  { t: "Caught about six months earlier", d: "316 of 536 test mules are scored high before their bank flagged them, with a median head start of 180 days." },
  { t: "Precise enough to act on", d: "Flagging 2.7% of accounts: 84% of flags are mules, and 81% of mules are flagged." },
  { t: "Rings only the network can see", d: "Accounts at different banks linked by rare shared counterparties form 40 rings (853 accounts). The supervisor issues one advisory; each bank learns only its own count." },
];

export function ResultScene({ i }: { i: number }) {
  return (
    <g>
      <Fade on={i === 0}>
        {[["Each bank alone", 0.764, "#d95926"], ["FedShield", 0.787, C.brand], ["Pooled data (not allowed)", 0.780, C.muted]].map(([n, s, c], k) => (
          <g key={`a${k}${i}`} transform={`translate(${170 + k * 250},60)`}>
            <rect x={0} y={0} width={130} height={320} rx={10} fill={C.raised} />
            <rect x={0} y={320 - (((s as number) - 0.6) / 0.25) * 320} width={130} height={(((s as number) - 0.6) / 0.25) * 320} rx={10} fill={c as string} className="fs-bottom" style={{ animation: `fs-grow 1.1s ${k * 0.35}s both` }} />
            <g style={{ animation: `fsin .4s ${0.9 + k * 0.35}s both` }}><T x={65} y={300 - (((s as number) - 0.6) / 0.25) * 320} s={22} w={700} a="middle">{(s as number).toFixed(3)}</T></g>
            <T x={65} y={350} s={13} w={600} a="middle">{n}</T>
          </g>))}
        <T x={500} y={428} s={11} a="middle" c={C.muted}>average precision (AUC-PR) on held-out accounts · axis starts at 0.60 · random ≈ 0.03</T>
      </Fade>
      <Fade on={i === 1}>
        {[["Bank A", 0.018, C.A], ["Bank B", 0.020, C.B], ["Bank C", 0.034, C.Cc]].map(([n, g, c], k) => (
          <g key={`g${k}${i}`} transform={`translate(150,${90 + k * 100})`}>
            <T x={0} y={26} s={16} w={700} c={c as string}>{n}</T>
            <rect x={120} y={6} width={((g as number) / 0.04) * 560} height={34} rx={8} fill={c as string} className="fs-left" style={{ animation: `fs-growx 1s ${k * 0.3}s both` }} />
            <g style={{ animation: `fsin .4s ${1 + k * 0.3}s both` }}><T x={130 + ((g as number) / 0.04) * 560} y={30} s={18} w={700}>+{(g as number).toFixed(3)}</T></g>
          </g>))}
        <T x={150} y={400} s={12} c={C.muted}>gain in average precision on each bank's own test accounts</T>
      </Fade>
      <Fade on={i === 2}>
        <g transform="translate(80,200)">
          <line x1={0} y1={0} x2={840} y2={0} stroke={C.line} strokeWidth={5} strokeLinecap="round" />
          <circle cx={120} cy={0} r={12} fill={C.brand} />
          <T x={120} y={-24} s={14} w={700} a="middle" c={C.brand}>FedShield alert</T>
          <circle cx={740} cy={0} r={12} fill={C.red} />
          <T x={740} y={-24} s={14} w={700} a="middle" c={C.red}>bank flags the mule</T>
          <path d="M120 40 L740 40" stroke={C.good} strokeWidth={4} markerEnd="url(#ra)" strokeDasharray="700" style={{ animation: "draw 1.8s ease both" }} />
          <T x={430} y={72} s={20} w={700} a="middle" c={C.good}>≈ 180 days earlier (median)</T>
          <Mv key={`c${i}`} from={[120, 0]} to={[740, 0]} dur={2.2} loop><Coin r={10} /></Mv>
        </g>
        <T x={500} y={350} s={34} w={700} a="middle">316 of 536</T>
        <T x={500} y={380} s={13} a="middle" c={C.muted}>test mules caught before their bank flagged them</T>
      </Fade>
      <Fade on={i === 3}>
        {[["Precision", 0.84, "of flagged accounts are mules"], ["Recall", 0.81, "of mules are flagged"]].map(([n, val, sub], k) => (
          <g key={`p${k}${i}`} transform={`translate(${300 + k * 400},230)`}>
            <circle r={110} fill="none" stroke={C.line} strokeWidth={22} />
            <circle r={110} fill="none" stroke={k ? C.good : C.brand} strokeWidth={22} strokeDasharray={691} strokeDashoffset={691 * (1 - (val as number))} transform="rotate(-90)" style={{ animation: `fs-arc 1.6s ease ${k * 0.3}s both` }} />
            <T x={0} y={8} s={40} w={700} a="middle">{Math.round((val as number) * 100)}%</T>
            <T x={0} y={34} s={13} a="middle" c={C.muted}>{n}</T>
            <T x={0} y={160} s={12} a="middle" c={C.muted}>{sub}</T>
          </g>))}
        <T x={500} y={60} s={14} w={600} a="middle">while flagging only 2.7% of accounts</T>
      </Fade>
      <Fade on={i === 4}>
        {(() => {
          const pts = Array.from({ length: 12 }, (_, k) => { const a = (k / 12) * Math.PI * 2; return [330 + 150 * Math.cos(a), 230 + 150 * Math.sin(a), k % 3] as const; });
          return <g>
            {pts.map(([x, y], k) => { const [x2, y2] = pts[(k + 1) % 12]; return <line key={`l${k}${i}`} x1={x} y1={y} x2={x2} y2={y2} stroke={pts[k][2] !== pts[(k + 1) % 12][2] ? C.red : C.line} strokeWidth={2} strokeDasharray="300" style={{ animation: `draw 1s ${0.8 + k * 0.1}s both` }} />; })}
            {pts.map(([x, y, b], k) => <Pop key={`n${k}${i}`} x={x} y={y} delay={k * 0.07}><circle r={11} fill={k % 4 === 0 ? BANKS[b].c : C.surface} stroke={BANKS[b].c} strokeWidth={3} /></Pop>)}
            <T x={330} y={225} s={30} w={700} a="middle">40 rings</T>
            <T x={330} y={250} s={13} a="middle" c={C.muted}>853 accounts, all span 2+ banks</T>
            <g transform="translate(560,60)">
              <rect width={360} height={320} rx={14} fill={C.raised} />
              <T x={20} y={34} s={15} w={700} c="#d55181">Supervisor's advisory</T>
              {BANKS.map((b, k) => (
                <g key={`s${k}${i}`}>
                  <Mv from={[20, 70]} to={[20, 90 + k * 70]} dur={0.7} delay={1 + k * 0.25}><rect width={320} height={54} rx={10} fill={C.surface} stroke={b.c} strokeWidth={2} /><T x={16} y={24} s={14} w={700} c={b.c}>{b.n}</T><T x={16} y={44} s={12} c={C.ink}>{[4, 3, 5][k]} of your accounts: review and freeze</T></Mv>
                </g>))}
              <T x={20} y={310} s={11} c={C.muted}>no bank sees another bank's customers</T>
            </g>
          </g>;
        })()}
      </Fade>
      <defs><marker id="ra" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill={C.good} /></marker></defs>
    </g>
  );
}

// ================================================================== FIH26 network (5 banks). Numbers: FIH26 full run
// (reports/stage1_validation.md, reports/stage2_results.md, work/fih26/summary.json, federation.json, clusters.json).
const F5 = [
  { n: "Sahyadri", k: "Public-sector", c: "#3987e5", acc: 445906, mules: 1120, L: 0.257, F: 0.267, FP: 0.267, R1: 0.276, aucL: 0.858, aucF: 0.875, t5L: 0.58, t5F: 0.59, lift: "+0.010 [−0.002, 0.021]", sig: false, alerts: 1017 },
  { n: "Meridian", k: "Private", c: "#d95926", acc: 309327, mules: 953, L: 0.150, F: 0.163, FP: 0.160, R1: 0.159, aucL: 0.847, aucF: 0.854, t5L: 0.46, t5F: 0.48, lift: "+0.013 [0.002, 0.025]", sig: true, alerts: 870 },
  { n: "Unnati SFB", k: "Small finance", c: "#199e70", acc: 123015, mules: 254, L: 0.057, F: 0.079, FP: 0.071, R1: 0.083, aucL: 0.765, aucF: 0.805, t5L: 0.37, t5F: 0.41, lift: "+0.022 [−0.002, 0.042]", sig: false, alerts: 174 },
  { n: "Deccan UCB", k: "Urban co-op", c: "#9b59d0", acc: 56034, mules: 49, L: 0.034, F: 0.037, FP: 0.042, R1: 0.044, aucL: 0.772, aucF: 0.737, t5L: 0.35, t5F: 0.27, lift: "+0.003 [−0.044, 0.054]", sig: false, alerts: 29 },
  { n: "Swift PB", k: "Payments", c: "#c2a000", acc: 123815, mules: 516, L: 0.230, F: 0.248, FP: 0.245, R1: 0.257, aucL: 0.862, aucF: 0.869, t5L: 0.59, t5F: 0.59, lift: "+0.018 [0.000, 0.034]", sig: true, alerts: 556 },
];

export const FIH_LOCAL_STEPS: SceneStep[] = [
  { t: "Five banks, five different feeds", d: "Each bank has its own transaction partitions, customers, account snapshots and mule flags. Swift (payments bank) has no app-session data at all; Deccan (urban co-op) is small." },
  { t: "Freeze time: score as of a date T", d: "Every feature uses only data strictly before T; the label is 'first flagged as a mule from 90 days before to 120 days after T'. Train on T1 30 Sep 2024 and T2 30 Nov 2024, test once on T3 31 May 2025, score T4 31 Dec 2025 (today)." },
  { t: "138 label-free features, one contract", d: "Volumes, pass-through speed, counterparties, channels, timing, balances, devices, prior alerts, payee graph. Contract v1: 5.3 million account-dates, 9 of 9 checks passed; each ring sits in one fold, so no ring leaks across folds." },
  { t: "Each bank trains its own model", d: "Gradient-boosted trees on the bank's own accounts only, tuned on its own validation fold. The holdout date is looked at exactly once." },
  { t: "Alone, every bank hits a ceiling", d: "Holdout PR-AUC alone: Sahyadri 0.257, Meridian 0.150, Unnati 0.057, Deccan 0.034 (49 mules), Swift 0.230. Random guessing scores the mule rate, about 0.3%." },
];

export function FihLocalScene({ i }: { i: number }) {
  const X = (k: number) => 110 + k * 195;
  return (
    <g>
      {F5.map((b, k) => (
        <g key={`b${k}`} transform={`translate(${X(k)},70)`}>
          <rect x={-80} y={-30} width={160} height={60} rx={12} fill={C.surface} stroke={b.c} strokeWidth={2.5} />
          <T x={0} y={-6} s={15} w={700} a="middle" c={b.c}>{b.n}</T>
          <T x={0} y={14} s={11} a="middle" c={C.muted}>{b.k} bank</T>
        </g>))}
      <Fade on={i === 0}>
        {F5.map((b, k) => (
          <g key={`f${k}${i}`} transform={`translate(${X(k)},140)`}>
            {["transactions", "customers · accounts", "mule flags", k === 4 ? "no sessions ✕" : "app sessions"].map((r, j) => (
              <Pop key={j} x={0} y={j * 40} delay={0.15 * j + 0.1 * k}>
                <rect x={-76} y={0} width={152} height={30} rx={6} fill={j === 3 && k === 4 ? "#fdecec" : C.raised} stroke={j === 3 && k === 4 ? C.red : C.line} />
                <T x={0} y={20} s={12} a="middle" c={j === 3 && k === 4 ? C.red : C.ink}>{r}</T>
              </Pop>))}
            <T x={0} y={190} s={11} a="middle" c={C.muted}>{b.acc.toLocaleString("en-IN")} accounts</T>
          </g>))}
      </Fade>
      <Fade on={i === 1}>
        <g transform="translate(80,250)">
          <line x1={0} y1={0} x2={840} y2={0} stroke={C.line} strokeWidth={5} strokeLinecap="round" />
          {[["T1", "30 Sep 2024", "train", C.brand, 110], ["T2", "30 Nov 2024", "train", C.brand, 290], ["T3", "31 May 2025", "holdout (once)", "#d95926", 560], ["T4", "31 Dec 2025", "today: score", C.good, 800]].map(([t, dte, role, c, x], k) => (
            <Pop key={`t${k}${i}`} x={x as number} y={0} delay={k * 0.3}>
              <circle r={13} fill={c as string} />
              <T x={0} y={-26} s={16} w={700} a="middle" c={c as string}>{t}</T>
              <T x={0} y={36} s={12} a="middle">{dte}</T>
              <T x={0} y={54} s={11} a="middle" c={C.muted}>{role}</T>
            </Pop>))}
          <path d="M560 -60 L760 -60" stroke="#d95926" strokeWidth={3} strokeDasharray="6 5" />
          <T x={660} y={-70} s={12} w={600} a="middle" c="#d95926">label window: flagged Mar–Sep 2025</T>
          <T x={420} y={110} s={13} a="middle" c={C.muted}>features use data strictly before T · label = first mule flag from T − 90 days to T + 120 days</T>
        </g>
      </Fade>
      <Fade on={i === 2}>
        {[["volume & value", 0.9], ["pass-through 24/48 h", 0.8], ["counterparties", 0.7], ["devices & sessions", 0.6], ["prior alerts & flags", 0.75], ["payee graph", 0.65]].map(([n, w], k) => (
          <g key={`c${k}${i}`} transform={`translate(150,${150 + k * 34})`}>
            <T x={0} y={16} s={13} w={600}>{n}</T>
            <rect x={200} y={4} width={360 * (w as number)} height={16} rx={4} fill={C.brand} opacity={0.8} className="fs-left" style={{ animation: `fs-growx .7s ${0.2 + k * 0.15}s both` }} />
          </g>))}
        <g transform="translate(760,170)">
          <rect width={200} height={170} rx={14} fill={C.raised} />
          <T x={100} y={50} s={40} w={700} a="middle" c={C.brand}>147</T>
          <T x={100} y={74} s={12} a="middle" c={C.muted}>label-free features</T>
          <T x={100} y={112} s={22} w={700} a="middle" c={C.good}>11 / 11</T>
          <T x={100} y={134} s={12} a="middle" c={C.muted}>contract checks</T>
          <T x={100} y={156} s={11} a="middle" c={C.muted}>4.2 M account-dates</T>
        </g>
      </Fade>
      <Fade on={i === 3}>
        {F5.map((b, k) => <g key={`t${k}${i}`}><TreeGlyph x={X(k)} y={170} w={110} levels={3} c={b.c} delay={k * 0.35} /><T x={X(k)} y={300} s={12} a="middle" c={C.muted}>own data only</T></g>)}
      </Fade>
      <Fade on={i === 4}>
        {F5.map((b, k) => {
          const h = (b.L / 0.22) * 200;
          return <g key={`l${k}${i}`} transform={`translate(${X(k)},0)`}>
            <rect x={-40} y={340 - h} width={80} height={h} rx={8} fill={b.c} className="fs-bottom" style={{ animation: `fs-grow 1s ${k * 0.2}s both` }} />
            <T x={0} y={332 - h} s={15} w={700} a="middle">{b.L.toFixed(3)}</T>
            <T x={0} y={362} s={11} a="middle" c={C.muted}>{b.mules} holdout mules</T>
          </g>;
        })}
        <T x={500} y={400} s={11} a="middle" c={C.muted}>PR-AUC alone on the holdout date · full scale from 0 · random ≈ 0.002</T>
      </Fade>
    </g>
  );
}

export const FIH_RESULT_STEPS: SceneStep[] = [
  { t: "FedShield vs alone vs pooled, per bank", d: "Holdout PR-AUC. FedShield is ahead of working alone at all five banks and closes 70% of the gap to the pooled model (which no regulator would allow); at Meridian it matches it." },
  { t: "All 5 ahead, 2 clearly", d: "Lift with 95% bootstrap intervals: clear at Meridian (+0.013) and Swift (+0.018). Sahyadri and Unnati (+38%) intervals just touch 0; Deccan has only 49 mules." },
  { t: "It ranks mules well", d: "ROC-AUC rises at four banks (Unnati 0.765 → 0.805). Reviewing a bank's riskiest 5% of accounts finds 41–59% of its mules at Sahyadri, Meridian, Unnati and Swift." },
  { t: "The exceptions, honestly", d: "Gate 2 left Deccan's updates out (peer score 0.053): it still uses the shared model, but its ROC-AUC falls 0.772 → 0.737. PSI cross-bank signals cover 89–97% of accounts but add nothing measurable on top, except a small gain at Deccan." },
  { t: "Today: alerts and rings", d: "Scoring 31 Dec 2025: Sahyadri 1,017, Meridian 870, Unnati 174, Deccan 29, Swift 556 alerts. The supervisor sees 40 rings spanning 2+ banks (largest 29 accounts); each bank learns only its own count." },
];

export function FihResultScene({ i }: { i: number }) {
  const X = (k: number) => 110 + k * 195;
  return (
    <g>
      <Fade on={i === 0}>
        {F5.map((b, k) => (
          <g key={`a${k}${i}`} transform={`translate(${X(k)},0)`}>
            {([["L", "#d95926"], ["F", C.brand], ["R1", C.muted]] as const).map(([m, c], j) => {
              const v = b[m], h = (v / 0.22) * 260;
              return <g key={m}><rect x={-54 + j * 37} y={340 - h} width={32} height={h} rx={5} fill={c} className="fs-bottom" style={{ animation: `fs-grow .9s ${k * 0.15 + j * 0.1}s both` }} />
                <T x={-38 + j * 37} y={334 - h} s={10} w={700} a="middle">{v.toFixed(3)}</T></g>;
            })}
            <T x={0} y={362} s={13} w={700} a="middle" c={b.c}>{b.n}</T>
          </g>))}
        <g transform="translate(330,400)">{[["alone", "#d95926"], ["FedShield", C.brand], ["pooled (not allowed)", C.muted]].map(([n, c], k) => <g key={k} transform={`translate(${k * 130},0)`}><rect width={12} height={12} rx={2} fill={c} /><T x={18} y={11} s={11}>{n}</T></g>)}</g>
      </Fade>
      <Fade on={i === 1}>
        {F5.map((b, k) => (
          <g key={`g${k}${i}`} transform={`translate(120,${70 + k * 66})`}>
            <T x={0} y={26} s={16} w={700} c={b.c}>{b.n}</T>
            <T x={180} y={26} s={15} w={700} c={b.sig ? C.good : C.muted}>{b.lift}</T>
            <Pop x={600} y={18} delay={0.3 + k * 0.2}><rect x={0} y={-14} width={170} height={26} rx={13} fill={b.sig ? C.good : C.raised} /><T x={85} y={4} s={12} w={700} a="middle" c={b.sig ? "#fff" : C.muted}>{b.sig ? "clear gain" : "not significant"}</T></Pop>
          </g>))}
        <T x={120} y={420} s={11} c={C.muted}>FedShield − alone, holdout PR-AUC, 95% stratified bootstrap interval (1,000 resamples)</T>
      </Fade>
      <Fade on={i === 2}>
        {F5.map((b, k) => (
          <g key={`r${k}${i}`} transform={`translate(${X(k)},210)`}>
            <circle r={62} fill="none" stroke={C.line} strokeWidth={14} />
            <circle r={62} fill="none" stroke={b.c} strokeWidth={14} strokeDasharray={390} strokeDashoffset={390 * (1 - b.t5F)} transform="rotate(-90)" style={{ animation: `fs-arc 1.4s ease ${k * 0.2}s both` }} />
            <T x={0} y={6} s={24} w={700} a="middle">{Math.round(b.t5F * 100)}%</T>
            <T x={0} y={24} s={10} a="middle" c={C.muted}>in top 5%</T>
            <T x={0} y={-80} s={14} w={700} a="middle" c={b.c}>{b.n}</T>
            <T x={0} y={92} s={12} a="middle">ROC-AUC {b.aucF.toFixed(3)}</T>
            <T x={0} y={110} s={11} a="middle" c={C.muted}>alone {b.aucL.toFixed(3)} · {Math.round(b.t5L * 100)}%</T>
          </g>))}
        <T x={500} y={400} s={11} a="middle" c={C.muted}>share of each bank's holdout mules found in its riskiest 5% of accounts (FedShield) · all banks pooled ROC-AUC 0.865</T>
      </Fade>
      <Fade on={i === 3}>
        {[["Deccan · Gate 2", "Peer score 0.053 on the other banks' data (robust z −4.0): its updates were left out of training. It still receives the shared model.", "#9b59d0"],
          ["Swift · no sessions", "The session block is declared missing in the contract, yet Swift still gains clearly: PR-AUC 0.230 → 0.248 (interval 0.000 to 0.034); ROC-AUC 0.862 → 0.869.", "#c2a000"],
          ["PSI · nothing extra", "Cross-bank identifier signals cover 89–97% of accounts, but every F+PSI − F interval contains 0 (best case: Deccan +0.005). The PSI protocol matched the hashed join exactly on 30 pairs (~384 bytes, 0.046 s per identifier).", C.brand]].map(([h, txt, c], k) => (
          <Pop key={`x${k}${i}`} x={60 + k * 310} y={90} delay={k * 0.3}>
            <rect width={290} height={250} rx={14} fill={C.raised} stroke={c} strokeWidth={2} />
            <T x={18} y={38} s={16} w={700} c={c}>{h}</T>
            <foreignObject x={18} y={54} width={256} height={190}><div style={{ fontSize: 14, lineHeight: 1.45, color: "var(--c-ink-2)" }}>{txt}</div></foreignObject>
          </Pop>))}
      </Fade>
      <Fade on={i === 4}>
        {F5.map((b, k) => {
          const w = (b.alerts / 900) * 360;
          return <g key={`t${k}${i}`} transform={`translate(70,${80 + k * 56})`}>
            <T x={0} y={22} s={14} w={700} c={b.c}>{b.n}</T>
            <rect x={130} y={6} width={w} height={24} rx={6} fill={b.c} className="fs-left" style={{ animation: `fs-growx .9s ${k * 0.15}s both` }} />
            <T x={138 + w} y={24} s={14} w={700}>{b.alerts}</T>
          </g>;
        })}
        <T x={70} y={380} s={11} c={C.muted}>FedShield alerts on 31 Dec 2025 (each bank's own line, at most 1% of its accounts)</T>
        <g transform="translate(640,80)">
          <rect width={300} height={280} rx={14} fill={C.raised} />
          {Array.from({ length: 10 }, (_, k) => { const a = (k / 10) * Math.PI * 2; return [150 + 80 * Math.cos(a), 120 + 80 * Math.sin(a), k % 5] as const; }).map(([x, y, bk], k, arr) => {
            const [x2, y2] = arr[(k + 1) % arr.length];
            return <g key={`n${k}${i}`}><line x1={x} y1={y} x2={x2} y2={y2} stroke={C.line} strokeWidth={2} /><Pop x={x} y={y} delay={k * 0.08}><circle r={10} fill={F5[bk].c} /></Pop></g>;
          })}
          <T x={150} y={126} s={26} w={700} a="middle">40 rings</T>
          <T x={150} y={232} s={12} a="middle" c={C.muted}>span 2+ banks · largest 29 accounts</T>
          <T x={150} y={256} s={11} a="middle" c={C.muted}>each bank sees only its own count</T>
        </g>
      </Fade>
    </g>
  );
}

