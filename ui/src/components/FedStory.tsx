import { useEffect, useState } from "react";
import { BANK_COLOR, session } from "../api";

/* How local views become one federated model, one round, with small example numbers.
   Mechanics follow fedshield/fl: contract.py (quality gate), federation.py (gates 1 and 2),
   privacy.py (X25519 pairwise masks, Shamir dropout recovery, secure sum), gbdt.py (tree).
   The network shown follows the signed-in dataset: NFPC demo (3 banks) or FIH26 (5 banks, facts from the FIH26 run). */

type NB = { id: string; n: string; g: number };
type Net = {
  key: string; B: NB[]; pairs: [number, number, number][]; SENT: number[]; TOTAL: number;
  bad: number; badWhy: string; badMode: "quality" | "gate2"; drop: number; quorum: string; rounds: number; agree: number[];
  okNote?: { i: number; text: string };
};
function build(key: string, B: NB[], masks: number[], o: Omit<Net, "key" | "B" | "pairs" | "SENT" | "TOTAL">): Net {
  const pairs: [number, number, number][] = [];
  let k = 0;
  for (let a = 0; a < B.length; a++) for (let b = a + 1; b < B.length; b++) pairs.push([a, b, masks[k++]]);
  const SENT = B.map((x, i) => x.g + pairs.reduce((acc, [a, b, m]) => acc + (a === i ? m : b === i ? -m : 0), 0));
  return { key, B, pairs, SENT, TOTAL: B.reduce((a, x) => a + x.g, 0), ...o };
}
const NETS: Record<string, Net> = {
  nfpc: build("nfpc", [{ id: "Bank-A", n: "Aster", g: 275 }, { id: "Bank-B", n: "Banyan", g: 220 }, { id: "Bank-C", n: "Cedar", g: 180 }],
    [4817, 9203, 6150], { bad: 1, badWhy: "balances ×100", badMode: "quality", drop: 2, quorum: "2 of 3", rounds: 250, agree: [0.96, 0.94, 0.92] }),
  // FIH26: real facts from the full run: Swift has no session data (declared missing block, passes the contract);
  // Gate 2 excluded Deccan (peer AUC-PR 0.004, robust z −0.87); the federated model has 300 trees.
  fih26: build("fih26", [
    { id: "BNK_1HVW7FN4W8", n: "Sahyadri", g: 312 }, { id: "BNK_39NSYXAQ6V", n: "Meridian", g: 248 },
    { id: "BNK_3KC40AK69X", n: "Unnati", g: 96 }, { id: "BNK_0D317PCJEW", n: "Deccan", g: 21 }, { id: "BNK_1DKTCR5W5B", n: "Swift", g: 173 }],
    [4817, 9203, 6150, 2741, 7388, 5012, 3569, 8124, 1977, 6630],
    { bad: 3, badWhy: "peer score 0.053", badMode: "gate2", drop: 4, quorum: "3 of 5", rounds: 300, agree: [0.96, 0.95, 0.93, 0, 0.91],
      okNote: { i: 4, text: "✓ ok · sessions: declared missing" } }),
};
let N: Net = NETS.nfpc;
const fmt = (v: number) => v.toLocaleString("en-IN");
const sgn = (v: number) => (v >= 0 ? `+${fmt(v)}` : `−${fmt(-v)}`);
const names = (ix: number[]) => ix.map((i) => N.B[i].n).join(", ");

