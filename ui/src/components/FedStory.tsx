import { useEffect, useState } from "react";
import { BANK_COLOR } from "../api";

/* How three local views become one federated model, one round, with small example numbers.
   Mechanics follow fedshield/fl: contract.py (quality gate), federation.py (gates 1 and 2),
   privacy.py (X25519 pairwise masks, Shamir dropout recovery, secure sum), gbdt.py (tree). */

const B = [
  { id: "Bank-A", n: "Aster", g: 275 },
  { id: "Bank-B", n: "Banyan", g: 220 },
  { id: "Bank-C", n: "Cedar", g: 180 },
];
const M = { AB: 4817, AC: 9203, BC: 6150 };                 // pairwise masks (from X25519 shared secrets)
const SENT = [275 + M.AB + M.AC, 220 - M.AB + M.BC, 180 - M.AC - M.BC];
const TOTAL = 675;
const fmt = (v: number) => v.toLocaleString("en-IN");

type Step = { k: string; t: string; tag: string; d: JSX.Element };
const STEPS: Step[] = [
  { k: "local", tag: "inside each bank", t: "Each bank looks at its own data",
    d: <>Every bank runs the current shared model on its <b>own</b> accounts and measures how wrong it is, summed per feature bin. Example bin: <i>"over 15% of counterparties already flagged"</i>. Aster's sum is 275, Banyan's 220, Cedar's 180. <b>No account leaves the bank</b>; only these sums will, and only masked.</> },
  { k: "quality", tag: "before joining", t: "Quality gate",
    d: <>Before a bank's numbers are used, it checks its own table against the shared <b>feature contract</b>: same features, valid ranges, expected missing rates. Example: Banyan sends balances in <b>paise instead of rupees</b> (100× too large). The check fails and Banyan sits out until it fixes the feed, so one broken feed can't spoil everyone's model.</> },
  { k: "byz", tag: "every round", t: "Byzantine gates",
    d: <><b>Gate 2 (once):</b> each bank trains a small probe model; the other banks score it on their own validation accounts. A bank whose probe is far worse than the rest is left out. <b>Gate 1 (each round):</b> each bank's update is compared with the others'. If one points the opposite way (e.g. labels flipped on purpose), it sits that round out. Here all three agree (0.96, 0.94, 0.92).</> },
  { k: "keys", tag: "bank ↔ bank", t: "X25519: banks agree secrets in pairs",
    d: <>Each bank publishes a public key. Using X25519, every pair (Aster–Banyan, Aster–Cedar, Banyan–Cedar) computes the <b>same secret without ever sending it</b>. The aggregator only relays public keys, so it can't compute any secret. From each secret the pair derives a random mask: here 4,817, 9,203 and 6,150.</> },
  { k: "mask", tag: "sent, protected", t: "Each bank masks its numbers",
    d: <>Each bank adds the masks it shares, one side with +, the other with −. Aster sends 275 + 4,817 + 9,203 = <b>{fmt(SENT[0])}</b>. Banyan sends 220 − 4,817 + 6,150 = <b>{fmt(SENT[1])}</b>. Cedar sends 180 − 9,203 − 6,150 = <b>{fmt(SENT[2])}</b>. Each number alone looks like noise.</> },
  { k: "sum", tag: "at the aggregator", t: "Secure aggregation: masks cancel",
    d: <>The aggregator adds what it received: {fmt(SENT[0])} + {fmt(SENT[1])} + ({fmt(SENT[2])}) = <b>{TOTAL}</b>. Every mask appears once with + and once with −, so they cancel. It learns the <b>network total</b> (675) and nothing about any single bank's 275, 220 or 180.</> },
  { k: "shamir", tag: "if a bank drops", t: "Shamir: recovering from a dropped bank",
    d: <>If Cedar's connection fails after masking, Aster's and Banyan's masks with Cedar no longer cancel. So at the start each bank <b>splits its private key into shares</b> (Shamir secret sharing) and gives one to each peer, encrypted. Any 2 of 3 shares rebuild it. Aster and Banyan hand in their shares of Cedar's key, the aggregator removes the leftover masks and gets 275 + 220 = <b>495</b>. Cedar's own number is never revealed.</> },
  { k: "tree", tag: "back to every bank", t: "One tree for everyone, then repeat",
    d: <>From the totals of every bin and feature, the aggregator picks the best split and sends the <b>same tree to every bank</b>. Each bank updates its scores, and the next round starts from step 1. After 250 rounds, those 250 trees <b>are</b> the federated model. Finished local models are never averaged: the shared model is built tree by tree from everyone's summed signals.</> },
];

// ---------------------------------------------------------------- per-step animations, driven by time since the step began
const cl = (v: number, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const ease = (v: number) => { const x = cl(v); return x < 0.5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2; };
const seg = (t: number, a: number, b: number) => ease((t - a) / (b - a));   // 0→1 between seconds a and b
const lerp = (a: number, b: number, u: number) => a + (b - a) * u;

function useClock(key: string, loop = 9) {
  const [t, setT] = useState(0);
  useEffect(() => {
    const t0 = performance.now(); let h = 0;
    const f = (now: number) => { setT(((now - t0) / 1000) % loop); h = requestAnimationFrame(f); };
    h = requestAnimationFrame(f);
    return () => cancelAnimationFrame(h);
  }, [key, loop]);
  return t;
}

const W = 640, H = 340, AX = 320, AY = 52;
const POS = [{ x: 110, y: 236 }, { x: 320, y: 236 }, { x: 530, y: 236 }];
const PURPLE = "#7a5af5", BLUE = "#3987e5", GREEN = "#12a150", RED = "#d03b3b";

function Bank({ i, label, sub, stroke, opacity = 1, dx = 0, mono }: { i: number; label?: string; sub?: React.ReactNode; stroke?: string; opacity?: number; dx?: number; mono?: boolean }) {
  const b = B[i], p = POS[i];
  return <g transform={`translate(${p.x + dx},${p.y})`} opacity={opacity}>
    <rect x={-78} y={-32} width={156} height={64} rx={12} fill="var(--c-surface)" stroke={stroke ?? BANK_COLOR[b.id]} strokeWidth={2.5} />
    <text y={-9} textAnchor="middle" fontSize={14} fontWeight={700} fill={BANK_COLOR[b.id]}>{label ?? b.n}</text>
    <text y={13} textAnchor="middle" fontSize={12.5} fontWeight={600} fill="var(--c-ink)" fontFamily={mono ? "ui-monospace,monospace" : undefined}>{sub}</text>
  </g>;
}
function Agg({ line, color, glow }: { line: React.ReactNode; color?: string; glow?: boolean }) {
  return <g>
    <rect x={AX - 120} y={AY - 30} width={240} height={60} rx={12} fill="var(--c-surface)" stroke={glow ? BLUE : "var(--c-axis)"} strokeWidth={glow ? 2.5 : 2} />
    <text x={AX} y={AY - 7} textAnchor="middle" fontSize={14} fontWeight={600} fill="var(--c-ink)">Aggregator</text>
    <text x={AX} y={AY + 13} textAnchor="middle" fontSize={12} fill={color ?? "var(--c-muted)"} fontWeight={color ? 700 : 400}>{line}</text>
  </g>;
}
const Links = ({ dim }: { dim?: number[] }) => <>{POS.map((p, i) => <line key={i} x1={p.x} y1={p.y - 34} x2={AX} y2={AY + 30} stroke="var(--c-line)" strokeWidth={2} strokeDasharray="5 6" opacity={dim?.includes(i) ? 0.2 : 1} />)}</>;
const along = (from: { x: number; y: number }, to: { x: number; y: number }, u: number, arc = -40) => {
  const cx = (from.x + to.x) / 2, cy = Math.min(from.y, to.y) + arc;
  const v = 1 - u; return { x: v * v * from.x + 2 * v * u * cx + u * u * to.x, y: v * v * from.y + 2 * v * u * cy + u * u * to.y };
};
const scramble = (target: number, u: number, seed: number) => u >= 1 ? fmt(target) : fmt(Math.round(((Math.sin(seed * 999 + Math.floor(u * 30)) + 1) / 2) * 90000 - 20000));

/** 1 · each bank sums its own accounts: account dots drop into a bin that fills, the sum counts up. */
function Local({ t }: { t: number }) {
  return <>
    <Links />
    <Agg line="waiting: sees no rows" />
    {B.map((b, i) => {
      const p = POS[i], fill = seg(t, 0.6 + i * 0.3, 2.6 + i * 0.3);
      return <g key={i}>
        {Array.from({ length: 7 }, (_, j) => {
          const u = seg(t, 0.2 + j * 0.25 + i * 0.15, 0.8 + j * 0.25 + i * 0.15);
          return <circle key={j} cx={p.x - 45 + j * 15} cy={lerp(p.y + 70, p.y + 18, u)} r={4} fill={BANK_COLOR[b.id]} opacity={u > 0 && u < 1 ? 0.9 : u >= 1 ? 0 : 0.35} />;
        })}
        <Bank i={i} sub={fmt(Math.round(b.g * fill))} />
        <rect x={p.x - 60} y={p.y + 20} width={120} height={5} rx={2} fill="var(--c-raised)" />
        <rect x={p.x - 60} y={p.y + 20} width={120 * fill * b.g / 275} height={5} rx={2} fill={BANK_COLOR[b.id]} />
        {t > 3.4 && <text x={p.x} y={p.y + 52} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)" style={{ animation: "fsin .4s ease both" }}>🔒 accounts stay here</text>}
      </g>;
    })}
  </>;
}

/** 2 · a scanner checks each bank's table against the contract; Banyan fails (×100), shakes, sits out. */
function Quality({ t }: { t: number }) {
  return <>
    <Links dim={t > 4 ? [1] : []} />
    <Agg line={t > 4 ? "uses Aster + Cedar this round" : "feature contract: names · ranges · missing"} />
    {B.map((_, i) => {
      const p = POS[i], a = 0.4 + i * 1.1, u = seg(t, a, a + 0.9), doneI = t > a + 0.9, bad = i === 1;
      const shake = bad && doneI && t < a + 1.6 ? Math.sin(t * 60) * 4 : 0;
      return <g key={i}>
        <Bank i={i} dx={shake} stroke={bad && doneI ? RED : undefined} opacity={bad && t > 4 ? 0.45 : 1}
          sub={!doneI ? (u > 0 ? "checking…" : "waiting") : bad ? <tspan fill={RED}>✕ balances ×100</tspan> : <tspan fill={GREEN}>✓ contract ok</tspan>} />
        {u > 0 && u < 1 && <rect x={p.x - 78 + 156 * u - 2} y={p.y - 34} width={4} height={68} fill={BLUE} opacity={0.7} />}
        {bad && t > 4 && <g style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both", transformBox: "fill-box", transformOrigin: "center" }}><rect x={p.x - 40} y={p.y + 38} width={80} height={20} rx={5} fill={RED} /><text x={p.x} y={p.y + 52} textAnchor="middle" fontSize={11} fontWeight={800} fill="#fff">SITS OUT</text></g>}
      </g>;
    })}
  </>;
}

/** 3 · each bank's update is an arrow; they swing into agreement; a consensus arrow forms at the aggregator. */
function Byz({ t }: { t: number }) {
  const start = [-70, 35, 80], target = [-16, -22, -12], u = seg(t, 0.6, 2.8);
  return <>
    <Links />
    <Agg line={t > 3.2 ? "consensus direction ✓ all agree" : "comparing directions…"} color={t > 3.2 ? GREEN : undefined} glow={t > 3.2} />
    {t > 3.2 && <g transform={`translate(${AX + 140},${AY})`} style={{ animation: "fsin .4s ease both" }}><line x1={-22} y1={0} x2={22} y2={-8} stroke={GREEN} strokeWidth={4} markerEnd="url(#fs-g)" /></g>}
    {B.map((_, i) => {
      const p = POS[i], ang = lerp(start[i], target[i], u), ok = t > 3.2;
      return <g key={i}>
        <Bank i={i} sub={ok ? <tspan fill={GREEN}>agree {[0.96, 0.94, 0.92][i]}</tspan> : t > 0.6 ? "update direction…" : "probe model ✓"} />
        <g transform={`translate(${p.x},${p.y - 62}) rotate(${ang})`}><line x1={-26} y1={0} x2={26} y2={0} stroke={ok ? GREEN : "#c98500"} strokeWidth={4} markerEnd={ok ? "url(#fs-g)" : "url(#fs-o)"} /></g>
      </g>;
    })}
    {t > 4.5 && <text x={AX} y={H - 6} textAnchor="middle" fontSize={11} fill="var(--c-muted)" style={{ animation: "fsin .4s ease both" }}>An arrow pointing the other way (e.g. flipped labels) would sit this round out.</text>}
  </>;
}

/** 4 · public keys go up and are relayed to peers; each pair then derives the same secret mask. */
function Keys({ t }: { t: number }) {
  const pairs: [number, number, number][] = [[0, 1, M.AB], [0, 2, M.AC], [1, 2, M.BC]];
  const up = seg(t, 0.3, 1.6), down = seg(t, 1.9, 3.2);
  return <>
    <Links />
    <Agg line="relays public keys only" color={t > 1.6 && t < 3.2 ? PURPLE : undefined} />
    {B.map((_, i) => <Bank key={i} i={i} sub={t < 3.4 ? "public key ↑" : <tspan fill={PURPLE}>secrets derived</tspan>} />)}
    {/* public keys up */}
    {up > 0 && up < 1 && POS.map((p, i) => { const q = along({ x: p.x, y: p.y - 34 }, { x: AX, y: AY + 30 }, up, 0); return <g key={i} transform={`translate(${q.x},${q.y})`}><circle r={11} fill={PURPLE} /><text y={4} textAnchor="middle" fontSize={9} fontWeight={700} fill="#fff">pk</text></g>; })}
    {/* relayed down to the other two banks */}
    {down > 0 && down < 1 && POS.flatMap((_, i) => POS.map((q, j) => {
      if (i === j) return null;
      const r = along({ x: AX, y: AY + 30 }, { x: q.x + (i - j) * 12, y: q.y - 34 }, down, 0);
      return <g key={`${i}${j}`} transform={`translate(${r.x},${r.y})`}><circle r={8} fill={BANK_COLOR[B[i].id]} /><text y={3} textAnchor="middle" fontSize={7} fontWeight={700} fill="#fff">pk</text></g>;
    }))}
    {/* pair arcs draw in */}
    {pairs.map(([a, b, m], j) => {
      const p = POS[a], q = POS[b], my = j === 1 ? 336 : 308, u = seg(t, 3.4 + j * 0.5, 4.2 + j * 0.5);
      if (u <= 0) return null;
      return <g key={j}>
        <path d={`M${p.x},${p.y + 32} Q${(p.x + q.x) / 2},${my} ${q.x},${q.y + 32}`} fill="none" stroke={PURPLE} strokeWidth={2.5} pathLength={1} strokeDasharray="1" strokeDashoffset={1 - u} />
        {u >= 1 && <text x={(p.x + q.x) / 2} y={(p.y + 32 + my) / 2 + 16} textAnchor="middle" fontSize={11} fontWeight={700} fill={PURPLE} style={{ animation: "fsin .3s ease both" }}>🔑 {fmt(m)}</text>}
      </g>;
    })}
  </>;
}

/** 5 · each bank's true number gets its masks added and scrambles into noise. */
function Mask({ t }: { t: number }) {
  const tags = ["+4,817 +9,203", "−4,817 +6,150", "−9,203 −6,150"];
  return <>
    <Links />
    <Agg line="nothing received yet" />
    {B.map((b, i) => {
      const p = POS[i], a = 0.6 + i * 1.2, slide = seg(t, a, a + 0.7), sc = seg(t, a + 0.7, a + 1.8);
      return <g key={i}>
        <Bank i={i} mono sub={sc <= 0 ? fmt(b.g) : <tspan fill={sc >= 1 ? "var(--c-ink)" : "var(--c-muted)"}>{scramble(SENT[i], sc, i + 1)}</tspan>} />
        {slide > 0 && sc < 1 && <text x={p.x + lerp(110, 0, slide)} y={p.y + 52} textAnchor="middle" fontSize={11.5} fontWeight={700} fill={PURPLE} opacity={1 - sc}>{tags[i]}</text>}
        {sc >= 1 && <text x={p.x} y={p.y + 52} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)" style={{ animation: "fsin .3s ease both" }}>looks like noise</text>}
      </g>;
    })}
  </>;
}

/** 6 · masked numbers fly up, the sum is written out, the masks cancel, the total pops. */
function Sum({ t }: { t: number }) {
  const fly = seg(t, 0.3, 1.8);
  return <>
    <Links />
    <Agg line={t < 4.6 ? "adding…" : <tspan>total = <tspan fontSize={15}>{TOTAL}</tspan></tspan>} color={t >= 4.6 ? GREEN : undefined} glow={t >= 4.6} />
    {B.map((_, i) => <Bank key={i} i={i} mono sub={fmt(SENT[i])} opacity={fly > 0 && fly < 1 ? 0.6 : 1} />)}
    {fly > 0 && fly < 1 && POS.map((p, i) => { const q = along({ x: p.x, y: p.y - 34 }, { x: AX, y: AY + 30 }, fly, -20); return <g key={i} transform={`translate(${q.x},${q.y})`}><rect x={-34} y={-10} width={68} height={20} rx={6} fill={BANK_COLOR[B[i].id]} /><text y={4} textAnchor="middle" fontSize={10} fontWeight={700} fill="#fff" fontFamily="ui-monospace,monospace">{fmt(SENT[i])}</text></g>; })}
    {t > 1.9 && <g transform={`translate(${AX},${AY + 70})`} fontSize={12} fontFamily="ui-monospace,monospace" style={{ animation: "fsin .4s ease both" }}>
      <text textAnchor="middle" fill="var(--c-ink)">275 + 220 + 180</text>
      {[["+4,817", "−4,817"], ["+9,203", "−9,203"], ["+6,150", "−6,150"]].map(([a, b], j) => {
        const on = t > 2.6 + j * 0.5, gone = t > 3.9;
        return on && <g key={j} transform={`translate(${(j - 1) * 120},24)`} opacity={gone ? 0.35 : 1} style={{ animation: "fsin .3s ease both" }}>
          <text textAnchor="middle" fill={PURPLE}>{a} {b}</text>
          {gone && <line x1={-48} y1={-4} x2={48} y2={-4} stroke={RED} strokeWidth={2} />}
          {gone && <text y={16} textAnchor="middle" fontSize={10} fill={GREEN}>= 0</text>}
        </g>;
      })}
    </g>}
  </>;
}

/** 7 · Cedar drops; its key shares (given out at the start) come back from Aster and Banyan and rebuild its key. */
function Shamir({ t }: { t: number }) {
  const off = t > 0.8, give = seg(t, 1.4, 2.6), back = seg(t, 3.0, 4.3), built = t > 4.4;
  const C = POS[2];
  return <>
    <Links dim={off ? [2] : []} />
    {off && t < 1.6 && <line x1={C.x} y1={C.y - 34} x2={AX} y2={AY + 30} stroke={RED} strokeWidth={3} opacity={Math.sin(t * 20) > 0 ? 1 : 0.2} />}
    <Agg line={built ? "Cedar's key rebuilt → A + B = 495" : back > 0 ? "collecting shares (2 of 3)…" : off ? "Cedar's masks don't cancel!" : "waiting for 3 banks"} color={built ? GREEN : off ? RED : undefined} glow={built} />
    <Bank i={0} sub={give >= 1 && back <= 0 ? "holds a share of C" : "275 (masked)"} />
    <Bank i={1} sub={give >= 1 && back <= 0 ? "holds a share of C" : "220 (masked)"} />
    <Bank i={2} sub={off ? <tspan fill={RED}>✕ offline</tspan> : "180 (masked)"} opacity={off ? 0.4 : 1} stroke={off ? RED : undefined} />
    {/* replay: Cedar's key split into shares at set-up */}
    {give > 0 && give < 1 && [0, 1].map((j) => { const q = along({ x: C.x, y: C.y }, { x: POS[j].x, y: POS[j].y }, give, -70); return <text key={j} x={q.x} y={q.y} textAnchor="middle" fontSize={18}>🧩</text>; })}
    {give > 0 && give < 1 && <text x={C.x} y={C.y + 54} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)">(shares were handed out at the start)</text>}
    {back > 0 && back < 1 && [0, 1].map((j) => { const q = along({ x: POS[j].x, y: POS[j].y - 34 }, { x: AX, y: AY + 30 }, back, -10); return <text key={j} x={q.x} y={q.y} textAnchor="middle" fontSize={18}>🧩</text>; })}
    {built && <text x={AX + 150} y={AY + 6} textAnchor="middle" fontSize={22} style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both", transformBox: "fill-box", transformOrigin: "center" }}>🔑</text>}
  </>;
}

/** 8 · a tree grows at the aggregator, a copy flies to every bank, and the round counter runs to 250. */
function Tree({ t }: { t: number }) {
  const g1 = seg(t, 0.3, 1.2), g2 = seg(t, 1.1, 2.1), fly = seg(t, 2.4, 3.6), rounds = Math.max(1, Math.round(lerp(1, 250, seg(t, 3.8, 6.8))));
  const tree = (s: number, u1: number, u2: number) => <g transform={`scale(${s})`}>
    <circle r={6} fill={BLUE} />
    {[[-26, 26], [26, 26]].map(([x, y], j) => <g key={j}><line x1={0} y1={0} x2={x * u1} y2={y * u1} stroke={BLUE} strokeWidth={2.5} />{u1 >= 1 && <circle cx={x} cy={y} r={5} fill={BLUE} />}
      {[[-14, 22], [14, 22]].map(([a, b], k) => <g key={k}><line x1={x} y1={y} x2={x + a * u2} y2={y + b * u2} stroke={BLUE} strokeWidth={2} />{u2 >= 1 && <circle cx={x + a} cy={y + b} r={4} fill={k ? RED : GREEN} />}</g>)}</g>)}
  </g>;
  return <>
    <Links />
    <Agg line={t < 3.8 ? "best split → new tree" : `round ${rounds} of 250`} color={t >= 3.8 ? BLUE : undefined} glow />
    <g transform={`translate(${AX + 160},${AY - 22})`}>{tree(0.9, g1, g2)}</g>
    {B.map((_, i) => <Bank key={i} i={i} sub={fly >= 1 ? <tspan fill={GREEN}>✓ same tree · scores updated</tspan> : "waiting"} />)}
    {fly > 0 && fly < 1 && POS.map((p, i) => { const q = along({ x: AX, y: AY + 30 }, { x: p.x, y: p.y - 40 }, fly, -10); return <g key={i} transform={`translate(${q.x},${q.y - 20})`}>{tree(0.45, 1, 1)}</g>; })}
    {t > 6.9 && <text x={AX} y={H - 6} textAnchor="middle" fontSize={11.5} fontWeight={600} fill={BLUE} style={{ animation: "fsin .4s ease both" }}>250 trees = the federated model</text>}
  </>;
}

function Diagram({ k }: { k: string; tick?: number }) {
  const t = useClock(k);
  const S: Record<string, (p: { t: number }) => JSX.Element> = { local: Local, quality: Quality, byz: Byz, keys: Keys, mask: Mask, sum: Sum, shamir: Shamir, tree: Tree };
  const C = S[k] ?? Local;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-full" role="img" aria-label={`Animation: ${k}`}>
      <defs>
        <marker id="fs-g" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill={GREEN} /></marker>
        <marker id="fs-o" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#c98500" /></marker>
      </defs>
      <C t={t} />
    </svg>
  );
}

export default function FedStory({ compact = false, step: ext, onStep }: { compact?: boolean; step?: number; onStep?: (i: number) => void }) {
  const [own, setOwn] = useState(0);
  const [play, setPlay] = useState(true);
  const [tick, setTick] = useState(0);
  const i = ext ?? own;
  const go = (n: number) => { (onStep ?? setOwn)((n + STEPS.length) % STEPS.length); setTick((t) => t + 1); };
  useEffect(() => { if (!play || ext != null) return; const h = window.setTimeout(() => go(i + 1), 9000); return () => window.clearTimeout(h); }, [play, i, ext]);
  useEffect(() => { const h = window.setInterval(() => setTick((t) => t + 1), 2600); return () => window.clearInterval(h); }, []);
  const s = STEPS[i];
  return (
    <div className="flex flex-col gap-3 min-h-0 h-full">
      <div className="flex flex-wrap gap-1.5">
        {STEPS.map((x, j) => (
          <button key={x.k} onClick={() => { setPlay(false); go(j); }}
            className={`text-[11.5px] px-2.5 py-1 rounded-full border transition-all ${j === i ? "bg-brand text-white border-brand" : j < i ? "border-brand/40 text-ink-2" : "border-line text-ink-muted hover:bg-raised"}`}>
            {j + 1}. {x.t.split(":")[0]}</button>))}
        {ext == null && <button onClick={() => setPlay(!play)} className="ml-auto text-[11.5px] px-2.5 py-1 rounded-full border border-line">{play ? "❚❚ Pause" : "▶ Play"}</button>}
      </div>
      <div className={`grid ${compact ? "grid-cols-1" : "grid-cols-1 lg:grid-cols-[1.25fr_1fr]"} gap-4 items-center content-center flex-1 min-h-0`}>
        <div className="min-h-[240px] max-h-[440px] h-full" key={s.k}><Diagram k={s.k} tick={tick} /></div>
        <div key={`t-${s.k}`} style={{ animation: "fadein .4s ease both" }}>
          <div className="text-[11px] uppercase tracking-wider text-brand">Step {i + 1} of {STEPS.length} · {s.tag}</div>
          <h3 className="text-lg font-semibold mt-1">{s.t}</h3>
          <p className="text-sm text-ink-2 mt-2 leading-relaxed">{s.d}</p>
          <div className="flex gap-2 mt-3">
            <button className="btn text-xs" onClick={() => { setPlay(false); go(i - 1); }}>← Back</button>
            <button className="btn-primary text-xs" onClick={() => { setPlay(false); go(i + 1); }}>Next →</button>
          </div>
        </div>
      </div>
      <p className="text-[10.5px] text-ink-muted">Small illustrative numbers for one bin of one feature. A real round does this for every bin of every feature at once (code: fedshield/fl/privacy.py, federation.py, contract.py).</p>
    </div>
  );
}

export const FED_STEPS = STEPS.map((s) => s.k);
