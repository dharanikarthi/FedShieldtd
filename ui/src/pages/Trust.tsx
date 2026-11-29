import { Fragment, useEffect, useState } from "react";
import { BANK_COLOR, bn, get, pct } from "../api";
import { Icon } from "../components/icons";
import { Section } from "../components/ui";
import { Chapters } from "../components/layout";

const LAYERS = [
  { n: "Bank-side features and label shield", d: "176 behavioural features (rolling windows, money flow, dwell time) computed inside each bank; doubtful labels are down-weighted, not trusted blindly.", code: "features/, patterns/", status: "built" },
  { n: "Federated boosting with secure aggregation", d: "Banks send masked gradient histograms; the aggregator decodes only their sum. A min-cell rule keeps any released cell from describing fewer than k accounts.", code: "fl/gbdt.py, fl/privacy.py", status: "built" },
  { n: "Robustness gates", d: "Peer AUC-PR probe at the start and gradient-direction consensus every round exclude a bank whose updates are corrupt.", code: "fl/federation.py", status: "built" },
  { n: "Contribution weighting", d: "Each bank's update is weighted by how well its probe model scores on the other banks' data.", code: "fl/federation.py", status: "built" },
  { n: "Hashed consortium registry", d: "Rare counterparties and devices of confirmed mules are shared as HMAC digests; the member banks hold the key, so the operator cannot reverse them.", code: "registry.py", status: "built" },
  { n: "Pattern library and versioned rounds", d: "Typologies move emerging → confirmed → dormant → retired; every round is logged with participants, weights and privacy budget.", code: "patterns/library.py", status: "built" },
  { n: "Local inference and three-condition alerts", d: "Scoring runs on the bank's own systems. Alerts rank by (1) high risk, (2) a strong cross-bank link, (3) a hit on an outside intelligence feed, with plain-language reasons and an STR draft.", code: "api/, stream/", status: "partial" },
];

const THREATS = [
  { t: "Aggregator reads a bank's histograms", s: "Protected", d: "Pairwise masks come from X25519 key agreement between banks; the aggregator holds only public keys and decodes only the sum." },
  { t: "Inference about a small segment from the sum", s: "Mitigated", d: "Min-cell rule: no released histogram cell describes fewer than k accounts." },
  { t: "A bank's broken or poisoned updates", s: "Protected", d: "Two gates exclude outlying updates; tested against label flipping and gradient scaling." },
  { t: "Bank looks up competitors' customers in the registry", s: "Mitigated", d: "Keyed HMAC; the key stays with member banks and production refuses to start without one. Lookups return counts only and are audited." },
  { t: "Membership inference from the final model", s: "Partial", d: "Optional differential privacy, but its accuracy cost is high at this scale. Reported, not hidden." },
  { t: "A bank drops out mid-round", s: "Protected", d: "Each bank Shamir-shares its key with the others (majority threshold); survivors reveal shares for the dropped bank only, so the sum still decodes." },
  { t: "A majority of banks colluding with the aggregator", s: "Not covered", d: "Together they could rebuild a bank's key. Late-arrival protection (self-masks) is also not yet implemented." },
  { t: "Gate-1 direction vectors", s: "Disclosed", d: "Each tree, every bank sends an unmasked, normalised gradient-direction summary so the aggregator can spot a poisoned update. It reveals which features move a bank's gradients, not accounts." },
  { t: "Local quantiles for binning", s: "Disclosed", d: "At start-up each bank sends its per-feature quantiles (64 cut-points) to build shared bins: the rough distribution of each feature at that bank." },
  { t: "Gate-2 probe models", s: "Disclosed", d: "Each bank's small probe model is scored by its peers once per run. Peers see a model trained on that bank's data, not its rows; membership-inference risk is the same as for any shared model." },
];
const TONE: Record<string, string> = { Protected: "text-good", Mitigated: "text-brand", Partial: "text-warn", Disclosed: "text-warn", "Not covered": "text-critical" };

function Delta({ a, b }: { a?: number; b?: number }) {
  if (a == null || b == null) return <span>—</span>;
  const d = b - a;
  return <span className={d >= 0 ? "text-good" : "text-critical"}>{d >= 0 ? "+" : ""}{d.toFixed(3)}</span>;
}

