import { useEffect, useRef, useState } from "react";
import { BANKS, BANK_COLOR, bn, get, inr, session } from "../api";
import { Icon } from "../components/icons";

type Hop = { bank: string; account: string; kind?: string; local_score: number; local_threshold: number; fed_score: number; fed_threshold: number; typology?: string };
type Sc = { key: string; name: string; victim: string; amount: number; story: string; minutes: number[]; cashout: number };

const GOLDEN = 60;
const W = 1000, H = 250;
const KIND_LABEL: Record<string, string> = { rescued: "caught only with FedShield", both: "caught by both", neither: "caught by neither", local_only: "caught only alone" };

/** Where the money is at minute t, and whether this lane stopped it. */
function laneState(hops: Hop[], sc: Sc, mode: "local" | "fed", t: number) {
  const stopAt = hops.findIndex((h) => (mode === "local" ? h.local_score >= h.local_threshold : h.fed_score >= h.fed_threshold));
  const times = [0, ...sc.minutes, sc.cashout];                       // node arrival minutes: victim, hops..., ATM
  const last = stopAt >= 0 ? stopAt + 1 : times.length - 1;            // node where the coin ends
  let seg = 0;
  while (seg < last && t >= times[seg + 1]) seg++;
  const frac = seg >= last ? 0 : Math.max(0, Math.min(1, (t - times[seg]) / (times[seg + 1] - times[seg])));
  const stopped = stopAt >= 0 && t >= times[stopAt + 1];
  const cashed = stopAt < 0 && t >= sc.cashout;
  return { stopAt, seg, frac, stopped, cashed, times, at: stopped ? times[stopAt + 1] : cashed ? sc.cashout : null };
}

function nodeXY(i: number, n: number) {
  const x = 80 + (i / (n - 1)) * (W - 160);
  const y = H / 2 + 22 + (i % 2 === 0 ? 16 : -16) * (i === 0 || i === n - 1 ? 0 : 1);
  return [x, y];
}

