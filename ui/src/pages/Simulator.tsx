import { Chapters } from "../components/layout";
import { useEffect, useRef, useState } from "react";
import { BANKS, BANK_COLOR, bn, get, inr } from "../api";
import { Icon } from "../components/icons";

type Hop = { bank: string; account: string; kind?: string; local_score: number; local_threshold: number; fed_score: number; fed_threshold: number; typology?: string };
type Sc = { key: string; name: string; victim: string; amount: number; story: string; minutes: number[]; cashout: number };

const GOLDEN = 60;
const W = 1000, H = 210;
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
  const x = 70 + (i / (n - 1)) * (W - 140);
  const y = H / 2 + (i % 2 === 0 ? 18 : -22) * (i === 0 || i === n - 1 ? 0 : 1);
  return [x, y];
}

function Map({ hops, sc, mode, t, sel, onSel }: { hops: Hop[]; sc: Sc; mode: "local" | "fed"; t: number; sel: number | null; onSel: (i: number) => void }) {
  const st = laneState(hops, sc, mode, t);
  const n = hops.length + 2;
  const pts = Array.from({ length: n }, (_, i) => nodeXY(i, n));
  const path = (i: number) => { const [x1, y1] = pts[i], [x2, y2] = pts[i + 1]; return `M${x1},${y1} Q${(x1 + x2) / 2},${Math.min(y1, y2) - 46} ${x2},${y2}`; };
  // coin position on the current segment (quadratic bezier)
  const coin = (() => {
    const i = Math.min(st.seg, n - 2), f = st.seg >= n - 1 ? 1 : st.frac;
    const [x1, y1] = pts[i], [x2, y2] = pts[i + 1], cx = (x1 + x2) / 2, cy = Math.min(y1, y2) - 46;
    const u = 1 - f;
    return st.seg >= (st.stopAt >= 0 ? st.stopAt + 1 : n - 1) ? pts[st.stopAt >= 0 ? st.stopAt + 1 : n - 1] : [u * u * x1 + 2 * u * f * cx + f * f * x2, u * u * y1 + 2 * u * f * cy + f * f * y2];
  })();
  const fed = mode === "fed";
  const accent = fed ? "#12a150" : "#d95926";
  return (
    <div className={`card p-4 transition-shadow duration-500 ${st.stopped ? "shadow-[0_0_0_2px_#12a15066]" : st.cashed ? "shadow-[0_0_0_2px_#d03b3b66]" : ""}`}>
      <div className="flex items-start gap-3">
        <div>
          <div className="font-semibold">{fed ? "With FedShield" : "Today: each bank alone"}</div>
          <div className="text-xs text-ink-muted">{fed ? "Same banks, same accounts; each model has learned from the whole network" : "Each bank's own model, trained only on its own accounts"}</div>
        </div>
        <div className="ml-auto text-right min-h-[40px]">
          {st.stopped && <div className="text-good font-semibold" style={{ animation: "fadein .4s ease both" }}>Frozen at minute {st.at} · {inr(sc.amount)} saved</div>}
          {st.cashed && <div className="text-critical font-semibold" style={{ animation: "fadein .4s ease both" }}>Cashed out at minute {sc.cashout} · {inr(sc.amount)} lost</div>}
          {!st.stopped && !st.cashed && <div className="text-ink-2 text-sm tabular-nums">{t > 0 ? `money moving · minute ${Math.floor(t)}` : "waiting"}</div>}
        </div>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto mt-1" role="img" aria-label={`${fed ? "With FedShield" : "Alone"}: money path`}>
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
          const r = 26, c = 2 * Math.PI * (r + 7);
          const freezeHere = st.stopped && i === st.stopAt + 1;
          return (
            <g key={i} transform={`translate(${x},${y})`} onClick={() => isHop && onSel(i - 1)} style={{ cursor: isHop ? "pointer" : "default" }}>
              {freezeHere && <circle r={r + 22} fill={`url(#g${mode})`} style={{ animation: "burst 1.2s ease-out infinite" }} />}
              {i === n - 1 && st.cashed && <circle r={r + 22} fill="#d03b3b33" style={{ animation: "burst 1s ease-out infinite" }} />}
              <circle r={r} fill="var(--c-surface)" stroke={isHop ? BANK_COLOR[h!.bank] ?? "#888" : "var(--c-axis)"} strokeWidth={sel === i - 1 && isHop ? 5 : 3} opacity={reached || i === 0 ? 1 : .45} />
              {isHop && <circle r={r + 7} fill="none" stroke="var(--c-line)" strokeWidth={4} />}
              {isHop && reached && <circle r={r + 7} fill="none" stroke={flag ? "#d03b3b" : "var(--c-muted)"} strokeWidth={4} strokeLinecap="round"
                strokeDasharray={`${c * score} ${c}`} transform="rotate(-90)" style={{ transition: "stroke-dasharray .8s ease" }} />}
              {isHop && <line x1={0} y1={-(r + 3)} x2={0} y2={-(r + 11)} stroke="var(--c-ink)" strokeWidth={2} transform={`rotate(${thr * 360})`} />}
              <text textAnchor="middle" y={5} fontSize={i === 0 || i === n - 1 ? 18 : 13} fontWeight={700} fill="var(--c-ink)">
                {i === 0 ? "₹" : i === n - 1 ? "ATM" : BANKS[h!.bank]?.mono ?? "?"}</text>
              <text textAnchor="middle" y={r + 26} fontSize={12} fill="var(--c-ink-2)">
                {i === 0 ? sc.victim.split(",")[0] : i === n - 1 ? "cash-out" : `${bn(h!.bank, true)} · ${reached ? Math.round(score * 100) + "%" : "…"}`}</text>
              {flag && !freezeHere && <text textAnchor="middle" y={-(r + 16)} fontSize={11} fontWeight={700} fill="#d03b3b" style={{ animation: "fadein .3s ease both" }}>FLAG</text>}
              {freezeHere && <g style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both" }}><rect x={-44} y={-r - 44} width={88} height={22} rx={5} fill="#12a150" /><text textAnchor="middle" y={-r - 28} fontSize={12} fontWeight={800} fill="#fff">FROZEN</text></g>}
              {i === n - 1 && st.cashed && <g style={{ animation: "stamp .5s cubic-bezier(.2,1.6,.4,1) both" }}><rect x={-50} y={-r - 44} width={100} height={22} rx={5} fill="#d03b3b" /><text textAnchor="middle" y={-r - 28} fontSize={12} fontWeight={800} fill="#fff">CASHED OUT</text></g>}
            </g>
          );
        })}
        {t > 0 && !st.cashed && (
          <g transform={`translate(${coin[0]},${coin[1]})`}>
            <circle r={13} fill={st.stopped ? "#12a150" : "#f2b705"} stroke="#fff" strokeWidth={2.5} style={{ filter: "drop-shadow(0 2px 4px rgba(0,0,0,.3))" }} />
            <text textAnchor="middle" y={5} fontSize={13} fontWeight={800} fill="#3b2a00">₹</text>
          </g>
        )}
      </svg>
    </div>
  );
}

