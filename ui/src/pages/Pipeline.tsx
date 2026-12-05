import { useEffect, useMemo, useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BANK_COLOR, bn, get, post, session, wsUrl } from "../api";
import { axis, tooltipStyle } from "../components/ui";
import FedStory, { FED_STEPS } from "../components/FedStory";

type Ev = Record<string, any>;

export default function Pipeline() {
  const [ds, setDs] = useState<{ registered: string[]; available: Record<string, boolean> }>();
  const [cfg, setCfg] = useState({ dataset: session()?.dataset === "fih26" ? "fih26" : "nfpc", attack: "", n_trees: 40 });
  const [events, setEvents] = useState<Ev[]>([]);
  const [err, setErr] = useState<string>();
  const [step, setStep] = useState(0);
  const [follow, setFollow] = useState(true);

  useEffect(() => { get("/datasets").then(setDs).catch(() => {}); }, []);
  useEffect(() => {
    const ws = new WebSocket(wsUrl(`/api/pipeline`));
    ws.onmessage = (m) => {
      const e: Ev = JSON.parse(m.data);
      if (e.stage === "load" && e.status === "loading") { setEvents([e]); setErr(undefined); }
      else setEvents((p) => [...p, e]);
      if (e.stage === "error") setErr(e.message);
    };
    return () => ws.close();
  }, []);

  const load = events.find((e) => e.stage === "load" && e.status === "ready");
  const setup = events.find((e) => e.stage === "setup");
  const trees = events.filter((e) => e.stage === "tree");
  const g1 = [...events].reverse().find((e) => e.stage === "gate1");
  const hist = [...events].reverse().find((e) => e.stage === "histograms");
  const done = events.find((e) => e.stage === "done");
  const banks: string[] = load?.banks ?? [];
  const running = events.length > 0 && !done && !err;
  const curve = trees.filter((t) => t.eval_auprc != null).map((t) => ({ round: t.round, auprc: t.eval_auprc }));
  const sentMB = useMemo(() => events.filter((e) => e.stage === "histograms").reduce((a, e) => a + Object.values(e.sent as Record<string, any>).reduce((x: number, v: any) => x + v.bytes, 0), 0) / 1e6, [events.length]);
  const g1Out = useMemo(() => { const c: Record<string, number> = {}; trees.forEach((t) => (t.gate1_rejected || []).forEach((b: string) => (c[b] = (c[b] || 0) + 1))); return c; }, [trees.length]);
  const nT = setup?.n_trees ?? cfg.n_trees;
  const atk = setup ? Object.entries(setup.banks as Record<string, any>).find(([, v]) => v.attack)?.[0] : undefined;

  const liveStep = !events.length ? -1 : trees.length ? FED_STEPS.indexOf("tree") : hist ? FED_STEPS.indexOf("sum") : setup ? FED_STEPS.indexOf("byz") : FED_STEPS.indexOf("local");
  // while a run is going, the explainer walks through all 8 steps (each round repeats them), 7 s per step
  useEffect(() => {
    if (!follow || !running) return;
    const h = window.setInterval(() => setStep((x) => (x + 1) % FED_STEPS.length), 7000);
    return () => window.clearInterval(h);
  }, [follow, running]);

  async function start() {
    setErr(undefined); setFollow(true); setStep(0);
    try { await post("/pipeline/run", { dataset: cfg.dataset, n_trees: cfg.n_trees, sample: 30000, attack: cfg.attack || null, dp_epsilon: null, byzantine: true, secure_agg: true }); }
    catch (e: any) { setErr(e.message); }
  }

  const per = (f: (b: string) => string, bad?: (b: string) => boolean) => (
    <div className="grid grid-cols-3 gap-1 mt-1">{banks.map((b) => <div key={b} className={`rounded px-1.5 py-1 text-[10.5px] ${bad?.(b) ? "bg-critical/10 text-critical" : "bg-raised"}`}>
      <div className="font-medium" style={{ color: bad?.(b) ? undefined : BANK_COLOR[b] }}>{bn(b, true)}</div><div className="tabular-nums truncate">{f(b)}</div></div>)}</div>);

  // the same steps as the explainer, filled with this run's real values
  const LIVE: { k: string; t: string; on: boolean; body: JSX.Element | null | undefined }[] = [
    { k: "local", t: "Local data", on: !!setup, body: setup && per((b) => `${setup.banks[b].rows.toLocaleString("en-IN")} rows · ${setup.banks[b].positives} positives`) },
    { k: "quality", t: "Quality gate", on: !!load, body: load && <div className="text-[11px] text-ink-2">Runs when a bank joins: each bank checks its own table against the contract. This run uses {load.features} contract features of {String(load.dataset).toUpperCase()}.</div> },
    { k: "byz", t: "Byzantine gates", on: !!setup, body: setup && <>
      <div className="text-[10.5px] text-ink-muted">Gate 2 · peer score of each probe model</div>{per((b) => `${setup.gate2?.[b]?.peer_auprc?.toFixed(3) ?? "—"} ${setup.gate2?.[b]?.rejected ? "✕ out" : "✓"}`, (b) => !!setup.gate2?.[b]?.rejected)}
      {g1 && <><div className="text-[10.5px] text-ink-muted mt-1.5">Gate 1 · agreement with the others (latest round){Object.keys(g1.cos ?? {}).length ? "" : ": needs 3 or more banks, so not run this round"}</div>{per((b) => setup.gate2?.[b]?.rejected ? "out (Gate 2)" : g1.cos?.[b] != null ? `${g1.cos[b].toFixed(2)}${g1Out[b] ? ` · out ${g1Out[b]}×` : ""}` : "—", (b) => !!g1Out[b] || !!setup.gate2?.[b]?.rejected)}</>}</> },
    { k: "keys", t: "X25519 key pairs", on: !!hist, body: hist && <div className="text-[11px] text-ink-2">{Object.keys(hist.sent).length * (Object.keys(hist.sent).length - 1) / 2} pair(s) among the {Object.keys(hist.sent).length} participating banks, fresh keys every round; the aggregator saw public keys only.</div> },
    { k: "mask", t: "Masked numbers sent", on: !!hist, body: hist && per((b) => (hist.masked_preview?.[b] ?? []).slice(0, 2).join(" ") || "—") },
    { k: "sum", t: "Secure sum", on: !!hist, body: hist && <div className="text-[11px] text-ink-2"><b>{sentMB.toFixed(1)} MB</b> of masked histograms so far; only network totals decoded; <b className="text-good">0</b> customer rows shared.</div> },
    { k: "shamir", t: "Shamir recovery", on: !!hist, body: hist && <div className="text-[11px] text-ink-2">{Object.keys(hist.sent).length >= 3 ? "Key shares exchanged every round; no bank dropped out in this run, so none were opened." : "Needs 3 or more participating banks; with fewer, there is nothing to recover from."}</div> },
    { k: "tree", t: "Trees → federated model", on: trees.length > 0, body: trees.length ? <>
      <div className="flex items-baseline gap-2 text-[11px]"><b className="text-base tabular-nums">{trees.length}/{nT}</b> trees · AUC-PR <b>{curve[curve.length - 1]?.auprc?.toFixed(3) ?? "…"}</b>{done && <span className="text-good ml-auto">✓ done in {done.seconds.toFixed(0)} s</span>}</div>
      <div className="h-14 mt-1"><ResponsiveContainer><LineChart data={curve} margin={{ left: 0, right: 4, top: 2, bottom: 0 }}>
        <XAxis dataKey="round" {...axis} hide /><YAxis {...axis} domain={[0, 1]} hide /><Tooltip {...tooltipStyle} formatter={(v: number) => v.toFixed(3)} labelFormatter={(l) => `tree ${l}`} />
        <Line dataKey="auprc" stroke="#3987e5" strokeWidth={2} dot={false} isAnimationActive={false} /></LineChart></ResponsiveContainer></div></> : null },
  ];

  return (
    <div className="h-full grid grid-cols-1 xl:grid-cols-[1fr_380px] gap-3 min-h-0">
      <section className="card p-5 flex flex-col min-h-0">
        <h2 className="font-semibold">How three local views become one federated model</h2>
        <p className="text-xs text-ink-muted mb-3">The same steps as the run on the right, with small numbers you can follow by hand. Start a run and this walks through every step while it trains; click any step to stop and look.{running && !follow && <button className="ml-2 text-brand underline" onClick={() => setFollow(true)}>resume following</button>}</p>
        <div className="flex-1 min-h-0"><FedStory step={step} onStep={(n) => { setFollow(false); setStep(n); }} /></div>
      </section>

      <section className="card p-4 flex flex-col min-h-0">
        <div className="font-semibold text-sm">Run it for real</div>
        <div className="flex flex-wrap gap-1.5 mt-2">
          <select className="btn text-xs" value={cfg.dataset} onChange={(e) => setCfg({ ...cfg, dataset: e.target.value })} aria-label="dataset">
            {(ds?.registered ?? ["nfpc"]).map((d) => <option key={d} value={d} disabled={ds && !ds.available[d]}>{d.toUpperCase()}</option>)}</select>
          <select className="btn text-xs" value={cfg.n_trees} onChange={(e) => setCfg({ ...cfg, n_trees: +e.target.value })} aria-label="trees">
            {[20, 40, 80].map((n) => <option key={n} value={n}>{n} trees</option>)}</select>
          <select className="btn text-xs" value={cfg.attack} onChange={(e) => setCfg({ ...cfg, attack: e.target.value })} aria-label="attack">
            <option value="">All banks honest</option><option value="label_flip">One bank flips labels</option><option value="gradient_scale">One bank sends huge updates</option></select>
          <button className="btn-primary text-xs flex-1" disabled={running} onClick={start}>{running ? "Running…" : "▶ Start a run"}</button>
        </div>
        {atk && <div className="text-[11px] text-critical mt-2">⚠ {bn(atk, true)} is the attacker in this run: watch the gates.</div>}
        {err && <div className="text-xs text-critical mt-2">{err}</div>}
        <div className="flex-1 min-h-0 overflow-hidden mt-3 space-y-1.5">
          {LIVE.map((l, i) => (
            <button key={l.k} onClick={() => { setFollow(false); setStep(FED_STEPS.indexOf(l.k)); }}
              className={`w-full text-left rounded-lg border px-2.5 py-1.5 transition-all ${FED_STEPS.indexOf(l.k) === step ? "border-brand bg-brand/5" : "border-line"} ${l.on ? "" : "opacity-50"}`}>
              <div className="flex items-center gap-2 text-xs"><span className={`w-4 h-4 rounded-full grid place-items-center text-[9px] font-semibold ${l.on ? "bg-brand text-white" : "bg-raised"}`}>{i + 1}</span><b>{l.t}</b>
                {running && FED_STEPS.indexOf(l.k) === liveStep && <span className="ml-auto w-2 h-2 rounded-full bg-brand animate-pulse" />}</div>
              {l.on && l.body}
            </button>))}
        </div>
        <p className="text-[10.5px] text-ink-muted mt-2">A real, smaller run on this server (30,000-account sample, depth 4). The production model: all accounts, 250 trees, depth 6.</p>
      </section>
    </div>
  );
}
