import { useEffect, useState } from "react";
import { get } from "../api";

const ICON: Record<string, string> = { contract: "1", quality: "2", labels: "3", shadow: "4", live: "5" };

export default function Onboarding() {
  const [d, setD] = useState<any>(null);
  const [i, setI] = useState(0);
  const [run, setRun] = useState(false);
  useEffect(() => { get("/experiments").then((r) => setD(r.onboarding_demo ?? { error: true })); }, []);
  useEffect(() => {
    if (!run || !d?.steps) return;
    if (i >= d.steps.length - 1) { setRun(false); return; }
    const h = setTimeout(() => setI(i + 1), 2200);
    return () => clearTimeout(h);
  }, [run, i, d]);
  if (!d) return <div className="card p-10 text-center text-ink-muted">Loading…</div>;
  if (d.error) return <div className="card p-6 text-sm">Run <code>python -m fedshield.node onboard-demo</code> first.</div>;
  const s = d.steps[i];
  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
      <div className="card px-5 py-4 flex items-center gap-4 flex-wrap">
        <div>
          <div className="label">A new member joins</div>
          <h2 className="text-lg font-semibold">{d.bank}: from first extract to live alerts</h2>
          <p className="text-xs text-ink-muted">Real checks on 4,000 held-out NFPC accounts the network never trained on. Every check runs inside the joining bank; only verdicts leave.</p>
        </div>
        <button className="btn-primary ml-auto" onClick={() => { setI(0); setRun(true); }}>▶ Run onboarding</button>
      </div>
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-3">
        <ol className="card p-3 space-y-1.5">
          {d.steps.map((x: any, j: number) => (
            <li key={x.k}>
              <button onClick={() => { setI(j); setRun(false); }} className={`w-full text-left flex items-center gap-3 rounded-lg px-3 py-2.5 border transition-all ${j === i ? "border-brand/50 bg-brand/5" : "border-transparent hover:bg-raised"}`}>
                <span className={`w-7 h-7 rounded-full grid place-items-center text-xs font-semibold ${j < i || (j === i && !run) ? (x.ok ? "bg-good text-white" : "bg-critical text-white") : j === i ? "bg-brand text-white animate-pulse" : "bg-raised text-ink-muted"}`}>
                  {j < i || (j === i && !run) ? (x.ok ? "✓" : "!") : ICON[x.k]}</span>
                <span className="text-sm">{x.title}</span>
              </button>
            </li>
          ))}
        </ol>
        <div key={s.k} className="card p-5 min-h-0 overflow-y-auto" style={{ animation: "fadein .35s ease both" }}>
          <Step s={s} />
        </div>
      </div>
    </div>
  );
}

function Step({ s }: { s: any }) {
  const d = s.detail;
  if (s.k === "contract") return (
    <Body title="Feature contract" what="The bank computes the shared feature definitions on its own data and validates units, ranges, missing rates and 0/1 flags against the contract.">
      <Kpis items={[["Checks passed", d.pass], ["Failed", d.fail], ["Rows checked", d.rows_checked?.toLocaleString("en-IN")], ["Contract", `v${d.contract_version}`]]} />
      <Verdict ok={d.ready_to_join} yes="Ready to join" no="Fix the failing features first" />
    </Body>);
  if (s.k === "quality") return (
    <Body title="Data-quality gate" what="Runs before every training round. A bank whose feed breaks sits that round out instead of corrupting the shared model.">
      <div className="grid md:grid-cols-2 gap-3">
        <div className="rounded-lg border border-good/40 p-3"><div className="label">This bank's feed</div><div className="text-sm mt-1">{d.clean_feed.pass} checks passed, {d.clean_feed.fail} failed</div><Verdict ok={d.clean_feed.ready_to_join} yes="Admitted to the round" no="Sits out" /></div>
        <div className="rounded-lg border border-critical/40 p-3"><div className="label">Example: {d.broken_feed_example.problem}</div>
          {d.broken_feed_example.failed.map((f: any) => <div key={f.feature} className="text-xs mt-1"><code>{f.feature}</code>: {f.detail}</div>)}
          <Verdict ok={d.broken_feed_example.ready_to_join} yes="Admitted" no="Caught: sits this round out" /></div>
      </div>
    </Body>);
  if (s.k === "labels") return (
    <Body title="Label check" what="The network model scores the bank's own labelled accounts. If its mules rank below its legitimate accounts, the labels are probably coded backwards. The bank is asked to confirm; nothing is flipped automatically.">
      <div className="grid md:grid-cols-2 gap-3">
        <Lab t="Labels as sent" v={d.as_sent} />
        <Lab t="Same file coded backwards" v={d.if_coded_backwards} />
      </div>
    </Body>);
  if (s.k === "shadow") return (
    <Body title="Shadow mode" what={d.note + " Alerts are logged, not acted on, until the bank signs off."}>
      <Kpis items={[["Accounts", d.accounts.toLocaleString("en-IN")], ["Alerts", d.alerts], ["Alerts that are mules", `${(d.precision * 100).toFixed(0)}%`], ["Mules caught", `${(d.recall * 100).toFixed(0)}%`]]} />
      <p className="text-xs text-ink-muted mt-3">AUC-PR {d.auprc.toFixed(3)} on day one, before the bank contributes a single training round.</p>
    </Body>);
  return (
    <Body title="Go live" what={d.rule}>
      <Verdict ok={s.ok} yes="All checks passed: alerts start flowing to the triage desk" no="Blocked" />
      <ul className="text-sm text-ink-2 mt-4 space-y-1.5 list-disc pl-5">
        <li>Integration: nightly extract in the bank's own column layout (see docs/INTEGRATION.md).</li>
        <li>From the next round the bank also contributes masked summaries and earns contribution credits.</li>
      </ul>
    </Body>);
}

function Body({ title, what, children }: any) {
  return <div><h3 className="text-xl font-semibold">{title}</h3><p className="text-sm text-ink-2 mt-2 mb-4 leading-relaxed max-w-3xl">{what}</p>{children}</div>;
}
function Kpis({ items }: { items: [string, any][] }) {
  return <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">{items.map(([l, v]) => <div key={l} className="rounded-lg bg-raised p-3"><div className="text-[11px] text-ink-muted">{l}</div><div className="text-2xl font-semibold mt-0.5">{v}</div></div>)}</div>;
}
function Verdict({ ok, yes, no }: { ok: boolean; yes: string; no: string }) {
  return <div className={`mt-3 inline-flex items-center gap-2 text-sm px-3 py-1.5 rounded-md ${ok ? "bg-good/10 text-good" : "bg-critical/10 text-critical"}`}>{ok ? "✓" : "✕"} {ok ? yes : no}</div>;
}
function Lab({ t, v }: { t: string; v: any }) {
  const ok = v.verdict === "consistent";
  return (
    <div className={`rounded-lg border p-3 ${ok ? "border-good/40" : "border-critical/40"}`}>
      <div className="label">{t}</div>
      <div className="text-2xl font-semibold mt-1">AUC {v.auc.toFixed(2)}</div>
      <div className="text-[11px] text-ink-muted">95% interval {v.ci[0].toFixed(2)}–{v.ci[1].toFixed(2)}</div>
      <div className={`text-sm mt-2 ${ok ? "text-good" : "text-critical"}`}>{v.verdict}: {v.action}</div>
    </div>
  );
}
