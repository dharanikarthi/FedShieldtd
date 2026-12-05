import { useEffect, useMemo, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BANK_COLOR, bn, get } from "../api";
import { axis, tooltipStyle } from "../components/ui";

const ok = (v: boolean) => <span className={v ? "text-good" : "text-critical"}>{v ? "●" : "●"}</span>;
const pc = (v: number, d = 1) => `${(v * 100).toFixed(d)}%`;

function Card({ title, sub, children, className = "" }: { title: string; sub?: string; children: React.ReactNode; className?: string }) {
  return <section className={`card p-4 min-h-0 flex flex-col ${className}`}><div className="font-semibold text-sm">{title}</div>{sub && <div className="text-[11px] text-ink-muted mb-2">{sub}</div>}{children}</section>;
}

export default function Federation() {
  const [f, setF] = useState<any>(null);
  useEffect(() => { get("/federation").then(setF); }, []);
  const rounds = useMemo(() => (f?.rounds ?? []).filter((r: any) => Object.keys(r).some((k) => k.startsWith("val_auprc_"))), [f]);
  if (!f) return <div className="text-ink-muted">Loading…</div>;
  const banks = Object.keys(f.banks ?? {});
  const g2 = f.gate2 ?? {}, cfg = f.config ?? {};
  const last = rounds[rounds.length - 1] ?? {};
  const byz = f.byzantine ?? {};
  const ga = (k: string) => byz[k]?.overall?.auprc ?? 0;
  const dp: any[] = f.dp ?? [];
  const byzMax = Math.max(0.001, ...Object.values(byz).map((v: any) => v?.overall?.auprc ?? 0));
  const dpMax = Math.max(0.001, ...dp.map((d) => d.auprc ?? 0));
  const ls = f.label_shield ?? {};
  const lsTotal = Object.values(ls).reduce((a: number, b: any) => a + b, 0) as number;
  const fair = f.fairness?.branch_type ?? {};
  const checks = [
    ["All members accepted", banks.every((b) => !g2[b]?.rejected)],
    ["Secure aggregation on", !!cfg.secure_agg],
    ["Byzantine gates on", !!cfg.byzantine],
    ["Raw rows shared: 0", true],
  ] as [string, boolean][];

  return (
    <div className="h-full grid grid-cols-1 xl:grid-cols-3 grid-rows-[auto_1fr_1fr] gap-3 min-h-0">
      {/* status strip */}
      <div className="xl:col-span-3 card px-4 py-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
        <span className="font-semibold">Network status</span>
        {checks.map(([l, v]) => <span key={l} className="inline-flex items-center gap-1.5">{ok(v)}{l}</span>)}
        {f.note_gate2 && <span className="text-xs text-ink-2 basis-full">{f.note_gate2}</span>}
        <span className="ml-auto text-xs text-ink-muted">{banks.length} members · {(f.rounds ?? []).length} rounds (1 round = 1 tree) · last full run {cfg.seconds ? `${Math.round(cfg.seconds / 60)} min` : ""}{f.dataset === "fih26" ? " · curve = shared model after k trees" : ""}</span>
      </div>

      {/* members */}
      <Card title="Members" sub="Each bank's data, its peer check and its weight in the network" className="xl:row-span-2">
        <div className="space-y-2.5 overflow-hidden">
          {banks.map((b) => (
            <div key={b} className="rounded-lg border border-line p-3" style={{ borderLeft: `4px solid ${BANK_COLOR[b]}` }}>
              <div className="flex items-center"><span className="font-semibold">{bn(b)}</span>
                <span className={`ml-auto text-xs ${g2[b]?.rejected ? "text-critical" : "text-good"}`}>{g2[b]?.rejected ? "✕ excluded" : "✓ active"}</span></div>
              <div className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs mt-2">
                <span className="text-ink-muted">Accounts</span><span className="text-right tabular-nums">{f.banks[b].accounts.toLocaleString("en-IN")}</span>
                <span className="text-ink-muted">Confirmed mules</span><span className="text-right tabular-nums">{f.banks[b].mules.toLocaleString("en-IN")}</span>
                <span className="text-ink-muted">Peer check (Gate 2)</span><span className="text-right tabular-nums">{g2[b]?.peer_auprc?.toFixed(3) ?? "—"}</span>
                <span className="text-ink-muted">Contribution weight</span><span className="text-right tabular-nums">× {f.weights?.[b]?.toFixed(2) ?? "—"}</span>
                <span className="text-ink-muted">Latest validation AUC-PR</span><span className="text-right tabular-nums font-semibold">{last[`val_auprc_${b}`]?.toFixed(3) ?? "—"}</span>
              </div>
              <div className="text-[10.5px] text-ink-muted mt-1.5 truncate" title={f.banks[b].states.join(", ")}>Regions: {f.banks[b].states.join(", ")}</div>
            </div>))}
        </div>
      </Card>

      {/* learning curve */}
      <Card title="Is the shared model learning?" sub="Each bank checks the model on its own validation accounts and reports only this number">
        <div className="flex-1 min-h-[150px]">
          <ResponsiveContainer>
            <LineChart data={rounds} margin={{ left: -12, right: 8, top: 6 }}>
              <CartesianGrid stroke="var(--c-line)" vertical={false} />
              <XAxis dataKey="round" {...axis} /><YAxis {...axis} domain={["auto", "auto"]} tickFormatter={(v) => v.toFixed(2)} />
              <Tooltip {...tooltipStyle} formatter={(v: number) => v.toFixed(3)} labelFormatter={(l) => `tree ${l}`} />
              {banks.map((b) => <Line key={b} dataKey={`val_auprc_${b}`} name={bn(b, true)} stroke={BANK_COLOR[b]} strokeWidth={2} dot={false} connectNulls isAnimationActive={false} />)}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* safety */}
      <Card title="Can a bad member break it?" sub="One bank attacks; network AUC-PR with the gates off vs on">
        {!Object.keys(byz).length ? <p className="text-xs text-ink-muted mt-2">The attack test has not been run on the FIH26 network yet (it was run on NFPC). Byzantine gates were on in the FIH26 training run: Gate 2 is what excluded Deccan's update.</p> :
        <div className="space-y-3 mt-1">
          {f.robust?.config?.attacker && <div className="text-[11px] text-ink-2">Attacker: {f.robust.config.attacker}. Bars are AUC-PR on the full T3 holdout.</div>}
          {[["Flips its labels", "label_flip"], ["Sends huge updates", "gradient_scale"]].map(([l, k]) => (
            <div key={k}><div className="text-xs font-medium mb-1">{l}</div>
              {[["gates off", ga(`${k}_gates_off`), "#d03b3b"], ["gates on", ga(`${k}_gates_on`), "#12a150"]].map(([n, v, c]: any) => (
                <div key={n} className="flex items-center gap-2 text-[11px] mb-0.5"><span className="w-14 text-ink-muted">{n}</span>
                  <div className="flex-1 h-3.5 rounded bg-raised"><div className="h-3.5 rounded" style={{ width: `${(v / byzMax) * 100}%`, background: c }} /></div><span className="w-10 text-right tabular-nums">{v.toFixed(3)}</span></div>))}
            </div>))}
        </div>}
      </Card>

      {/* privacy budget */}
      <Card title="Extra privacy has a cost" sub="Optional differential-privacy noise vs model quality (AUC-PR)">
        {!dp.length && <p className="text-xs text-ink-muted mt-2">Differential-privacy runs have not been done on FIH26 yet; the FIH26 model trained without noise (secure aggregation on).</p>}
        <div className="space-y-1 mt-1">
          {dp.map((d) => (
            <div key={String(d.epsilon_target)} className="flex items-center gap-2 text-[11px]"><span className="w-20 text-ink-muted">{d.epsilon_target == null ? "no noise" : `ε = ${d.epsilon_target}`}</span>
              <div className="flex-1 h-3.5 rounded bg-raised"><div className="h-3.5 rounded" style={{ width: `${(d.auprc / dpMax) * 100}%`, background: d.epsilon_target == null ? "#3987e5" : "#9aa5b8" }} /></div><span className="w-10 text-right tabular-nums">{d.auprc.toFixed(3)}</span></div>))}
        </div>
        {f.robust?.latency && <p className="text-[11px] text-ink-2 mt-2">Scoring speed: {f.robust.latency.single_row_ms} ms per transaction, {f.robust.latency.rows_per_second.toLocaleString("en-IN")} rows/s in batch (one CPU core).</p>}
        <p className="text-[11px] text-ink-muted mt-2">Measured in a separate, smaller experiment. Production runs without noise: secure aggregation already hides each bank's numbers.</p>
      </Card>

      {/* labels + fairness */}
      <Card title="Label quality and fairness" sub="Doubtful mule labels are down-weighted; false alerts are checked by branch type">
        <div className="flex h-3 rounded-full overflow-hidden mt-1">
          {Object.entries(ls).map(([k, v]: any, i) => <div key={k} title={`${k.replace(/_/g, " ")}: ${v}`} style={{ width: `${(v / lsTotal) * 100}%`, background: k === "clean" ? "#12a150" : ["#c98500", "#d95926", "#d55181", "#7a5af5", "#3987e5", "#9aa5b8"][i % 6] }} />)}
        </div>
        <div className="text-[11px] text-ink-2 mt-1">{(ls.clean ?? 0).toLocaleString("en-IN")} mule labels pass every check; the others were caught by one or more checks (hover the bar) and train with lower weight.</div>
        <table className="w-full text-[11px] mt-3"><thead><tr className="text-ink-muted"><th className="text-left font-normal">Branch</th><th className="text-right font-normal">Mules caught</th><th className="text-right font-normal">False alerts</th></tr></thead>
          <tbody>{Object.entries(fair).filter(([, v]: any) => typeof v === "object").map(([k, v]: any) => (
            <tr key={k} className="border-t border-line"><td className="py-1 capitalize">{k}</td><td className="text-right tabular-nums">{pc(v.tpr, 0)}</td><td className="text-right tabular-nums">{pc(v.fpr, 2)}</td></tr>))}</tbody></table>
        {f.robust?.gender && (() => { const g = f.robust.gender; const w = g.with.overall, o = g.without.overall; return (
          <div className="text-[11px] text-ink-2 mt-3 border-t border-line pt-2"><span className="font-medium">Gender removed from the model:</span> AUC-PR {w.auprc.toFixed(3)} → {o.auprc.toFixed(3)}, ROC-AUC {w.auc.toFixed(3)} → {o.auc.toFixed(3)}. False-alert rate by gender group: {Object.entries(g.without.fpr_parity).map(([k, v]: any) => `${k.replace("code_", "group ")} ${pc(v.fpr, 2)}`).join(" · ")}.</div>); })()}
      </Card>
    </div>
  );
}
