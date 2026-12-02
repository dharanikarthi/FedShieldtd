import NetworkHero from "../components/NetworkHero";
import { Chapters } from "../components/layout";
import FedStory from "../components/FedStory";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BANKS, BANK_COLOR, session, get } from "../api";
import { BankMark, CountUp, GrowBar, Reveal } from "../components/motion";
import { Icon } from "../components/icons";

const STEPS = [
  { icon: "bank", t: "Each bank trains on its own data", d: "Transactions, KYC and confirmed mule labels stay inside the bank." },
  { icon: "lock", t: "Only masked summaries leave", d: "Gradient histograms, masked so no single bank's numbers can be read." },
  { icon: "network", t: "Aggregator decodes the sum", d: "Builds one shared model, without seeing any bank's data." },
  { icon: "shield", t: "Every bank gets the network model", d: "Plugs in beside the bank's existing mule model; signals can feed national fraud registries." },
];

// results/nfpc_full.json: accounts and mules per bank; own-test AUC-PR gain from joining (registry/fed, the deployed configuration)
const MEMBERS = [
  { id: "Bank-A", accounts: 38205, mules: 1036, gain: 0.018 },
  { id: "Bank-B", accounts: 33399, mules: 1002, gain: 0.020 },
  { id: "Bank-C", accounts: 24487, mules: 645, gain: 0.034 },
];

function Kpi({ label, value, sub, tone }: { label: string; value: React.ReactNode; sub: string; tone?: string }) {
  return (
    <div className="card p-5 transition-all hover:-translate-y-0.5 hover:shadow-md">
      <div className="label">{label}</div>
      <div className="text-3xl font-semibold mt-2 tracking-tight" style={tone ? { color: tone } : undefined}>{value}</div>
      <div className="text-xs text-ink-muted mt-1 leading-relaxed">{sub}</div>
    </div>
  );
}

