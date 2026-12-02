import { useEffect, useMemo, useState } from "react";
import { Area, Bar, ComposedChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { bn, get, inr, pct, post, session } from "../api";
import FlowGraph from "../components/FlowGraph";
import { Tabs } from "../components/layout";
import { CountUp, Reveal } from "../components/motion";
import { axis, Legend, ScoreBar, Tier, tooltipStyle } from "../components/ui";

type Alert = { account_id: string; score: number; threshold: number; model: string; tier: string; bank: string; state: string; window: [string, string] | null; status?: string; ground_truth: number; conditions?: string[]; at_risk?: number; intel?: string[] };

const FILTERS = [
  { key: "all", label: "All" },
  { key: "review", label: "Review" },
  { key: "cross_bank", label: "Cross-bank" },
  { key: "external_intel", label: "Outside intel" },
  { key: "open", label: "Not actioned" },
];
const COND: Record<string, { label: string; cls: string }> = {
  high_risk: { label: "High risk", cls: "bg-critical/10 text-critical" },
  cross_bank: { label: "Cross-bank", cls: "bg-brand/10 text-brand" },
  external_intel: { label: "Outside intel", cls: "bg-violet-500/10 text-violet-600" },
};

export default function Console() {
  const bank = session()?.bank ?? "";
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [cases, setCases] = useState<any[]>([]);
  const [sel, setSel] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [f, setF] = useState("all");
  const refresh = () => get<Alert[]>(`/alerts?limit=300`).then(setAlerts);
  useEffect(() => {
    get<Alert[]>(`/alerts?limit=300`).then((a) => { setAlerts(a); setSel(a[0]?.account_id ?? null); });
    get(`/demo/cases`).then((d) => setCases(d.cases ?? [])).catch(() => {});
  }, [bank]);
  const [advs, setAdvs] = useState<any[]>([]);
  useEffect(() => { get<any[]>("/advisories").then(setAdvs).catch(() => {}); }, [bank]);
  const thr = alerts[0]?.threshold ?? 0.5;
  const model = alerts[0]?.model;
  const shown = alerts.filter((a) => (!q || a.account_id.toLowerCase().includes(q.toLowerCase()))
    && (f === "all" || (f === "review" ? a.score >= thr : f === "open" ? !a.status : a.conditions?.includes(f))));
  const counts = useMemo(() => ({
    review: alerts.filter((a) => a.score >= thr).length,
    actioned: alerts.filter((a) => a.status).length,
    atRisk: alerts.filter((a) => a.score >= thr).reduce((s, a) => s + (a.at_risk ?? 0), 0),
  }), [alerts, thr]);
  const watch = new Set(cases.map((c) => c.account_id));
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (/INPUT|TEXTAREA/.test((e.target as HTMLElement)?.tagName)) return;
      const i = shown.findIndex((a) => a.account_id === sel);
      if (e.key === "j" && i < shown.length - 1) setSel(shown[i + 1].account_id);
      if (e.key === "k" && i > 0) setSel(shown[i - 1].account_id);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [shown, sel]);

  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
    {advs.length > 0 && (
      <div className="card px-4 py-2 flex items-center gap-3 text-sm border-l-4 border-l-critical shrink-0">
        <b className="text-critical">RBI advisory</b>
        <span className="text-ink-2">A cross-bank mule ring includes <b>{advs[0].your_accounts}</b> of your accounts: {advs[0].action === "review" ? "review and freeze if confirmed, within 24 hours" : advs[0].action === "monitor" ? "enhanced monitoring for 30 days" : "for information"}.{advs[0].note ? ` "${advs[0].note}"` : ""}</span>
        <span className="ml-auto text-xs text-ink-muted">{advs.length} advisor{advs.length > 1 ? "ies" : "y"} · ids hashed: match against your own keys</span>
      </div>)}
    <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[300px_1fr] xl:grid-cols-[300px_1fr_290px] gap-4">
      <div className="card flex flex-col min-h-0 overflow-hidden">
        <div className="p-3 border-b border-line space-y-2.5">
          <div className="flex items-center gap-2">
            <span className={`text-[11px] px-2 py-0.5 rounded-full border ${model === "federated" ? "border-good/50 text-good bg-good/5" : "border-axis text-ink-2"}`}>
              {model === "federated" ? "● Network model" : `○ ${bn(bank, true)} model only`}
            </span>
            <span className="ml-auto text-[11px] text-ink-muted">j / k to move</span>
          </div>
          <div className="grid grid-cols-3 gap-1.5 text-center">
            <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none">{counts.review}</div><div className="text-[10px] text-ink-muted mt-1">to review</div></div>
            <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none">{counts.actioned}</div><div className="text-[10px] text-ink-muted mt-1">actioned</div></div>
            <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none">{inr(counts.atRisk)}</div><div className="text-[10px] text-ink-muted mt-1">at risk</div></div>
          </div>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search account…"
            className="w-full bg-page border border-line rounded-md px-2 py-1.5 text-sm outline-none focus:border-ink-muted" />
          <div className="flex flex-wrap gap-1">
            {FILTERS.map((x) => (
              <button key={x.key} onClick={() => setF(x.key)}
                className={`text-[11px] px-2 py-0.5 rounded-full border ${f === x.key ? "bg-brand text-white border-brand" : "border-line text-ink-2 hover:bg-raised"}`}>{x.label}</button>
            ))}
          </div>
        </div>
        <ul className="flex-1 overflow-y-auto min-h-0">
          {shown.map((a, i) => (
            <li key={a.account_id} style={i < 14 ? { animation: `fadein .35s ease ${i * 35}ms both` } : undefined}>
              <button onClick={() => setSel(a.account_id)}
                className={`w-full text-left px-3 py-2.5 border-b border-line border-l-2 transition-colors ${sel === a.account_id ? "bg-raised border-l-brand" : "border-l-transparent hover:bg-raised/60"}`}>
                <div className="flex items-center gap-2">
                  <span className="font-medium text-sm">{a.account_id}</span>
                  {watch.has(a.account_id) && <span title="A test mule this bank's own model missed" className="text-[10px] px-1.5 rounded bg-warn/15 text-warn">missed alone</span>}
                  <span className="ml-auto text-xs tabular-nums text-ink-2">{a.at_risk ? inr(a.at_risk) : ""}</span>
                </div>
                <div className="mt-1.5"><ScoreBar v={a.score} thr={thr} /></div>
                <div className="flex flex-wrap gap-1 mt-1.5 items-center">
                  {(a.conditions ?? []).map((c) => COND[c] && <span key={c} className={`text-[10px] px-1.5 py-px rounded ${COND[c].cls}`}>{COND[c].label}</span>)}
                  {a.status && <span className="text-[10px] text-ink-muted ml-auto">✓ {a.status}</span>}
                </div>
              </button>
            </li>
          ))}
          {!shown.length && <li className="p-6 text-center text-sm text-ink-muted">Nothing matches this filter.</li>}
        </ul>
      </div>
      {sel ? <AccountView id={sel} onAction={refresh} /> : <div className="card p-10 text-center text-ink-muted xl:col-span-2">No alerts</div>}
    </div>
    </div>
  );
}

