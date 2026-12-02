import { useEffect, useState } from "react";
import { get, post, session } from "../api";
import { CountUp, GrowBar } from "../components/motion";

const KIND: Record<string, string> = { mobile: "Mobile number", vpa: "UPI handle", device: "Device fingerprint", account: "Account number" };

/** Where each feed would come from in a real deployment, and what it lists. */
const SOURCE: Record<string, { real: string; lists: string; why: string }> = {
  "cyber-complaints": {
    real: "I4C National Cybercrime Reporting Portal (cybercrime.gov.in) and the 1930 helpline",
    lists: "Mobile numbers and accounts named by victims in fraud complaints",
    why: "Victims report within hours; the same number often appears on mule accounts at several banks.",
  },
  "mule-list": {
    real: "Payment-network (NPCI-style) fraud and mule registries for UPI",
    lists: "UPI handles reported as collection points for scam money",
    why: "Scam money usually enters through UPI, so a flagged handle is a strong, early signal.",
  },
  "sim-swap": {
    real: "Telecom operators, e.g. via DoT's Digital Intelligence Platform (Financial Fraud Risk Indicator)",
    lists: "Mobile numbers with a recent SIM swap, or flagged as burner / disconnected",
    why: "Taking over an account usually starts with taking over its phone number.",
  },
  "device-reuse": {
    real: "Device-intelligence and fraud-prevention vendors",
    lists: "Phone or browser fingerprints seen operating many different accounts",
    why: "Mule herders run dozens of accounts from a handful of devices.",
  },
  "own-denylist": {
    real: "Your bank's own fraud and investigations team",
    lists: "Accounts your investigators have already confirmed",
    why: "Your own confirmed cases, matched across the network without revealing who they are.",
  },
};

const trustColor = (w: number) => (w >= 0.65 ? "#12a150" : w >= 0.5 ? "#e0a10b" : "#d03b3b");

