import { useEffect, useMemo, useState } from "react";
import { BANKS, bn, get, inr, pct, post, session } from "../api";
import { ScoreBar, Tier } from "../components/ui";
import { Icon } from "../components/icons";
import { Tabs } from "../components/layout";

// FIH26 triage desk for ONE member bank, laid out like the NFPC desk: queue · case · decide.
// Every request is scoped by the server to the signed-in bank.
const FILTERS = [
  { key: "all", label: "All" },
  { key: "review", label: "To review" },
  { key: "fedonly", label: "FedShield only" },
  { key: "open", label: "Not actioned" },
];

export default function FihDesk() {
  const s = session()!;
  const short = BANKS[s.bank!]?.short ?? "Your bank";
  const [snap, setSnap] = useState<"T4" | "T3">("T4");
  const [q, setQ] = useState<any>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [find, setFind] = useState("");
  const [f, setF] = useState("all");
  const [hist, setHist] = useState<any>({ actions: {}, history: [] });
  const [advs, setAdvs] = useState<any[]>([]);
  const [err, setErr] = useState<string>();
  const loadHist = () => get("/fih26/actions").then(setHist).catch(() => {});
  useEffect(() => { loadHist(); get<any[]>("/advisories").then(setAdvs).catch(() => {}); }, []);
  useEffect(() => {
    setQ(null); setSel(null);
    get(`/fih26/alerts?snap=${snap}&model=F&limit=300`).then((d) => { setQ(d); setSel(d.rows[0]?.account_id ?? null); }).catch((e) => setErr(e.message));
  }, [snap]);
  const done = useMemo(() => { const m: Record<string, string> = {}; for (const h of hist.history) m[h.account_id] = h.label; return m; }, [hist]);
  const rows: any[] = q?.rows ?? [];
  const shown = rows.filter((a) => (!find || a.account_id.toLowerCase().includes(find.toLowerCase()))
    && (f === "all" || (f === "review" ? a.score >= a.threshold : f === "fedonly" ? a.score >= a.threshold && a.local_alert === false : !done[a.account_id])));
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
  if (err && !q) return <div className="card p-4 text-sm text-critical">{err}</div>;
  const fedOnly = rows.filter((a) => a.score >= a.threshold && a.local_alert === false).length;

  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
      {advs.length > 0 && (
        <div className="card px-4 py-2 flex items-center gap-3 text-sm border-l-4 border-l-critical shrink-0">
          <b className="text-critical">RBI advisory</b>
          <span className="text-ink-2">A cross-bank mule ring includes <b>{advs[0].your_accounts}</b> of your accounts: {advs[0].action === "review" ? "review and freeze if confirmed, within 24 hours" : advs[0].action === "monitor" ? "enhanced monitoring for 30 days" : "for information"}.</span>
          <span className="ml-auto text-xs text-ink-muted">ids hashed: match against your own keys</span>
        </div>)}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-[300px_1fr] xl:grid-cols-[300px_1fr_290px] gap-4">
        {/* queue */}
        <div className="card flex flex-col min-h-0 overflow-hidden">
          <div className="p-3 border-b border-line space-y-2.5">
            <div className="flex items-center gap-2">
              <span className="text-[11px] px-2 py-0.5 rounded-full border border-good/50 text-good bg-good/5">● Network model</span>
              <span className="ml-auto text-[11px] text-ink-muted">j / k to move</span>
            </div>
            <div className="inline-flex w-full rounded-md border border-line overflow-hidden text-[11px]" role="tablist">
              {([["T4", "Today · 31 Dec 2025"], ["T3", "Backtest · 31 May 2025"]] as const).map(([k, l]) => (
                <button key={k} onClick={() => setSnap(k)} className={`flex-1 px-2 py-1 ${snap === k ? "bg-brand text-white" : "hover:bg-raised"}`}>{l}</button>))}
            </div>
            <div className="grid grid-cols-3 gap-1.5 text-center">
              <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none">{q ? q.n_alerts.toLocaleString("en-IN") : "…"}</div><div className="text-[10px] text-ink-muted mt-1">to review</div></div>
              <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none">{fedOnly}</div><div className="text-[10px] text-ink-muted mt-1">FedShield only</div></div>
              <div className="rounded-md bg-raised py-1.5"><div className="text-lg font-semibold leading-none">{hist.history.length}</div><div className="text-[10px] text-ink-muted mt-1">actioned</div></div>
            </div>
            <input value={find} onChange={(e) => setFind(e.target.value)} placeholder="Search account…"
              className="w-full bg-page border border-line rounded-md px-2 py-1.5 text-sm outline-none focus:border-ink-muted" />
            <div className="flex flex-wrap gap-1">
              {FILTERS.map((x) => (
                <button key={x.key} onClick={() => setF(x.key)}
                  className={`text-[11px] px-2 py-0.5 rounded-full border ${f === x.key ? "bg-brand text-white border-brand" : "border-line text-ink-2 hover:bg-raised"}`}>{x.label}</button>))}
            </div>
          </div>
          <ul className="flex-1 overflow-y-auto min-h-0">
            {!q && <li className="p-6 text-center text-sm text-ink-muted">Loading queue…</li>}
            {shown.map((a, i) => (
              <li key={a.account_id} style={i < 14 ? { animation: `fadein .35s ease ${i * 35}ms both` } : undefined}>
                <button onClick={() => setSel(a.account_id)}
                  className={`w-full text-left px-3 py-2.5 border-b border-line border-l-2 transition-colors ${sel === a.account_id ? "bg-raised border-l-brand" : "border-l-transparent hover:bg-raised/60"}`}>
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm font-mono">{a.account_id}</span>
                    {snap === "T3" && a.outcome === 1 && <span className="ml-auto text-[10px] px-1.5 rounded bg-critical/10 text-critical">became mule</span>}
                  </div>
                  <div className="mt-1.5"><ScoreBar v={a.score} thr={a.threshold} /></div>
                  <div className="flex flex-wrap gap-1 mt-1.5 items-center">
                    {a.score >= a.threshold && a.local_alert === false && <span className="text-[10px] px-1.5 py-px rounded bg-good/10 text-good">missed alone</span>}
                    {a.score >= a.threshold && a.local_alert && <span className="text-[10px] px-1.5 py-px rounded bg-raised text-ink-2">both models</span>}
                    {done[a.account_id] && <span className="text-[10px] text-ink-muted ml-auto">✓ {done[a.account_id]}</span>}
                  </div>
                </button>
              </li>))}
            {q && !shown.length && <li className="p-6 text-center text-sm text-ink-muted">Nothing matches this filter.</li>}
          </ul>
        </div>
        {sel ? <Case key={`${sel}-${snap}`} id={sel} snap={snap} short={short} actions={hist.actions} history={hist.history.filter((h: any) => h.account_id === sel)} onAction={loadHist} />
          : <div className="card p-10 text-center text-ink-muted xl:col-span-2">{q ? "No alerts" : "Loading…"}</div>}
      </div>
    </div>
  );
}