function AccountView({ id, onAction }: { id: string; onAction: () => void }) {
  const [d, setD] = useState<any>(null);
  const [g, setG] = useState<any>(null);
  const [note, setNote] = useState("");
  const [tab, setTab] = useState("why");
  const [lang, setLang] = useState<string>(() => { try { return localStorage.getItem("fedshield.lang") || "en"; } catch { return "en"; } });
  const [str, setStr] = useState(false);
  const [done, setDone] = useState<string>();
  const load = () => get(`/accounts/${id}?lang=${lang}`).then(setD);
  useEffect(() => { setD(null); setG(null); setDone(undefined); load(); get(`/accounts/${id}/graph`).then(setG).catch(() => setG({ nodes: [], edges: [] })); }, [id]);
  useEffect(() => { try { localStorage.setItem("fedshield.lang", lang); } catch { /* private mode */ } if (d) load(); }, [lang]);
  if (!d) return <div className="card p-10 text-center text-ink-muted xl:col-span-2">Loading…</div>;
  const act = async (a: string) => { await post(`/accounts/${id}/action`, { action: a, note }); setNote(""); setDone(d.actions[a]); load(); onAction(); };
  const win = d.window?.[0] ? [d.window[0].slice(0, 7), d.window[1].slice(0, 7)] : null;
  const reg = d.registry ?? {};
  const intel: any[] = d.intel ?? [];
  const rescued = d.model === "federated" && d.local_score != null && d.local_score < d.local_threshold && d.score >= d.threshold;
  return (
    <>
      {str && <StrDraft d={d} onClose={() => setStr(false)} />}
      <div className="card flex flex-col min-h-0 overflow-hidden" key={id} style={{ animation: "fadein .3s ease both" }}>
        <div className="p-4 border-b border-line flex items-center gap-5 flex-wrap">
          <div>
            <div className="text-lg font-semibold leading-tight">{d.account_id}</div>
            <div className="text-xs text-ink-muted">{bn(d.bank)} · {d.state} · {d.window?.[0] ? `active ${d.window[0]} → ${d.window[1]}` : "no window"}</div>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-semibold tabular-nums"><CountUp key={d.account_id} to={d.score * 100} decimals={1} ms={700} suffix="%" /></span>
            <span className="text-xs text-ink-muted">risk · alert line {(d.threshold * 100).toFixed(0)}%</span>
          </div>
          {d.probability != null && <div className="text-xs text-ink-2" title="Recalibrated on this bank's own validation accounts">≈ <b>{Math.round(d.probability * 100)} in 100</b> like this are mules</div>}
          <div className="ml-auto"><Tier tier={d.tier} /></div>
        </div>
        <div className="px-4">
          <Tabs value={tab} onChange={setTab} tabs={[
            { key: "why", label: "Why" },
            { key: "flow", label: "Money flow" },
            { key: "activity", label: "Activity" },
            { key: "intel", label: "Outside intel", badge: intel.length ? <span className="text-[10px] px-1.5 rounded-full bg-violet-500/15 text-violet-600">{intel.length}</span> : undefined },
            { key: "truth", label: "Ground truth" },
          ]} />
        </div>
        <div className="flex-1 min-h-0 overflow-y-auto p-4">
          {tab === "why" && (
            <div>
              <div className="flex justify-end mb-2">
                <div className="inline-flex rounded-md border border-line overflow-hidden text-xs" role="group" aria-label="Reason language">
                  {[["en", "EN"], ["hi", "हिंदी"], ["kn", "ಕನ್ನಡ"]].map(([k, l]) => (
                    <button key={k} onClick={() => setLang(k)} className={`px-2 py-1 ${lang === k ? "bg-brand text-white" : "hover:bg-raised"}`}>{l}</button>
                  ))}
                </div>
              </div>
              <WhyPanel d={d} />
            </div>
          )}
          {tab === "flow" && <div><p className="text-xs text-ink-muted mb-2">Top counterparties by value, plus other accounts that share rare counterparties. Other banks' accounts appear only as keyed hashes.</p><FlowGraph data={g} /></div>}
          {tab === "activity" && (
            <div className="h-full flex flex-col">
              <div className="flex items-center mb-2"><span className="text-xs text-ink-muted">{win ? "Shaded band: predicted suspicious window" : "Monthly credits and debits"}</span>
                <div className="ml-auto"><Legend items={[{ label: "Credits", color: "#3987e5" }, { label: "Debits", color: "#d95926" }]} /></div></div>
              <div className="flex-1 min-h-[220px]">
                <ResponsiveContainer>
                  <ComposedChart data={d.timeline} margin={{ left: 8, right: 8, top: 4 }}>
                    <XAxis dataKey="month" {...axis} minTickGap={30} />
                    <YAxis {...axis} tickFormatter={(v) => inr(v)} width={70} />
                    <Tooltip {...tooltipStyle} formatter={(v: number) => inr(v)} />
                    {win && <ReferenceArea x1={win[0]} x2={win[1]} fill="#d03b3b" fillOpacity={0.08} stroke="#d03b3b" strokeOpacity={0.3} />}
                    <Bar dataKey="credit" name="Credits" fill="#3987e5" radius={[4, 4, 0, 0]} maxBarSize={10} />
                    <Area dataKey="debit" name="Debits" stroke="#d95926" strokeWidth={2} fill="#d95926" fillOpacity={0.08} type="monotone" />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
          {tab === "intel" && <IntelHits hits={intel} />}
          {tab === "truth" && (
            <div>
              <p className="text-xs text-ink-muted mb-3">Prototype only: the evaluation label. A real officer would not see this.</p>
              <dl className="grid grid-cols-[180px_1fr] gap-y-2 text-sm">
                <dt className="text-ink-muted">Labelled mule</dt><dd>{d.label.is_mule ? "yes" : "no"}</dd>
                <dt className="text-ink-muted">Flag date</dt><dd>{d.label.flag_date ?? "—"}</dd>
                <dt className="text-ink-muted">Bank's alert reason</dt><dd>{d.label.alert_reason ?? "—"}</dd>
                <dt className="text-ink-muted">Label confidence</dt><dd>{pct(d.label.label_confidence, 0)}</dd>
                <dt className="text-ink-muted">Red-herring flags</dt><dd className="text-xs">{d.label.red_herring_flags ?? "none"}</dd>
              </dl>
            </div>
          )}
        </div>
      </div>

      <div className="flex flex-col gap-3 min-h-0 overflow-y-auto lg:col-span-2 xl:col-span-1">
        <div className={`card p-3.5 ${rescued ? "border-critical/60" : ""}`}>
          <div className="label mb-2">Alone vs with the network</div>
          {d.local_score != null ? (
            <div className="space-y-2">
              <Compare label={`${bn(d.bank, true)} alone`} v={d.local_score} thr={d.local_threshold} muted />
              {d.model === "federated" && <Compare label="With FedShield" v={d.score} thr={d.threshold} />}
              {rescued && <p className="text-[11px] text-ink-2 leading-snug">Missed alone, caught with the network: learned from other banks' confirmed cases. None of their data left them.</p>}
              {d.model !== "federated" && <p className="text-[11px] text-ink-muted">The network model is not deployed yet.</p>}
            </div>
          ) : <p className="text-xs text-ink-muted">No local score for this account.</p>}
        </div>
        <div className="card p-3.5 space-y-2.5">
          <div className="label">Signals from outside this bank</div>
          <Signal on={!!reg.strong_link} title="Consortium registry" text={reg.strong_link ? "Shares rare counterparties with mules confirmed at other banks" : "No strong cross-bank link"} />
          <Signal on={intel.length > 0} title="Outside intelligence" text={intel.length ? `${intel.length} feed hit${intel.length > 1 ? "s" : ""}: ${intel.map((h) => h.name).join(", ")}` : "No feed lists this customer"} onClick={intel.length ? () => setTab("intel") : undefined} />
        </div>
        <div className="card p-3.5 flex-1">
          <div className="label mb-2">Decide</div>
          {done && <div className="text-xs mb-2 px-2 py-1.5 rounded bg-good/10 text-good" style={{ animation: "fadein .3s ease both" }}>✓ {done}: logged and queued as a training label</div>}
          <div className="grid grid-cols-2 gap-1.5">
            {Object.entries(d.actions).map(([k, v]: any) => (
              <button key={k} className={`btn text-left text-[11px] leading-tight px-2 ${k === "dismiss" ? "text-ink-2" : ""} ${k === "freeze" || k === "hold" ? "border-critical/40" : ""}`} onClick={() => act(k)}>{v}</button>
            ))}
          </div>
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Case note (optional)"
            className="mt-2 w-full bg-page border border-line rounded-md px-2 py-1.5 text-xs outline-none focus:border-ink-muted" />
          <button className="btn-primary text-xs mt-2 w-full" onClick={() => setStr(true)}>Draft STR for FIU-IND</button>
          {d.history.length > 0 && (
            <ul className="mt-2.5 text-[11px] text-ink-2 space-y-1 max-h-24 overflow-y-auto">
              {d.history.map((h: any) => <li key={h.ts}>{h.ts.slice(5, 16).replace("T", " ")} · {h.label}{h.note ? ` — ${h.note}` : ""}</li>)}
            </ul>
          )}
        </div>
      </div>
    </>
  );
}

function Compare({ label, v, thr, muted }: { label: string; v: number; thr: number; muted?: boolean }) {
  const hit = v >= thr;
  return (
    <div>
      <div className="flex items-center text-xs"><span className={muted ? "text-ink-muted" : "text-ink"}>{label}</span>
        <span className={`ml-auto font-semibold tabular-nums ${hit ? "text-critical" : "text-ink-2"}`}>{(v * 100).toFixed(1)}% {hit ? "flagged" : "missed"}</span></div>
      <div className="mt-1"><ScoreBar v={v} thr={thr} /></div>
    </div>
  );
}

function Signal({ on, title, text, onClick }: { on: boolean; title: string; text: string; onClick?: () => void }) {
  return (
    <button disabled={!onClick} onClick={onClick} className="w-full text-left flex gap-2 items-start disabled:cursor-default">
      <span className={`mt-1 w-2 h-2 rounded-full shrink-0 ${on ? "bg-critical animate-pulse" : "bg-axis"}`} />
      <span><span className="text-xs font-medium">{title}</span><span className="block text-[11px] text-ink-muted leading-snug">{text}</span></span>
    </button>
  );
}

function IntelHits({ hits }: { hits: any[] }) {
  if (!hits.length) return <p className="text-sm text-ink-muted">No connected feed lists this customer's identifiers.</p>;
  return (
    <div className="space-y-3">
      {hits.map((h, i) => (
        <div key={h.feed} className="rounded-lg border border-line p-3 flex items-center gap-3" style={{ animation: `fadein .4s ease ${i * 90}ms both` }}>
          <span className="w-8 h-8 rounded-full grid place-items-center bg-violet-500/10 text-violet-600 text-[10px] font-semibold uppercase">{h.kind.slice(0, 3)}</span>
          <div className="flex-1">
            <div className="text-sm font-medium">{h.name}</div>
            <div className="text-[11px] text-ink-muted">Matched on the customer's {h.kind === "vpa" ? "UPI handle" : h.kind} (keyed hash) · listed {h.age_days} day{h.age_days > 1 ? "s" : ""} ago</div>
          </div>
          <span className="text-[10px] px-1.5 py-0.5 rounded border border-line text-ink-muted">simulated feed</span>
        </div>
      ))}
      <p className="text-[11px] text-ink-muted">Matching happens on keyed hashes: the feed never learns which bank's customer matched, and this bank never sees the feed's other entries.</p>
    </div>
  );
}

function StrDraft({ d, onClose }: { d: any; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  const today = new Date().toISOString().slice(0, 10);
  const total = (d.timeline ?? []).reduce((a: number, m: any) => a + (m.credit || 0), 0);
  const text = [
    `SUSPICIOUS TRANSACTION REPORT: DRAFT (for FIU-IND FINnet submission; review before filing)`,
    ``,
    `Reporting entity : ${bn(d.bank)}`,
    `Date of draft    : ${today}`,
    `Account          : ${d.account_id} (${d.state})`,
    `Suspicion window : ${d.window?.[0] ? `${d.window[0]} to ${d.window[1]}` : "not determined"}`,
    `Credits in data  : ${inr(total)}`,
    `Risk score       : ${(d.score * 100).toFixed(1)}% (${d.model === "federated" ? "FedShield federated model" : "bank's own model"}; alert threshold ${(d.threshold * 100).toFixed(0)}%)`,
    `Suspected typology: money-mule account`,
    ``,
    `GROUNDS OF SUSPICION`,
    ...d.reasons.map((r: any, i: number) => `${i + 1}. ${r.text}`),
    d.registry?.reg_cp_flagged ? `${d.reasons.length + 1}. ${d.registry.reg_cp_flagged} counterparties are linked to mule accounts confirmed at other member banks (hashed consortium registry; no other bank's customer data was disclosed).` : null,
    ``,
    `ACTION TAKEN`,
    ...(d.history?.length ? d.history.map((h: any) => `- ${h.ts.slice(0, 10)}: ${h.label}${h.note ? ` (${h.note})` : ""}`) : ["- None recorded yet."]),
    ``,
    `Prepared by the fraud-risk unit with FedShield decision support. The officer must verify every ground above before filing.`,
  ].filter((l) => l !== null).join(String.fromCharCode(10));
  return (
    <div className="fixed inset-0 z-50 bg-black/40 grid place-items-center p-4" onClick={onClose}>
      <div className="card w-full max-w-2xl p-5" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="STR draft">
        <div className="flex items-center gap-2">
          <h3 className="font-semibold">STR draft: {d.account_id}</h3>
          <span className="text-xs text-ink-muted">auto-filled from the alert; edit before filing</span>
          <button className="ml-auto btn text-xs" onClick={onClose}>Close</button>
        </div>
        <textarea defaultValue={text} className="mt-3 w-full h-80 sel font-mono text-xs leading-relaxed" aria-label="STR text" />
        <div className="flex gap-2 mt-3">
          <button className="btn-primary" onClick={() => { navigator.clipboard?.writeText(text); setCopied(true); }}>{copied ? "Copied" : "Copy text"}</button>
          <button className="btn" onClick={() => { const w = window.open("", "_blank"); if (w) { w.document.write(`<pre style="font:13px/1.5 monospace;white-space:pre-wrap">${text.replace(/</g, "&lt;")}</pre>`); w.print(); } }}>Print</button>
        </div>
      </div>
    </div>
  );
}

const ratio = (v: any, m: any) => (typeof v === "number" && typeof m === "number" && Math.abs(m) > 1e-9 ? v / m : null);

/** Explainability: verdict in one sentence, animated driver bars with each factor's share, value vs typical, next step. */
function WhyPanel({ d }: { d: any }) {
  const [go, setGo] = useState(false);
  useEffect(() => { setGo(false); const h = requestAnimationFrame(() => setGo(true)); return () => cancelAnimationFrame(h); }, [d.account_id, d.reasons?.length]);
  const rs: any[] = d.reasons ?? [];
  const total = rs.reduce((s, r) => s + Math.max(0, r.impact), 0) || 1;
  const inds = Array.from(new Set(rs.map((r) => r.indicator_label).filter(Boolean)));
  const flagged = d.score >= d.threshold;
  const crossBank = d.registry?.strong_link;
  const next = !flagged ? "Keep under routine monitoring; no action needed now."
    : crossBank ? "Escalate: place a debit hold and start enhanced due diligence. The cross-bank link means the funds may already be moving."
    : d.probability != null && d.probability >= 0.6 ? "Review today: call the customer, check recent credits, and consider a debit hold."
    : "Review within the week: verify the source of recent credits.";
  if (!rs.length) return <p className="text-sm text-ink-muted">No risk-raising factors.</p>;
  return (
    <div className="space-y-4">
      <div className={`rounded-lg p-3 border ${flagged ? "border-critical/40 bg-critical/5" : "border-line bg-raised/50"}`}>
        <div className="text-sm leading-relaxed">
          <b>{flagged ? "Flagged" : "Below the alert line"}</b>{" "}
          {d.probability != null && <>— about <b>{Math.round(d.probability * 100)} in 100</b> accounts scoring like this are confirmed mules. </>}
          The biggest driver is <b>{rs[0].label?.toLowerCase?.() ?? rs[0].feature}</b>, which accounts for <b>{Math.round((Math.max(0, rs[0].impact) / total) * 100)}%</b> of the risk shown below.
        </div>
        {inds.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2" aria-label="Mule indicators matched">
            {inds.map((x) => <span key={x as string} className="text-[11px] px-2 py-0.5 rounded-full bg-critical/10 text-critical">{x as string}</span>)}
            {crossBank && !inds.some((x: any) => /registry/i.test(String(x))) && <span className="text-[11px] px-2 py-0.5 rounded-full bg-brand/10 text-brand">Cross-bank registry link</span>}
          </div>
        )}
      </div>
      <ol className="space-y-3">
        {rs.map((r, i) => {
          const share = Math.max(0, r.impact) / total;
          const k = ratio(r.value, r.typical);
          return (
            <li key={r.feature} className="grid grid-cols-[1.25rem_1fr_3rem] gap-x-2 items-start">
              <span className="text-ink-muted text-xs pt-0.5 tabular-nums">{i + 1}</span>
              <div className="min-w-0">
                <div className="text-sm">{r.text}</div>
                <div className="flex items-center gap-2 mt-1 text-[11px] text-ink-muted">
                  {r.indicator_label && <span>{r.indicator_label}</span>}
                  {k != null && isFinite(k) && k > 0 && (k >= 1.5 || k <= 0.67) && (
                    <span className="px-1.5 rounded bg-raised text-ink-2">{k >= 1 ? `${k >= 10 ? Math.round(k) : k.toFixed(1)}× typical` : `${(1 / k).toFixed(1)}× below typical`}</span>
                  )}
                </div>
                <div className="mt-1.5 h-1.5 rounded-full bg-raised overflow-hidden">
                  <div className="h-full rounded-full bg-critical" style={{ width: go ? `${share * 100}%` : "0%", transition: `width .9s cubic-bezier(.2,.7,.2,1) ${i * 120}ms` }} />
                </div>
              </div>
              <span className="text-xs text-right tabular-nums text-ink-2 pt-0.5">{Math.round(share * 100)}%</span>
            </li>
          );
        })}
        {d.mitigating && <li className="text-sm text-good pl-7">↓ {d.mitigating.text}</li>}
      </ol>
      <Reveal>
        <div className="rounded-lg border border-line p-3 text-sm flex gap-2">
          <span className="label shrink-0 pt-0.5">Next step</span><span className="text-ink-2">{next}</span>
        </div>
      </Reveal>
      <p className="text-[11px] text-ink-muted">Shares are each factor's part of the score's tree-path attribution for this account. Typical = the median account in the network (about 97% of accounts are legitimate).</p>
    </div>
  );
}