export default function Intel() {
  const role = session()?.role;
  const [d, setD] = useState<any>(null);
  const [sel, setSel] = useState(0);
  useEffect(() => { get("/intel").then(setD); }, []);
  if (!d) return <div className="card p-10 text-center text-ink-muted">Loading…</div>;
  const feeds: any[] = d.feeds;
  const f = feeds[sel];
  const src = SOURCE[f.id] ?? { real: f.provider, lists: KIND[f.kind], why: "" };
  const b = d.baf_experiment;

  return (
    <div className="h-full overflow-y-auto pr-1">
      <div className="space-y-4 pb-4">
        {/* header */}
        <div className="card p-5">
          <div className="flex items-start gap-4 flex-wrap">
            <div className="flex-1 min-w-[300px]">
              <h2 className="text-xl font-semibold">Outside intelligence, plugged into the network without sharing customers</h2>
              <p className="text-[15px] text-ink-2 mt-1 leading-relaxed">
                Government, payment-network, telecom and vendor lists of risky phone numbers, UPI handles and devices are matched against
                {role === "bank" ? " your bank's" : " every member bank's"} accounts using keyed hashes. Nobody sees the raw lists or the customers.
                How much each source counts is <b>learned</b> from how often analysts confirm its hits.
              </p>
            </div>
            <div className="rounded-lg border border-warn/50 bg-warn/5 p-3 text-sm max-w-[420px] leading-snug">
              <div className="font-medium text-warn mb-1">What is real here</div>
              <div className="text-ink-2"><b className="text-good">Real:</b> hashing and matching, learned trust weights (from analyst decisions), the deny-list upload, and the BAF experiment.</div>
              <div className="text-ink-2 mt-1"><b className="text-warn">Simulated:</b> the feeds' contents. Real feeds need data-sharing agreements this project does not have.</div>
            </div>
          </div>
        </div>

        {/* sources table */}
        <div className="card overflow-hidden">
          <div className="px-5 py-3 border-b border-line flex items-center">
            <h3 className="font-semibold">Connected sources</h3>
            <span className="ml-3 text-sm text-ink-muted">{feeds.length} feeds · counts for {d.scope === "network" ? "the whole network" : "your bank"} · click a row for details</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs uppercase tracking-wider text-ink-muted border-b border-line">
                  <th className="px-5 py-2.5 font-medium">Source</th>
                  <th className="px-3 py-2.5 font-medium">Real-world counterpart</th>
                  <th className="px-3 py-2.5 font-medium">Matches on</th>
                  <th className="px-3 py-2.5 font-medium">Refresh</th>
                  <th className="px-3 py-2.5 font-medium text-right">Hits</th>
                  <th className="px-3 py-2.5 font-medium text-right">Hits that are mules</th>
                  <th className="px-5 py-2.5 font-medium w-[200px]">Learned trust</th>
                </tr>
              </thead>
              <tbody>
                {feeds.map((x, i) => (
                  <tr key={x.id} onClick={() => setSel(i)}
                    className={`cursor-pointer border-b border-line last:border-0 transition-colors ${i === sel ? "bg-brand/5" : "hover:bg-raised/60"}`}>
                    <td className={`px-5 py-3 border-l-[3px] ${i === sel ? "border-l-brand" : "border-l-transparent"}`}>
                      <div className="font-medium text-[15px]">{x.name}</div>
                      <div className="text-xs text-ink-muted">{x.provider}</div>
                    </td>
                    <td className="px-3 py-3 text-ink-2 max-w-[320px]">{SOURCE[x.id]?.real ?? "—"}</td>
                    <td className="px-3 py-3 whitespace-nowrap">{KIND[x.kind]}</td>
                    <td className="px-3 py-3 whitespace-nowrap text-ink-2">{x.cadence}</td>
                    <td className="px-3 py-3 text-right tabular-nums font-medium">{x.hits.toLocaleString("en-IN")}</td>
                    <td className="px-3 py-3 text-right tabular-nums font-medium">{x.precision != null ? `${Math.round(x.precision * 100)}%` : "—"}</td>
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-2">
                        <div className="flex-1"><GrowBar value={x.weight} max={1} color={trustColor(x.weight)} height={8} /></div>
                        <span className="tabular-nums w-10 text-right font-semibold">{x.weight.toFixed(2)}</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* selected source */}
        <div className="card p-5" key={f.id} style={{ animation: "fadein .3s ease both" }}>
          <div className="flex items-start gap-3 flex-wrap">
            <div>
              <div className="text-xs uppercase tracking-wider text-ink-muted">{f.provider}</div>
              <h3 className="text-xl font-semibold">{f.name}</h3>
            </div>
            <span className="ml-auto text-xs px-2 py-1 rounded border border-line text-ink-muted">simulated contents · real pipeline</span>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mt-4 text-[15px]">
            <Info k="Where it would come from" v={src.real} />
            <Info k="What it lists" v={src.lists} />
            <Info k="Why it helps catch mules" v={src.why} />
          </div>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mt-4">
            <Kpi label="Hits on held-out accounts" v={<CountUp to={f.hits} />} />
            <Kpi label="Hits that are real mules" v={f.precision != null ? <CountUp to={f.precision * 100} decimals={0} suffix="%" /> : "—"} />
            <Kpi label="Analyst confirmed" v={<CountUp to={f.confirmed} />} sub={`${f.dismissed} dismissed`} />
            <Kpi label="Trust" v={f.weight.toFixed(2)} sub={`started at ${f.prior.toFixed(2)}`} />
          </div>
          <div className="mt-5">
            <div className="label mb-2">How one identifier travels</div>
            <Pipeline kind={f.kind} />
          </div>
          <p className="text-sm text-ink-2 mt-4 leading-relaxed">
            <b className="text-ink">How trust is learned.</b> Each source starts at a prior trust. Every time an analyst confirms or dismisses one of its hits,
            the trust moves toward the share confirmed (the prior counts as 10 decisions). A source that floods the queue with false hits loses influence
            on its own; nobody edits a rule.
          </p>
        </div>

        {/* evidence + upload */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="card p-5">
            <h3 className="font-semibold">Does an outside source actually help?</h3>
            <p className="text-sm text-ink-muted">Account-opening fraud (BAF, 1 million applications), recall at a 5% false-positive rate</p>
            {b ? (
              <div className="mt-4 space-y-4">
                <Row label="Network model alone" v={b.base.recall_at_5fpr} />
                <Row label="Network model + one outside source" v={b.with_feed.recall_at_5fpr} accent />
                <p className="text-sm text-ink-2 leading-relaxed">
                  The source is simulated: it lists {Math.round(b.coverage * 100)}% of fraudulent applicants and {(b.false_hit_rate * 100).toFixed(1)}% of genuine ones.
                  The gain shows what a source of that quality is worth, not a measured real feed.
                </p>
              </div>
            ) : <p className="text-sm text-ink-muted mt-3">Experiment not run yet (python -m fedshield.experiments.baf).</p>}
          </div>
          {role === "bank" ? <Upload /> : (
            <div className="card p-5">
              <h3 className="font-semibold">Who can add a source</h3>
              <p className="text-[15px] text-ink-2 mt-2 leading-relaxed">
                Member banks upload their own deny-lists from the bank console; identifiers are canonicalised and hashed on upload, and raw values are never stored.
                The {role === "rbi" ? "supervisor" : "network operator"} sees counts and trust weights only, never identifiers.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function Info({ k, v }: { k: string; v: string }) {
  return <div className="rounded-lg bg-raised/60 p-3"><div className="text-xs text-ink-muted mb-1">{k}</div><div className="leading-snug">{v}</div></div>;
}

function Kpi({ label, v, sub }: { label: string; v: any; sub?: string }) {
  return <div className="rounded-lg bg-raised p-3"><div className="text-xs text-ink-muted">{label}</div><div className="text-2xl font-semibold mt-0.5">{v}</div>{sub && <div className="text-xs text-ink-muted">{sub}</div>}</div>;
}

function Row({ label, v, accent }: { label: string; v: number; accent?: boolean }) {
  return (
    <div>
      <div className="flex text-[15px]"><span className={accent ? "font-medium" : "text-ink-2"}>{label}</span><span className="ml-auto font-semibold tabular-nums"><CountUp to={v * 100} decimals={1} suffix="%" /></span></div>
      <div className="mt-1.5"><GrowBar value={v} max={1} color={accent ? "#7c3aed" : "#3987e5"} height={10} /></div>
    </div>
  );
}

/** Path of one identifier: raw (stays home) -> canonical -> keyed hash -> match -> weighted signal. */
function Pipeline({ kind }: { kind: string }) {
  const sample: Record<string, string[]> = {
    mobile: ["098450 12345", "+919845012345"], vpa: [" Ravi.K@OkBank ", "ravi.k@okbank"],
    device: ["DEV:a1-77-fe", "dev:a177fe"], account: ["0012-3456 7890", "ASTR_001234567890"],
  };
  const [raw, canon] = sample[kind] ?? sample.account;
  const steps = [
    { t: "Raw value", v: raw, note: "stays inside the bank or source" },
    { t: "Canonical form", v: canon, note: "same format everywhere" },
    { t: "Keyed hash", v: "9f3c…e1a7", note: "HMAC-SHA256; only members hold the key" },
    { t: "Match", v: "1 hit", note: "a count, never who" },
    { t: "Signal", v: "× trust", note: "weighted input to triage" },
  ];
  return (
    <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
      {steps.map((s, i) => (
        <div key={s.t} className="rounded-lg border border-line p-3 text-center relative" style={{ animation: `fadein .45s ease ${i * 140}ms both` }}>
          <div className="text-xs text-ink-muted">{i + 1}. {s.t}</div>
          <div className={`text-sm font-mono mt-1 truncate ${i === 0 ? "text-critical" : i >= 3 ? "text-violet-600" : ""}`}>{s.v}</div>
          <div className="text-xs text-ink-muted mt-1 leading-tight">{s.note}</div>
        </div>
      ))}
    </div>
  );
}

function Upload() {
  const [text, setText] = useState("");
  const [kind, setKind] = useState("account");
  const [r, setR] = useState<any>(null);
  const go = async () => setR(await post("/intel/upload", { text, kind }));
  return (
    <div className="card p-5 flex flex-col">
      <h3 className="font-semibold">Add your own deny-list</h3>
      <p className="text-sm text-ink-muted">Values are canonicalised and hashed; raw identifiers are never stored.</p>
      <div className="flex gap-2 mt-3">
        <select className="sel" value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Identifier kind">
          <option value="account">Accounts</option><option value="mobile">Mobiles</option><option value="vpa">UPI handles</option>
        </select>
        <button className="btn" onClick={() => setText("0012-3456 7890\n0000000000\n0098 7654 3210\nNA")}>Load sample</button>
        <button className="btn-primary ml-auto" disabled={!text.trim()} onClick={go}>Hash & add</button>
      </div>
      <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="One identifier per line (or CSV, first column)"
        className="mt-3 flex-1 min-h-[110px] sel font-mono text-sm" aria-label="Identifiers" />
      {r && <div className="text-sm mt-3 text-ink-2" style={{ animation: "fadein .3s ease both" }}>
        <span className="text-good">✓ {r.accepted} hashed</span> · {r.rejected_placeholders} placeholders refused · raw values stored: {r.raw_values_stored}
        <div className="font-mono text-xs text-ink-muted truncate mt-1">{r.sample_digests.join("  ")}</div></div>}
    </div>
  );
}