export default function Trust() {
  const [g, setG] = useState<any>();
  const [ops, setOps] = useState<any>();
  useEffect(() => { get("/gaps").then(setG).catch(() => setG(null)); get("/ops").then(setOps).catch(() => setOps(null)); }, []);
  const banks = g ? Object.keys(g.baseline) : [];

  return (
    <Chapters chapters={[
      { key: "arch", title: "Architecture", sub: "Seven layers, each mapped to code", body: <div>      <Section title="Architecture: seven layers, each mapped to code" sub="Every layer below exists in the repository. Partial means one input is simulated (outside intelligence feeds need data agreements).">
        <ol className="grid md:grid-cols-2 gap-3">
          {LAYERS.map((l, i) => (
            <li key={l.n} className="rounded-lg border border-line p-3 flex gap-3">
              <span className="w-7 h-7 rounded-full bg-brand/10 text-brand grid place-items-center text-sm font-semibold shrink-0">{i + 1}</span>
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-medium text-sm">{l.n}</span>
                  <span className={`text-[10px] px-1.5 py-px rounded ${l.status === "built" ? "bg-good/10 text-good" : "bg-warn/10 text-warn"}`}>{l.status === "built" ? "built" : "partial"}</span>
                </div>
                <p className="text-xs text-ink-2 mt-1 leading-relaxed">{l.d}</p>
                <code className="text-[10px] text-ink-muted">{l.code}</code>
              </div>
            </li>
          ))}
        </ol>
      </Section>

</div> },
      { key: "join", title: "Joining", sub: "Feature contract a bank passes before it joins", body: <div>{ops?.contract && <ContractPanel c={ops.contract} />}</div> },
      { key: "run", title: "Release & drift", sub: "Rollback rule, drift and calibration", body: <div>{ops?.monitor && <MonitorPanel m={ops.monitor} />}</div> },
      { key: "checks", title: "Data checks", sub: "Before a bank's data is used", body: <div>{ops?.trust && <TrustChecksPanel t={ops.trust} />}</div> },
      { key: "ops", title: "Inside a bank", sub: "Review capacity, calibration, alert funnel", body: <div>{ops?.bankops && <BankOpsPanel o={ops.bankops} />}</div> },
      { key: "stress", title: "Stress tests", sub: "Different banks, companion mode, cost", body: <div className="space-y-5">      {g === null && <div className="card p-4 text-sm text-ink-2">Stress-test results not generated yet: run <code>python -m fedshield.experiments.gaps</code>.</div>}
      {g && (
        <>
          <Section title="Stress test: banks are not identical" sub="Real NFPC features. AUC-PR on each bank's own held-out accounts; compact model.">
            <table className="data w-full">
              <thead><tr><th>Scenario</th>{banks.map((b) => <th key={b} style={{ color: BANK_COLOR[b] }}>{bn(b, true)}: alone → FedShield</th>)}</tr></thead>
              <tbody>
                {[["Identical schemas (baseline)", g.baseline],
                  [`${bn(g.schema.missing_features.bank, true)} lacks ${g.schema.missing_features.features_missing} of its features`, g.schema.missing_features.per_bank],
                  [`${bn(g.schema.noisy_measurement.bank, true)} measures every value with ±25% error`, g.schema.noisy_measurement.per_bank]].map(([lab, pb]: any) => (
                  <tr key={lab}><td>{lab}</td>{banks.map((b) => (
                    <td key={b}>{pb[b].local.toFixed(3)} → <b>{pb[b].federated.toFixed(3)}</b> <span className="text-xs">(<Delta a={pb[b].local} b={pb[b].federated} />)</span></td>
                  ))}</tr>
                ))}
              </tbody>
            </table>
            <p className="text-xs text-ink-muted mt-2">The bank with damaged data gains the most from the network. A bank with missing or noisy data still trains and scores; missing values go to a dedicated bin, so no schema harmonisation is required to join.</p>
          </Section>

          <div className="grid lg:grid-cols-2 gap-5">
            <Section title="Companion mode: does the network add lift to a bank's own model?" sub="Input = the bank's own model score (cross-fitted). FedShield adds the network signal on top.">
              <table className="data w-full">
                <thead><tr><th>Bank</th><th>Own model alone</th><th>Own model + FedShield</th><th>Lift</th></tr></thead>
                <tbody>{banks.map((b) => (
                  <tr key={b}><td style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</td><td>{g.companion[b].own_model_alone.toFixed(3)}</td>
                    <td className="font-medium">{g.companion[b].own_model_plus_fedshield.toFixed(3)}</td>
                    <td><Delta a={g.companion[b].own_model_alone} b={g.companion[b].own_model_plus_fedshield} /></td></tr>
                ))}</tbody>
              </table>
              <p className="text-xs text-ink-muted mt-2">Honest result: the lift is clear for the bank with the weakest own model and roughly neutral where the own model is already strong. The larger value of the network is the cross-bank signal (condition 2) and the cold start for small banks. In deployment the input is the bank's existing mule-model score; here a local model stands in for it.</p>
            </Section>

            <Section title="Three-condition alert engine" sub={`Canonical model, held-out accounts. Base rate ${pct(g.alerts.base_rate)}. Condition 2 = rare counterparties shared with confirmed mules, top 3% of training accounts.`}>
              <table className="data w-full">
                <thead><tr><th>Condition</th><th>Alerts</th><th>Precision</th><th>Recall</th></tr></thead>
                <tbody>
                  {[["1 · High model risk", g.alerts.condition_1_high_risk], ["2 · Strong cross-bank link", g.alerts.condition_2_cross_bank_links],
                    ["1 and 2", g.alerts.both], ["1 or 2", g.alerts.either]].map(([l, r]: any) => (
                    <tr key={l}><td>{l}</td><td>{r.alerts.toLocaleString("en-IN")}</td><td>{pct(r.precision)}</td><td>{pct(r.recall)}</td></tr>
                  ))}
                  <tr className="text-ink-muted"><td>Rejected rule: any 2+ links to confirmed mules</td><td>{g.alerts.rejected_rule_broad_links.alerts.toLocaleString("en-IN")}</td><td>{pct(g.alerts.rejected_rule_broad_links.precision)}</td><td>{pct(g.alerts.rejected_rule_broad_links.recall)}</td></tr>
                  <tr><td>3 · Active I4C case</td><td colSpan={3} className="text-xs text-ink-muted">Interface only: no public I4C feed exists.</td></tr>
                </tbody>
              </table>
            </Section>
          </div>

          <div className="grid lg:grid-cols-2 gap-5">
            <Section title="Privacy rule cost: min-cell (k-anonymity)" sub="No released histogram cell may describe fewer than k accounts.">
              <table className="data w-full">
                <thead><tr><th>Rule</th>{banks.map((b) => <th key={b}>{bn(b, true)}</th>)}</tr></thead>
                <tbody>
                  <tr><td>Off</td>{banks.map((b) => <td key={b}>{g.baseline[b].federated.toFixed(3)}</td>)}</tr>
                  {Object.entries(g.min_cell).map(([k, pb]: any) => (
                    <tr key={k}><td>k = {k}</td>{banks.map((b) => <td key={b}>{pb[b].federated.toFixed(3)} <span className="text-xs">(<Delta a={g.baseline[b].federated} b={pb[b].federated} />)</span></td>)}</tr>
                  ))}
                </tbody>
              </table>
            </Section>

            <Section title="Cost and scale (measured)" sub="Measured on this run; upload per bank does not grow with network size">
              <dl className="grid grid-cols-2 gap-y-2 text-sm">
                <dt className="text-ink-muted">Upload per bank, full model</dt><dd className="font-medium">{g.scale.mb_per_bank_per_model} MB</dd>
                <dt className="text-ink-muted">Per tree, per bank</dt><dd>{(g.scale.bytes_per_bank_per_tree / 1e6).toFixed(2)} MB</dd>
                <dt className="text-ink-muted">Time per tree (3 banks, laptop)</dt><dd>{g.scale.seconds_per_tree_3_banks} s</dd>
                <dt className="text-ink-muted">Full model (3 banks, laptop)</dt><dd>{g.scale.seconds_full_model_3_banks} s</dd>
                <dt className="text-ink-muted">Accounts used</dt><dd>{g.scale.rows_used.toLocaleString("en-IN")}</dd>
              </dl>
              <p className="text-xs text-ink-muted mt-2">{g.scale.note} Measured as raw float64 arrays, including zeroed cells for features not sampled that round; float32 and sending only sampled features would cut this by about 65%. A nightly retrain fits a batch window; no GPU needed.</p>
            </Section>
          </div>
        </>
      )}

</div> },
      { key: "threat", title: "Threat model", sub: "Protected, mitigated, not covered", body: <div>      <Section title="Threat model" sub="What is protected, what is mitigated, and what is not covered">
        <div className="grid md:grid-cols-2 gap-3">
          {THREATS.map((t) => (
            <div key={t.t} className="rounded-lg border border-line p-3">
              <div className="flex items-center justify-between gap-2"><span className="text-sm font-medium">{t.t}</span><span className={`text-xs font-medium ${TONE[t.s]}`}>{t.s}</span></div>
              <p className="text-xs text-ink-2 mt-1">{t.d}</p>
            </div>
          ))}
        </div>
      </Section>

</div> },
      { key: "gov", title: "Governance", sub: "Who runs it and how it pays for itself", body: <div>      <div className="grid lg:grid-cols-2 gap-5">
        <Section title="Governance" sub="Who runs what">
          <ul className="space-y-2 text-sm text-ink-2">
            {[["Operator", "A neutral body (RBIH, or the DPIP operator) runs the aggregator. Member banks hold the registry key, so the operator sees digests it cannot reverse."],
              ["Members", "Regulated entities join by agreement; each runs the bank-side node on its own infrastructure."],
              ["Decisions stay with banks", "FedShield ranks and explains; freezing remains the bank officer's decision, with a second approver."],
              ["Audit", "Every round and every officer action is logged; the supervisor sees pseudonymised trails."],
              ["Model changes", "A new global model ships only after every bank's own validation accepts it."]].map(([h, d]) => (
              <li key={h} className="flex gap-2"><Icon name="check" size={14} className="text-good mt-1" /><span><b className="text-ink">{h}.</b> {d}</span></li>
            ))}
          </ul>
        </Section>
        <Section title="Business model" sub="How it sustains itself">
          <ul className="space-y-2 text-sm text-ink-2">
            {[["Public good core", "The federation and registry are run as shared infrastructure, like other DPI."],
              ["Tiered membership", "Large banks pay a membership fee scaled by size; co-operative banks and RRBs join at low or no cost, because their data adds the most new patterns."],
              ["Contribution credits", "Banks whose data improves others (measured leave-one-out lift) earn fee credits."],
              ["Integration partners", "Fraud-platform vendors integrate the bank-side node into existing EFRM and AML stacks."]].map(([h, d]) => (
              <li key={h} className="flex gap-2"><Icon name="check" size={14} className="text-good mt-1" /><span><b className="text-ink">{h}.</b> {d}</span></li>
            ))}
          </ul>
        </Section>
      </div>
</div> },
    ]} />
  );
}

