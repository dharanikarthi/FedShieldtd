import { useEffect, useState } from "react";
import { get, inr } from "../api";
import { CountUp, GrowBar } from "../components/motion";

const TIERS = [
  { k: "coop", l: "Co-operative bank / RRB", fee: 200000, note: "subsidised: their data adds the most new patterns" },
  { k: "mid", l: "Small finance / mid-size bank", fee: 1500000, note: "" },
  { k: "large", l: "Large public or private bank", fee: 4000000, note: "" },
];

export default function Roi() {
  const [r, setR] = useState<any>(null);
  const [accounts, setAccounts] = useState(500000);
  const [muleRate, setMuleRate] = useState(0.05);          // % of accounts used as mules per year (conservative default)
  const [labels, setLabels] = useState(60);                // confirmed mules the bank has on file
  const [hold, setHold] = useState(25);                    // % of preventable outflow actually stopped (conservative)
  const [tier, setTier] = useState("coop");
  const [credit, setCredit] = useState(20);
  useEffect(() => { get("/experiments").then(setR); }, []);
  const e = r?.impact?.early, sc = r?.impact?.scarcity;
  if (!r) return <div className="card p-10 text-center text-ink-muted">Loading…</div>;
  if (!e || !sc) return <div className="card p-6 text-sm">Run the impact experiments first.</div>;
  const mules = accounts * muleRate / 100;
  const perMule = (e.results.fed.preventable_outflow_inr - e.results.local.preventable_outflow_inr) / e.test_mules;
  // label scarcity: interpolate the measured curve at the bank's number of confirmed mules
  const c: any[] = sc.curve;
  const at = (key: string) => {
    if (labels <= c[0].k) return c[0][key];
    for (let i = 1; i < c.length; i++) if (labels <= c[i].k) { const a = c[i - 1], b = c[i], t = (labels - a.k) / (b.k - a.k); return a[key] + t * (b[key] - a[key]); }
    return c[c.length - 1][key];
  };
  const recL = at("local_recall_top2"), recF = at("fed_recall_top2");
  const extraCaught = Math.max(0, (recF - recL) * mules);
  const saved = mules * Math.max(perMule, 0) * hold / 100;
  const T = TIERS.find((x) => x.k === tier)!;
  const fee = T.fee * (1 - credit / 100);
  const value = saved;
  return (
    <div className="grid grid-cols-1 xl:grid-cols-[360px_1fr] gap-4 h-full min-h-0">
      <div className="card p-4 space-y-4 overflow-y-auto min-h-0">
        <div><div className="label">Your bank</div><p className="text-xs text-ink-muted mt-0.5">Move the sliders; everything on the right recomputes from the measured experiments.</p></div>
        <Slider l="Savings / current accounts" v={accounts} set={setAccounts} min={50000} max={20000000} step={50000} fmt={(v) => v.toLocaleString("en-IN")} />
        <Slider l="Accounts used as mules per year" v={muleRate} set={setMuleRate} min={0.01} max={1} step={0.01} fmt={(v) => `${v.toFixed(2)}%`} />
        <Slider l="Confirmed mules on file (labels)" v={labels} set={setLabels} min={c[0].k} max={c[c.length - 1].k} step={5} fmt={(v) => String(v)} />
        <Slider l="Share of preventable outflow actually stopped" v={hold} set={setHold} min={10} max={100} step={5} fmt={(v) => `${v}%`} />
        <div>
          <div className="text-xs text-ink-2 mb-1.5">Membership tier</div>
          <div className="space-y-1">{TIERS.map((t) => (
            <button key={t.k} onClick={() => setTier(t.k)} className={`w-full text-left text-xs rounded-md border px-2.5 py-2 ${tier === t.k ? "border-brand bg-brand/5" : "border-line hover:bg-raised"}`}>
              <b>{t.l}</b> · {inr(t.fee)}/yr{t.note && <span className="block text-ink-muted">{t.note}</span>}</button>))}</div>
        </div>
        <Slider l="Contribution credit" v={credit} set={setCredit} min={0} max={50} step={5} fmt={(v) => `${v}% off`} />
      </div>
      <div className="grid grid-rows-[auto_auto_1fr] gap-4 min-h-0">
        <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
          <Kpi l="Mule accounts per year" v={<CountUp to={Math.round(mules)} />} />
          <Kpi l="Extra mules in the top 2% of alerts" v={<>+<CountUp to={Math.round(extraCaught)} /></>} sub={`${(recL * 100).toFixed(0)}% → ${(recF * 100).toFixed(0)}% caught with ${labels} labels`} />
          <Kpi l="Outflow stopped per year" v={inr(saved)} sub={`${inr(perMule)} per mule × ${hold}% acted on`} />
          <Kpi l="Return on the fee" v={fee > 0 ? (value / fee >= 10 ? `${Math.round(value / fee)}×` : `${(value / fee).toFixed(1)}×`) : "—"} sub={`fee ${inr(fee)} after credits`} good={value > fee} />
        </div>
        <div className="card p-4">
          <div className="label mb-2">Detection quality with {labels} confirmed mules (measured curve, AUC-PR)</div>
          <div className="space-y-2">
            <div><div className="flex text-xs"><span>Own model</span><span className="ml-auto">{at("local_auprc").toFixed(2)}</span></div><GrowBar value={at("local_auprc")} max={1} color="#d95926" /></div>
            <div><div className="flex text-xs"><span>With FedShield</span><span className="ml-auto font-semibold">{at("fed_auprc").toFixed(2)}</span></div><GrowBar value={at("fed_auprc")} max={1} color="#1e40af" /></div>
          </div>
        </div>
        <div className="card p-4 text-xs text-ink-2 space-y-1.5 overflow-y-auto">
          <div className="label">How these estimates are built</div>
          <p><b>Outflow per mule</b>: on {e.test_mules} held-out NFPC mules, money debited between FedShield's first alert and the bank's own flag, minus the same for the bank's own model, divided by the number of mules.</p>
          <p><b>Extra mules</b>: the label-scarcity experiment's recall in the top 2% of scores, own model vs FedShield, interpolated at your number of confirmed mules.</p>
          <p><b>Defaults are deliberately conservative</b> (0.05% of accounts used as mules a year, a quarter of preventable outflow actually stopped). The NFPC sample has far more mules than a real book (2.8%), and its mule accounts move large sums, so the per-mule figure is an upper bound.</p>
          <p><b>Fees</b> are a proposal, not market prices. Estimates come from one dataset split into simulated banks; a shadow-mode pilot replaces them with the bank's own numbers.</p>
        </div>
      </div>
    </div>
  );
}

function Slider({ l, v, set, min, max, step, fmt }: { l: string; v: number; set: (n: number) => void; min: number; max: number; step: number; fmt: (n: number) => string }) {
  return (
    <label className="block">
      <div className="flex text-xs"><span className="text-ink-2">{l}</span><span className="ml-auto font-semibold tabular-nums">{fmt(v)}</span></div>
      <input type="range" min={min} max={max} step={step} value={v} onChange={(e) => set(+e.target.value)} className="w-full accent-[#1e40af]" />
    </label>
  );
}
function Kpi({ l, v, sub, good }: { l: string; v: any; sub?: string; good?: boolean }) {
  return <div className="card p-4"><div className="text-[11px] text-ink-muted">{l}</div><div className={`text-2xl font-semibold mt-1 ${good ? "text-good" : ""}`}>{v}</div>{sub && <div className="text-[10px] text-ink-muted mt-0.5">{sub}</div>}</div>;
}
