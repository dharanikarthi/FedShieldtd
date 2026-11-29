import { useEffect, useMemo, useState } from "react";
import { BANK_COLOR, bn, get, inr } from "../api";
import { Chapters } from "../components/layout";
import { CountUp, GrowBar } from "../components/motion";
import { Section } from "../components/ui";

const LOC = "#d95926", FED = "#1e40af";

export default function Impact() {
  const [r, setR] = useState<any>(null);
  useEffect(() => { get("/experiments").then(setR); }, []);
  if (!r) return <div className="card p-10 text-center text-ink-muted">Loading…</div>;
  const im = r.impact ?? {}, lk = r.links;
  const ch = [
    im.scarcity && { key: "scarce", title: "Few confirmed mules", sub: "Where federation pays off most", body: <Scarcity s={im.scarcity} /> },
    im.early && { key: "early", title: "Caught earlier", sub: "Days before the bank's own flag", body: <Early e={im.early} /> },
    im.early && { key: "money", title: "Money that could be stopped", sub: "Outflow after the first catch", body: <Money e={im.early} /> },
    im.splits && { key: "splits", title: "Banks that really differ", sub: "Three ways to split the network", body: <Splits s={im.splits} /> },
    lk && { key: "links", title: "Cross-bank links (PSI)", sub: "No central registry needed", body: <Links l={lk} /> },
    im.contribution && { key: "contrib", title: "Who contributes what", sub: "Leave-one-bank-out credits", body: <Contrib c={im.contribution} /> },
  ].filter(Boolean) as any[];
  if (!ch.length) return <div className="card p-6 text-sm">Impact experiments not run yet: <code>python -m fedshield.experiments.impact</code>.</div>;
  return <Chapters chapters={ch} />;
}