function ContractPanel({ c }: { c: any }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <Section title={`Joining the network: feature contract v${c.version}`}
      sub={`${c.n_features} features, each with a definition, unit, valid range and expected missing rate. A bank validates its own data locally; only the pass/fail report leaves the bank.`}>
      <table className="data w-full">
        <thead><tr><th>Bank</th><th>Pass</th><th>Fail</th><th>Not computed</th><th>Ready to join</th><th></th></tr></thead>
        <tbody>
          {c.reports.map((r: any) => (
            <Fragment key={r.bank}>
              <tr>
                <td>{bn(r.bank, true)}</td><td>{r.pass}</td><td className={r.fail ? "text-critical font-medium" : ""}>{r.fail}</td><td>{r.missing}</td>
                <td>{r.ready_to_join ? <span className="text-good font-medium">Yes</span> : <span className="text-critical font-medium">Fix first</span>}</td>
                <td>{r.checks.length > 0 && <button className="btn text-xs" onClick={() => setOpen(open === r.bank ? null : r.bank)}>{open === r.bank ? "Hide" : "Show issues"}</button>}</td>
              </tr>
              {open === r.bank && (
                <tr><td colSpan={6}>
                  <ul className="text-xs space-y-0.5">
                    {r.checks.slice(0, 16).map((k: any) => <li key={k.feature}><code>{k.feature}</code>: <span className={k.status === "fail" ? "text-critical" : "text-ink-muted"}>{k.detail}</span></li>)}
                  </ul>
                </td></tr>
              )}
            </Fragment>
          ))}
        </tbody>
      </table>
      <p className="text-xs text-ink-muted mt-2">The last row is a deliberately broken bank: balances in paise instead of rupees and no registry features. The validator catches the unit error before it can corrupt the shared model; missing features are allowed. Run: <code>python -m fedshield.contract validate your_features.parquet</code></p>
    </Section>
  );
}

