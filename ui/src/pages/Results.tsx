import { Chapters } from "../components/layout";
import { GrowBar } from "../components/motion";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { SERIES, bn, get, num, pct } from "../api";
import { Legend, Section, Stat, axis, tooltipStyle } from "../components/ui";

function perBank(block: any) {
  if (!block?.rows) return [];
  const fed = block.rows.find((r: any) => r.model === "FedShield");
  return Object.keys(fed?.per_bank ?? {}).map((b) => {
    const loc = block.rows.find((r: any) => r.model === `${b} local-only`);
    return { bank: b, local: loc?.per_bank?.[b]?.auprc, fed: fed.per_bank[b].auprc };
  });
}

function Comparison({ title, sub, block }: { title: string; sub: string; block: any }) {
  const data = perBank(block);
  const cen = block?.summary?.central_overall_auprc;
  return (
    <Section title={title} sub={sub} right={<Legend items={[{ label: "Local only", color: SERIES[1] }, { label: "FedShield", color: SERIES[0] }, { label: "Centralised ceiling", color: "var(--c-muted)", dash: true }]} />}>
      <div className="h-64">
        <ResponsiveContainer>
          <BarChart data={data} margin={{ left: 0, right: 12, top: 18 }} barGap={2}>
            <CartesianGrid stroke="var(--c-line)" vertical={false} />
            <XAxis dataKey="bank" {...axis} />
            <YAxis {...axis} width={40} tickFormatter={(v) => v.toFixed(2)} />
            <Tooltip {...tooltipStyle} formatter={(v: number) => v?.toFixed(4)} />
            {cen != null && <ReferenceLine y={cen} stroke="var(--c-muted)" strokeDasharray="4 4" />}
            <Bar dataKey="local" name="Local only" fill={SERIES[1]} radius={[4, 4, 0, 0]} maxBarSize={36}>
              <LabelList dataKey="local" position="top" formatter={(v: number) => v?.toFixed(3)} fill="var(--c-ink-2)" fontSize={11} />
            </Bar>
            <Bar dataKey="fed" name="FedShield" fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={36}>
              <LabelList dataKey="fed" position="top" formatter={(v: number) => v?.toFixed(3)} fill="var(--c-ink-2)" fontSize={11} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-ink-muted mt-1">AUC-PR on each bank's own held-out accounts. Dashed line: pooled-data model, overall test set.</p>
    </Section>
  );
}

