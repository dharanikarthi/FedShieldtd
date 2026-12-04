import { useEffect, useState } from "react";
import { session as fihSession } from "../api";
import { FihProof } from "./FihHow";
import { BANK_COLOR, bn, get } from "../api";

const LOCAL = "#d95926", FED = "#3987e5";

/** One horizontal bar with a value label. */
function HBar({ v, max, color, label }: { v: number; max: number; color: string; label: string }) {
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-28 shrink-0 text-ink-2">{label}</span>
      <div className="flex-1 h-5 rounded bg-raised overflow-hidden">
        <div className="h-5 rounded" style={{ width: `${(v / max) * 100}%`, background: color, transition: "width .8s" }} />
      </div>
      <span className="w-12 text-right tabular-nums font-semibold">{v.toFixed(3)}</span>
    </div>
  );
}

function Card({ n, title, sub, children }: { n: number; title: string; sub: string; children: React.ReactNode }) {
  return (
    <section className="card p-5" style={{ animation: `fadein .5s ease ${n * 0.08}s both` }}>
      <div className="flex items-baseline gap-2"><span className="text-brand font-semibold">{n}</span><h2 className="font-semibold">{title}</h2></div>
      <p className="text-xs text-ink-muted mt-0.5 mb-4">{sub}</p>
      {children}
    </section>
  );
}