function Scarcity({ s }: { s: any }) {
  const c: any[] = s.curve;
  const [k, setK] = useState<number>(c[0].k);
  const [hov, setHov] = useState<number | null>(null);
  const at = useMemo(() => {
    const f = (key: string) => { if (k <= c[0].k) return c[0][key]; for (let i = 1; i < c.length; i++) if (k <= c[i].k) { const a = c[i - 1], b = c[i], t = (k - a.k) / (b.k - a.k); return a[key] + t * (b[key] - a[key]); } return c[c.length - 1][key]; };
    return { l: f("local_auprc"), f: f("fed_auprc") };
  }, [k, c]);
  const W = 560, H = 250, pad = 36;
  const xs = (i: number) => pad + (i / (c.length - 1)) * (W - pad * 1.5);
  const ys = (v: number) => H - pad - v * (H - pad * 1.6);
  const path = (k: string) => c.map((p, i) => `${i ? "L" : "M"}${xs(i)},${ys(p[k])}`).join(" ");
  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1.4fr_1fr] gap-4">
      <Section title={`${bn(s.bank)} keeps only k confirmed mules`} sub={`Its own model vs FedShield, AUC-PR on its ${s.test_mules} held-out mules (mean of 2 resamples). Other banks keep all their labels.`}>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label="Accuracy versus number of confirmed mules">
          {[0, 0.25, 0.5, 0.75, 1].map((v) => <g key={v}><line x1={pad} x2={W - pad / 2} y1={ys(v)} y2={ys(v)} stroke="var(--c-line)" /><text x={pad - 6} y={ys(v) + 4} fontSize={10} textAnchor="end" fill="var(--c-muted)">{v.toFixed(2)}</text></g>)}
          {c.map((p, i) => <text key={p.k} x={xs(i)} y={H - pad + 16} fontSize={10} textAnchor="middle" fill="var(--c-muted)">{i === c.length - 1 ? `all ${p.k}` : p.k}</text>)}
          <path d={path("local_auprc")} fill="none" stroke={LOC} strokeWidth={2.5} strokeDasharray="1000" style={{ animation: "draw 1.4s ease forwards" }} />
          <path d={path("fed_auprc")} fill="none" stroke={FED} strokeWidth={3} strokeDasharray="1000" style={{ animation: "draw 1.4s ease .3s forwards", strokeDashoffset: 1000 }} />
          {c.map((p, i) => <g key={i} onMouseEnter={() => setHov(i)} onMouseLeave={() => setHov(null)} style={{ cursor: "pointer" }}>
            <rect x={xs(i) - 18} y={0} width={36} height={H - pad} fill="transparent" />
            {hov === i && <line x1={xs(i)} x2={xs(i)} y1={ys(1)} y2={H - pad} stroke="var(--c-axis)" strokeDasharray="3 3" />}
            <circle cx={xs(i)} cy={ys(p.local_auprc)} r={hov === i ? 7 : 4} fill={LOC} style={{ transition: "r .15s" }} /><circle cx={xs(i)} cy={ys(p.fed_auprc)} r={hov === i ? 7 : 4} fill={FED} style={{ transition: "r .15s" }} />
            {hov === i && <g><rect x={Math.min(xs(i) + 10, W - 150)} y={ys(p.fed_auprc) - 46} width={140} height={40} rx={6} fill="var(--c-surface)" stroke="var(--c-axis)" />
              <text x={Math.min(xs(i) + 18, W - 142)} y={ys(p.fed_auprc) - 29} fontSize={11} fill="var(--c-ink)">{p.k} mules: alone {p.local_auprc.toFixed(2)}</text>
              <text x={Math.min(xs(i) + 18, W - 142)} y={ys(p.fed_auprc) - 14} fontSize={11} fill={FED} fontWeight={700}>with FedShield {p.fed_auprc.toFixed(2)}</text></g>}
          </g>)}
        </svg>
        <div className="flex gap-4 text-xs mt-1"><span><span className="inline-block w-3 h-[3px] mr-1 align-middle" style={{ background: LOC }} />Bank's own model</span><span><span className="inline-block w-3 h-[3px] mr-1 align-middle" style={{ background: FED }} />FedShield</span></div>
      </Section>
      <div className="space-y-4">
        <div className="card p-5">
          <div className="label">Drag: a bank with {k} confirmed mules</div>
          <input type="range" min={c[0].k} max={c[c.length - 1].k} value={k} onChange={(e) => setK(+e.target.value)} className="w-full accent-[#1e40af] mt-2" aria-label="Confirmed mules" />
          <div className="flex items-baseline gap-3 mt-2"><span className="text-3xl font-semibold tabular-nums" style={{ color: LOC }}>{at.l.toFixed(2)}</span><span className="text-ink-muted">→</span><span className="text-4xl font-semibold tabular-nums" style={{ color: FED }}>{at.f.toFixed(2)}</span>
            <span className={`ml-auto text-sm font-semibold ${at.f - at.l > 0.05 ? "text-good" : "text-ink-muted"}`}>{at.f - at.l >= 0 ? "+" : ""}{(at.f - at.l).toFixed(2)}</span></div>
          <p className="text-sm text-ink-2 mt-2">{at.f / Math.max(at.l, 0.01) > 1.15 ? `With ${k} confirmed mules a bank gets ${(at.f / Math.max(at.l, 0.01)).toFixed(1)}× the detection quality by joining, without sharing a single record.` : `With ${k} confirmed mules a bank's own model is already close: the network adds little accuracy here.`}</p>
        </div>
        <div className="card p-4">
          <table className="data w-full"><thead><tr><th>Mules kept</th><th className="text-right">Own model</th><th className="text-right">FedShield</th><th className="text-right">Caught in top 2%</th></tr></thead>
            <tbody>{c.map((p) => <tr key={p.k}><td>{p.k}</td><td className="text-right">{p.local_auprc.toFixed(3)}</td><td className="text-right font-medium">{p.fed_auprc.toFixed(3)}</td>
              <td className="text-right text-xs">{(p.local_recall_top2 * 100).toFixed(0)}% → {(p.fed_recall_top2 * 100).toFixed(0)}%</td></tr>)}</tbody></table>
        </div>
      </div>
    </div>
  );
}

