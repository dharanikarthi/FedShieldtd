import { useEffect, useState } from "react";
import { BANKS, FIH_BANKS, FIH_METRIC_KEY, get, num, pct, session } from "../api";
import { Section } from "./ui";

// FIH 2026 outcome (results/fih26_final.json via /api/fih26/final): final leaderboard, FedShield on the full data,
// federated bagging and lessons. Aggregates only; a bank login sees its own bank's rows (server-enforced).
const BOARD: Record<string, string> = {
  fraud_transactions: "Fraud transactions", loan_default: "Loan default", payment_sessions: "Payment sessions", mule_accounts: "Mule accounts",
};
const SYS: Record<string, string> = {
  "LOCAL (each bank alone)": "Each bank alone", "FEDERATED (FedShield)": "FedShield federated",
  "FEDERATED + PSI (FedShield)": "FedShield + PSI", "POOLED (ensemble)": "Pooled (reference only)",
};
const BAG: Record<string, string> = { local: "Each bank alone", fed_equal: "Shared models, equal say", fed_weighted: "Shared models, weighted by mules" };
const ord = (n: number) => (n === 1 ? "1st" : n === 2 ? "2nd" : n === 3 ? "3rd" : `${n}th`);

export default function FihFinal() {
  const s = session()!;
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string>();
  useEffect(() => { get("/fih26/final").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <div className="card p-3 text-xs text-ink-muted">Competition outcome not available: {err}</div>;
  if (!d) return null;
  const lb = d.leaderboard ?? {}, fs = d.fedshield ?? {}, ov = fs.overall ?? {};
  const gap = (k: string) => { const L = ov["LOCAL (each bank alone)"]?.AP, P = ov["POOLED (ensemble)"]?.AP, F = ov[k]?.AP; return L != null && P != null && F != null && P !== L ? (F - L) / (P - L) : null; };
  const banks = FIH_BANKS.filter((b) => (fs.comparison ?? []).some((r: any) => r.bank === FIH_METRIC_KEY[b]));
  const nc = fs.new_customers ?? {};
  const bag = d.federated_bagging?.views?.all ?? {};
  const bagBanks = Object.keys(bag.local?.per_bank ?? {});
  return (
    <>
      <Section title="FIH 2026 final leaderboard" sub="Final rank = private window (Jan–Mar 2026) score of each team's best public (Oct–Dec 2025) file. Public scores were visible during the event; private scores were revealed at the end.">
        <table className="w-full text-sm">
          <thead className="text-xs text-ink-muted"><tr>
            <th className="text-left py-1 font-medium">Board</th><th className="text-left font-medium">Metric</th>
            <th className="text-right font-medium">Public</th><th className="text-right font-medium">Private (final)</th>
            <th className="text-right font-medium">Final rank</th><th className="text-left font-medium pl-4">Next best</th></tr></thead>
          <tbody>{["fraud_transactions", "loan_default", "payment_sessions", "mule_accounts"].filter((k) => lb[k]).map((k) => {
            const r = lb[k], o = r.leader ?? r.runner_up;
            return (
              <tr key={k} className="border-t border-line">
                <td className="py-1.5 font-medium">{BOARD[k]}</td><td>{r.metric}</td>
                <td className="text-right tabular-nums">{num(r.public)}</td>
                <td className="text-right tabular-nums font-semibold">{num(r.private)}</td>
                <td className={`text-right ${r.rank_private === 1 ? "text-good font-semibold" : ""}`}>{ord(r.rank_private)} of {r.teams}</td>
                <td className="pl-4 text-xs text-ink-muted">{o ? `${o.team}: ${num(o.private)}${r.leader ? " (ahead)" : ""}` : "—"}</td>
              </tr>);
          })}</tbody>
        </table>
        <p className="text-[11px] text-ink-muted mt-2">Mule accounts: 0.731 public fell to 0.140 private. The submitted file moved accounts that were quiet in Oct–Dec to the bottom, which held for the public window but not for Jan–Mar.</p>
      </Section>

      <Section title="FedShield on the full data" sub={`${fs.holdout ?? ""}. Same features for every setting; the pooled model is the competition ensemble trained on all banks' data (not legally possible, shown as the ceiling).`}>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
          {Object.keys(SYS).filter((k) => ov[k]).map((k) => (
            <div key={k} className={`rounded-lg border px-3 py-2 ${k.startsWith("FEDERATED (") ? "border-brand" : "border-line"}`}>
              <div className="text-xs text-ink-muted">{SYS[k]}</div>
              <div className="font-semibold text-lg tabular-nums">{num(ov[k].AP)}</div>
              <div className="text-[11px] text-ink-muted">ROC AUC {num(ov[k].ROC_AUC)} · top 1% catches {pct(ov[k].top_1pct?.recall, 1)}</div>
              {k.startsWith("FEDERATED") && gap(k) != null && <div className="text-[11px] text-brand mt-0.5">closes {pct(gap(k), 0)} of the gap to pooled</div>}
            </div>))}
        </div>
        {banks.length > 0 && (
          <table className="w-full text-sm mt-3">
            <thead className="text-xs text-ink-muted"><tr>
              <th className="text-left py-1 font-medium">Bank</th><th className="text-right font-medium">Alone</th><th className="text-right font-medium">FedShield</th>
              <th className="text-right font-medium">+ PSI</th><th className="text-right font-medium">Best gain</th>
              <th className="text-right font-medium">New customers: alone → FedShield</th></tr></thead>
            <tbody>{banks.map((b) => {
              const r = (fs.comparison ?? []).find((x: any) => x.bank === FIH_METRIC_KEY[b]) ?? {};
              const best = Math.max(r.F ?? 0, r.FP ?? 0), n = nc[FIH_METRIC_KEY[b]];
              return (
                <tr key={b} className="border-t border-line">
                  <td className="py-1.5">{BANKS[b]?.name ?? b}</td>
                  <td className="text-right tabular-nums">{num(r.L)}</td><td className="text-right tabular-nums font-medium">{num(r.F)}</td><td className="text-right tabular-nums">{num(r.FP)}</td>
                  <td className="text-right tabular-nums text-good">{r.L ? `+${Math.round((100 * (best - r.L)) / r.L)}%` : "—"}</td>
                  <td className="text-right tabular-nums">{n?.L ? <>{num(n.L.auprc)} → <b>{num(n.F?.auprc)}</b> <span className="text-[11px] text-ink-muted">({n.L.mules} mules)</span></> : "—"}</td>
                </tr>);
            })}</tbody>
          </table>)}
      </Section>

      {bagBanks.length > 0 && (
        <Section title="Another way to federate: share finished models" sub="Federated bagging: each bank trains its own model and the banks share the trained models. AP on the same holdout.">
          <table className="w-full text-sm">
            <thead className="text-xs text-ink-muted"><tr><th className="text-left py-1 font-medium">System</th>
              {s.role !== "bank" && <th className="text-right font-medium">All banks</th>}
              {bagBanks.map((b) => <th key={b} className="text-right font-medium">{b}</th>)}</tr></thead>
            <tbody>
              {Object.keys(BAG).filter((k) => bag[k]).map((k) => (
                <tr key={k} className="border-t border-line"><td className="py-1.5">{BAG[k]}</td>
                  {s.role !== "bank" && <td className="text-right tabular-nums">{num(bag[k].overall?.ap)}</td>}
                  {bagBanks.map((b) => <td key={b} className="text-right tabular-nums">{num(bag[k].per_bank?.[b])}</td>)}</tr>))}
              {s.role !== "bank" && ov["FEDERATED (FedShield)"] && (
                <tr className="border-t border-line font-medium"><td className="py-1.5">FedShield federated training</td>
                  <td className="text-right tabular-nums">{num(ov["FEDERATED (FedShield)"].AP)}</td>
                  {bagBanks.map((b) => { const id = FIH_BANKS.find((x) => (BANKS[x]?.name ?? "").startsWith(b)); return <td key={b} className="text-right tabular-nums">{num(id ? fs.per_bank_ap?.["FEDERATED (FedShield)"]?.[id] : null)}</td>; })}</tr>)}
            </tbody>
          </table>
          <p className="text-[11px] text-ink-muted mt-2">Sharing finished models rescues the smallest bank (Deccan, 73 training mules) but costs the largest ones; training one model together helps every bank.</p>
        </Section>)}

      {(d.lessons ?? []).length > 0 && (
        <Section title="What we learned on the leaderboard">
          <ul className="text-[12px] text-ink-2 space-y-1.5 list-disc pl-4">{d.lessons.map((x: string) => <li key={x}>{x}</li>)}</ul>
        </Section>)}
    </>
  );
}