export default function Simulator() {
  const [hops, setHops] = useState<Hop[]>([]);
  const [sc, setSc] = useState<Sc>();
  const [list, setList] = useState<{ key: string; name: string }[]>([]);
  const [sum, setSum] = useState<any>({});
  const [key, setKey] = useState("arrest");
  const [seed, setSeed] = useState(0);
  const [err, setErr] = useState<string>();
  const [t, setT] = useState(0);
  const [play, setPlay] = useState(false);
  const [speed, setSpeed] = useState(4);                 // simulated minutes per real second
  const [sel, setSel] = useState<number | null>(null);
  const first = useRef(true);
  const raf = useRef<number>();
  useEffect(() => {
    setPlay(false); setT(0); setSel(null);
    get(`/simulator?scenario=${key}&seed=${seed}`).then((d) => {
      setHops(d.hops); setSc(d.scenario); setList(d.scenarios); setSum(d.summary);
      const auto = first.current && new URLSearchParams(location.search).has("autoplay");
      if (auto || !first.current) setTimeout(() => setPlay(true), 350);
      first.current = false;
    }).catch((e) => setErr(e.message));
  }, [key, seed]);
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

  if (err) return <div className="card p-4 text-sm">Simulator unavailable: {err}</div>;
  if (!hops.length || !sc) return <div className="text-ink-muted text-sm">Loading…</div>;
  const end = sc.cashout + 2;
  const h = sel != null ? hops[sel] : null;
  return (
    <Chapters chapters={[
      { key: "scam", title: "One scam, two outcomes", sub: "Alone vs with FedShield", body: <div className="space-y-3">
      <section className="card p-4">
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Scenario">
          {list.map((x) => (
            <button key={x.key} onClick={() => { if (x.key === "shuffle") setSeed(seed + 1); setKey(x.key); }}
              className={`text-xs px-3 py-1.5 rounded-full border transition-all ${key === x.key ? "bg-brand text-white border-brand scale-105" : "border-line hover:bg-raised hover:-translate-y-0.5"}`}>
              {x.key === "shuffle" ? "🎲 " : ""}{x.name}</button>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_300px] gap-5 mt-3">
          <div key={sc.key + seed} style={{ animation: "fadein .4s ease both" }}>
            <div className="label">{sc.victim}</div>
            <h2 className="text-lg font-semibold mt-0.5">{sc.name}: {inr(sc.amount)} through {hops.length} mule account{hops.length > 1 ? "s" : ""}</h2>
            <p className="text-sm text-ink-2 mt-1 leading-relaxed">{sc.story}</p>
          </div>
          <div>
            <div className="flex items-baseline justify-between"><span className="label">Clock</span>
              <span className={`text-3xl font-semibold tabular-nums ${t > GOLDEN ? "text-critical" : ""}`}>{String(Math.floor(t)).padStart(2, "0")}:{String(Math.floor((t % 1) * 60)).padStart(2, "0")}</span></div>
            <input type="range" min={0} max={end} step={0.1} value={t} aria-label="Scrub the timeline"
              onChange={(e) => { setPlay(false); setT(+e.target.value); }} className="w-full accent-[#2f6fd0] mt-1" />
            <div className="flex justify-between text-[10px] text-ink-muted -mt-0.5"><span>victim pays</span><span>golden hour ends · 60 min</span></div>
            <div className="flex gap-1.5 mt-2">
              <button className="btn-primary flex-1 inline-flex items-center justify-center gap-1.5 text-xs" onClick={() => { if (t >= end) setT(0); setPlay(!play); }}>
                <Icon name="play" size={13} />{play ? "Pause" : t > 0 && t < end ? "Resume" : t >= end ? "Replay" : "Launch scam"}</button>
              {[2, 4, 8].map((s) => <button key={s} onClick={() => setSpeed(s)} className={`btn text-xs px-2 ${speed === s ? "bg-raised border-ink-muted" : ""}`}>{s / 4}×</button>)}
              <button className="btn text-xs px-2" onClick={() => { setPlay(false); setT(0); }} aria-label="Reset">↺</button>
            </div>
          </div>
        </div>
      </section>
      <div className="grid grid-cols-1 xl:grid-cols-[1fr_250px] gap-3">
        <div className="space-y-3">
          <Map hops={hops} sc={sc} mode="local" t={t} sel={sel} onSel={setSel} />
          <Map hops={hops} sc={sc} mode="fed" t={t} sel={sel} onSel={setSel} />
        </div>
        <div className="card p-4 text-sm">
          {h ? (
            <div key={sel} style={{ animation: "fadein .3s ease both" }}>
              <div className="label">Mule account {sel! + 1}</div>
              <div className="font-semibold mt-1" style={{ color: BANK_COLOR[h.bank] }}>{bn(h.bank)}</div>
              <div className="font-mono text-xs text-ink-muted">{h.account}</div>
              <div className="mt-3 space-y-2.5">
                {[["Bank alone", h.local_score, h.local_threshold], ["With FedShield", h.fed_score, h.fed_threshold]].map(([l, v, th]: any) => (
                  <div key={l}><div className="flex text-xs"><span>{l}</span><span className={`ml-auto font-semibold ${v >= th ? "text-critical" : "text-ink-2"}`}>{Math.round(v * 100)}% {v >= th ? "flag" : "pass"}</span></div>
                    <div className="relative h-2 rounded-full bg-raised mt-1"><div className="absolute h-2 rounded-full" style={{ width: `${v * 100}%`, background: v >= th ? "#d03b3b" : "var(--c-muted)", transition: "width .6s" }} />
                      <div className="absolute -top-0.5 h-3 w-0.5 bg-ink" style={{ left: `${th * 100}%` }} /></div></div>))}
              </div>
              <p className="text-xs text-ink-muted mt-3">A real held-out NFPC mule, {KIND_LABEL[h.kind ?? ""] ?? ""}. Its bank's alert reason: {h.typology ?? "not recorded"}.</p>
            </div>
          ) : (
            <div className="text-ink-muted text-xs leading-relaxed">
              <div className="label mb-2">How to play</div>
              <p>Press <b>Launch scam</b>, or drag the clock to scrub through time.</p>
              <p className="mt-2">Click any bank node to see that mule account's real scores, alone and with the network.</p>
              <p className="mt-2">The ring around a bank fills to its risk score; the tick marks its alert line.</p>
              <p className="mt-2">Try <b>🎲 Shuffle</b>: a new chain of real accounts every time.</p>
            </div>
          )}
        </div>
      </div>
      </div> },
      { key: "real", title: "Real laundering chains", sub: "AMLworld evidence", body: <div><RealChain /></div> },
      { key: "method", title: "How this was built", sub: "Real scores, no staging", body: <div>      <section className="card p-5 text-sm text-ink-2 leading-relaxed">
        <div className="font-medium text-ink mb-1 flex items-center gap-2"><Icon name="check" className="text-good" />What is real here</div>
        Each hop is a <b>real held-out mule account</b> from NFPC Phase-2 (shown hashed), picked by its actual scores from one of four
        groups: caught only with FedShield, caught by both, caught by neither, or caught only by the bank alone. The scenarios mix them on
        purpose, so some chains are stopped by the bank alone too and some by nobody. Scores and thresholds are the models' real outputs;
        the chain, amounts and timings are illustrative, because accounts at different simulated banks are not linked by real transfers.
        <div className="mt-2 text-xs text-ink-muted">All {sum.test_mules} held-out mules: {sum.rescued} caught only with FedShield, {sum.both} by both, {sum.neither} by neither, {sum.local_only} only by the bank alone (net +{(sum.rescued ?? 0) - (sum.local_only ?? 0)}).</div>
      </section>
</div> },
    ]} />
  );
}

const BANKS5 = ["Bank-A", "Bank-B", "Bank-C", "Bank-D", "Bank-E"];
const C5: Record<string, string> = { "Bank-A": "#3987e5", "Bank-B": "#d95926", "Bank-C": "#199e70", "Bank-D": "#9a5bd6", "Bank-E": "#c98a00" };

function RealChain() {
  const [c, setC] = useState<any>();
  const [mode, setMode] = useState<"local" | "fed">("local");
  useEffect(() => { get("/aml_chains").then(setC).catch(() => setC(null)); }, []);
  if (c === undefined) return null;
  if (c === null) return (
    <section className="card p-5 text-sm text-ink-2">Real-chain evidence not generated yet: run <code>python -m fedshield.experiments.aml_chains</code>.</section>
  );
  const sc = c.showcase;
  const W = 760, lanes = sc ? sc.banks : [];
  const laneY = (b: string) => 40 + lanes.indexOf(b) * 62;
  const H = 40 + Math.max(1, lanes.length) * 62;
  // place nodes left→right by first appearance in the time-ordered transfers
  const order: string[] = [];
  sc?.edges.forEach((e: any) => { [e.src, e.dst].forEach((n: string) => { if (!order.includes(n)) order.push(n); }); });
  sc?.nodes.forEach((n: any) => { if (!order.includes(n.id)) order.push(n.id); });
  const byId: Record<string, any> = Object.fromEntries((sc?.nodes ?? []).map((n: any) => [n.id, n]));
  const x = (id: string) => 70 + (order.indexOf(id) / Math.max(1, order.length - 1)) * (W - 140);
  const flagged = (n: any) => (mode === "local" ? n.local_score >= n.local_thr : n.fed_score >= n.fed_thr);
  const pct1 = (v: number) => (v < 0.05 ? `${(v * 100).toFixed(2)}%` : `${Math.round(v * 100)}%`);

  return (
    <section className="card p-6">
      <div className="flex flex-wrap items-start gap-4">
        <div className="flex-1 min-w-[280px]">
          <div className="label">Real data · IBM AMLworld (synthetic bank network, labelled laundering)</div>
          <h2 className="text-lg font-semibold mt-1">Real laundering chains cross banks. Does anyone catch them?</h2>
          <p className="text-sm text-ink-2 mt-1">A chain is a connected group of laundering transfers. We kept the {c.chains_evaluated.toLocaleString("en-IN")} chains that span 3 or more of {c.institutions} banks, and judged only accounts whose labels no model ever saw.</p>
        </div>
        <div className="inline-flex rounded-md border border-line overflow-hidden text-sm self-start" role="group" aria-label="Detection mode">
          <button onClick={() => setMode("local")} className={`px-3 py-1.5 ${mode === "local" ? "bg-[#d95926] text-white" : "hover:bg-raised"}`}>Each bank alone</button>
          <button onClick={() => setMode("fed")} className={`px-3 py-1.5 ${mode === "fed" ? "bg-brand text-white" : "hover:bg-raised"}`}>FedShield + registry</button>
        </div>
      </div>

      <div className="grid sm:grid-cols-3 gap-3 mt-4">
        {[["Chains interrupted", c.chains_interrupted, "at least one held-out account in the chain flagged"],
          ["Chain accounts flagged", c.chain_accounts_flagged, "share of held-out chain accounts flagged"],
          ["False-alarm rate", c.false_alarm_rate, "held-out clean accounts flagged"]].map(([l, v, sub]: any) => (
          <div key={l} className="rounded-lg border border-line p-3">
            <div className="label">{l}</div>
            <div className="text-2xl font-semibold mt-1" style={{ color: mode === "local" ? "#d95926" : "var(--c-brand)" }}>
              {pct1(mode === "local" ? v.each_bank_alone : v.fedshield_registry)}
            </div>
            <div className="text-[11px] text-ink-muted">{sub} · other mode {pct1(mode === "local" ? v.fedshield_registry : v.each_bank_alone)}</div>
          </div>
        ))}
      </div>

      {sc && (
        <div className="mt-5">
          <div className="text-sm font-medium">One real chain across {sc.banks.length} banks, transfers in time order</div>
          <div className="overflow-x-auto">
            <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[640px] h-auto" role="img" aria-label="Laundering chain across banks">
              {lanes.map((b: string) => (
                <g key={b}>
                  <line x1={60} y1={laneY(b)} x2={W - 20} y2={laneY(b)} stroke="var(--c-line)" />
                  <text x={8} y={laneY(b) + 4} fontSize={12} fill={C5[b] ?? "var(--c-ink)"} fontWeight={600}>{bn(b, true)}</text>
                </g>
              ))}
              {sc.edges.map((e: any, i: number) => byId[e.src] && byId[e.dst] && (
                <line key={i} x1={x(e.src)} y1={laneY(byId[e.src].bank)} x2={x(e.dst)} y2={laneY(byId[e.dst].bank)}
                  stroke="var(--c-muted)" strokeOpacity={0.6} markerEnd="url(#arr)" />
              ))}
              <defs><marker id="arr" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0L10,5L0,10z" fill="var(--c-muted)" /></marker></defs>
              {sc.nodes.map((n: any) => {
                const f = flagged(n);
                if (!n.held_out) return (
                  <g key={n.id} transform={`translate(${x(n.id)},${laneY(n.bank)})`}>
                    <circle r={4} fill="var(--c-axis)"><title>{n.id} · {bn(n.bank)} · training account (label used in training; not scored)</title></circle>
                  </g>
                );
                return (
                  <g key={n.id} transform={`translate(${x(n.id)},${laneY(n.bank)})`}>
                    <circle r={f ? 11 : 8} fill={f ? "#d03b3b" : "var(--c-surface)"} stroke={f ? "#d03b3b" : C5[n.bank]} strokeWidth={2} style={{ transition: "all .4s" }}>
                      <title>{n.id} · {bn(n.bank)} · own model {pct1(n.local_score)} (thr {pct1(n.local_thr)}) · FedShield {pct1(n.fed_score)} (thr {pct1(n.fed_thr)}){n.held_out ? " · held-out" : ""}</title>
                    </circle>
                  </g>
                );
              })}
            </svg>
          </div>
          <p className="text-[11px] text-ink-muted mt-1">Large circles = held-out accounts (red = flagged). Small grey dots = training accounts, whose labels were used for training, so they are not scored here. Hover a circle for both scores.</p>
        </div>
      )}
      <p className="text-xs text-ink-muted mt-3">
        Chains FedShield interrupts and no single bank does: <b>{c.chains_only_fedshield_interrupts}</b>; the reverse: <b>{c.chains_only_local_interrupts}</b>.
        Banks are 5 groups of AMLworld bank IDs; each sees only transfers touching its own accounts.
      </p>
    </section>
  );
}