function ProofNfpc() {
  const [r, setR] = useState<any>(null);
  const [sum, setSum] = useState<any>(null);
  useEffect(() => { get("/experiments").then(setR); get("/simulator?scenario=arrest&seed=0").then((d) => setSum(d.summary)); }, []);
  if (!r || !sum) return <div className="text-ink-muted">Loading…</div>;
  const nf = r.nfpc_full ?? {};
  const block = nf.registry?.fed ?? nf.main;
  const fed = block?.rows?.find((x: any) => x.model === "FedShield");
  const banks = Object.keys(fed?.per_bank ?? {});
  const pool = block?.rows?.find((x: any) => x.model.startsWith("Centralised"));
  const per = banks.map((b) => ({ b, local: block.rows.find((x: any) => x.model === `${b} local-only`)?.per_bank?.[b]?.auprc ?? 0, fed: fed.per_bank[b].auprc, pooled: pool?.per_bank?.[b]?.auprc ?? 0 }));
  const ov = { fed: fed?.overall, pool: pool?.overall };
  const byz = nf.byzantine ?? {};
  const g = (k: string) => byz[k]?.overall?.auprc ?? 0;
  const pools = [
    { k: "Caught by both", v: sum.both, c: "#12a150" },
    { k: "Only with FedShield", v: sum.rescued, c: FED },
    { k: "Only by the bank alone", v: sum.local_only, c: LOCAL },
    { k: "Missed by both", v: sum.neither, c: "var(--c-axis)" },
  ];
  return (
    <div className="h-full overflow-y-auto pr-1 grid grid-cols-1 xl:grid-cols-2 gap-3 content-start">
      <Card n={1} title="Every bank gets better, and matches pooled data" sub="Quality of each bank's alerts on its own held-out accounts (AUC-PR, higher is better). Same accounts, same test.">
        <div className="space-y-4">
          {per.map(({ b, local, fed, pooled }) => (
            <div key={b}>
              <div className="text-sm font-medium mb-1.5" style={{ color: BANK_COLOR[b] }}>{bn(b)} <span className="text-good text-xs ml-1">+{((fed - local) * 100).toFixed(1)} pts</span></div>
              <div className="space-y-1"><HBar v={local} max={1} color={LOCAL} label="Bank alone" /><HBar v={fed} max={1} color={FED} label="With FedShield" /><HBar v={pooled} max={1} color="var(--c-muted)" label="Pooled data" /></div>
            </div>))}
        </div>
      </Card>

      <Card n={2} title="The pooled model: the yardstick" sub="What if all three banks simply put their data in one place? Same algorithm, same 250 trees, trained centrally on every account.">
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 text-xs">
          <div className="rounded-lg border border-line p-3"><div className="label">Pooled model</div>
            <div className="mt-1 text-ink-2">All raw rows copied to one server. Not allowed under the DPDP Act and bank secrecy: shown only as a benchmark.</div>
            <div className="text-2xl font-semibold mt-2 tabular-nums">{ov.pool?.auprc?.toFixed(3)}</div><div className="text-ink-muted">AUC-PR, all test accounts</div></div>
          <div className="text-lg text-ink-muted">vs</div>
          <div className="rounded-lg border border-brand/40 bg-brand/5 p-3"><div className="label">FedShield</div>
            <div className="mt-1 text-ink-2">No row leaves any bank; only masked histogram sums move.</div>
            <div className="text-2xl font-semibold mt-2 tabular-nums" style={{ color: FED }}>{ov.fed?.auprc?.toFixed(3)}</div><div className="text-ink-muted">AUC-PR, all test accounts</div></div>
        </div>
        <table className="w-full text-xs mt-4"><thead><tr className="text-ink-muted"><th className="text-left font-normal py-1">on all 19,217 test accounts</th><th className="text-right font-normal">Pooled</th><th className="text-right font-normal">FedShield</th></tr></thead>
          <tbody>{[["Recall (mules caught)", "recall"], ["Precision (alerts that are mules)", "precision"], ["Accounts flagged", "flag_rate"]].map(([l, k]) => (
            <tr key={k} className="border-t border-line"><td className="py-1.5">{l}</td><td className="text-right tabular-nums">{((ov.pool?.[k] ?? 0) * 100).toFixed(1)}%</td><td className="text-right tabular-nums font-semibold">{((ov.fed?.[k] ?? 0) * 100).toFixed(1)}%</td></tr>))}</tbody></table>
        <p className="text-xs text-ink-2 mt-3">Federated training gives the same histogram sums the pooled model sees, so it lands within noise of it: you get pooled-data quality without pooling data.</p>
      </Card>

      <Card n={3} title="Wins and losses, honestly" sub={`All ${sum.test_mules} mule accounts the models never saw in training, by who caught them.`}>
        <div className="flex h-10 rounded-lg overflow-hidden">
          {pools.map((p) => <div key={p.k} title={`${p.k}: ${p.v}`} style={{ width: `${(p.v / sum.test_mules) * 100}%`, background: p.c }} />)}
        </div>
        <div className="grid grid-cols-2 gap-3 mt-4">
          {pools.map((p) => (
            <div key={p.k} className="flex items-center gap-2"><span className="w-3 h-3 rounded-sm shrink-0" style={{ background: p.c }} />
              <span className="text-2xl font-semibold tabular-nums">{p.v}</span><span className="text-xs text-ink-2 leading-tight">{p.k}</span></div>))}
        </div>
        <p className="text-xs text-ink-2 mt-4 leading-relaxed">FedShield catches <b>{sum.rescued}</b> mules no bank catches alone, and misses <b>{sum.local_only}</b> that a bank's own model catches: it uses one alert line for the whole network, set to keep false alerts low. The scam simulator shows each case.</p>
      </Card>

      <Card n={4} title="What leaves a bank, and what never does" sub="One training round. Raw data stays inside each bank's walls.">
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3 text-xs">
          <div className="rounded-lg border border-line p-3 space-y-1.5">
            <div className="label">Stays inside the bank</div>
            {["Customer names, account numbers", "Every transaction", "Labels: who is a mule", "Each bank's own totals"].map((x) => <div key={x}>🔒 {x}</div>)}
          </div>
          <div className="text-2xl text-ink-muted">→</div>
          <div className="rounded-lg border border-brand/40 bg-brand/5 p-3 space-y-1.5">
            <div className="label">Sent out, masked</div>
            {["Histogram of gradients per feature", "Masked with X25519 pairwise keys", "Masks cancel only in the sum", "Shamir shares cover a dropped bank"].map((x) => <div key={x}>📦 {x}</div>)}
          </div>
        </div>
        <p className="text-xs text-ink-2 mt-3">The aggregator learns only the network-wide sum, picks the best split, and sends the same new tree to every bank.</p>
      </Card>

      <Card n={5} title="A bad member cannot break it" sub="One bank sends poisoned updates. Network AUC-PR with the safety gates off and on.">
        <div className="space-y-4">
          {[["Flipped labels", g("label_flip_gates_off"), g("label_flip_gates_on")], ["Scaled-up updates", g("gradient_scale_gates_off"), g("gradient_scale_gates_on")]].map(([l, off, on]: any) => (
            <div key={l}><div className="text-sm font-medium mb-1.5">{l}</div>
              <div className="space-y-1"><HBar v={off} max={1} color="#d03b3b" label="Gates off" /><HBar v={on} max={1} color="#12a150" label="Gates on" /></div></div>))}
        </div>
        <p className="text-xs text-ink-2 mt-3">Gate 1 leaves out a member whose update points away from the consensus of the others; gate 2 has the other banks test each member's probe model on their own validation rows.</p>
      </Card>
    </div>
  );
}

/** FIH26 sessions see the FIH26 holdout results; NFPC sessions the original page. */
export default function Proof() { return fihSession()?.dataset === "fih26" ? <FihProof /> : <ProofNfpc />; }