type Step = { k: string; t: string; tag: string; d: () => JSX.Element };
const STEPS: Step[] = [
  { k: "local", tag: "inside each bank", t: "Each bank looks at its own data",
    d: () => <>Every bank runs the current shared model on its <b>own</b> accounts and measures how wrong it is, summed per feature bin. Example bin: <i>"payees shared with earlier mules ≥ 2"</i>. {N.B.map((b, i) => <span key={b.id}>{i ? (i === N.B.length - 1 ? " and " : ", ") : ""}{b.n}'s sum is {b.g}</span>)}. <b>No account leaves the bank</b>; only these sums will, and only masked.</> },
  { k: "quality", tag: "before joining", t: "Quality gate",
    d: () => N.key === "fih26"
      ? <>Before a bank's numbers are used, it checks its own table against the shared <b>FIH26 feature contract v1</b>: 138 features, valid ranges, expected missing rates. In the real run all five banks passed. <b>Swift</b> has no app-session data at all: that block is <b>declared missing</b> in the contract, so Swift still joins and the model learns to work without it. A feed that breaks the contract (e.g. balances in paise instead of rupees) would sit out until fixed.</>
      : <>Before a bank's numbers are used, it checks its own table against the shared <b>feature contract</b>: same features, valid ranges, expected missing rates. Example: Banyan sends balances in <b>paise instead of rupees</b> (100× too large). The check fails and Banyan sits out until it fixes the feed, so one broken feed can't spoil everyone's model.</> },
  { k: "byz", tag: "every round", t: "Byzantine gates",
    d: () => N.key === "fih26"
      ? <><b>Gate 2 (once):</b> each bank trains a small probe model; the other banks score it on their own validation accounts. In the real FIH26 run <b>Deccan's probe scored 0.004</b> on the others' data (robust z −0.87), so <b>Deccan's updates were left out of training</b>. Deccan still receives and uses the shared model. <b>Gate 1 (each round):</b> the remaining four banks' updates point the same way, so all four count. Contribution weights: Meridian ×1.33, Sahyadri ×1.06, Unnati ×0.84, Swift ×0.76.</>
      : <><b>Gate 2 (once):</b> each bank trains a small probe model; the other banks score it on their own validation accounts. A bank whose probe is far worse than the rest is left out. <b>Gate 1 (each round):</b> each bank's update is compared with the others'. If one points the opposite way (e.g. labels flipped on purpose), it sits that round out. Here all three agree (0.96, 0.94, 0.92).</> },
  { k: "keys", tag: "bank ↔ bank", t: "X25519: banks agree secrets in pairs",
    d: () => <>Each bank publishes a public key. Using X25519, every pair of banks computes the <b>same secret without ever sending it</b>: {N.B.length === 3 ? "3 pairs" : `${N.pairs.length} pairs for ${N.B.length} banks`}. The aggregator only relays public keys, so it can't compute any secret. From each secret the pair derives a random mask{N.B.length === 3 ? ": here 4,817, 9,203 and 6,150" : `, e.g. ${N.B[0].n}–${N.B[1].n} ${fmt(N.pairs[0][2])}, ${N.B[0].n}–${N.B[2].n} ${fmt(N.pairs[1][2])}`}.</> },
  { k: "mask", tag: "sent, protected", t: "Each bank masks its numbers",
    d: () => <>Each bank adds the masks it shares, one side of each pair with +, the other with −. {N.B.slice(0, 3).map((b, i) => <span key={b.id}>{b.n} sends <b>{fmt(N.SENT[i])}</b>{i < 2 ? ", " : ""}</span>)}{N.B.length > 3 ? <>, and so on for {names(N.B.slice(3).map((_, j) => j + 3))}</> : null}. Each number alone looks like noise.</> },
  { k: "sum", tag: "at the aggregator", t: "Secure aggregation: masks cancel",
    d: () => <>The aggregator adds what it received: {N.SENT.map((v) => (v < 0 ? `(−${fmt(-v)})` : fmt(v))).join(" + ")} = <b>{N.TOTAL}</b>. Every mask appears once with + and once with −, so all {N.pairs.length} cancel. It learns the <b>network total</b> ({N.TOTAL}) and nothing about any single bank's sum.</> },
  { k: "shamir", tag: "if a bank drops", t: "Shamir: recovering from a dropped bank",
    d: () => { const d = N.B[N.drop], rest = N.B.filter((_, i) => i !== N.drop), part = rest.reduce((a, x) => a + x.g, 0);
      return <>If {d.n}'s connection fails after masking, the other banks' masks with {d.n} no longer cancel. So at the start each bank <b>splits its private key into shares</b> (Shamir secret sharing) and gives one to each peer, encrypted. Any {N.quorum} shares rebuild it. The others hand in their shares of {d.n}'s key, the aggregator removes the leftover masks and gets the sum of the rest = <b>{part}</b>. {d.n}'s own number is never revealed.</>; } },
  { k: "tree", tag: "back to every bank", t: "One tree for everyone, then repeat",
    d: () => <>From the totals of every bin and feature, the aggregator picks the best split and sends the <b>same tree to every bank</b>. Each bank updates its scores, and the next round starts from step 1. After {N.rounds} rounds, those {N.rounds} trees <b>are</b> the federated model{N.key === "fih26" ? " (the real FIH26 model has 300 trees)" : ""}. Finished local models are never averaged: the shared model is built tree by tree from everyone's summed signals.</> },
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
let POS = [{ x: 110, y: 236 }, { x: 320, y: 236 }, { x: 530, y: 236 }];
let BW = 156;                                   // bank box width
function setNet(n: Net) {
  N = n;
  const k = n.B.length, gap = W / k;
  POS = n.B.map((_, i) => ({ x: Math.round(gap / 2 + i * gap), y: 236 }));
  BW = k > 3 ? Math.min(118, gap - 8) : 156;
}
const PURPLE = "#7a5af5", BLUE = "#3987e5", GREEN = "#12a150", RED = "#d03b3b";

function Bank({ i, label, sub, stroke, opacity = 1, dx = 0, mono }: { i: number; label?: string; sub?: React.ReactNode; stroke?: string; opacity?: number; dx?: number; mono?: boolean }) {
  const b = N.B[i], p = POS[i], sm = BW < 150;
  return <g transform={`translate(${p.x + dx},${p.y})`} opacity={opacity}>
    <rect x={-BW / 2} y={-32} width={BW} height={64} rx={12} fill="var(--c-surface)" stroke={stroke ?? BANK_COLOR[b.id]} strokeWidth={2.5} />
    <text y={-9} textAnchor="middle" fontSize={sm ? 12.5 : 14} fontWeight={700} fill={BANK_COLOR[b.id]}>{label ?? b.n}</text>
    <text y={13} textAnchor="middle" fontSize={sm ? 10 : 12.5} fontWeight={600} fill="var(--c-ink)" fontFamily={mono ? "ui-monospace,monospace" : undefined}>{sub}</text>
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
    {N.B.map((b, i) => {
      const p = POS[i], fill = seg(t, 0.6 + i * 0.3, 2.6 + i * 0.3), gmax = Math.max(...N.B.map((x) => x.g)), bw = BW - 36, nd = BW < 150 ? 5 : 7;
      return <g key={i}>
        {Array.from({ length: nd }, (_, j) => {
          const u = seg(t, 0.2 + j * 0.25 + i * 0.15, 0.8 + j * 0.25 + i * 0.15);
          return <circle key={j} cx={p.x - (nd - 1) * 7.5 + j * 15} cy={lerp(p.y + 70, p.y + 18, u)} r={4} fill={BANK_COLOR[b.id]} opacity={u > 0 && u < 1 ? 0.9 : u >= 1 ? 0 : 0.35} />;
        })}
        <Bank i={i} sub={fmt(Math.round(b.g * fill))} />
        <rect x={p.x - bw / 2} y={p.y + 20} width={bw} height={5} rx={2} fill="var(--c-raised)" />
        <rect x={p.x - bw / 2} y={p.y + 20} width={bw * fill * b.g / gmax} height={5} rx={2} fill={BANK_COLOR[b.id]} />
        {t > 3.4 && <text x={p.x} y={p.y + 52} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)" style={{ animation: "fsin .4s ease both" }}>{BW < 150 ? "🔒 stays here" : "🔒 accounts stay here"}</text>}
      </g>;
    })}
  </>;
}

/** 2 · a scanner checks each bank's table against the contract; Banyan fails (×100), shakes, sits out. */
function Quality({ t }: { t: number }) {
  return <>
    <Links dim={t > 4 && N.badMode === "quality" ? [N.bad] : []} />
    <Agg line={N.badMode === "quality" ? (t > 4 ? "uses Aster + Cedar this round" : "feature contract: names · ranges · missing") : (t > 5.6 ? "all 5 feeds pass contract v1" : "contract v1: 138 features · ranges · missing")} color={N.badMode !== "quality" && t > 5.6 ? GREEN : undefined} />
    {N.B.map((_, i) => {
      const step = N.B.length > 3 ? 1.0 : 1.1, a = 0.4 + i * step, p = POS[i], u = seg(t, a, a + 0.9), doneI = t > a + 0.9, bad = N.badMode === "quality" && i === N.bad;
      const shake = bad && doneI && t < a + 1.6 ? Math.sin(t * 60) * 4 : 0;
      return <g key={i}>
        <Bank i={i} dx={shake} stroke={bad && doneI ? RED : undefined} opacity={bad && t > 4 ? 0.45 : 1}
          sub={!doneI ? (u > 0 ? "checking…" : "waiting") : bad ? <tspan fill={RED}>✕ {N.badWhy}</tspan> : N.okNote?.i === i ? <tspan fill={GREEN}>{N.okNote.text}</tspan> : <tspan fill={GREEN}>✓ contract ok</tspan>} />
        {u > 0 && u < 1 && <rect x={p.x - BW / 2 + BW * u - 2} y={p.y - 34} width={4} height={68} fill={BLUE} opacity={0.7} />}
        {bad && t > 4 && <g style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both", transformBox: "fill-box", transformOrigin: "center" }}><rect x={p.x - 40} y={p.y + 38} width={80} height={20} rx={5} fill={RED} /><text x={p.x} y={p.y + 52} textAnchor="middle" fontSize={11} fontWeight={800} fill="#fff">SITS OUT</text></g>}
      </g>;
    })}
  </>;
}

/** 3 · each bank's update is an arrow; they swing into agreement; a consensus arrow forms at the aggregator. */
function Byz({ t }: { t: number }) {
  const start = [-70, 35, 80, 55, -40], target = [-16, -22, -12, 70, -18], u = seg(t, 0.6, 2.8), g2 = N.badMode === "gate2";
  return <>
    <Links dim={g2 && t > 3.2 ? [N.bad] : []} />
    <Agg line={t > 3.2 ? (g2 ? `Gate 2: ${N.B[N.bad].n} left out · 4 agree` : "consensus direction ✓ all agree") : "comparing directions…"} color={t > 3.2 ? GREEN : undefined} glow={t > 3.2} />
    {t > 3.2 && <g transform={`translate(${AX + 140},${AY})`} style={{ animation: "fsin .4s ease both" }}><line x1={-22} y1={0} x2={22} y2={-8} stroke={GREEN} strokeWidth={4} markerEnd="url(#fs-g)" /></g>}
    {N.B.map((_, i) => {
      const p = POS[i], ang = lerp(start[i], target[i], u), ok = t > 3.2, out = g2 && i === N.bad, L = BW < 150 ? 20 : 26;
      return <g key={i}>
        <Bank i={i} opacity={out && ok ? 0.5 : 1} stroke={out && ok ? RED : undefined}
          sub={ok ? (out ? <tspan fill={RED}>✕ {N.badWhy}</tspan> : <tspan fill={GREEN}>agree {N.agree[i]}</tspan>) : t > 0.6 ? "update direction…" : "probe model ✓"} />
        <g transform={`translate(${p.x},${p.y - 62}) rotate(${ang})`}><line x1={-L} y1={0} x2={L} y2={0} stroke={ok ? (out ? RED : GREEN) : "#c98500"} strokeWidth={4} markerEnd={ok && !out ? "url(#fs-g)" : "url(#fs-o)"} /></g>
        {out && ok && <g style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both", transformBox: "fill-box", transformOrigin: "center" }}><rect x={p.x - 40} y={p.y + 38} width={80} height={20} rx={5} fill={RED} /><text x={p.x} y={p.y + 52} textAnchor="middle" fontSize={11} fontWeight={800} fill="#fff">LEFT OUT</text></g>}
      </g>;
    })}
    {t > 4.5 && <text x={AX} y={H - 6} textAnchor="middle" fontSize={11} fill="var(--c-muted)" style={{ animation: "fsin .4s ease both" }}>{g2 ? "Real FIH26 run: Deccan's probe scored 0.004 on the others' data; it still uses the shared model." : "An arrow pointing the other way (e.g. flipped labels) would sit this round out."}</text>}
  </>;
}

/** 4 · public keys go up and are relayed to peers; each pair then derives the same secret mask. */
function Keys({ t }: { t: number }) {
  const pairs = N.pairs, many = pairs.length > 3;
  const up = seg(t, 0.3, 1.6), down = seg(t, 1.9, 3.2);
  return <>
    <Links />
    <Agg line="relays public keys only" color={t > 1.6 && t < 3.2 ? PURPLE : undefined} />
    {N.B.map((_, i) => <Bank key={i} i={i} sub={t < 3.4 ? "public key ↑" : <tspan fill={PURPLE}>{many ? `${N.B.length - 1} secrets` : "secrets derived"}</tspan>} />)}
    {/* public keys up */}
    {up > 0 && up < 1 && POS.map((p, i) => { const q = along({ x: p.x, y: p.y - 34 }, { x: AX, y: AY + 30 }, up, 0); return <g key={i} transform={`translate(${q.x},${q.y})`}><circle r={11} fill={PURPLE} /><text y={4} textAnchor="middle" fontSize={9} fontWeight={700} fill="#fff">pk</text></g>; })}
    {/* relayed down to the other two banks */}
    {down > 0 && down < 1 && POS.flatMap((_, i) => POS.map((q, j) => {
      if (i === j) return null;
      const r = along({ x: AX, y: AY + 30 }, { x: q.x + (i - j) * 12, y: q.y - 34 }, down, 0);
      return <g key={`${i}${j}`} transform={`translate(${r.x},${r.y})`}><circle r={many ? 5 : 8} fill={BANK_COLOR[N.B[i].id]} />{!many && <text y={3} textAnchor="middle" fontSize={7} fontWeight={700} fill="#fff">pk</text>}</g>;
    }))}
    {/* pair arcs draw in */}
    {pairs.map(([a, b, m], j) => {
      const p = POS[a], q = POS[b], span = b - a, my = many ? 290 + span * 12 : (j === 1 ? 336 : 308), u = seg(t, 3.4 + j * (many ? 0.22 : 0.5), 4.2 + j * (many ? 0.22 : 0.5));
      if (u <= 0) return null;
      return <g key={j}>
        <path d={`M${p.x},${p.y + 32} Q${(p.x + q.x) / 2},${my} ${q.x},${q.y + 32}`} fill="none" stroke={PURPLE} strokeWidth={many ? 1.6 : 2.5} opacity={many ? 0.75 : 1} pathLength={1} strokeDasharray="1" strokeDashoffset={1 - u} />
        {u >= 1 && (!many || span === 1) && <text x={(p.x + q.x) / 2} y={(p.y + 32 + my) / 2 + (many ? 6 : 16)} textAnchor="middle" fontSize={many ? 9.5 : 11} fontWeight={700} fill={PURPLE} style={{ animation: "fsin .3s ease both" }}>🔑 {fmt(m)}</text>}
      </g>;
    })}
    {many && t > 6 && <text x={AX} y={H - 2} textAnchor="middle" fontSize={10.5} fill={PURPLE} style={{ animation: "fsin .3s ease both" }}>{pairs.length} pairwise secrets for {N.B.length} banks (neighbouring pairs labelled)</text>}
  </>;
}

/** 5 · each bank's true number gets its masks added and scrambles into noise. */
function Mask({ t }: { t: number }) {
  const tags = N.B.map((_, i) => N.pairs.filter(([a, b]) => a === i || b === i).map(([a, , m]) => sgn(a === i ? m : -m)));
  const tagText = (i: number) => (tags[i].length > 2 ? `${tags[i].slice(0, 2).join(" ")} …(${tags[i].length})` : tags[i].join(" "));
  return <>
    <Links />
    <Agg line="nothing received yet" />
    {N.B.map((b, i) => {
      const p = POS[i], a = 0.6 + i * (N.B.length > 3 ? 0.8 : 1.2), slide = seg(t, a, a + 0.7), sc = seg(t, a + 0.7, a + 1.8);
      return <g key={i}>
        <Bank i={i} mono sub={sc <= 0 ? fmt(b.g) : <tspan fill={sc >= 1 ? "var(--c-ink)" : "var(--c-muted)"}>{scramble(N.SENT[i], sc, i + 1)}</tspan>} />
        {slide > 0 && sc < 1 && <text x={p.x + lerp(110, 0, slide)} y={p.y + 52} textAnchor="middle" fontSize={BW < 150 ? 9 : 11.5} fontWeight={700} fill={PURPLE} opacity={1 - sc}>{tagText(i)}</text>}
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
    <Agg line={t < 4.6 ? "adding…" : <tspan>total = <tspan fontSize={15}>{N.TOTAL}</tspan></tspan>} color={t >= 4.6 ? GREEN : undefined} glow={t >= 4.6} />
    {N.B.map((_, i) => <Bank key={i} i={i} mono sub={fmt(N.SENT[i])} opacity={fly > 0 && fly < 1 ? 0.6 : 1} />)}
    {fly > 0 && fly < 1 && POS.map((p, i) => { const q = along({ x: p.x, y: p.y - 34 }, { x: AX, y: AY + 30 }, fly, -20); return <g key={i} transform={`translate(${q.x},${q.y})`}><rect x={-34} y={-10} width={68} height={20} rx={6} fill={BANK_COLOR[N.B[i].id]} /><text y={4} textAnchor="middle" fontSize={10} fontWeight={700} fill="#fff" fontFamily="ui-monospace,monospace">{fmt(N.SENT[i])}</text></g>; })}
    {t > 1.9 && <g transform={`translate(${AX},${AY + 70})`} fontSize={12} fontFamily="ui-monospace,monospace" style={{ animation: "fsin .4s ease both" }}>
      <text textAnchor="middle" fill="var(--c-ink)">{N.B.map((b) => b.g).join(" + ")}{N.pairs.length > 3 ? `   (${N.pairs.length} masks)` : ""}</text>
      {N.pairs.slice(0, 3).map(([, , m]) => [`+${fmt(m)}`, `−${fmt(m)}`]).map(([a, b], j) => {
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
  const D = N.drop, C = POS[D], dn = N.B[D].n, others = N.B.map((_, i) => i).filter((i) => i !== D);
  const part = others.reduce((a, i) => a + N.B[i].g, 0);
  return <>
    <Links dim={off ? [D] : []} />
    {off && t < 1.6 && <line x1={C.x} y1={C.y - 34} x2={AX} y2={AY + 30} stroke={RED} strokeWidth={3} opacity={Math.sin(t * 20) > 0 ? 1 : 0.2} />}
    <Agg line={built ? `${dn}'s key rebuilt → rest = ${part}` : back > 0 ? `collecting shares (${N.quorum})…` : off ? `${dn}'s masks don't cancel!` : `waiting for ${N.B.length} banks`} color={built ? GREEN : off ? RED : undefined} glow={built} />
    {N.B.map((b, i) => i === D
      ? <Bank key={i} i={i} sub={off ? <tspan fill={RED}>✕ offline</tspan> : `${b.g} (masked)`} opacity={off ? 0.4 : 1} stroke={off ? RED : undefined} />
      : <Bank key={i} i={i} sub={give >= 1 && back <= 0 ? `share of ${dn.slice(0, 1)}` : `${b.g} (masked)`} />)}
    {give > 0 && give < 1 && others.map((j) => { const q = along({ x: C.x, y: C.y }, { x: POS[j].x, y: POS[j].y }, give, -70); return <text key={j} x={q.x} y={q.y} textAnchor="middle" fontSize={18}>🧩</text>; })}
    {give > 0 && give < 1 && <text x={C.x} y={C.y + 54} textAnchor="middle" fontSize={10.5} fill="var(--c-muted)">(shares handed out at the start)</text>}
    {back > 0 && back < 1 && others.map((j) => { const q = along({ x: POS[j].x, y: POS[j].y - 34 }, { x: AX, y: AY + 30 }, back, -10); return <text key={j} x={q.x} y={q.y} textAnchor="middle" fontSize={18}>🧩</text>; })}
    {built && <text x={AX + 150} y={AY + 6} textAnchor="middle" fontSize={22} style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both", transformBox: "fill-box", transformOrigin: "center" }}>🔑</text>}
  </>;
}

/** 8 · a tree grows at the aggregator, a copy flies to every bank, and the round counter runs to 250. */
function Tree({ t }: { t: number }) {
  const g1 = seg(t, 0.3, 1.2), g2 = seg(t, 1.1, 2.1), fly = seg(t, 2.4, 3.6), rounds = Math.max(1, Math.round(lerp(1, N.rounds, seg(t, 3.8, 6.8))));
  const tree = (s: number, u1: number, u2: number) => <g transform={`scale(${s})`}>
    <circle r={6} fill={BLUE} />
    {[[-26, 26], [26, 26]].map(([x, y], j) => <g key={j}><line x1={0} y1={0} x2={x * u1} y2={y * u1} stroke={BLUE} strokeWidth={2.5} />{u1 >= 1 && <circle cx={x} cy={y} r={5} fill={BLUE} />}
      {[[-14, 22], [14, 22]].map(([a, b], k) => <g key={k}><line x1={x} y1={y} x2={x + a * u2} y2={y + b * u2} stroke={BLUE} strokeWidth={2} />{u2 >= 1 && <circle cx={x + a} cy={y + b} r={4} fill={k ? RED : GREEN} />}</g>)}</g>)}
  </g>;
  return <>
    <Links />
    <Agg line={t < 3.8 ? "best split → new tree" : `round ${rounds} of ${N.rounds}`} color={t >= 3.8 ? BLUE : undefined} glow />
    <g transform={`translate(${AX + 160},${AY - 22})`}>{tree(0.9, g1, g2)}</g>
    {N.B.map((_, i) => <Bank key={i} i={i} sub={fly >= 1 ? <tspan fill={GREEN}>{BW < 150 ? "✓ same tree" : "✓ same tree · scores updated"}</tspan> : "waiting"} />)}
    {fly > 0 && fly < 1 && POS.map((p, i) => { const q = along({ x: AX, y: AY + 30 }, { x: p.x, y: p.y - 40 }, fly, -10); return <g key={i} transform={`translate(${q.x},${q.y - 20})`}>{tree(0.45, 1, 1)}</g>; })}
    {t > 6.9 && <text x={AX} y={H - 6} textAnchor="middle" fontSize={11.5} fontWeight={600} fill={BLUE} style={{ animation: "fsin .4s ease both" }}>{N.rounds} trees = the federated model</text>}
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
  setNet(session()?.dataset === "fih26" ? NETS.fih26 : NETS.nfpc);
  const [own, setOwn] = useState(0);
  const [play, setPlay] = useState(true);
  const [tick, setTick] = useState(0);
  const i = ext ?? own;
  const go = (n: number) => { (onStep ?? setOwn)((n + STEPS.length) % STEPS.length); setTick((t) => t + 1); };
  useEffect(() => { if (!play || ext != null) return; const h = window.setTimeout(() => go(i + 1), 9000); return () => window.clearTimeout(h); }, [play, i, ext]);
  useEffect(() => { const h = window.setInterval(() => setTick((t) => t + 1), 2600); return () => window.clearInterval(h); }, []);
  useEffect(() => {                                  // ← / → step, space play/pause
    const h = (e: KeyboardEvent) => {
      if (/INPUT|TEXTAREA|SELECT/.test((e.target as HTMLElement)?.tagName)) return;
      if (e.key === "ArrowRight") { e.preventDefault(); setPlay(false); go(i + 1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); setPlay(false); go(i - 1); }
      if (e.key === " " && ext == null) { e.preventDefault(); setPlay((p) => !p); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  });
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
          <p className="text-sm text-ink-2 mt-2 leading-relaxed">{s.d()}</p>
          <div className="flex gap-2 mt-3">
            <button className="btn text-xs" title="← key" onClick={() => { setPlay(false); go(i - 1); }}>← Back</button>
            <button className="btn-primary text-xs" title="→ key" onClick={() => { setPlay(false); go(i + 1); }}>Next →</button>
          </div>
        </div>
      </div>
      <p className="text-[10.5px] text-ink-muted">{N.key === "fih26" ? "FIH26 network: sums and masks are illustrative; the contract, Gate 2 decision, weights and tree count are from the real FIH26 run. " : ""}Small illustrative numbers for one bin of one feature. A real round does this for every bin of every feature at once (code: fedshield/fl/privacy.py, federation.py, contract.py).</p>
    </div>
  );
}

export const FED_STEPS = STEPS.map((s) => s.k);