function Early({ e }: { e: any }) {
  const f = e.results.fed, l = e.results.local;
  const cuts: number[] = e.cutoffs_days_before_flag;
  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1fr_1.2fr] gap-4">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <Big l="Caught ≥ 1 day before the bank's own flag" a={l.caught_before_flag} b={f.caught_before_flag} of={e.test_mules} />
          <Big l="Mean days before the flag, when caught (max 180)" a={l.mean_days_early} b={f.mean_days_early} suffix=" d" />
        </div>
        <div className="card p-4 text-sm text-ink-2">
          FedShield catches <b className="text-ink">{e.caught_earlier_by_fed}</b> mules earlier than the bank's own model; the own model is earlier on <b className="text-ink">{e.caught_earlier_by_local}</b>.
          <p className="text-[11px] text-ink-muted mt-2">{e.features}. {e.note}</p>
        </div>
      </div>
      <Section title="Share of held-out mules already flagged, by days before the flag date" sub={`${e.test_mules} mules; each column recomputes features as they were at that date`}>
        <div className="space-y-2.5">
          {cuts.map((d, i) => { const v = e.share_flagged_by_cutoff[String(d)]; return (
            <div key={d} className="grid grid-cols-[5rem_1fr_3rem] gap-2 items-center text-xs">
              <span className="text-ink-2">{d === 0 ? "flag day" : `${d} days before`}</span>
              <div className="space-y-1"><GrowBar value={v.local} max={1} color={LOC} height={7} delay={i * 60} /><GrowBar value={v.fed} max={1} color={FED} height={7} delay={i * 60 + 30} /></div>
              <span className="text-right tabular-nums">{(v.local * 100).toFixed(0)} / <b>{(v.fed * 100).toFixed(0)}%</b></span>
            </div>); })}
        </div>
      </Section>
    </div>
  );
}

function Money({ e }: { e: any }) {
  const f = e.results.fed.preventable_outflow_inr, l = e.results.local.preventable_outflow_inr;
  return (
    <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
      <div className="card p-6 xl:col-span-2">
        <div className="label">Money debited from caught mule accounts between the first catch and the bank's own flag</div>
        <div className="grid grid-cols-2 gap-6 mt-4">
          <div><div className="text-sm text-ink-2">Each bank alone</div><div className="text-4xl font-semibold mt-1" style={{ color: LOC }}>{inr(l)}</div></div>
          <div><div className="text-sm text-ink-2">With FedShield</div><div className="text-4xl font-semibold mt-1" style={{ color: FED }}>{inr(f)}</div></div>
        </div>
        <p className="text-sm text-ink-2 mt-4">This is the outflow a hold placed at the first alert could have stopped, on {e.test_mules} held-out mules. Difference: <b>{inr(f - l)}</b>.</p>
      </div>
      <div className="card p-5 text-xs text-ink-2 space-y-2">
        <div className="label">How it is measured</div>
        <p>For each mule, find the earliest date (from 180 days before its flag) at which the model's score crosses the alert line, using only transactions before that date.</p>
        <p>Sum the debits between that date and the flag date. A hold at the first alert could have stopped this money.</p>
        <p>Upper bound: some debits are legitimate, and a hold also needs the officer to act.</p>
      </div>
    </div>
  );
}

function Splits({ s }: { s: any }) {
  const NAMES: Record<string, string> = { state: "By state (headline)", size_skew: "Size-skewed: 60 / 30 / 10%", typology: "By scam type" };
  return (
    <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
      {Object.entries(s).map(([k, per]: any) => (
        <Section key={k} title={NAMES[k] ?? k} sub="AUC-PR on each bank's own held-out accounts">
          <div className="space-y-3">
            {Object.entries(per).map(([b, v]: any) => { const g = v.fed.auprc - v.local.auprc; return (
              <div key={b}>
                <div className="flex text-xs"><span><span className="inline-block w-2 h-2 rounded-full mr-1.5" style={{ background: BANK_COLOR[b] }} />{bn(b, true)} · {v.mules} mules</span>
                  <span className={`ml-auto font-semibold ${g >= 0 ? "text-good" : "text-critical"}`}>{g >= 0 ? "+" : ""}{g.toFixed(3)}</span></div>
                <div className="mt-1 space-y-0.5"><GrowBar value={v.local.auprc} max={1} color={LOC} height={6} /><GrowBar value={v.fed.auprc} max={1} color={FED} height={6} /></div>
              </div>); })}
          </div>
        </Section>
      ))}
    </div>
  );
}