export default function Overview() {
  const [s, setS] = useState<any>();
  const [t, setT] = useState<any>();
  const [sim, setSim] = useState<any>();
  const [scar, setScar] = useState<any>();
  useEffect(() => {
    // retry: right after sign-in the server may still be loading the model
    const load = (path: string, set: (v: any) => void, n = 4) =>
      get(path).then(set).catch(() => { if (n > 0) window.setTimeout(() => load(path, set, n - 1), 1500); });
    load("/simulator", setSim); load("/summary", setS); load("/theatre", setT);
    load("/experiments", (r: any) => setScar(r?.impact?.scarcity?.curve?.[0]));
  }, []);
  const role = session()?.role;
  const fed = s?.nfpc_registry?.fed;
  const fm = s?.final_model?.test;
  const cold = t?.cold_start?.runs?.["0.05"];
  const bars = fed ? [
    { k: "Each bank alone", v: fed.local_own_auprc_mean, c: "#d95926" },
    { k: "FedShield", v: fed.fed_own_auprc_mean, c: "var(--c-brand)" },
    { k: "Pooled data*", v: fed.central_overall_auprc, c: "var(--c-axis)" },
  ] : [];
  const next = role === "bank" ? { to: "/alerts", l: "Open alert queue" } : role === "admin" ? { to: "/training", l: "Run a federation round" } : { to: "/supervision", l: "Open supervisory view" };

  return (
    <Chapters chapters={[
      { key: "why", title: "The idea", sub: "The problem and the headline result", body: <div className="space-y-5">
      {/* Hero */}
      <section className="card p-7 relative overflow-hidden">
        <div className="absolute -right-16 -top-16 w-72 h-72 rounded-full bg-brand/5" aria-hidden />
        <div className="relative grid grid-cols-1 xl:grid-cols-[1.15fr_1fr] gap-6 items-center">
        <div className="relative">
          <div className="inline-flex items-center gap-1.5 text-[11px] font-medium px-2 py-1 rounded-full bg-brand/10 text-brand">
            <Icon name="shield" size={12} /> Track 1 · Privacy-preserving fraud-intelligence sharing
          </div>
          <h2 className="text-2xl md:text-[28px] font-semibold tracking-tight mt-3 leading-snug">
            Mule money crosses banks. Each bank sees only its own accounts.
            <span className="text-brand"> FedShield lets banks learn together without sharing customer data.</span>
          </h2>
          <p className="text-ink-2 mt-3 text-[15px] leading-relaxed">
            A federated learning layer for India's banks: each bank's existing model learns from the whole network's
            fraud patterns, while customer data never leaves the bank. Compliant by design with the DPDP Act 2023.
          </p>
          <div className="flex flex-wrap gap-2 mt-5">
            <Link to="/how-it-works" className="btn-primary inline-flex items-center gap-1.5"><Icon name="play" size={14} /> See how it works</Link>
            <Link to="/scam-simulator" className="btn inline-flex items-center gap-1.5"><Icon name="spark" size={14} /> Run the scam simulator</Link>
            <Link to={next.to} className="btn inline-flex items-center gap-1.5">{next.l} <Icon name="arrow" size={14} /></Link>
          </div>
        </div>
        <div className="hidden xl:block"><NetworkHero height={230} /></div>
        </div>
      </section>

      {/* KPIs */}
      <section className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <Kpi label="More mules caught" value={sim?.summary ? <CountUp prefix="+" to={sim.summary.rescued - sim.summary.local_only} /> : "—"} tone="#12a150"
          sub={sim?.summary ? `net, on held-out accounts: ${sim.summary.rescued} found that each bank's own model missed, ${sim.summary.local_only} lost` : ""} />
        <Kpi label="Detection quality (AUC-PR)" value={fed ? <CountUp to={fed.fed_own_auprc_mean} decimals={3} /> : "—"}
          sub={fed ? `vs ${fed.central_overall_auprc.toFixed(3)} if all data were pooled — ${(100 * fed.fed_own_auprc_mean / fed.central_overall_auprc).toFixed(1)}% of the ceiling` : ""} />
        <Kpi label="Small bank, few labels" value={scar ? <><CountUp to={scar.local_auprc} decimals={2} /> → <CountUp to={scar.fed_auprc} decimals={2} ms={1600} /></> : "—"} tone="var(--c-brand)"
          sub={scar ? `A bank with only ${scar.k} confirmed mules: its own model vs FedShield (AUC-PR)` : ""} />
        <Kpi label="Customer records shared" value="0" sub={fm ? `Only masked summaries move. ${Math.round(fm.precision_at_1pct * 100)}% of the top 1% of alerts are confirmed mules.` : "Only masked summaries move."} />
      </section>

</div> },
      { key: "how", title: "How it works", sub: "Four steps, and why it matches pooling", body: <div>      <div className="grid lg:grid-cols-[1.25fr_1fr] gap-6">
        {/* How it works */}
        <section className="card p-6">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">How it works</h3>
            <Link to="/how-it-works" className="text-sm text-brand inline-flex items-center gap-1">Watch it live <Icon name="arrow" size={14} /></Link>
          </div>
          <ol className="mt-4 grid sm:grid-cols-2 gap-4">
            {STEPS.map((x, i) => (
              <li key={x.t} className="flex gap-3">
                <div className="w-9 h-9 rounded-lg bg-brand/10 text-brand grid place-items-center shrink-0"><Icon name={x.icon} size={18} /></div>
                <div>
                  <div className="text-sm font-medium"><span className="text-ink-muted mr-1">{i + 1}.</span>{x.t}</div>
                  <div className="text-xs text-ink-muted mt-0.5 leading-relaxed">{x.d}</div>
                </div>
              </li>
            ))}
          </ol>
        </section>

        {/* Headline chart */}
        <section className="card p-6">
          <h3 className="font-semibold">Federated matches pooled — without pooling</h3>
          <p className="text-xs text-ink-muted mt-0.5">AUC-PR on each bank's held-out accounts · NFPC Phase-2</p>
          <div className="mt-5 space-y-4">
            {bars.map((x, i) => (
              <div key={x.k} className="grid grid-cols-[7.5rem_1fr_3.5rem] items-center gap-3">
                <span className={`text-sm ${x.k === "FedShield" ? "font-semibold" : "text-ink-2"}`}>{x.k}</span>
                <GrowBar value={x.v} color={x.c} height={14} delay={i * 180} label={`${x.k} ${x.v.toFixed(3)}`} />
                <span className="text-sm text-right font-medium"><CountUp to={x.v} decimals={3} /></span>
              </div>
            ))}
          </div>
          <p className="text-xs text-ink-2 mt-4">Full scale from 0. {fed && `FedShield is ${Math.abs(fed.fed_own_auprc_mean - fed.central_overall_auprc).toFixed(3)} ${fed.fed_own_auprc_mean >= fed.central_overall_auprc ? "above" : "below"} pooling all three banks' data in one place.`}</p>
          <p className="text-[11px] text-ink-muted">*Pooling customer data across banks is not legally possible; shown as the ceiling.</p>
        </section>
      </div>

</div> },
      { key: "fed", title: "How banks combine", sub: "Gates, X25519, masks, Shamir, secure sum", body: <section className="card p-5 h-full"><FedStory /></section> },
      { key: "net", title: "The network", sub: "Three fictional member banks", body: <div>      {/* Members */}
      <section className="card p-6">
        <div className="flex items-baseline justify-between flex-wrap gap-2">
          <h3 className="font-semibold">The network in this demo</h3>
          <Link to="/results" className="text-sm text-brand inline-flex items-center gap-1">What it achieves <Icon name="arrow" size={14} /></Link>
        </div>
        <p className="text-xs text-ink-muted mt-0.5">Three fictional member banks; their data is the NFPC Phase-2 dataset, split by customer state.</p>
        <div className="grid md:grid-cols-3 gap-4 mt-4">
          {MEMBERS.map((m, i) => {
            const b = BANKS[m.id];
            return (
              <Reveal key={m.id} delay={i * 120}>
                <div className="rounded-lg border border-line p-4 h-full">
                  <div className="flex items-center gap-3">
                    <BankMark mono={b.mono} color={BANK_COLOR[m.id]} />
                    <div><div className="font-medium text-sm">{b.name}</div><div className="text-[11px] text-ink-muted">{b.kind} · {b.city}</div></div>
                  </div>
                  <div className="grid grid-cols-3 gap-2 mt-4 text-center">
                    <div><div className="text-lg font-semibold"><CountUp to={m.accounts} /></div><div className="text-[10px] text-ink-muted">accounts</div></div>
                    <div><div className="text-lg font-semibold"><CountUp to={m.mules} /></div><div className="text-[10px] text-ink-muted">known mules</div></div>
                    <div><div className={`text-lg font-semibold ${m.gain >= 0 ? "text-good" : "text-ink-2"}`}>{m.gain >= 0 ? "+" : "−"}<CountUp to={Math.abs(m.gain)} decimals={3} /></div><div className="text-[10px] text-ink-muted">AUC-PR from joining</div></div>
                  </div>
                </div>
              </Reveal>
            );
          })}
        </div>
        <p className="text-[11px] text-ink-muted mt-3">Every member gains on its own held-out accounts; the smallest bank, Cedar Co-op, gains the most.</p>
      </section>

</div> },
      { key: "fit", title: "Where it fits", sub: "India's fraud stack", body: <div>      {/* Where it fits */}
      <section className="card p-6">
        <h3 className="font-semibold">Where it fits in India's fraud stack</h3>
        <div className="grid md:grid-cols-3 gap-4 mt-4 text-sm">
          {[
            ["Complements existing models", "In-bank models score accounts inside each bank. FedShield adds the cross-bank learning layer on top, so every bank learns from the whole network."],
            ["Feeds DPIP", "The hashed suspect registry and pattern library are privacy-safe signals a national platform can use."],
            ["Brings in small banks", "Co-operative banks and RRBs get network-grade detection without building their own model or sharing their data."],
          ].map(([h, d]) => (
            <div key={h} className="rounded-lg border border-line p-4">
              <div className="font-medium flex items-center gap-2"><Icon name="check" className="text-good" />{h}</div>
              <p className="text-ink-2 text-[13px] mt-1.5 leading-relaxed">{d}</p>
            </div>
          ))}
        </div>
      </section>
</div> },
    ]} />
  );
}
