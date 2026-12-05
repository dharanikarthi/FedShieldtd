import NetworkHero, { FIH_HERO } from "../components/NetworkHero";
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
  return session()?.dataset === "fih26" ? <FihOverview /> : <NfpcOverview />;
}

// ------------------------------------------------------------------ FIH26 network (5 banks; numbers from /api/fih26/overview)
const FIH_STEPS = [
  { icon: "bank", t: "Each bank scores its own accounts", d: "As of a date T, every account becomes one row of 138 label-free features built only from data before T." },
  { icon: "lock", t: "Only masked summaries leave", d: "Gradient histograms, masked pairwise (X25519 + Shamir), so no single bank's numbers can be read." },
  { icon: "network", t: "Aggregator decodes the sum", d: "Grows one shared tree from the network total: 300 trees make the FIH26 model. Gate 2 screens each member first." },
  { icon: "shield", t: "Every bank gets the network model", d: "Each bank scores today's accounts (31 Dec 2025) for mule risk over the next 6 months, with reasons." },
];
const f3 = (v?: number | null) => (v == null ? "—" : v.toFixed(3));
const pc0 = (v?: number | null) => (v == null ? "—" : `${Math.round(v * 100)}%`);
const ciLo = (ci?: string) => { const m = /\[(-?[\d.]+),/.exec(ci ?? ""); return m ? +m[1] : null; };

function FihOverview() {
  const [d, setD] = useState<any>();
  const [err, setErr] = useState<string>();
  useEffect(() => {
    const load = (n = 4) => get("/fih26/overview").then(setD).catch((e) => { if (n > 0) window.setTimeout(() => load(n - 1), 1500); else setErr(e.message); });
    load();
  }, []);
  const role = session()?.role;
  const next = role === "bank" ? { to: "/fih26/desk", l: "Open triage desk" } : role === "admin" ? { to: "/training", l: "Run a federation round" } : { to: "/supervision", l: "Open supervisory view" };
  if (err) return <div className="card p-4 text-sm text-critical">{err}</div>;
  if (!d) return <div className="text-ink-muted">Loading…</div>;
  const banks: any[] = d.banks;
  const sig = banks.filter((b) => (ciLo(b.lift?.["F-L_ci"]) ?? -1) > 0);
  const byId = (id: string) => banks.find((b) => b.id === id);
  const deccan = byId("BNK_0D317PCJEW"), swift = byId("BNK_1DKTCR5W5B"), unnati = byId("BNK_3KC40AK69X");
  const max = Math.max(...banks.flatMap((b) => ["L", "F", "R1"].map((k) => b.metrics[k]?.auprc ?? 0)));
  const rejected = Object.entries(d.federation?.gate2 ?? {}).filter(([, v]: any) => v?.rejected).map(([k]) => byId(k)?.short ?? k);
  const cover = banks.map((b) => b.psi_any).filter((v) => v != null) as number[];
  return (
    <Chapters chapters={[
      { key: "why", title: "The idea", sub: "The problem and the headline result", body: <div className="space-y-5">
        <section className="card p-7 relative overflow-hidden">
          <div className="absolute -right-16 -top-16 w-72 h-72 rounded-full bg-brand/5" aria-hidden />
          <div className="relative grid grid-cols-1 xl:grid-cols-[1.15fr_1fr] gap-6 items-center">
            <div>
              <div className="inline-flex items-center gap-1.5 text-[11px] font-medium px-2 py-1 rounded-full bg-brand/10 text-brand">
                <Icon name="shield" size={12} /> FIH26 network · 5 member banks · synthetic data
              </div>
              <h2 className="text-2xl md:text-[28px] font-semibold tracking-tight mt-3 leading-snug">
                Which accounts will turn out to be mules in the next 6 months?
                <span className="text-brand"> Five banks answer it together, without sharing a single customer row.</span>
              </h2>
              <p className="text-ink-2 mt-3 text-[15px] leading-relaxed">
                A public-sector bank, a private bank, a small finance bank, an urban co-op and a payments bank train one shared
                mule model. Trained on 30 Sep and 30 Nov 2024, tested once on 31 May 2025 (mules flagged Mar–Sep 2025), and scoring
                today's accounts as of 31 Dec 2025.
              </p>
              <div className="flex flex-wrap gap-2 mt-5">
                <Link to="/how-it-works" className="btn-primary inline-flex items-center gap-1.5"><Icon name="play" size={14} /> See how it works</Link>
                <Link to="/scam-simulator" className="btn inline-flex items-center gap-1.5"><Icon name="spark" size={14} /> Run the scam simulator</Link>
                <Link to={next.to} className="btn inline-flex items-center gap-1.5">{next.l} <Icon name="arrow" size={14} /></Link>
              </div>
            </div>
            <div className="hidden xl:block"><NetworkHero height={230} banks={FIH_HERO} rounds={300} /></div>
          </div>
        </section>
        <section className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <Kpi label="Banks that clearly gain" value={<><CountUp to={sig.length} /> of 5</>} tone="#12a150"
            sub={`FedShield beats working alone (95% interval above 0) at ${sig.map((b) => b.short).join(", ")}, matching the pooled model there.`} />
          <Kpi label="Ranking quality (ROC-AUC)" value={d.pooled_all?.R1 ? <CountUp to={d.pooled_all.R1.auc} decimals={3} /> : "—"}
            sub={`All banks, pooled reference. FedShield per bank: ${banks.map((b) => `${b.short.split(" ")[0]} ${f3(b.metrics.F?.auc)}`).join(" · ")}.`} />
          <Kpi label="Small bank gains most" value={unnati ? <><CountUp to={unnati.metrics.L?.auprc ?? 0} decimals={3} /> → <CountUp to={unnati.metrics.F?.auprc ?? 0} decimals={3} ms={1600} /></> : "—"} tone="var(--c-brand)"
            sub="Unnati SFB, PR-AUC alone → FedShield (holdout). Random guessing ≈ the mule rate, about 0.2%." />
          <Kpi label="Customer records shared" value="0" sub={`Only masked summaries move. PSI identifier matching checked identical on ${d.psi_check?.pairs ?? 30} bank pairs (~${d.psi_check?.bytes_per_id ?? 384} bytes per identifier).`} />
        </section>
      </div> },
      { key: "how", title: "How it works", sub: "Four steps, and the result per bank", body: <div className="grid lg:grid-cols-[1fr_1.2fr] gap-6">
        <section className="card p-6">
          <div className="flex items-center justify-between"><h3 className="font-semibold">How it works</h3>
            <Link to="/how-it-works" className="text-sm text-brand inline-flex items-center gap-1">Watch it live <Icon name="arrow" size={14} /></Link></div>
          <ol className="mt-4 grid sm:grid-cols-2 gap-4">
            {FIH_STEPS.map((x, i) => (
              <li key={x.t} className="flex gap-3">
                <div className="w-9 h-9 rounded-lg bg-brand/10 text-brand grid place-items-center shrink-0"><Icon name={x.icon} size={18} /></div>
                <div><div className="text-sm font-medium"><span className="text-ink-muted mr-1">{i + 1}.</span>{x.t}</div>
                  <div className="text-xs text-ink-muted mt-0.5 leading-relaxed">{x.d}</div></div>
              </li>))}
          </ol>
        </section>
        <section className="card p-6">
          <h3 className="font-semibold">Alone vs FedShield vs pooled, per bank</h3>
          <p className="text-xs text-ink-muted mt-0.5">PR-AUC on the holdout date (31 May 2025 → mules flagged Mar–Sep 2025) · full scale from 0</p>
          <div className="mt-4 space-y-3">
            {banks.map((b, i) => (
              <div key={b.id}>
                <div className="flex items-baseline text-sm"><span className="font-medium" style={{ color: BANK_COLOR[b.id] }}>{b.short}</span>
                  <span className="ml-2 text-[11px] text-ink-muted">{b.mules_T3} holdout mules</span>
                  <span className="ml-auto text-[11px] text-ink-2">lift {(b.lift?.["F-L"] ?? 0) >= 0 ? "+" : ""}{f3(b.lift?.["F-L"])} <span className="text-ink-muted">{b.lift?.["F-L_ci"]}</span></span></div>
                {([["Alone", "L", "#d95926"], ["FedShield", "F", "var(--c-brand)"], ["Pooled*", "R1", "var(--c-axis)"]] as const).map(([l, k, c], j) => (
                  <div key={k} className="grid grid-cols-[4.5rem_1fr_3rem] items-center gap-2 mt-1">
                    <span className={`text-[11px] ${k === "F" ? "font-semibold" : "text-ink-muted"}`}>{l}</span>
                    <GrowBar value={b.metrics[k]?.auprc ?? 0} max={max} color={c} height={8} delay={i * 120 + j * 60} label={`${b.short} ${l}`} />
                    <span className="text-[11px] text-right tabular-nums">{f3(b.metrics[k]?.auprc)}</span>
                  </div>))}
              </div>))}
          </div>
          <p className="text-[11px] text-ink-muted mt-3">*Pooling customer data across banks is not legally possible; shown as the ceiling.</p>
        </section>
      </div> },
      { key: "fed", title: "How banks combine", sub: "Gates, X25519, masks, Shamir, secure sum", body: <section className="card p-5 h-full"><FedStory /></section> },
      { key: "net", title: "The network", sub: "Five fictional member banks", body: <section className="card p-6">
        <div className="flex items-baseline justify-between flex-wrap gap-2">
          <h3 className="font-semibold">The FIH26 network</h3>
          <Link to="/fih26/results" className="text-sm text-brand inline-flex items-center gap-1">Full results <Icon name="arrow" size={14} /></Link>
        </div>
        <p className="text-xs text-ink-muted mt-0.5">Five fictional banks from the RBIH FinTech Hackathon 2026 synthetic dataset. Holdout = accounts open on 31 May 2025.</p>
        <div className="grid md:grid-cols-3 xl:grid-cols-5 gap-3 mt-4">
          {banks.map((b, i) => (
            <Reveal key={b.id} delay={i * 100}>
              <div className="rounded-lg border border-line p-3 h-full" style={{ borderTop: `3px solid ${BANK_COLOR[b.id]}` }}>
                <div className="flex items-center gap-2.5"><BankMark mono={b.mono} color={BANK_COLOR[b.id]} />
                  <div className="min-w-0"><div className="font-medium text-sm truncate">{b.name}</div><div className="text-[11px] text-ink-muted">{b.kind}</div></div></div>
                <div className="grid grid-cols-2 gap-y-2 gap-x-2 mt-3 text-center">
                  <div><div className="font-semibold"><CountUp to={b.accounts_T3} /></div><div className="text-[10px] text-ink-muted">holdout accounts</div></div>
                  <div><div className="font-semibold"><CountUp to={b.mules_T3} /></div><div className="text-[10px] text-ink-muted">mules (Mar–Sep 25)</div></div>
                  <div><div className="font-semibold">{f3(b.metrics.F?.auc)}</div><div className="text-[10px] text-ink-muted">ROC-AUC FedShield</div></div>
                  <div><div className="font-semibold">{pc0(b.metrics.L?.recall_at_5pct)} → {pc0(b.metrics.F?.recall_at_5pct)}</div><div className="text-[10px] text-ink-muted">mules in top 5%</div></div>
                </div>
                {b.alerts_T4_F != null && <div className="text-[11px] text-ink-2 mt-2 text-center">{b.alerts_T4_F.toLocaleString("en-IN")} alerts today (31 Dec 2025)</div>}
              </div>
            </Reveal>))}
        </div>
      </section> },
      { key: "honest", title: "Wins and exceptions", sub: "What works, what doesn't, and PSI", body: <section className="card p-6">
        <h3 className="font-semibold">The honest picture</h3>
        <div className="grid md:grid-cols-2 xl:grid-cols-4 gap-4 mt-4 text-sm">
          {[
            ["good", `${sig.length} of 5 banks clearly gain`, `${sig.map((b) => `${b.short} +${f3(b.lift["F-L"])}`).join(", ")} PR-AUC; each matches or beats the pooled model, without pooling data.`],
            ["warn", "Deccan: not significant", `Only ${deccan?.mules_T3 ?? 36} holdout mules. PR-AUC ${f3(deccan?.metrics.L?.auprc)} → ${f3(deccan?.metrics.F?.auprc)} (CI ${deccan?.lift?.["F-L_ci"]}). ${rejected.length ? `Gate 2 left ${rejected.join(", ")}'s updates out of training; it still uses the shared model.` : ""} Its top-5% catch doubles: ${pc0(deccan?.metrics.L?.recall_at_5pct)} → ${pc0(deccan?.metrics.F?.recall_at_5pct)}.`],
            ["warn", "Swift: slightly worse PR-AUC", `${f3(swift?.metrics.L?.auprc)} alone vs ${f3(swift?.metrics.F?.auprc)} (CI ${swift?.lift?.["F-L_ci"]}, not significant), but better ROC-AUC ${f3(swift?.metrics.L?.auc)} → ${f3(swift?.metrics.F?.auc)}. Swift has no session data.`],
            ["info", "PSI adds nothing measurable", `Cross-bank identifier signals cover ${pc0(Math.min(...cover))}–${pc0(Math.max(...cover))} of accounts, yet every F+PSI vs F interval contains 0. The PSI protocol matched the plain hashed join exactly on ${d.psi_check?.pairs} pairs (${d.psi_check?.seconds_per_id} s per identifier).`],
          ].map(([tone, h, txt]) => (
            <div key={h} className="rounded-lg border border-line p-4">
              <div className="font-medium flex items-center gap-2"><Icon name={tone === "good" ? "check" : "spark"} className={tone === "good" ? "text-good" : tone === "warn" ? "text-[#c98500]" : "text-brand"} />{h}</div>
              <p className="text-ink-2 text-[13px] mt-1.5 leading-relaxed">{txt}</p>
            </div>))}
        </div>
        {d.rings && <p className="text-xs text-ink-muted mt-4">The supervisor's view finds {d.rings.n} rings spanning 2+ banks ({d.rings.accounts} accounts, largest {d.rings.largest}); each bank only learns how many of its own accounts are in a ring.</p>}
      </section> },
    ]} />
  );
}

function NfpcOverview() {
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