function RowsTable({ rows }: { rows: any[] }) {
  return (
    <table className="data w-full">
      <thead><tr><th>Model</th><th>AUC</th><th>AUC-PR</th><th>Precision</th><th>Recall</th><th>F1</th><th>Flag rate</th></tr></thead>
      <tbody>
        {rows.map((r) => {
          const o = r.model.includes("local-only") ? Object.values(r.per_bank)[0] as any : r.overall;
          return (
            <tr key={r.model}>
              <td>{r.model}{r.model.includes("local-only") ? <span className="text-ink-muted text-xs"> (own test)</span> : ""}</td>
              <td>{num(o.auc)}</td><td className="font-medium">{num(o.auprc)}</td><td>{pct(o.precision)}</td>
              <td>{pct(o.recall)}</td><td>{num(o.f1)}</td><td>{pct(o.flag_rate, 2)}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export default function Results() {
  const [r, setR] = useState<any>(null);
  useEffect(() => { get("/experiments").then(setR); }, []);
  if (!r) return <div className="text-ink-muted">Loading…</div>;
  const nf = r.nfpc_full ?? {};
  const na = r.nfpc_asof ?? {};
  const lk = r.nfpc_leakage ?? {};
  const st = r.stability ?? {};
  const aml = r["aml_HI-Small"] ?? {};
  const fm = nf.final_model?.test;
  const regGain = (x: any) => x?.summary ? x.summary.fed_overall_auprc : null;
  const baf = r.baf;
  return (
    <Chapters chapters={[
      { key: "head", title: "Headline", sub: "Local vs FedShield vs pooled, on two datasets", body: <div className="space-y-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Stat label="NFPC final model AUC-PR" value={num(fm?.auprc)} sub={`AUC ${num(fm?.auc)} · F1 ${num(fm?.f1)} · ${nf.n_features ?? "—"} features`} />
        <Stat label="NFPC precision / recall" value={`${pct(fm?.precision, 0)} / ${pct(fm?.recall, 0)}`} sub={`flag rate ${pct(fm?.flag_rate, 2)}`} />
        <Stat label="AML: federated vs mean local" value={`${num(aml.experiments?.base?.summary?.fed_own_auprc_mean)} vs ${num(aml.experiments?.base?.summary?.local_own_auprc_mean)}`} sub="AUC-PR on each bank's own accounts" />
        <Stat label="AML + consortium registry" value={num(regGain(aml.experiments?.registry_fed))} sub={`local-scope registry: ${num(regGain(aml.experiments?.registry_local))}`} />
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Comparison title="NFPC · regional banks" sub="RBIH NFPC Phase-2, 3 banks by state, 5-year window" block={nf.main} />
        <Comparison title="IBM AMLworld · 5 institutions" sub="HI-Small; 98% of laundering transactions cross banks" block={aml.experiments?.base} />
      </div>
      </div> },
      { key: "reg", title: "With the registry", sub: "Adding hashed links to mules confirmed at other banks", body: <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Comparison title="NFPC + consortium suspect registry (headline numbers)" sub="The canonical run quoted everywhere: adds hashed links to mules confirmed at any consortium bank" block={nf.registry?.fed} />
        <Comparison title="AMLworld + consortium suspect registry" sub="Counterparty and same-owner (KYC entity) links across banks" block={aml.experiments?.registry_fed} />
      </div> },
      { key: "baf", title: "Account opening (BAF)", sub: "Stopping the mule account before money moves", body: <BafPanel b={baf} fair={r.baf_fair} /> },
      { key: "tables", title: "All models", sub: "Every row, threshold picked on validation", body: <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Section title="NFPC: all models" sub="Test set; threshold picked on validation (max F1)">{nf.main && <RowsTable rows={nf.main.rows} />}</Section>
        <Section title="AMLworld: all models" sub="Test set; threshold picked on validation (max F1)">{aml.experiments?.base && <RowsTable rows={aml.experiments.base.rows} />}</Section>
</div> },
      { key: "robust", title: "Robustness", sub: "Labels, leakage, seeds", body: <div>      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Section title="Label shield ablation" sub="FedShield trained on raw vs confidence-weighted labels">
          <table className="data w-full"><tbody>
            <tr><td>Raw labels</td><td className="font-medium">{num(nf.label_shield?.without?.overall?.auprc)}</td></tr>
            <tr><td>Confidence-weighted</td><td className="font-medium">{num(nf.label_shield?.with?.overall?.auprc)}</td></tr>
          </tbody></table>
        </Section>
        <Section title="Point-in-time evaluation" sub="Features use only transactions before each account's cutoff (no post-flag behaviour)">
          <table className="data w-full"><tbody>
            <tr><td>Full window (same sample)</td><td className="font-medium">{num(lk.full_window?.auprc)}</td></tr>
            <tr><td>As-of cutoff (deployment-honest)</td><td className="font-medium">{num(lk.asof?.auprc ?? lk.as_of?.auprc ?? na.main?.summary?.fed_overall_auprc)}</td></tr>
          </tbody></table>
          <p className="text-xs text-ink-muted mt-2">Leakage sample: every mule plus 12,000 legitimate accounts (mule rate {pct(lk.base_rate, 0)}), so AUC-PR here is higher than on the full test set.</p>
        </Section>
        <Section title="Seed stability" sub="5 resplits; every model stops at its best validation round (AUC-PR, own-bank test)">
          <table className="data w-full">
            <thead><tr><th>Resplit</th><th>Local mean</th><th>FedShield</th><th>Gain</th></tr></thead>
            <tbody>{(st.rows ?? nf.seeds ?? []).map((s: any) => <tr key={s.seed}><td>{s.seed}</td><td>{num(s.local_own_mean_es ?? s.local_own_mean)}</td><td className="font-medium">{num(s.fed_own_mean_es ?? s.fed_own_mean)}</td>
              <td className={(s.gain_es ?? 0) >= 0 ? "text-good" : "text-critical"}>{s.gain_es != null ? `${s.gain_es >= 0 ? "+" : ""}${s.gain_es.toFixed(3)}` : "—"}</td></tr>)}</tbody>
          </table>
          {st.summary && <p className="text-xs text-ink-muted mt-2">FedShield ahead in {st.summary.wins_early_stop} of {st.summary.n} resplits (last-tree models: {st.summary.wins_last_tree} of {st.summary.n}).</p>}
        </Section>
      </div>

</div> },
      { key: "scope", title: "Limits", sub: "What these numbers do not show", body: <div>      <Section title="What is and isn't shown here" sub="Scope, stated plainly">
        <ul className="text-sm text-ink-2 list-disc pl-5 space-y-1">
          <li>The banks are partitions of one dataset (NFPC by state; AMLworld by bank-ID hash). Real cross-bank gains depend on how different real institutions are.</li>
          <li>EFRM / AML / I4C evidence feeds are simulated from the labels; the fusion logic runs, but its inputs aren't live bank feeds.</li>
          <li>Registry features are built only from training-split confirmations, and an account's own label is never used for its own features.</li>
          <li>PaySim drives the live stream only. Its near-perfect separability makes accuracy on it meaningless as evidence.</li>
        </ul>
      </Section>
</div> },
    ]} />
  );
}

function BafPanel({ b, fair }: { b: any; fair?: any }) {
  if (!b) return <Section title="BAF not run yet" sub="python -m fedshield.experiments.baf"><p className="text-sm text-ink-muted">No numbers claimed until it runs.</p></Section>;
  const banks = Object.keys(b.members);
  const base = b.base, feed = b.external_feed?.results;
  const rows = [
    ...banks.flatMap((k) => [
      { k: `${bn(k, true)} alone`, v: base.local[k].recall_at_5fpr, f: base.local[k].fpr_ratio_50plus, c: SERIES[1] },
      { k: `${bn(k, true)} with FedShield`, v: base.fed[k].recall_at_5fpr, f: base.fed[k].fpr_ratio_50plus, c: SERIES[0] },
    ]),
    { k: "Pooled ceiling (all applicants)", v: base.central.overall.recall_at_5fpr, f: base.central.overall.fpr_ratio_50plus, c: "var(--c-muted)" },
    ...(feed ? [{ k: "FedShield + simulated outside feed (all)", v: feed.fed.overall.recall_at_5fpr, f: feed.fed.overall.fpr_ratio_50plus, c: "#7c3aed" },
                { k: "FedShield without the feed (all)", v: base.fed.overall.recall_at_5fpr, f: base.fed.overall.fpr_ratio_50plus, c: SERIES[0] }] : []),
  ];
  return (
    <div className="grid grid-cols-1 lg:grid-cols-[1.4fr_1fr] gap-4">
      <Section title="Fraud caught at a 5% false-positive rate" sub={`${b.rows.toLocaleString()} account-opening applications · ${b.protocol}`}>
        <div className="space-y-3">
          {rows.map((x, i) => (
            <div key={x.k}>
              <div className="flex text-sm"><span>{x.k}</span><span className="ml-auto font-semibold tabular-nums">{(x.v * 100).toFixed(1)}%</span></div>
              <div className="mt-1"><GrowBar value={x.v} max={1} color={x.c} delay={i * 90} /></div>
            </div>
          ))}
        </div>
        <p className="text-xs text-ink-muted mt-3">Each pair is scored on that bank's own applicants. Honest reading: on application data the shared model roughly matches each bank alone (within about one point); its value here is that a new or small bank gets that level without training its own model. The outside feed is simulated ({Math.round((b.external_feed?.coverage ?? 0) * 100)}% coverage of fraud, {((b.external_feed?.false_hit_rate ?? 0) * 100).toFixed(1)}% of genuine applicants listed).</p>
      </Section>
      <Section title="Fairness: older applicants" sub="False-positive rate for applicants 50+ divided by under-50, same threshold. 1.0 = equal treatment.">
        <table className="data w-full"><tbody>
          {rows.map((x) => <tr key={x.k}><td>{x.k}</td><td className={`font-medium text-right ${x.f > 1.25 ? "text-critical" : ""}`}>{x.f.toFixed(2)}×</td></tr>)}
        </tbody></table>
        <p className="text-xs text-ink-muted mt-2">BAF is built to expose this bias: genuine older applicants are flagged more often.</p>
        {fair && (
          <div className="mt-3 rounded-lg border border-good/40 p-3">
            <div className="label mb-1">Mitigated: one threshold per age group</div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div><div className="text-[11px] text-ink-muted">50+ vs under-50 false-flag ratio</div><b>{fair.single_threshold.fpr_ratio_50plus.toFixed(2)}× → <span className="text-good">{fair.per_group_thresholds.fpr_ratio_50plus.toFixed(2)}×</span></b></div>
              <div><div className="text-[11px] text-ink-muted">Fraud caught (all applicants)</div><b>{(fair.single_threshold.recall * 100).toFixed(1)}% → {(fair.per_group_thresholds.recall * 100).toFixed(1)}%</b></div>
            </div>
            <p className="text-[11px] text-ink-muted mt-1.5">Same federated model; each age group's threshold gives a 5% false-flag rate on the validation month. The fairness gain costs {((fair.single_threshold.recall - fair.per_group_thresholds.recall) * 100).toFixed(1)} points of recall.</p>
          </div>
        )}
      </Section>
    </div>
  );
}
