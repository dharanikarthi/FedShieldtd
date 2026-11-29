import { useEffect, useState } from "react";
import { get, post, session } from "../api";
import { CountUp, GrowBar } from "../components/motion";

const KIND: Record<string, string> = { mobile: "Mobile", vpa: "UPI handle", device: "Device", account: "Account" };

export default function Intel() {
  const role = session()?.role;
  const [d, setD] = useState<any>(null);
  const [eg, setEg] = useState<any>(null);
  const [sel, setSel] = useState(0);
  useEffect(() => { get("/intel").then(setD); get("/egress").then(setEg).catch(() => {}); }, []);
  if (!d) return <div className="card p-10 text-center text-ink-muted">Loading…</div>;
  const feeds: any[] = d.feeds;
  const f = feeds[sel];
  const b = d.baf_experiment;
  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-12 card p-4 flex items-center gap-4 flex-wrap">
        <div className="flex-1 min-w-[280px]">
          <h2 className="font-semibold">Plug outside intelligence into the network, without sharing customers</h2>
          <p className="text-sm text-ink-2 mt-0.5">Every list is reduced to one record and matched on keyed hashes. Each feed's influence is learned from how often analysts confirm its hits.</p>
        </div>
        <div className="flex gap-1.5 flex-wrap text-[11px]">
          {d.record.map((r: string, i: number) => (
            <span key={r} className="px-2 py-1 rounded-md border border-line bg-raised" style={{ animation: `fadein .4s ease ${i * 80}ms both` }}>{r}</span>
          ))}
        </div>
        <details className="text-[11px] px-2 py-1 rounded-md border border-warn/50 text-warn max-w-[340px]">
          <summary className="cursor-pointer">Simulated feeds: what is real here?</summary>
          <div className="text-ink-2 mt-1.5 space-y-1 leading-snug">
            <p><b className="text-good">Real:</b> the hashing and matching path, the learned trust weights (from analyst decisions in the audit log), the deny-list upload, and the BAF experiment where a feed is a real model input (+1.5 points).</p>
            <p><b className="text-warn">Simulated:</b> the feeds' contents. Which accounts a feed lists is drawn from a keyed hash and the account's label at stated coverage, so hits look predictive. On NFPC they drive the triage filters and tab only, not the headline model.</p>
          </div>
        </details>
      </div>

      {/* feeds */}
      <div className="col-span-12 lg:col-span-5 card p-3">
        <div className="label px-1 mb-2">Connected sources · {d.scope === "network" ? "whole network" : "your bank"}</div>
        <div className="space-y-1.5">
          {feeds.map((x, i) => (
            <button key={x.id} onClick={() => setSel(i)}
              className={`w-full text-left rounded-lg border px-3 py-2.5 transition-all ${i === sel ? "border-brand/50 bg-brand/5" : "border-line hover:bg-raised"}`}>
              <div className="flex items-center gap-2">
                <span className="relative flex w-2 h-2"><span className="absolute inline-flex h-full w-full rounded-full bg-good opacity-60 animate-ping" /><span className="relative w-2 h-2 rounded-full bg-good" /></span>
                <span className="text-sm font-medium">{x.name}</span>
                <span className="ml-auto text-[11px] text-ink-muted">{KIND[x.kind]} · {x.cadence}</span>
              </div>
              <div className="grid grid-cols-[1fr_60px] gap-2 items-center mt-2">
                <GrowBar value={x.weight} max={1} color={x.weight >= 0.65 ? "#12a150" : x.weight >= 0.5 ? "#e0a10b" : "#d03b3b"} />
                <span className="text-xs tabular-nums text-right">trust {x.weight.toFixed(2)}</span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* selected feed detail */}
      <div className="col-span-12 lg:col-span-7 card p-4" key={f.id} style={{ animation: "fadein .3s ease both" }}>
        <div className="flex items-start gap-3">
          <div>
            <div className="label">{f.provider}</div>
            <h3 className="text-lg font-semibold">{f.name}</h3>
          </div>
          <span className="ml-auto text-[10px] px-1.5 py-0.5 rounded border border-line text-ink-muted">simulated feed</span>
        </div>
        <div className="grid grid-cols-4 gap-3 mt-4">
          <Kpi label="Held-out hits" v={<CountUp to={f.hits} />} />
          <Kpi label="Hits that are mules" v={f.precision != null ? <CountUp to={f.precision * 100} decimals={0} suffix="%" /> : "—"} />
          <Kpi label="Analyst confirmed" v={<CountUp to={f.confirmed} />} sub={`${f.dismissed} dismissed`} />
          <Kpi label="Starting trust" v={f.prior.toFixed(2)} sub={`now ${f.weight.toFixed(2)}`} />
        </div>
        <Pipeline kind={f.kind} />
        <p className="text-[11px] text-ink-muted mt-3">Trust starts at the prior and moves toward the share of this feed's hits that analysts confirm (weight 10 for the prior). A feed that floods the queue with false hits loses influence without anyone editing a rule.</p>
      </div>

      {/* BAF evidence */}
      <div className="col-span-12 lg:col-span-5 card p-4">
        <div className="label">Does an outside feed help? Account-opening fraud (BAF)</div>
        {b ? (
          <div className="mt-3 space-y-3">
            <Row label="Network model" v={b.base.recall_at_5fpr} />
            <Row label="Network model + one outside feed" v={b.with_feed.recall_at_5fpr} accent />
            <p className="text-[11px] text-ink-muted">Recall at a 5% false-positive rate on months 6–7 of the BAF Base dataset (1M applications). The feed is simulated: it lists {Math.round(b.coverage * 100)}% of fraudulent applicants and {(b.false_hit_rate * 100).toFixed(1)}% of genuine ones. The gain shows how much a feed of that quality is worth, not a measured feed.</p>
          </div>
        ) : <p className="text-sm text-ink-muted mt-3">Experiment not run yet (python -m fedshield.experiments.baf).</p>}
      </div>

      {/* egress + upload */}
      <div className="col-span-12 lg:col-span-7 grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="card p-4">
          <div className="label mb-2">What leaves the bank in a training round</div>
          {eg && (
            <ul className="space-y-1.5 text-xs">
              {eg.leaves.map((l: any) => (
                <li key={l.what} className="flex gap-2"><span className="text-good">↑</span>
                  <span><span className="font-medium">{l.what}</span>{l.bytes_per_round ? <span className="text-ink-muted"> · {l.bytes_per_round < 1024 ? `${l.bytes_per_round} B` : `${Math.round(l.bytes_per_round / 1024).toLocaleString()} KB`}</span> : null}<span className="block text-ink-muted">{l.readable_by}</span></span></li>
              ))}
              <li className="pt-1.5 mt-1.5 border-t border-line text-ink-2"><span className="text-critical">✕</span> Never: {eg.never.join(" · ")}</li>
            </ul>
          )}
        </div>
        {role === "bank" ? <Upload /> : (
          <div className="card p-4 text-sm text-ink-2">
            <div className="label mb-2">Who can add a feed</div>
            Member banks upload their own deny-lists from the bank console. The {role === "rbi" ? "supervisor" : "operator"} sees counts and trust weights only, never identifiers.
          </div>
        )}
      </div>
    </div>
  );
}

function Kpi({ label, v, sub }: { label: string; v: any; sub?: string }) {
  return <div className="rounded-lg bg-raised p-2.5"><div className="text-[10px] text-ink-muted">{label}</div><div className="text-xl font-semibold mt-0.5">{v}</div>{sub && <div className="text-[10px] text-ink-muted">{sub}</div>}</div>;
}

function Row({ label, v, accent }: { label: string; v: number; accent?: boolean }) {
  return (
    <div>
      <div className="flex text-sm"><span className={accent ? "font-medium" : "text-ink-2"}>{label}</span><span className="ml-auto font-semibold tabular-nums"><CountUp to={v * 100} decimals={1} suffix="%" /></span></div>
      <div className="mt-1"><GrowBar value={v} max={1} color={accent ? "#7c3aed" : "#3987e5"} /></div>
    </div>
  );
}

/** Animated path of one identifier: raw (stays home) -> canonical -> keyed hash -> match -> weighted signal. */
function Pipeline({ kind }: { kind: string }) {
  const sample: Record<string, string[]> = {
    mobile: ["098450 12345", "+919845012345"], vpa: [" Ravi.K@OkBank ", "ravi.k@okbank"],
    device: ["DEV:a1-77-fe", "dev:a177fe"], account: ["0012-3456 7890", "ASTR_001234567890"],
  };
  const [raw, canon] = sample[kind] ?? sample.account;
  const steps = [
    { t: "Raw value", v: raw, note: "stays inside the bank" },
    { t: "Canonical", v: canon, note: "same format everywhere" },
    { t: "Keyed hash", v: "9f3c…e1a7", note: "HMAC, banks hold the key" },
    { t: "Match", v: "1 feed hit", note: "count only, never who" },
    { t: "Signal", v: "× trust", note: "weighted model input" },
  ];
  return (
    <div className="mt-4 relative">
      <div className="grid grid-cols-5 gap-2">
        {steps.map((s, i) => (
          <div key={s.t} className="rounded-lg border border-line p-2 text-center" style={{ animation: `fadein .45s ease ${i * 160}ms both` }}>
            <div className="text-[10px] text-ink-muted">{i + 1}. {s.t}</div>
            <div className={`text-xs font-mono mt-1 truncate ${i === 0 ? "text-critical" : i >= 3 ? "text-violet-600" : ""}`}>{s.v}</div>
            <div className="text-[10px] text-ink-muted mt-1 leading-tight">{s.note}</div>
          </div>
        ))}
      </div>
      <div className="h-1 mt-2 rounded-full bg-raised overflow-hidden"><div className="h-full w-1/4 bg-brand/60 rounded-full" style={{ animation: "slide 2.4s ease-in-out infinite" }} /></div>
    </div>
  );
}

function Upload() {
  const [text, setText] = useState("");
  const [kind, setKind] = useState("account");
  const [r, setR] = useState<any>(null);
  const go = async () => setR(await post("/intel/upload", { text, kind }));
  return (
    <div className="card p-4 flex flex-col">
      <div className="label mb-2">Add your own deny-list</div>
      <div className="flex gap-2">
        <select className="sel text-xs" value={kind} onChange={(e) => setKind(e.target.value)} aria-label="Identifier kind">
          <option value="account">Accounts</option><option value="mobile">Mobiles</option><option value="vpa">UPI handles</option>
        </select>
        <button className="btn text-xs" onClick={() => setText("0012-3456 7890\n0000000000\n0098 7654 3210\nNA")}>Sample</button>
        <button className="btn-primary text-xs ml-auto" disabled={!text.trim()} onClick={go}>Hash & add</button>
      </div>
      <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="One identifier per line (or CSV, first column)"
        className="mt-2 flex-1 min-h-[50px] h-16 sel font-mono text-xs" aria-label="Identifiers" />
      {r && <div className="text-xs mt-2 text-ink-2" style={{ animation: "fadein .3s ease both" }}>
        <span className="text-good">✓ {r.accepted} hashed</span> · {r.rejected_placeholders} placeholders refused · raw values stored: {r.raw_values_stored}
        <div className="font-mono text-[10px] text-ink-muted truncate">{r.sample_digests.join("  ")}</div></div>}
    </div>
  );
}
