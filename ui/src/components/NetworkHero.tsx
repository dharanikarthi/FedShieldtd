import { useEffect, useState } from "react";

/** Animated picture of the protocol: three banks send sealed (masked) summaries up to a neutral
 *  aggregator, which sends one shared model back down. Hover a bank to see what stays inside it. */
export type HeroBank = { n: string; c: string };
const NFPC_BANKS: HeroBank[] = [{ n: "Aster", c: "#3987e5" }, { n: "Banyan", c: "#d95926" }, { n: "Cedar Co-op", c: "#199e70" }];
export const FIH_HERO: HeroBank[] = [{ n: "Sahyadri", c: "#3987e5" }, { n: "Meridian", c: "#d95926" }, { n: "Unnati SFB", c: "#199e70" }, { n: "Deccan UCB", c: "#9b59d0" }, { n: "Swift PB", c: "#c2a000" }];

export default function NetworkHero({ dark = false, height = 240, banks: list = NFPC_BANKS, rounds }: { dark?: boolean; height?: number; banks?: HeroBank[]; rounds?: number }) {
  const [hover, setHover] = useState<number | null>(null);
  const [round, setRound] = useState(1);
  useEffect(() => { const h = setInterval(() => setRound((r) => r + 1), 3200); return () => clearInterval(h); }, []);
  const W = 520, H = 240;
  const ax = W / 2, ay = 46;
  const k = list.length, gap = W / k, bw = k > 3 ? gap - 8 : 140, sm = k > 3;
  const banks = list.map((b, i) => ({ ...b, x: Math.round(gap / 2 + i * gap) }));
  const by = 186;
  const ink = dark ? "#eef2fb" : "var(--c-ink)", soft = dark ? "#aebbe0" : "var(--c-ink-2)";
  const box = dark ? "#13244f" : "var(--c-surface)", line = dark ? "#2c4588" : "var(--c-axis)";
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height }} role="img" aria-label={`${k} banks send masked summaries to a neutral aggregator, which returns one shared model`}>
      <defs>
        <marker id="nh-a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill={line} /></marker>
      </defs>
      {banks.map((b, i) => (
        <g key={b.n}>
          <path id={`nh-up${i}`} d={`M${b.x} ${by - 26} Q ${(b.x + ax) / 2} ${(by + ay) / 2 + 14} ${ax} ${ay + 22}`} fill="none" stroke={line} strokeWidth={2} strokeDasharray="5 6" markerEnd="url(#nh-a)" />
          <path id={`nh-dn${i}`} d={`M${ax} ${ay + 22} Q ${(b.x + ax) / 2 + 24} ${(by + ay) / 2 + 30} ${b.x} ${by - 26}`} fill="none" stroke="none" />
          {/* sealed envelope = masked histogram */}
          <g>
            <rect x={-11} y={-8} width={22} height={16} rx={3} fill={b.c} stroke={dark ? "#fff" : "none"} strokeWidth={1} />
            <path d="M-10 -7L0 2L10 -7" fill="none" stroke="#fff" strokeWidth={1.4} />
            <animateMotion dur="3.2s" begin={`${i * 0.35}s`} repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;.55;1" calcMode="linear"><mpath href={`#nh-up${i}`} /></animateMotion>
          </g>
          {/* shared model coming back */}
          <g>
            <circle r={7} fill="#3ddc97" stroke="#fff" strokeWidth={1.5} />
            <animateMotion dur="3.2s" begin="1.9s" repeatCount="indefinite" keyPoints="0;0;1" keyTimes="0;.6;1" calcMode="linear"><mpath href={`#nh-dn${i}`} /></animateMotion>
          </g>
          <g onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} style={{ cursor: "default" }}>
            <rect x={b.x - bw / 2} y={by - 26} width={bw} height={50} rx={12} fill={box} stroke={b.c} strokeWidth={hover === i ? 3.5 : 2} style={{ transition: "stroke-width .2s" }} />
            <text x={b.x} y={by - 4} textAnchor="middle" fontSize={sm ? 12 : 14} fontWeight={700} fill={ink}>{b.n}</text>
            <text x={b.x} y={by + 13} textAnchor="middle" fontSize={sm ? 9 : 10.5} fill={soft}>{hover === i ? (sm ? "rows stay here" : "rows, labels, balances stay here") : (sm ? "data stays here" : "customer data stays here")}</text>
          </g>
        </g>
      ))}
      <rect x={ax - 92} y={ay - 26} width={184} height={50} rx={14} fill={dark ? "#1b2f66" : "var(--c-raised)"} stroke={dark ? "#6ea0ff" : "var(--c-brand)"} strokeWidth={2} />
      <text x={ax} y={ay - 4} textAnchor="middle" fontSize={14} fontWeight={700} fill={ink}>Neutral aggregator</text>
      <text x={ax} y={ay + 13} textAnchor="middle" fontSize={10.5} fill={soft}>decodes only the sum · tree {rounds ? ((round - 1) % rounds) + 1 : round}</text>
      <g transform={`translate(${W - 8},${H - 6})`}>
        <text textAnchor="end" fontSize={10} fill={soft}>■ masked summary ↑ · ● shared model ↓</text>
      </g>
    </svg>
  );
}