function Map({ hops, sc, mode, t, sel, onSel }: { hops: Hop[]; sc: Sc; mode: "local" | "fed"; t: number; sel: number | null; onSel: (i: number) => void }) {
  const st = laneState(hops, sc, mode, t);
  const n = hops.length + 2;
  const pts = Array.from({ length: n }, (_, i) => nodeXY(i, n));
  const path = (i: number) => { const [x1, y1] = pts[i], [x2, y2] = pts[i + 1]; return `M${x1},${y1} Q${(x1 + x2) / 2},${Math.min(y1, y2) - 60} ${x2},${y2}`; };
  // coin position on the current segment (quadratic bezier)
  const coin = (() => {
    const i = Math.min(st.seg, n - 2), f = st.seg >= n - 1 ? 1 : st.frac;
    const [x1, y1] = pts[i], [x2, y2] = pts[i + 1], cx = (x1 + x2) / 2, cy = Math.min(y1, y2) - 60;
    const u = 1 - f;
    return st.seg >= (st.stopAt >= 0 ? st.stopAt + 1 : n - 1) ? pts[st.stopAt >= 0 ? st.stopAt + 1 : n - 1] : [u * u * x1 + 2 * u * f * cx + f * f * x2, u * u * y1 + 2 * u * f * cy + f * f * y2];
  })();
  const fed = mode === "fed";
  const accent = fed ? "#12a150" : "#d95926";
  return (
    <div className={`card p-3 flex flex-col min-h-0 transition-shadow duration-500 ${st.stopped ? "shadow-[0_0_0_2px_#12a15066]" : st.cashed ? "shadow-[0_0_0_2px_#d03b3b66]" : ""}`}>
      <div className="flex items-start gap-3">
        <div>
          <div className="font-semibold text-base">{fed ? "With FedShield" : "Today: each bank alone"}</div>
          <div className="text-[11px] text-ink-muted">{fed ? "Same banks, same accounts; each model has learned from the whole network" : "Each bank's own model, trained only on its own accounts"}</div>
        </div>
        <div className="ml-auto text-right">
          {st.stopped && <div className="text-good font-semibold text-base" style={{ animation: "fadein .4s ease both" }}>Frozen at minute {st.at} · {inr(sc.amount)} saved</div>}
          {st.cashed && <div className="text-critical font-semibold text-base" style={{ animation: "fadein .4s ease both" }}>Cashed out at minute {sc.cashout} · {inr(sc.amount)} lost</div>}
          {!st.stopped && !st.cashed && <div className="text-ink-2 text-sm tabular-nums">{t > 0 ? `money moving · minute ${Math.floor(t)}` : "waiting"}</div>}
        </div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet" className="w-full flex-1 min-h-0" role="img" aria-label={`${fed ? "With FedShield" : "Alone"}: money path`}>
        <defs>
          <radialGradient id={`g${mode}`}><stop offset="0%" stopColor={accent} stopOpacity=".55" /><stop offset="100%" stopColor={accent} stopOpacity="0" /></radialGradient>
        </defs>
        {pts.slice(0, -1).map((_, i) => {
          const passed = i < st.seg || (i === st.seg && st.frac > 0);
          const blocked = st.stopAt >= 0 && i > st.stopAt;
          return (
            <g key={i}>
              <path d={path(i)} fill="none" stroke="var(--c-line)" strokeWidth={3} strokeDasharray="6 7" />
              {passed && !blocked && <path d={path(i)} fill="none" stroke={fed && st.stopped ? accent : "#d95926"} strokeWidth={3.5} pathLength={1}
                strokeDasharray="1" strokeDashoffset={i < st.seg ? 0 : 1 - st.frac} />}
            </g>
          );
        })}
        {pts.map(([x, y], i) => {
          const isHop = i > 0 && i < n - 1;
          const h = isHop ? hops[i - 1] : null;
          const reached = t >= st.times[i] && !(st.stopAt >= 0 && i > st.stopAt + 1);
          const score = h ? (fed ? h.fed_score : h.local_score) : 0;
          const thr = h ? (fed ? h.fed_threshold : h.local_threshold) : 1;
          const flag = h && reached && score >= thr;
          const r = 36, c = 2 * Math.PI * (r + 8);
          const freezeHere = st.stopped && i === st.stopAt + 1;
          return (
            <g key={i} transform={`translate(${x},${y})`} onClick={() => isHop && onSel(i - 1)} style={{ cursor: isHop ? "pointer" : "default" }}>
              {freezeHere && <circle r={r + 22} fill={`url(#g${mode})`} style={{ animation: "burst 1.2s ease-out infinite" }} />}
              {i === n - 1 && st.cashed && <circle r={r + 22} fill="#d03b3b33" style={{ animation: "burst 1s ease-out infinite" }} />}
              <circle r={r} fill="var(--c-surface)" stroke={isHop ? BANK_COLOR[h!.bank] ?? "#888" : "var(--c-axis)"} strokeWidth={sel === i - 1 && isHop ? 5 : 3} opacity={reached || i === 0 ? 1 : .45} />
              {isHop && <circle r={r + 8} fill="none" stroke="var(--c-line)" strokeWidth={5} />}
              {isHop && reached && <circle r={r + 8} fill="none" stroke={flag ? "#d03b3b" : "var(--c-muted)"} strokeWidth={5} strokeLinecap="round"
                strokeDasharray={`${c * score} ${c}`} transform="rotate(-90)" style={{ transition: "stroke-dasharray .8s ease" }} />}
              {isHop && <line x1={0} y1={-(r + 3)} x2={0} y2={-(r + 13)} stroke="var(--c-ink)" strokeWidth={2.5} transform={`rotate(${thr * 360})`} />}
              <text textAnchor="middle" y={6} fontSize={i === 0 || i === n - 1 ? 22 : 16} fontWeight={700} fill="var(--c-ink)">
                {i === 0 ? "₹" : i === n - 1 ? "ATM" : BANKS[h!.bank]?.mono ?? "?"}</text>
              <text textAnchor="middle" y={r + 30} fontSize={15} fontWeight={600} fill="var(--c-ink-2)">
                {i === 0 ? sc.victim.split(",")[0] : i === n - 1 ? "cash-out" : `${bn(h!.bank, true)} · ${reached ? Math.round(score * 100) + "%" : "…"}`}</text>
              {flag && !freezeHere && <text textAnchor="middle" y={-(r + 20)} fontSize={13} fontWeight={700} fill="#d03b3b" style={{ animation: "fadein .3s ease both" }}>FLAG</text>}
              {freezeHere && <g style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both" }}><rect x={-52} y={-r - 48} width={104} height={26} rx={6} fill="#12a150" /><text textAnchor="middle" y={-r - 30} fontSize={14} fontWeight={800} fill="#fff">FROZEN</text></g>}
              {i === n - 1 && st.cashed && <g style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both" }}><rect x={-60} y={-r - 48} width={120} height={26} rx={6} fill="#d03b3b" /><text textAnchor="middle" y={-r - 30} fontSize={14} fontWeight={800} fill="#fff">CASHED OUT</text></g>}
            </g>
          );
        })}
        {t > 0 && !st.cashed && (
          <g transform={`translate(${coin[0]},${coin[1]})`}>
            <circle r={17} fill={st.stopped ? "#12a150" : "#f2b705"} stroke="#fff" strokeWidth={3} style={{ filter: "drop-shadow(0 2px 4px rgba(0,0,0,.3))" }} />
            <text textAnchor="middle" y={6} fontSize={17} fontWeight={800} fill="#3b2a00">₹</text>
          </g>
        )}
      </svg>
    </div>
  );
}


type Why = { fed_down?: string[]; fed_up?: string[]; local_up?: string[]; registry_effect?: number };
type H2 = Hop & { why?: Why };
const pc = (v: number) => `${Math.round(v * 100)}%`;
const lc = (a?: string[]) => (a && a.length ? a.map((x) => x.toLowerCase()).join(", ") : "a mix of small signals");

/** The story as it unfolds: one line per moment, with both models' real scores. */
function timeline(hops: H2[], sc: Sc) {
  const out: { at: number; hop: number | null; text: JSX.Element; tone: string }[] = [
    { at: 0, hop: null, tone: "text-ink-2", text: <>{sc.victim.split(",")[0]} pays <b>{inr(sc.amount)}</b> to the scammer's first account.</> },
  ];
  let fedDone = false, locDone = false;
  hops.forEach((h, i) => {
    const lf = h.local_score >= h.local_threshold, ff = h.fed_score >= h.fed_threshold;
    const tone = ff && !fedDone ? "text-good" : lf && !locDone ? "text-[#d95926]" : "text-ink-2";
    out.push({
      at: sc.minutes[i], hop: i, tone,
      text: <>Money lands in a <b style={{ color: BANK_COLOR[h.bank] }}>{bn(h.bank, true)}</b> mule account.{" "}
        {!locDone && <>Bank alone: {pc(h.local_score)} {lf ? <b className="text-[#d95926]">→ frozen</b> : "→ passes"}. </>}
        {!fedDone && <>FedShield: {pc(h.fed_score)} {ff ? <b className="text-good">→ frozen</b> : "→ passes"}.</>}
        {fedDone && locDone && <span className="text-ink-muted">Already stopped in both worlds.</span>}</>,
    });
    if (ff) fedDone = true;
    if (lf) locDone = true;
  });
  out.push({ at: sc.cashout, hop: null, tone: locDone ? "text-ink-2" : "text-critical", text: locDone ? <>Cash-out attempt at the ATM: nothing left to withdraw.</> : <>Without FedShield the money reaches the ATM and is <b>cashed out</b>.</> });
  return out;
}

export default function Simulator() {
  const [hops, setHops] = useState<H2[]>([]);
  const [sc, setSc] = useState<Sc>();
  const [list_, setList] = useState<{ key: string; name: string }[]>([]);
  const [sum, setSum] = useState<any>({});
  const [key, setKey] = useState("");
  const [seed, setSeed] = useState(() => Math.floor(Math.random() * 1e6));
  const [err, setErr] = useState<string>();
  const [t, setT] = useState(0);
  const [play, setPlay] = useState(false);
  const [auto, setAuto] = useState(true);
  const [count, setCount] = useState(0);
  const [speed, setSpeed] = useState(8);
  const [sel, setSel] = useState<number | null>(null);
  const [guess, setGuess] = useState<number | null>(null);
  const [score, setScore] = useState({ right: 0, played: 0 });
  const raf = useRef<number>();

  useEffect(() => {
    if (key) return;
    get(`/simulator?scenario=arrest&seed=0`).then((d) => { const ks = d.scenarios.filter((x: any) => x.key !== "shuffle"); setKey(ks[Math.floor(Math.random() * ks.length)].key); }).catch((e) => setErr(e.message));
  }, [key]);
  useEffect(() => {
    if (!key) return;
    setPlay(false); setT(0); setSel(null); setGuess(null);
    get(`/simulator?scenario=${key}&seed=${seed}`).then((d) => {
      setHops(d.hops); setSc(d.scenario); setList(d.scenarios); setSum(d.summary);
    }).catch((e) => setErr(e.message));
  }, [key, seed]);
  useEffect(() => {                                              // a moment to make a guess first, then play
    if (!sc) return;
    const id = window.setTimeout(() => setPlay(true), 1200);
    return () => window.clearTimeout(id);
  }, [sc]);
  useEffect(() => {
    if (!play || !sc) return;
    let last = performance.now();
    const end = sc.cashout + 2;
    const tick = (now: number) => {
      const dt = (now - last) / 1000; last = now;
      setT((x) => { const y = Math.min(end, x + dt * speed); if (y >= end) setPlay(false); return y; });
      raf.current = requestAnimationFrame(tick);
    };
    raf.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf.current!);
  }, [play, speed, sc]);
  const end = sc ? sc.cashout + 2 : 1;
  const finished = !!sc && t >= end;
  const fedStop = hops.findIndex((h) => h.fed_score >= h.fed_threshold);
  useEffect(() => {
    if (!finished) return;
    setSel(fedStop >= 0 ? fedStop : 0);
    if (guess != null) setScore((s) => ({ right: s.right + (guess === fedStop ? 1 : 0), played: s.played + 1 }));
    setCount(6);
  }, [finished]);
  useEffect(() => {
    if (!finished || !auto) return;
    if (count <= 0) { nextScenario(); return; }
    const id = setTimeout(() => setCount((c) => c - 1), 1000); return () => clearTimeout(id);
  }, [finished, auto, count]);
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (/INPUT|TEXTAREA|SELECT/.test((e.target as HTMLElement)?.tagName)) return;
      if (e.key === "ArrowRight") { e.preventDefault(); nextScenario(); }
      if (e.key === "ArrowLeft") { e.preventDefault(); setT(0); setPlay(true); }
      if (e.key === " ") { e.preventDefault(); setPlay((p) => !p); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  });
  const nextScenario = () => {
    const ks = list_.filter((x) => x.key !== "shuffle" && x.key !== key);
    setKey(ks[Math.floor(Math.random() * ks.length)].key); setSeed(Math.floor(Math.random() * 1e6));
  };

  if (err) return <div className="card p-4 text-sm">Simulator unavailable: {err}</div>;
  if (!hops.length || !sc) return <div className="text-ink-muted text-sm">Loading…</div>;
  const L = laneState(hops, sc, "local", end), F = laneState(hops, sc, "fed", end);
  const lines = timeline(hops, sc);
  const h = sel != null ? hops[sel] : null;
  const saved = !L.stopped ? sc.amount : 0;
  const verdict = !finished ? null : !L.stopped
    ? { t: `FedShield froze it at minute ${F.at}. Alone, all ${inr(sc.amount)} was cashed out.`, c: "text-good" }
    : { t: `FedShield froze it at minute ${F.at}, ${L.at! - F.at!} minutes before the bank alone (minute ${L.at}).`, c: "text-good" };

  return (
    <div className="h-full flex flex-col gap-2.5 min-h-0 overflow-hidden">
      {/* scam header */}
      <section className="card px-4 py-3 shrink-0">
        <div className="flex flex-wrap items-start gap-x-6 gap-y-2">
          <div className="flex-1 min-w-[320px]" key={sc.key + seed} style={{ animation: "fadein .4s ease both" }}>
            <div className="label">{sc.victim}</div>
            <h2 className="font-semibold mt-0.5">{sc.name}: {inr(sc.amount)} through {hops.length} mule account{hops.length > 1 ? "s" : ""}</h2>
            <p className="text-xs text-ink-2 mt-0.5 leading-relaxed line-clamp-1" title={sc.story}>{sc.story}</p>
          </div>
          <div className="w-[300px]">
            <div className="flex items-baseline justify-between"><span className="label">Clock</span>
              <span className={`text-2xl font-semibold tabular-nums ${t > GOLDEN ? "text-critical" : ""}`}>{String(Math.floor(t)).padStart(2, "0")}:{String(Math.floor((t % 1) * 60)).padStart(2, "0")}</span></div>
            <input type="range" min={0} max={end} step={0.1} value={t} aria-label="Scrub the timeline"
              onChange={(e) => { setPlay(false); setT(+e.target.value); }} className="w-full accent-[#2f6fd0]" />
            <div className="flex gap-1.5 mt-1">
              <button className="btn-primary flex-1 inline-flex items-center justify-center gap-1.5 text-xs" onClick={() => { if (t >= end) setT(0); setPlay(!play); }}>
                <Icon name="play" size={13} />{play ? "Pause" : t > 0 && t < end ? "Resume" : t >= end ? "Replay" : "Start now"}</button>
              {[4, 8, 16].map((s) => <button key={s} onClick={() => setSpeed(s)} className={`btn text-xs px-2 ${speed === s ? "bg-raised border-ink-muted" : ""}`}>{s / 8}×</button>)}
              <button className="btn text-xs px-2" onClick={nextScenario}>Next scam ⟶</button>
            </div>
          </div>
        </div>
        {/* interactive: guess first */}
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
          {t === 0 || guess == null && !finished ? <>
            <span className="text-ink-2 font-medium">Your guess: at which mule account does FedShield freeze the money?</span>
            {hops.map((x, i) => <button key={i} onClick={() => setGuess(i)} className={`px-2.5 py-1 rounded-full border ${guess === i ? "bg-brand text-white border-brand" : "border-line hover:bg-raised"}`}>
              {i + 1} · {bn(x.bank, true)}</button>)}
          </> : verdict ? <>
            <b className={verdict.c}>{verdict.t}</b>
            {guess != null && <span className={guess === fedStop ? "text-good" : "text-ink-muted"}>{guess === fedStop ? "✓ You guessed right." : `You guessed account ${guess + 1}.`}</span>}
          </> : <span className="text-ink-muted">{guess != null ? `You guessed account ${guess + 1}. Watch…` : "Watching…"}</span>}
          <span className="ml-auto text-ink-muted">{score.played ? `${score.right}/${score.played} guessed right · ` : ""}
            {finished && <label className="inline-flex items-center gap-1"><input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} />{auto ? `next scam in ${count}s` : "auto-advance off"}</label>}</span>
        </div>
      </section>

      <div className="flex-1 min-h-0 grid grid-cols-1 xl:grid-cols-[1fr_320px] gap-3">
        <div className="min-h-0 grid grid-rows-2 gap-3">
          <Map hops={hops} sc={sc} mode="local" t={t} sel={sel} onSel={setSel} />
          <Map hops={hops} sc={sc} mode="fed" t={t} sel={sel} onSel={setSel} />
        </div>
        <div className="card p-4 min-h-0 flex flex-col text-sm">
          <div className="label">What happens, minute by minute</div>
          <div className="text-[11px] text-ink-muted mb-2">Click a line to jump there.</div>
          <ol className="space-y-1.5 shrink-0">
            {lines.map((l, i) => {
              const on = t >= l.at;
              return (
                <li key={i} onClick={() => { setPlay(false); setT(Math.max(l.at, 0.01)); if (l.hop != null) setSel(l.hop); }}
                  className={`flex gap-2 rounded-md px-1.5 py-1 cursor-pointer text-[12.5px] leading-snug transition-all ${on ? "opacity-100" : "opacity-30"} ${l.hop != null && sel === l.hop ? "bg-raised" : "hover:bg-raised"}`}>
                  <span className="w-9 shrink-0 tabular-nums text-ink-muted">{String(l.at).padStart(2, "0")}m</span><span className={on ? l.tone : ""}>{l.text}</span>
                </li>);
            })}
          </ol>
          {h && t >= sc.minutes[sel!] && (
            <div className="mt-3 pt-3 border-t border-line min-h-0 overflow-hidden" key={`${sel}-${seed}`} style={{ animation: "fadein .3s ease both" }}>
              <div className="flex items-baseline"><span className="font-semibold" style={{ color: BANK_COLOR[h.bank] }}>{bn(h.bank)}</span><span className="ml-auto font-mono text-[11px] text-ink-muted">{h.account}</span></div>
              <div className="mt-2 space-y-2">
                {[["Bank alone", h.local_score, h.local_threshold], ["FedShield", h.fed_score, h.fed_threshold]].map(([l, v, th]: any) => (
                  <div key={l}><div className="flex text-xs"><span>{l}</span><span className={`ml-auto font-semibold ${v >= th ? "text-critical" : "text-ink-2"}`}>{pc(v)} · line {pc(th)}</span></div>
                    <div className="relative h-2 rounded-full bg-raised mt-1"><div className="absolute h-2 rounded-full" style={{ width: `${v * 100}%`, background: v >= th ? "#d03b3b" : "var(--c-muted)", transition: "width .6s" }} />
                      <div className="absolute -top-0.5 h-3 w-0.5 bg-ink" style={{ left: `${th * 100}%` }} /></div></div>))}
              </div>
              {h.fed_score >= h.fed_threshold && h.local_score < h.local_threshold && (
                <p className="text-[12.5px] text-ink-2 mt-2 leading-relaxed"><b className="text-good">How FedShield caught it: </b>
                  {(h.why?.registry_effect ?? 0) > 0.05
                    ? <>this account shares rare counterparties with mules confirmed at other banks, which {bn(h.bank, true)} cannot see alone. The network model also reacts to {lc(h.why?.fed_up)}.</>
                    : <>the network model has learned this pattern from mules at the other banks: {lc(h.why?.fed_up)}. {bn(h.bank, true)}'s own history has too few such mules to learn it.</>}</p>)}
            </div>)}
        </div>
      </div>
      <p className="text-[10.5px] text-ink-muted px-1 shrink-0">Every mule is a real held-out {session()?.dataset === "fih26" ? "FIH26 account (holdout date 31-May-2025, mule flagged Mar–Sep 2025)" : "NFPC account"} with its real scores; story, amounts and timings are illustrative. These chains are picked to show FedShield catching mules. Across all {sum.test_mules} held-out mules: {sum.rescued} caught only with FedShield, {sum.both} by both, {sum.local_only} only by the bank alone, {sum.neither} by neither (see What it achieves).</p>
    </div>
  );
}
