import { useEffect, useRef, useState } from "react";
import { Stat } from "../components/ui";
import { BANK_COLOR, bn, session, wsUrl } from "../api";


type Ev = {
  t: number; bank: string; account: string; cp: string; dir: "in" | "out"; amount: number; channel: string;
  score: number; threshold: number; decision: string; reasons: string; is_fraud: number;
};

const CHANNEL: Record<string, string> = {
  UPC: "UPI", UPD: "UPI", IPM: "IMPS", NTD: "NEFT", ATW: "ATM withdrawal", CSD: "Cash", OCD: "Cash", END: "Card (POS)",
  CHQ: "Cheque", FTD: "Fund transfer", FTC: "Fund transfer", P2A: "UPI to account", MAC: "Mobile banking", STD: "Standing instruction",
  RCD: "Recharge / bill", MCR: "Merchant credit", TPD: "Third-party transfer",
};
const DECISION: Record<string, { label: string; cls: string }> = {
  ALLOW: { label: "Allowed", cls: "text-good" },
  "STEP-UP": { label: "Held for review", cls: "text-[#d95926]" },
  FLAG: { label: "Credited · account flagged", cls: "text-[#d95926]" },
  BLOCK: { label: "Blocked", cls: "text-critical" },
};
const clock = (t: number) => {
  const d = Math.floor(t / 86400) + 1, h = Math.floor((t % 86400) / 3600), m = Math.floor((t % 3600) / 60);
  return { day: `day ${d}`, hm: `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}` };
};
const inr = (v: number) => `₹${v.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

export default function Stream() {
  const me = session();
  const bankView = me?.role === "bank";
  const [events, setEvents] = useState<Ev[]>([]);
  const [agg, setAgg] = useState<Record<string, { payments: number; blocked: number; step_up: number }> | null>(null);
  const [running, setRunning] = useState(true);
  const [rate, setRate] = useState(10);
  const [held, setHeld] = useState<Record<string, { score: number; out: number; amount: number; mule: number; reasons: string }>>({});
  const tot = useRef({ n: 0, out: 0, inn: 0, block: 0, hold: 0, flag: 0, muleOut: 0, muleStopped: 0 });
  useEffect(() => {
    if (!running) return;
    const ws = new WebSocket(wsUrl(`/api/stream?rate=${rate}&token=${encodeURIComponent(me?.token ?? "")}`));
    ws.onmessage = (m) => {
      const d = JSON.parse(m.data);
      if (d.aggregate) { setAgg(d.per_bank); return; }
      const e: Ev = d;
      const t = tot.current;
      t.n++; e.dir === "out" ? t.out++ : t.inn++;
      if (e.decision === "BLOCK") t.block++;
      if (e.decision === "STEP-UP") t.hold++;
      if (e.decision === "FLAG") t.flag++;
      if (e.is_fraud && e.dir === "out") { t.muleOut += e.amount; if (e.decision !== "ALLOW") t.muleStopped += e.amount; }
      if (e.decision !== "ALLOW") setHeld((h) => {
        const o = h[e.account] ?? { score: e.score, out: 0, amount: 0, mule: e.is_fraud, reasons: e.reasons };
        return { ...h, [e.account]: { ...o, out: o.out + (e.dir === "out" ? 1 : 0), amount: o.amount + (e.dir === "out" ? e.amount : 0) } };
      });
      setEvents((p) => [e, ...p].slice(0, 80));
    };
    return () => ws.close();
  }, [running, rate]);
  const t = tot.current;
  const myBank = me?.bank ? bn(me.bank, true) : "";
  const heldList = Object.entries(held).sort((a, b) => b[1].score - a[1].score);

  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
      <div className="card px-4 py-2.5 flex flex-wrap items-center gap-3 text-sm">
        <button className="btn-primary text-xs w-20" onClick={() => setRunning((r) => !r)}>{running ? "Pause" : "Resume"}</button>
        <span className={`inline-flex items-center gap-1.5 text-xs ${running ? "text-good" : "text-ink-muted"}`}>
          <span className={`w-2 h-2 rounded-full ${running ? "bg-good animate-pulse" : "bg-axis"}`} />{running ? "Live" : "Paused"}</span>
        {bankView && <>
          <span className="label ml-3">Transactions / sec</span>
          <div className="inline-flex rounded-md border border-line overflow-hidden">
            {[2, 10, 30].map((r) => <button key={r} className={`px-3 py-1 text-xs ${rate === r ? "bg-brand text-white" : "hover:bg-raised"}`} onClick={() => setRate(r)}>{r}</button>)}
          </div></>}
        <span className="text-[11px] text-ink-muted ml-auto max-w-[620px] leading-snug text-right">
          {bankView
            ? <>Real {session()?.dataset === "fih26" ? "FIH26 transactions (Jul–Sep 2025, after the holdout date)" : "NFPC transactions"} of <b>{myBank}</b>'s own held-out customers, each checked against the account's FedShield risk. The other side of each payment is outside {myBank} and appears only as a hashed counterparty. Other banks' transactions never reach this screen.</>
            : "Transactions stay inside each bank. The network operator and RBI see counts per bank only."}
        </span>
      </div>

      {!bankView && <Aggregate agg={agg} />}
      {bankView && <>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          <Stat label="Transactions checked" value={t.n.toLocaleString("en-IN")} sub={`${t.out} money out · ${t.inn} money in`} />
          <Stat label="Blocked" value={t.block} sub="money out, risk 90% or more" />
          <Stat label="Held for review" value={t.hold} sub="money out, risk above the alert line" />
          <Stat label="Flagged on arrival" value={t.flag} sub="money in to a high-risk account" />
          <Stat label="Mule money stopped" value={t.muleOut ? `${Math.round((t.muleStopped / t.muleOut) * 100)}%` : "—"} sub={`${inr(t.muleStopped)} of ${inr(t.muleOut)} sent by mules`} />
        </div>
        <div className="flex-1 min-h-0 grid grid-cols-1 xl:grid-cols-[1fr_340px] gap-3">
          <div className="card flex flex-col min-h-0 overflow-hidden">
            <div className="px-4 py-2.5 border-b border-line flex items-center"><h3 className="text-sm font-semibold">{myBank} customers' transactions, as they happen</h3><span className="ml-auto text-[11px] text-ink-muted">newest first</span></div>
            <div className="flex-1 min-h-0 overflow-auto">
              <table className="data w-full min-w-[900px] table-fixed">
                <colgroup><col className="w-16" /><col className="w-28" /><col className="w-64" /><col className="w-28" /><col className="w-16" /><col className="w-44" /><col /></colgroup>
                <thead className="sticky top-0 bg-surface z-10"><tr><th>Time</th><th>Direction</th><th>From → To</th><th className="text-right">Amount</th><th className="text-right">Risk</th><th>Action taken</th><th>Why this account is risky</th></tr></thead>
                <tbody>
                  {events.map((e, i) => {
                    const c = clock(e.t), dc = DECISION[e.decision] ?? DECISION.ALLOW, mine = <><b style={{ color: BANK_COLOR[e.bank] }}>{bn(e.bank, true)}</b> · {e.account}</>, other = <span className="text-ink-muted">{e.cp} (outside {bn(e.bank, true)})</span>;
                    return (
                      <tr key={`${e.t}-${e.account}-${i}-${t.n}`} className={e.decision !== "ALLOW" ? "bg-critical/5" : ""} style={i === 0 ? { animation: "fadein .35s ease both" } : undefined}>
                        <td className="text-ink-muted tabular-nums">{c.hm}<div className="text-[10px]">{c.day}</div></td>
                        <td>{e.dir === "out" ? <span className="text-xs font-medium text-[#d95926]">↗ Money out</span> : <span className="text-xs font-medium text-good">↙ Money in</span>}
                          <div className="text-[10px] text-ink-muted">{CHANNEL[e.channel] ?? e.channel}</div></td>
                        <td className="text-xs truncate">{e.dir === "out" ? <>{mine} → {other}</> : <>{other} → {mine}</>}</td>
                        <td className="text-right tabular-nums">{inr(e.amount)}</td>
                        <td className={`text-right tabular-nums ${e.score >= e.threshold ? "text-critical font-semibold" : ""}`}>{Math.round(e.score * 100)}%</td>
                        <td className="whitespace-nowrap"><span className={`text-xs font-medium ${dc.cls}`}>{dc.label}</span>{e.is_fraud ? <span className="block text-[10px] text-ink-muted">confirmed mule (label)</span> : null}</td>
                        <td className="text-xs text-ink-2 truncate" title={e.reasons}>{e.score >= e.threshold ? e.reasons : <span className="text-ink-muted">below the alert line</span>}</td>
                      </tr>);
                  })}
                  {!events.length && <tr><td colSpan={7} className="text-center text-ink-muted py-8">Waiting for the stream…</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
          <div className="card p-4 flex flex-col min-h-0">
            <div className="label">Accounts stopped this session</div>
            <div className="text-[11px] text-ink-muted mb-2">Risk at or above the alert line ({events[0] ? Math.round(events[0].threshold * 100) : 82}%). Money out is held or blocked; money in is credited and flagged.</div>
            <div className="flex-1 min-h-0 overflow-y-auto space-y-2">
              {heldList.map(([a, h]) => (
                <div key={a} className="rounded-lg border border-line p-2.5 text-xs" style={{ animation: "fadein .4s ease both" }}>
                  <div className="flex items-center"><span className="font-mono">{a}</span><span className="ml-auto font-semibold text-critical">{Math.round(h.score * 100)}%</span></div>
                  <div className="text-ink-muted mt-0.5">{h.out} payment{h.out === 1 ? "" : "s"} out stopped · {inr(h.amount)}</div>
                  <div className="text-ink-2 mt-0.5 truncate" title={h.reasons}>{h.reasons}</div>
                  <div className={`mt-1 text-[10px] font-medium ${h.mule ? "text-good" : "text-ink-muted"}`}>{h.mule ? `✓ confirmed mule in ${session()?.dataset === "fih26" ? "FIH26" : "NFPC"} labels` : "not a labelled mule (false alert)"}</div>
                </div>))}
              {!heldList.length && <div className="text-xs text-ink-muted">None yet.</div>}
            </div>
          </div>
        </div>
      </>}
    </div>
  );
}

function Aggregate({ agg }: { agg: Record<string, { payments: number; blocked: number; step_up: number }> | null }) {
  return (
    <div className="card p-5">
      <div className="font-semibold">Transactions checked at each member bank</div>
      <p className="text-xs text-ink-2 mt-1">Each bank checks its own customers' transactions on its own systems. Your role sees only these counts: no transaction, account or amount leaves a bank.</p>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mt-4">
        {Object.entries(agg ?? {}).map(([b, c]) => (
          <div key={b} className="rounded-lg border border-line p-4" style={{ borderTop: `3px solid ${BANK_COLOR[b] ?? "#999"}` }}>
            <div className="font-medium">{bn(b)}</div>
            <div className="text-3xl font-semibold tabular-nums mt-2">{c.payments.toLocaleString("en-IN")}</div>
            <div className="text-xs text-ink-muted">transactions checked this session</div>
            <div className="flex gap-4 text-sm mt-2"><span><b className="text-critical">{c.blocked}</b> blocked</span><span><b>{c.step_up}</b> held or flagged</span></div>
          </div>))}
        {!agg && <div className="text-sm text-ink-muted">Waiting for the first counts…</div>}
      </div>
    </div>
  );
}