function Links({ l }: { l: any }) {
  const banks = Object.keys(l.per_bank);
  const p = l.psi?.[0];
  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1.4fr_1fr] gap-4">
      <Section title="Link alerts: accounts sharing rare counterparties with mules confirmed at other banks" sub={`Rare = seen at ≤ ${l.rare_threshold} accounts. Found by private set intersection between each pair of banks.`}>
        <table className="data w-full"><thead><tr><th>Bank</th><th className="text-right">Shared links ≥</th><th className="text-right">Alerts</th><th className="text-right">Precision</th><th className="text-right">Mules found</th><th className="text-right">Own model missed</th></tr></thead>
          <tbody>{banks.flatMap((b) => l.per_bank[b].levels.filter((x: any) => x.min_links <= 2).map((x: any) => (
            <tr key={b + x.min_links}><td>{x.min_links === 1 ? bn(b, true) : ""}</td><td className="text-right">{x.min_links}</td><td className="text-right">{x.alerts}</td>
              <td className="text-right font-medium">{(x.precision * 100).toFixed(0)}%</td><td className="text-right">{x.mules_caught} / {l.per_bank[b].test_mules}</td><td className="text-right">{x.caught_that_own_model_missed}</td></tr>)))}</tbody></table>
        <p className="text-xs text-ink-muted mt-2">Base rate is about {(l.base_rate * 100).toFixed(1)}%: a link alert is right 6 to 9 times out of 10, about 30× the base rate. It finds only a few percent of mules, so it complements the model rather than replacing it.</p>
      </Section>
      <div className="space-y-4">
        <div className="card p-4">
          <div className="label mb-2">Private set intersection, run for real</div>
          <ol className="text-xs text-ink-2 space-y-1.5 list-decimal pl-4">
            <li>Bank X blinds its confirmed-mule counterparties with its secret key and sends them.</li>
            <li>Bank Y blinds its own counterparties and blinds X's list again.</li>
            <li>X blinds Y's list again. Double-blinded values match only for shared items.</li>
            <li>Y learns which of ITS counterparties X has seen with mules. X learns only how many items Y has.</li>
          </ol>
          {p && <p className="text-xs mt-3">Sample run {bn(p.from, true)} → {bn(p.to, true)}: {p.sample_x} × {p.sample_y} items in {p.seconds}s, {(p.bytes / 1024).toFixed(0)} KB exchanged, result {l.psi_correct ? "identical to the plain intersection ✓" : "mismatch"}.</p>}
        </div>
        <div className="card p-4 text-xs text-ink-2">No central registry and no shared key: the operator never sees the lists. Group: 2048-bit MODP (RFC 3526), semi-honest security. <code>fedshield/psi.py</code></div>
      </div>
    </div>
  );
}

function Contrib({ c }: { c: any }) {
  const banks = Object.keys(c.banks);
  return (
    <div className="grid grid-cols-1 xl:grid-cols-[1.3fr_1fr] gap-4">
      <Section title="What each bank's data is worth to the others" sub="Retrain without the bank; how much does every other bank's AUC-PR drop? That drop is its contribution.">
        <div className="space-y-4">
          {banks.map((b, i) => { const v = c.banks[b]; return (
            <div key={b}>
              <div className="flex text-sm"><span><span className="inline-block w-2 h-2 rounded-full mr-1.5" style={{ background: BANK_COLOR[b] }} />{bn(b)} · {v.mules} mules</span>
                <span className="ml-auto font-semibold">{v.lift_to_others >= 0 ? "+" : ""}{v.lift_to_others.toFixed(4)}</span></div>
              <div className="mt-1"><GrowBar value={Math.max(v.credit_share, 0)} max={1} color={BANK_COLOR[b]} delay={i * 120} /></div>
              <div className="text-[11px] text-ink-muted mt-0.5">{(v.credit_share * 100).toFixed(0)}% of fee credits</div>
            </div>); })}
        </div>
      </Section>
      <div className="card p-5 text-sm text-ink-2 space-y-2">
        <div className="label">How credits work</div>
        <p>Every quarter the operator re-runs this leave-one-out test on the shared validation metrics (no data needed: each bank reports only a score).</p>
        <p>Membership fees are reduced in proportion to each bank's share of the lift it gives others. Banks whose data teaches the network the most pay the least.</p>
      </div>
    </div>
  );
}

function Big({ l, a, b, of, suffix = "" }: { l: string; a: number; b: number; of?: number; suffix?: string }) {
  return (
    <div className="card p-4">
      <div className="text-[11px] text-ink-muted">{l}</div>
      <div className="flex items-baseline gap-2 mt-1"><span className="text-xl font-semibold" style={{ color: LOC }}>{Math.round(a)}{suffix}</span><span className="text-ink-muted">→</span><span className="text-3xl font-semibold" style={{ color: FED }}><CountUp to={b} />{suffix}</span></div>
      {of && <div className="text-[11px] text-ink-muted">of {of} held-out mules</div>}
    </div>
  );
}
