import { useEffect, useRef, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Stat, Tier, axis, tooltipStyle } from "../components/ui";
import { bn, wsUrl } from "../api";

type Ev = { step: number; type: string; amount: number; sender: string; receiver: string; bank: string; score: number; decision: string; reasons: string[]; is_fraud: number; latency_ms: number; receiver_fanin_24h: number };

export default function Stream() {
  const [events, setEvents] = useState<Ev[]>([]);
  const [running, setRunning] = useState(true);
  const [rate, setRate] = useState(10);
  const lat = useRef<number[]>([]);
  const tot = useRef({ n: 0, block: 0, step: 0, caught: 0, fraud: 0 });
  useEffect(() => {
    if (!running) return;
    const ws = new WebSocket(wsUrl(`/api/stream?rate=${rate}`));
    ws.onmessage = (m) => {
      const e: Ev = JSON.parse(m.data);
      lat.current.push(e.latency_ms);
      if (lat.current.length > 2000) lat.current.shift();
      const t = tot.current;
      t.n++; if (e.decision === "BLOCK") t.block++; if (e.decision === "STEP-UP") t.step++;
      if (e.is_fraud) { t.fraud++; if (e.decision !== "ALLOW") t.caught++; }
      setEvents((p) => [e, ...p].slice(0, 60));
    };
    return () => ws.close();
  }, [running, rate]);
  const sorted = [...lat.current].sort((a, b) => a - b);
  const p = (q: number) => (sorted.length ? sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))] : 0);
  const bins = Array.from({ length: 12 }, (_, i) => ({ ms: `${i * 2}-${i * 2 + 2}`, n: 0 }));
  sorted.forEach((v) => { bins[Math.min(11, Math.floor(v / 2))].n++; });
  const t = tot.current;
  const allow = Math.max(t.n - t.block - t.step, 0);
  const mix = [{ k: "Allow", v: allow, c: "#12a150" }, { k: "Step-up", v: t.step, c: "#ec835a" }, { k: "Block", v: t.block, c: "#d03b3b" }];
  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
      <div className="card px-4 py-2.5 flex items-center gap-3 text-sm">
        <button className="btn-primary text-xs w-20" onClick={() => setRunning((r) => !r)}>{running ? "Pause" : "Resume"}</button>
        <span className={`inline-flex items-center gap-1.5 text-xs ${running ? "text-good" : "text-ink-muted"}`}>
          <span className={`w-2 h-2 rounded-full ${running ? "bg-good animate-pulse" : "bg-axis"}`} />{running ? "Live" : "Paused"}</span>
        <span className="label ml-3">Events / sec</span>
        <div className="inline-flex rounded-md border border-line overflow-hidden">
          {[2, 10, 30].map((r) => <button key={r} className={`px-3 py-1 text-xs ${rate === r ? "bg-brand text-white" : "hover:bg-raised"}`} onClick={() => setRate(r)}>{r}</button>)}
        </div>
        <span className="text-[11px] text-ink-muted ml-auto max-w-[560px] leading-snug text-right">
          A PaySim-derived payment stream (about 1 fraud per 25 events), scored on the bank's own system with the federated transaction model and an online feature store. PaySim accuracy is not reported as a FedShield result.
        </span>
      </div>
      <div className="grid grid-cols-5 gap-3">
        <Stat label="Events scored" value={t.n.toLocaleString()} />
        <Stat label="Blocked" value={t.block} sub="score ≥ 0.9" />
        <Stat label="Step-up auth" value={t.step} sub="score ≥ threshold" />
        <Stat label="Fraud intercepted" value={t.fraud ? `${Math.round((t.caught / t.fraud) * 100)}%` : "—"} sub={`${t.caught}/${t.fraud} this session`} />
        <Stat label="Latency p50 / p99" value={`${p(0.5).toFixed(1)} / ${p(0.99).toFixed(1)} ms`} sub="feature lookup + scoring" />
      </div>
      <div className="flex-1 min-h-0 grid grid-cols-1 xl:grid-cols-[1fr_340px] gap-3">
        <div className="card flex flex-col min-h-0 overflow-hidden">
          <div className="px-4 py-2.5 border-b border-line flex items-center"><h3 className="text-sm font-semibold">Live decisions</h3><span className="ml-auto text-[11px] text-ink-muted">newest first · last 60</span></div>
          <div className="flex-1 min-h-0 overflow-y-auto">
            <table className="data w-full table-fixed">
              <colgroup><col className="w-14" /><col className="w-28" /><col className="w-44" /><col className="w-28" /><col className="w-20" /><col className="w-20" /><col className="w-32" /><col /></colgroup>
              <thead className="sticky top-0 bg-surface z-10"><tr><th>Hour</th><th>Bank</th><th>Payment</th><th className="text-right">Amount</th><th className="text-right">Fan-in</th><th className="text-right">Score</th><th>Decision</th><th>Top signals</th></tr></thead>
              <tbody>
                {events.map((e, i) => (
                  <tr key={`${e.step}-${e.sender}-${i}-${t.n}`} className={e.decision !== "ALLOW" ? "bg-critical/5" : ""} style={i === 0 ? { animation: "fadein .35s ease both" } : undefined}>
                    <td className="text-ink-muted tabular-nums">{e.step}</td>
                    <td className="truncate">{bn(e.bank, true)}</td>
                    <td className="truncate">{e.type}<div className="text-[11px] text-ink-muted truncate">…{e.sender} → …{e.receiver}</div></td>
                    <td className="text-right tabular-nums">{e.amount.toLocaleString("en-IN", { maximumFractionDigits: 0 })}</td>
                    <td className="text-right tabular-nums">{e.receiver_fanin_24h}</td>
                    <td className="text-right tabular-nums">{(e.score * 100).toFixed(1)}%</td>
                    <td className="whitespace-nowrap"><Tier tier={e.decision} />{e.is_fraud ? <span className="block text-[10px] text-ink-muted">label: fraud</span> : null}</td>
                    <td className="text-xs text-ink-2 truncate" title={e.reasons.join(", ")}>{e.reasons.join(", ") || "—"}</td>
                  </tr>
                ))}
                {!events.length && <tr><td colSpan={8} className="text-center text-ink-muted py-8">Waiting for the stream…</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
        <div className="flex flex-col gap-3 min-h-0">
          <div className="card p-4">
            <div className="label mb-2">Decision mix</div>
            <div className="flex h-3 rounded-full overflow-hidden bg-raised">
              {mix.map((m) => <div key={m.k} style={{ width: `${t.n ? (m.v / t.n) * 100 : 0}%`, background: m.c, transition: "width .5s" }} />)}
            </div>
            <div className="grid grid-cols-3 gap-2 mt-2 text-xs">{mix.map((m) => <div key={m.k}><span className="inline-block w-2 h-2 rounded-full mr-1" style={{ background: m.c }} />{m.k} <b>{m.v}</b></div>)}</div>
          </div>
          <div className="card p-4 flex-1 min-h-0 flex flex-col">
            <div className="label">Scoring latency</div>
            <div className="text-[11px] text-ink-muted">Last 2,000 events, ms per event</div>
            <div className="flex-1 min-h-[140px] mt-2">
              <ResponsiveContainer>
                <BarChart data={bins} margin={{ left: 0, right: 8 }}>
                  <XAxis dataKey="ms" {...axis} interval={1} />
                  <YAxis {...axis} width={36} />
                  <Tooltip {...tooltipStyle} />
                  <Bar dataKey="n" name="events" fill="#3987e5" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <p className="text-[11px] text-ink-muted mt-2">UPI's end-to-end budget is a few hundred ms; risk scoring has to fit in a small slice of it.</p>
          </div>
        </div>
      </div>
    </div>
  );
}
