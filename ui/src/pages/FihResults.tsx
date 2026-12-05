import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ErrorBar, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BANKS, FIH_BANKS, FIH_METRIC_KEY, get, num, pct, session } from "../api";
import { Section, axis, tooltipStyle } from "../components/ui";
import FihFinal from "../components/FihFinal";

// FIH26 evaluation on the holdout date (31 May 2025 → mules flagged from 90 days before to 120 days after: Mar–Sep 2025).
// A bank sees only its own row (server-enforced); the operator and RBI see every bank.
const M = [
  { k: "L", label: "Bank alone", color: "#9aa4b2" },
  { k: "F", label: "FedShield", color: "#3987e5" },
  { k: "FP", label: "FedShield + PSI", color: "#199e70" },
  { k: "R1", label: "Pooled (reference)", color: "#d95926" },
];

export default function FihResults() {
  const s = session()!;
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string>();
  useEffect(() => { get("/fih26/results").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <div className="card p-4 text-sm text-critical">{err}</div>;
  if (!d) return <div className="text-ink-muted">Loading…</div>;
  const banks = FIH_BANKS.filter((b) => d.banks[b]);
  const data = banks.map((b) => {
    const m = d.metrics[FIH_METRIC_KEY[b]] ?? {};
    const row: any = { bank: BANKS[b]?.short ?? b };
    for (const x of M) {
      const v = m[x.k];
      if (!v) continue;
      row[x.k] = v.auprc;
      row[`${x.k}_err`] = [v.auprc - (v.auprc_ci_lo ?? v.auprc), (v.auprc_ci_hi ?? v.auprc) - v.auprc];
    }
    return row;
  });
  const comp: any[] = d.comparison ?? [];
  const allRow = d.metrics.ALL;

  return (
    <div className="h-full overflow-y-auto space-y-3">
      <FihFinal />
      <Section title={s.role === "bank" ? "Your bank: alone vs FedShield vs pooled" : "Every member bank: alone vs FedShield vs pooled"}
        sub="Holdout: accounts open on 31 May 2025, scored with behaviour up to that day, checked against mules flagged from 90 days before to 120 days after (Mar–Sep 2025). PR-AUC with 95% bootstrap intervals. Random guessing ≈ the mule rate (~0.2%).">
        <div className="h-72">
          <ResponsiveContainer>
            <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -8 }}>
              <CartesianGrid vertical={false} stroke="var(--c-grid)" />
              <XAxis dataKey="bank" {...axis} />
              <YAxis {...axis} />
              <Tooltip {...tooltipStyle} formatter={(v: any) => num(v)} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              {M.filter((x) => data.some((r) => r[x.k] != null)).map((x) => (
                <Bar key={x.k} dataKey={x.k} name={x.label} fill={x.color} radius={[3, 3, 0, 0]}>
                  <ErrorBar dataKey={`${x.k}_err`} width={3} stroke="var(--c-muted)" />
                </Bar>))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Section>

      <Section title="Gain from joining, per bank" sub="Lift = FedShield − alone, with a 95% bootstrap interval. '% of gap closed' is shown only where pooled is clearly better than alone (its interval excludes 0); otherwise 'n/a'.">
        <table className="w-full text-sm">
          <thead className="text-xs text-ink-muted"><tr>
            <th className="text-left py-1 font-medium">Bank</th><th className="text-right font-medium">Mules</th>
            <th className="text-right font-medium">Alone</th><th className="text-right font-medium">FedShield</th><th className="text-right font-medium">+ PSI</th>
            <th className="text-right font-medium">Lift (95% CI)</th><th className="text-right font-medium">Lift with PSI</th>
            <th className="text-right font-medium">% gap closed</th></tr></thead>
          <tbody>{comp.map((r) => {
            const b = Object.keys(FIH_METRIC_KEY).find((x) => FIH_METRIC_KEY[x] === r.bank);
            return (
              <tr key={r.bank} className="border-t border-line">
                <td className="py-1.5">{b ? BANKS[b]?.name : r.bank}</td>
                <td className="text-right">{r.pos}</td>
                <td className="text-right">{num(r.L)}</td><td className="text-right font-medium">{num(r.F)}</td><td className="text-right">{num(r.FP)}</td>
                <td className="text-right">{r["F-L"] >= 0 ? "+" : ""}{num(r["F-L"])} <span className="text-ink-muted text-xs">{r["F-L_ci"]}</span></td>
                <td className="text-right">{r["FP-L"] >= 0 ? "+" : ""}{num(r["FP-L"])} <span className="text-ink-muted text-xs">{r["FP-L_ci"]}</span></td>
                <td className="text-right">{r.gap_closed_F_vs_R1 ?? "—"}</td>
              </tr>);
          })}</tbody>
        </table>
      </Section>

      <Section title="Ranking quality: ROC-AUC and top-5% catch" sub="ROC-AUC: chance that a real mule is ranked above a normal account (1.0 perfect, 0.5 random); it does not depend on how rare mules are. Top-5%: share of the bank's mules found by reviewing its riskiest 5% of accounts.">
        <table className="w-full text-sm">
          <thead className="text-xs text-ink-muted"><tr>
            <th className="text-left py-1 font-medium">Bank</th>
            {M.map((x) => <th key={x.k} className="text-right font-medium">{x.label}</th>)}
            <th className="text-right font-medium">Top-5% catch: alone → FedShield</th></tr></thead>
          <tbody>{banks.map((b) => {
            const m = d.metrics[FIH_METRIC_KEY[b]] ?? {};
            const best = Math.max(...M.filter((x) => x.k !== "R1").map((x) => m[x.k]?.auc ?? 0));
            return (
              <tr key={b} className="border-t border-line">
                <td className="py-1.5">{BANKS[b]?.name ?? b}</td>
                {M.map((x) => <td key={x.k} className={`text-right tabular-nums ${x.k !== "R1" && m[x.k]?.auc === best ? "font-semibold" : ""}`}>{num(m[x.k]?.auc)}</td>)}
                <td className="text-right tabular-nums">{pct(m.L?.recall_at_5pct, 0)} → <b>{pct(m.F?.recall_at_5pct, 0)}</b></td>
              </tr>);
          })}</tbody>
        </table>
        {s.role !== "bank" && d.metrics.ALL?.R1 && <div className="text-xs text-ink-muted mt-2">All banks together, pooled reference: ROC-AUC {num(d.metrics.ALL.R1.auc)} · top-5% catch {pct(d.metrics.ALL.R1.recall_at_5pct, 0)}.</div>}
      </Section>

      {s.role !== "bank" && allRow && (
        <Section title="Whole network (pooled reference models)" sub="Scored on all banks' holdout accounts together.">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
            {Object.entries(allRow).map(([k, v]: any) => (
              <div key={k} className="rounded-lg border border-line px-3 py-2">
                <div className="text-xs text-ink-muted">{k}</div>
                <div className="font-semibold">{num(v.auprc)}</div>
                <div className="text-[11px] text-ink-muted">top-5% catch {pct(v.recall_at_5pct, 0)}</div>
              </div>))}
          </div>
        </Section>)}
    </div>
  );
}