function Case({ id, snap, short, actions, history, onAction }: { id: string; snap: string; short: string; actions: Record<string, string>; history: any[]; onAction: () => void }) {
  const [d, setD] = useState<any>(null);
  const [str, setStr] = useState(false);
  const [tab, setTab] = useState("why");
  const [note, setNote] = useState("");
  const [done, setDone] = useState<string>();
  useEffect(() => { get(`/fih26/accounts/${id}?snap=${snap}&model=F`).then(setD).catch(() => setD({ error: true })); }, [id, snap]);
  if (!d) return <div className="card p-10 text-center text-ink-muted xl:col-span-2">Loading…</div>;
  if (d.error) return <div className="card p-10 text-center text-critical xl:col-span-2">Could not load this account.</div>;
  const F = d.scores.F, L = d.scores.L, FP = d.scores.FP;
  const rescued = L && F && (L.score ?? 0) < L.threshold && (F.score ?? 0) >= F.threshold;
  const act = async (a: string) => { const r = await post(`/fih26/accounts/${id}/action`, { action: a, note }); setNote(""); setDone(r.label); onAction(); };
  const psi = (d.behaviour ?? []).filter((x: any) => x.cross_bank && (x.value ?? 0) > 0);
  return (
    <>
      {str && <StrDraft d={d} history={history} onClose={() => setStr(false)} />}
      <div className="card flex flex-col min-h-0 overflow-hidden" style={{ animation: "fadein .3s ease both" }}>
        <div className="p-4 border-b border-line flex items-center gap-5 flex-wrap">
          <div>
            <div className="text-lg font-semibold leading-tight font-mono">{d.account_id}</div>
            <div className="text-xs text-ink-muted">{short} · as of {d.as_of} · uses behaviour before this date only</div>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-semibold tabular-nums">{((F?.score ?? 0) * 100).toFixed(1)}%</span>
            <span className="text-xs text-ink-muted">risk · alert line {((F?.threshold ?? 0) * 100).toFixed(0)}%</span>
          </div>
          <div className="text-xs text-ink-2">riskier than <b>{pct(F?.percentile, 1)}</b> of your accounts</div>
          <div className="ml-auto"><Tier tier={F?.tier} /></div>
        </div>
        <div className="px-4">
          <Tabs value={tab} onChange={setTab} tabs={[
            { key: "why", label: "Why" },
            { key: "behaviour", label: "Behaviour" },
            ...(snap === "T3" ? [{ key: "truth", label: "What happened" }] : []),
          ]} />
        </div>
        <div className="flex-1 min-h-0 overflow-y-auto p-4">
          {tab === "why" && (d.reasons.length ? (
            <ul className="space-y-2.5">{d.reasons.map((x: any, i: number) => (
              <li key={x.feature} className="flex gap-3 items-start" style={{ animation: `fadein .3s ease ${i * 60}ms both` }}>
                <span className="w-6 h-6 rounded-full bg-critical/10 text-critical grid place-items-center text-xs font-semibold shrink-0">{i + 1}</span>
                <div><div className="text-sm">{x.text}</div><div className="text-[11px] text-ink-muted">{x.indicator_label}</div></div>
              </li>))}
              {d.mitigating && <li className="flex gap-3 items-start"><Icon name="check" size={16} className="text-good mt-0.5" /><div className="text-sm text-ink-2">{d.mitigating.text}</div></li>}
            </ul>) : <p className="text-sm text-ink-muted">{d.note ?? "No single behaviour stands out; the score comes from a combination."}</p>)}
          {tab === "behaviour" && (
            <table className="w-full text-sm">
              <thead className="text-xs text-ink-muted"><tr><th className="text-left font-medium py-1">Before the date</th><th className="text-right font-medium">This account</th><th className="text-right font-medium">Typical at {short}</th></tr></thead>
              <tbody>{(d.behaviour ?? []).map((x: any) => (
                <tr key={x.feature} className="border-t border-line">
                  <td className="py-1.5 text-ink-2">{x.label}{x.cross_bank && <span className="ml-1 text-[10px] px-1 rounded bg-brand/10 text-brand">via PSI</span>}</td>
                  <td className="text-right font-medium tabular-nums">{x.value == null ? "—" : Number(x.value).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td>
                  <td className="text-right text-ink-muted tabular-nums">{x.typical == null ? "—" : Number(x.typical).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</td>
                </tr>))}</tbody>
            </table>)}
          {tab === "truth" && (
            <div className="text-sm space-y-2">
              <p className="text-xs text-ink-muted">Backtest only: mule flags from 90 days before to 120 days after 31 May 2025. An officer would not see this live.</p>
              <div className={`inline-block px-3 py-1.5 rounded-md ${d.outcome ? "bg-critical/10 text-critical" : "bg-good/10 text-good"}`}>{d.outcome ? "Flagged as a mule between Jul and Dec 2025" : "Not flagged within 6 months"}</div>
            </div>)}
        </div>
      </div>

      <div className="flex flex-col gap-3 min-h-0 overflow-y-auto lg:col-span-2 xl:col-span-1">
        <div className={`card p-3.5 ${rescued ? "border-critical/60" : ""}`}>
          <div className="label mb-2">Alone vs with the network</div>
          <div className="space-y-2.5">
            {L && <Compare label={`${short} alone`} v={L.score ?? 0} thr={L.threshold} muted />}
            {F && <Compare label="With FedShield" v={F.score ?? 0} thr={F.threshold} />}
            {FP && <Compare label="FedShield + PSI" v={FP.score ?? 0} thr={FP.threshold} muted />}
          </div>
          {rescued && <p className="text-[11px] text-ink-2 leading-snug mt-2">Missed alone, caught with the network: learned from other banks' confirmed cases. None of their data left them.</p>}
        </div>
        <div className="card p-3.5 space-y-2">
          <div className="label">Signals from other banks (PSI)</div>
          {psi.length ? psi.map((x: any) => <div key={x.feature} className="text-xs flex gap-2"><span className="w-2 h-2 rounded-full bg-critical mt-1 shrink-0" />{x.label}: <b>{Number(x.value).toLocaleString("en-IN")}</b></div>)
            : <div className="text-xs text-ink-muted">No cross-bank match for this account.</div>}
          <div className="text-[10px] text-ink-muted">Private set intersection on hashed IDs: only the count reaches your bank.</div>
        </div>
        <div className="card p-3.5 flex-1">
          <div className="label mb-2">Decide</div>
          {done && <div className="text-xs mb-2 px-2 py-1.5 rounded bg-good/10 text-good" style={{ animation: "fadein .3s ease both" }}>✓ {done}: logged to your audit trail</div>}
          <div className="grid grid-cols-2 gap-1.5">
            {Object.entries(actions).map(([k, v]) => (
              <button key={k} className={`btn text-left text-[11px] leading-tight px-2 ${k === "dismiss" ? "text-ink-2" : ""} ${k === "freeze" || k === "hold" ? "border-critical/40" : ""}`} onClick={() => act(k)}>{v}</button>))}
          </div>
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Case note (optional)"
            className="mt-2 w-full bg-page border border-line rounded-md px-2 py-1.5 text-xs outline-none focus:border-ink-muted" />
          <button className="btn-primary text-xs mt-2 w-full" onClick={() => setStr(true)}>Draft STR for FIU-IND</button>
          {history.length > 0 && <ul className="mt-2 text-[11px] text-ink-2 space-y-1 max-h-20 overflow-y-auto">
            {history.map((h: any) => <li key={h.ts}>{h.ts.slice(5, 16).replace("T", " ")} · {h.label}{h.note ? ` — ${h.note}` : ""}</li>)}</ul>}
        </div>
      </div>
    </>
  );
}

function Compare({ label, v, thr, muted }: { label: string; v: number; thr: number; muted?: boolean }) {
  const hit = v >= thr;
  return (
    <div>
      <div className="flex items-center text-xs mb-1"><span className={muted ? "text-ink-2" : "font-medium"}>{label}</span>
        <span className={`ml-auto tabular-nums ${hit ? "text-critical font-semibold" : "text-ink-muted"}`}>{(v * 100).toFixed(1)}% {hit ? "· alert" : "· clear"}</span></div>
      <ScoreBar v={v} thr={thr} />
    </div>
  );
}

/** STR draft for FIU-IND (FINnet), auto-filled from the FIH26 alert; the officer edits and verifies before filing. */
function StrDraft({ d, history, onClose }: { d: any; history: any[]; onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  const today = new Date().toISOString().slice(0, 10);
  const F = d.scores.F, L = d.scores.L;
  const b = (k: string) => (d.behaviour ?? []).find((x: any) => x.feature === k)?.value;
  const psi = (d.behaviour ?? []).filter((x: any) => x.cross_bank && (x.value ?? 0) > 0);
  const nl = String.fromCharCode(10);
  const text = [
    "SUSPICIOUS TRANSACTION REPORT: DRAFT (for FIU-IND FINnet submission; review before filing)",
    "",
    `Reporting entity : ${bn(d.bank)}`,
    `Date of draft    : ${today}`,
    `Account          : ${d.account_id}`,
    `Assessment date  : ${d.as_of} (behaviour in the 180 days before this date)`,
    `Credits, 180 days: ${b("sum_cr_180") != null ? inr(b("sum_cr_180")) : "n/a"}   Debits, 180 days: ${b("sum_dr_180") != null ? inr(b("sum_dr_180")) : "n/a"}`,
    `Risk score       : ${((F?.score ?? 0) * 100).toFixed(1)}% (FedShield federated model; alert line ${((F?.threshold ?? 0) * 100).toFixed(0)}%; riskier than ${pct(F?.percentile, 1)} of the bank's accounts)`,
    L ? `Bank's own model : ${((L.score ?? 0) * 100).toFixed(1)}% (alert line ${(L.threshold * 100).toFixed(0)}%)` : null,
    "Suspected typology: money-mule account (receipt and onward transfer of proceeds of fraud)",
    "",
    "GROUNDS OF SUSPICION",
    ...(d.reasons.length ? d.reasons.map((r: any, i: number) => `${i + 1}. ${r.text}`) : ["1. Combination of behaviours scored high by the model; no single dominant factor."]),
    ...psi.map((x: any, i: number) => `${d.reasons.length + i + 1}. ${x.label}: ${Number(x.value).toLocaleString("en-IN")} (private set intersection on hashed identifiers with other member banks; no other bank's customer data was disclosed).`),
    "",
    "ACTION TAKEN",
    ...(history.length ? history.map((h: any) => `- ${h.ts.slice(0, 10)}: ${h.label}${h.note ? ` (${h.note})` : ""}`) : ["- None recorded yet."]),
    "",
    "Prepared by the fraud-risk unit with FedShield decision support (FIH26 network). The officer must verify every ground above before filing.",
  ].filter((l) => l !== null).join(nl);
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