function MonitorPanel({ m }: { m: any }) {
  const banks = Object.keys(m.drift);
  const tc = m.releases.test_check ?? {};
  const keys = Object.keys(tc);
  return (
    <div className="grid lg:grid-cols-2 gap-5">
      <Section title="Can a bank rely on it? Release rule with rollback" sub={m.releases.rule}>
        <div className="flex flex-wrap gap-1.5">
          {m.releases.versions.map((v: any) => (
            <span key={v.round} title={Object.entries(v.val).map(([b, x]: any) => `${bn(b, true)} ${x}`).join(" · ")}
              className={`text-xs px-2 py-1 rounded border ${v.decision === "release" ? (v.round === m.releases.live_round ? "border-good bg-good/10 text-good font-medium" : "border-line") : "border-warn/50 text-warn"}`}>
              round {v.round}: {v.decision === "release" ? (v.round === m.releases.live_round ? "LIVE" : "released") : `held${Object.keys(v.regressions).length ? ` (${Object.keys(v.regressions).join(", ")} dropped)` : ""}`}
            </span>
          ))}
        </div>
        {keys.length === 2 && (
          <table className="data w-full mt-3">
            <thead><tr><th>Held-out test</th><th>Overall</th>{banks.map((b) => <th key={b} style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</th>)}</tr></thead>
            <tbody>{keys.map((k) => (
              <tr key={k}><td>Round {k}{+k === m.releases.live_round ? " (released)" : " (latest)"}</td><td>{tc[k].overall.toFixed(3)}</td>
                {banks.map((b) => <td key={b}>{tc[k][b].toFixed(3)}</td>)}</tr>
            ))}</tbody>
          </table>
        )}
        {keys.length === 2 && (() => { const [a, b] = keys; const live = tc[String(m.releases.live_round)] ?? tc[a]; const last = tc[b]; const better = banks.filter((x) => live[x] > last[x]);
          return <p className="text-xs text-ink-muted mt-2">The rule kept round {m.releases.live_round} because a bank's validation AUC-PR dipped by more than 0.01 later. On held-out accounts that version scores {live.overall.toFixed(3)} overall vs {last.overall.toFixed(3)} for the latest round{better.length ? `; better only for ${better.join(", ")}` : ""}. Every bank can veto a regression on its own data, but with small validation sets the 0.01 veto is conservative.</p>; })()}
      </Section>
      <Section title="Drift and calibration" sub="PSI: under 0.1 stable · 0.1–0.25 watch · over 0.25 act">
        <table className="data w-full">
          <thead><tr><th>Bank</th><th>Score PSI</th><th>Worst top-feature PSI</th><th>Status</th></tr></thead>
          <tbody>{banks.map((b) => {
            const fv = Object.values(m.drift[b].features).filter((x) => x != null) as number[];
            return <tr key={b}><td style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</td><td>{m.drift[b].score_psi.toFixed(3)}</td><td>{Math.max(...fv).toFixed(3)}</td>
              <td className={m.drift[b].status === "stable" ? "text-good" : "text-warn"}>{m.drift[b].status}</td></tr>;
          })}</tbody>
        </table>
        <div className="mt-3 label">Calibration · observed mule rate by score band (ECE {m.calibration.ece})</div>
        <div className="flex items-end gap-1 h-24 mt-1">
          {m.calibration.bands.map((c: any) => (
            <div key={c.band} className="flex-1 flex flex-col items-center justify-end h-full" title={`${c.band}: predicted ${(c.predicted * 100).toFixed(0)}%, observed ${(c.observed * 100).toFixed(1)}% (n=${c.n})`}>
              <div className="w-full flex items-end gap-px h-full">
                <div className="flex-1 bg-axis rounded-t" style={{ height: `${c.predicted * 100}%` }} />
                <div className="flex-1 bg-brand rounded-t" style={{ height: `${c.observed * 100}%` }} />
              </div>
              <span className="text-[9px] text-ink-muted mt-0.5">{c.band.split("-")[0]}</span>
            </div>
          ))}
        </div>
        <p className="text-xs text-ink-muted mt-2">Grey = score, blue = observed rate. {m.calibration.note}</p>
      </Section>
    </div>
  );
}

const f3 = (x: any) => (x == null ? "—" : (+x).toFixed(3));
const p1 = (x: any) => (x == null ? "—" : `${(x * 100).toFixed(1)}%`);
const LEVEL: Record<string, string> = { stable: "text-good", watch: "text-warn", act: "text-critical", consistent: "text-good", inverted: "text-critical", uninformative: "text-warn" };

function TrustChecksPanel({ t }: { t: any }) {
  const runs = ([
    ["Cedar Co-op let in unchecked", t.miscoded_gates_off], ["Cedar Co-op excluded by the gates", t.miscoded_gates_on],
    ["Cedar Co-op recovered after confirming the flip", t.recovered_after_flip],
  ] as [string, any][]).filter(([, r]) => r);
  return (
    <div className="grid lg:grid-cols-2 gap-5">
      <Section title="Same customer, different spelling: canonical identifiers" sub="Banks write one account or mobile number in different formats. The registry standardises before hashing.">
        {t.identity && (
          <table className="data w-full">
            <thead><tr><th>Cross-bank match rate</th><th>Raw hashing</th><th>Canonical hashing</th></tr></thead>
            <tbody>
              <tr><td>Account numbers</td><td className="text-critical">{p1(t.identity.raw.account_match_rate)}</td><td className="text-good">{p1(t.identity.canonical.account_match_rate)}</td></tr>
              <tr><td>Mobile numbers</td><td className="text-critical">{p1(t.identity.raw.mobile_match_rate)}</td><td className="text-good">{p1(t.identity.canonical.mobile_match_rate)}</td></tr>
            </tbody>
          </table>
        )}
        {t.placeholder && (
          <>
            <div className="label mt-3">Placeholder guard: one catch-all value for every unresolved counterparty</div>
            <table className="data w-full mt-1">
              <thead><tr><th></th><th>Innocent accounts falsely linked</th><th>True links kept</th></tr></thead>
              <tbody>{(["guard_off", "guard_on"] as const).map((k) => (
                <tr key={k}><td>{k === "guard_on" ? "Guard on" : "Guard off"}</td>
                  <td className={k === "guard_on" ? "text-good" : "text-critical"}>{t.placeholder[k].false_links_on_innocent.toLocaleString()} / {t.placeholder[k].innocent_looked_up.toLocaleString()}</td>
                  <td>{t.placeholder[k].true_links_kept} / {t.placeholder[k].of_true}</td></tr>
              ))}</tbody>
            </table>
            <p className="text-xs text-ink-muted mt-2">Zero-filled or blank values are refused when a bank publishes; a hash one bank publishes for too many different records is quarantined by the registry.</p>
          </>
        )}
      </Section>
      <Section title="Labels coded the wrong way round" sub="Before joining, a bank's own labels are scored by the network model. Flips are proposed, never automatic.">
        {t.polarity_checks && (
          <table className="data w-full">
            <thead><tr><th>Cedar Co-op's label file</th><th>AUC (95% CI)</th><th>Verdict</th></tr></thead>
            <tbody>{Object.entries(t.polarity_checks).map(([k, v]: any) => (
              <tr key={k}><td>{k}</td><td>{f3(v.auc)} ({f3(v.ci?.[0])}–{f3(v.ci?.[1])})</td><td className={LEVEL[v.verdict]}>{v.verdict}</td></tr>
            ))}</tbody>
          </table>
        )}
        {runs.length > 0 && (
          <table className="data w-full mt-3">
            <thead><tr><th>Mis-coded Cedar Co-op</th><th>AUC-PR overall</th><th>Cedar Co-op's own</th></tr></thead>
            <tbody>{runs.map(([k, r]) => (
              <tr key={k}><td>{k}</td><td>{f3(r.overall_auprc)}</td><td>{f3(r.per_bank_auprc?.["Bank-C"])}</td></tr>
            ))}</tbody>
          </table>
        )}
        <p className="text-xs text-ink-muted mt-2">A deliberate label-flipping attacker looks the same as an honest coding mistake, so the bank must confirm the flip and the flipped labels still pass the robustness gates.</p>
      </Section>
      <Section title="Data-quality gate every run" sub="A bank with a broken feed sits the run out instead of corrupting the shared model.">
        {t.quality_reports && (
          <table className="data w-full">
            <thead><tr><th>Bank</th><th>Checks passed</th><th>Failed</th><th>Admitted</th></tr></thead>
            <tbody>{Object.entries(t.quality_reports).map(([b, r]: any) => (
              <tr key={b}><td style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</td><td>{r.pass}</td><td title={r.failed?.join(", ")}>{r.fail}</td>
                <td className={r.ready_to_join ? "text-good" : "text-critical"}>{r.ready_to_join ? "yes" : "held out"}</td></tr>
            ))}</tbody>
          </table>
        )}
        {t.broken_feed_gate_off && t.broken_feed_gate_on && (
          <p className="text-sm mt-2">Cedar Co-op sends balances in paise and one corrupted column. Gate off: AUC-PR <b>{f3(t.broken_feed_gate_off.overall_auprc)}</b> · gate on: <b>{f3(t.broken_feed_gate_on.overall_auprc)}</b>.</p>
        )}
      </Section>
      <Section title="Automatic leakage screen" sub={t.leakage?.rule}>
        {t.leakage && (
          <>
            <p className="text-sm">Flagged: <b className={t.leakage.flagged.length ? "text-critical" : "text-good"}>{t.leakage.flagged.length ? t.leakage.flagged.join(", ") : "none"}</b></p>
            <table className="data w-full mt-2">
              <thead><tr><th>Strongest single features</th><th>AUC alone</th><th>AUC-PR lost if removed</th></tr></thead>
              <tbody>{t.leakage.top_single_feature.slice(0, 5).map((r: any) => (
                <tr key={r.feature}><td><code>{r.feature}</code></td><td>{f3(r.single_auc)}</td><td>{f3(t.leakage.drop_one_auprc_loss?.[r.feature])}</td></tr>
              ))}</tbody>
            </table>
            <p className="text-xs text-ink-muted mt-2">Fields a bank's own response creates (freezes, liens, re-KYC after a flag) give the label away. Blocked up front: {t.leakage.already_blocked.filter((x: string) => !["acct", "account_id", "is_mule", "split", "bank"].includes(x)).join(", ")}.</p>
          </>
        )}
      </Section>
    </div>
  );
}

function BankOpsPanel({ o }: { o: any }) {
  const banks = Object.keys(o.calibration ?? {});
  const months = o.funnel?.months ?? [];
  const maxA = Math.max(1, ...months.map((m: any) => m.alerts));
  return (
    <div className="grid lg:grid-cols-2 gap-5">
      <Section title="What a review team gets" sub="Precision and recall when a bank can review only its top k% of accounts (held-out).">
        <table className="data w-full">
          <thead><tr><th>Reviewed</th>{Object.keys(o.budget).map((b) => <th key={b} style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</th>)}</tr></thead>
          <tbody>{o.budget.Network.rows.map((r: any, i: number) => (
            <tr key={r.budget}><td>top {(r.budget * 100).toFixed(1)}%</td>
              {Object.keys(o.budget).map((b) => { const x = o.budget[b].rows[i]; return <td key={b}>{p1(x.precision)} <span className="text-ink-muted text-xs">/ {p1(x.recall)}</span></td>; })}</tr>
          ))}</tbody>
        </table>
        <p className="text-xs text-ink-muted mt-2">precision / recall. Legitimate-profile pre-filter (salary credits, money kept for days): {o.prefilter?.enabled ? "on" : "tested, no gain at the same budget, left off"}.</p>
      </Section>
      <Section title="Probabilities a bank can quote" sub="Per-bank recalibration on its own validation accounts. Ranking unchanged.">
        <table className="data w-full">
          <thead><tr><th>Bank</th><th>Calibration error before</th><th>after</th><th>AUC-PR</th></tr></thead>
          <tbody>{banks.map((b) => (
            <tr key={b}><td style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</td><td>{f3(o.calibration[b].ece_before)}</td><td className="text-good">{f3(o.calibration[b].ece_after)}</td><td>{f3(o.calibration[b].auprc_after)}</td></tr>
          ))}</tbody>
        </table>
        {o.federated_calibration && (
          <p className="text-sm mt-2">New bank with only {o.federated_calibration.cold_start_labelled_mules} labelled mules: own curve error {f3(o.federated_calibration.ece_test.own_curve_25_mules)} · network curve (built from masked per-bin counts) <b className="text-good">{f3(o.federated_calibration.ece_test.network_curve)}</b>.</p>
        )}
      </Section>
      <Section title="Drift over time and the response ladder" sub={o.drift?.rule}>
        <table className="data w-full">
          <thead><tr><th>Bank</th><th>Latest quarters</th><th>Now</th><th>If a scam wave tripled mules</th></tr></thead>
          <tbody>{banks.map((b) => {
            const rows = o.drift.banks[b] ?? [];
            return <tr key={b}><td style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</td>
              <td><div className="flex gap-0.5">{rows.slice(-8).map((r: any) => <span key={r.quarter} title={`${r.quarter}: volume ${r.volume_psi}, count ${r.count_psi}, risk mix ${r.risk_mix_psi}`} className={`w-3 h-3 rounded-sm ${r.status === "stable" ? "bg-good/60" : r.status === "watch" ? "bg-warn" : "bg-critical"}`} />)}</div></td>
              <td className={LEVEL[o.ladder[b].level]}>{o.ladder[b].level}</td>
              <td className={LEVEL[o.ladder[b].if_scam_wave.level]}>{o.ladder[b].if_scam_wave.level} <span className="text-xs text-ink-muted">(est. {o.ladder[b].if_scam_wave.estimated_rate_vs_validation}× without labels)</span></td></tr>;
          })}</tbody>
        </table>
        <ol className="text-xs text-ink-2 mt-2 list-decimal pl-4 space-y-0.5">{(o.ladder.order ?? []).map((s: string) => <li key={s}>{s}</li>)}</ol>
      </Section>
      <Section title="Alert funnel" sub={`${o.funnel?.alerts} alerts on held-out accounts, ${o.funnel?.confirmed} confirmed mules`}>
        <div className="flex items-end gap-px h-24">
          {months.slice(-36).map((m: any) => (
            <div key={m.month} className="flex-1 flex flex-col justify-end h-full" title={`${m.month}: ${m.alerts} alerts, ${m.confirmed} confirmed (${p1(m.confirmation_rate)})`}>
              <div className="bg-critical/40" style={{ height: `${((m.alerts - m.confirmed) / maxA) * 100}%` }} />
              <div className="bg-brand" style={{ height: `${(m.confirmed / maxA) * 100}%` }} />
            </div>
          ))}
        </div>
        <p className="text-xs text-ink-muted mt-2">Blue = confirmed, red = false positive, by month the suspicious window opened (last 36 months). {o.funnel?.confirmation_trend ? `Confirmation rate: last 6 months ${p1(o.funnel.confirmation_trend.last_6_months)} vs ${p1(o.funnel.confirmation_trend.before)} before; a fall is an early drift signal.` : ""}</p>
        {o.windows && <p className="text-sm mt-2">Suspicious window opens before the bank's own flag date for <b>{p1(o.windows.window_opens_before_flag)}</b> of caught mules, a median <b>{o.windows.median_lead_days} days</b> earlier (middle half {o.windows.lead_days_p25_p75[0]}–{o.windows.lead_days_p25_p75[1]} days).</p>}
      </Section>
    </div>
  );
}
