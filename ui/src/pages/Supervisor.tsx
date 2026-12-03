import { useEffect, useMemo, useState } from "react";
import { BANK_COLOR, bn, get, post } from "../api";

type Member = { id: string; bank: string; score: number; status: string; sources: string[] };
type Cluster = { cluster: string; size: number; banks: string[]; links: { a: string; b: string; via: string }[]; shared_counterparties?: number; confirmed?: number; max_score?: number; members: Member[] };
type Adv = { cluster: string; action: string; note: string; per_bank: Record<string, number>; size: number; ts: string };

const ACTIONS: Record<string, { l: string; d: string }> = {
  review: { l: "Review and freeze if confirmed", d: "Banks review every listed account within 24 hours" },
  monitor: { l: "Enhanced monitoring", d: "Banks watch these accounts closely for 30 days" },
  info: { l: "For information", d: "Banks are told; no action required" },
};

/** Ring diagram: members grouped by bank around a circle, links drawn through shared counterparties. */
function Ring({ c, hover, setHover }: { c: Cluster; hover: string | null; setHover: (s: string | null) => void }) {
  const W = 520, H = 420, cx = W / 2, cy = H / 2 + 6, R = 165;
  const mem = c.members.slice(0, 60);
  const order = [...mem].sort((a, b) => a.bank.localeCompare(b.bank));
  const pos = new Map(order.map((m, i) => { const a = (i / order.length) * 2 * Math.PI - Math.PI / 2; return [m.id, [cx + R * Math.cos(a), cy + R * Math.sin(a)]] as const; }));
  const banks = [...new Set(order.map((m) => m.bank))];
  const links = c.links.filter((l) => pos.has(l.a) && pos.has(l.b));
  const lit = (id: string) => !hover || hover === id || links.some((l) => (l.a === hover && l.b === id) || (l.b === hover && l.a === id));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-full" role="img" aria-label="Mule ring across banks">
      {banks.map((b) => {
        const idx = order.map((m, i) => (m.bank === b ? i : -1)).filter((i) => i >= 0);
        const a0 = (idx[0] / order.length) * 2 * Math.PI - Math.PI / 2, a1 = ((idx[idx.length - 1] + 1) / order.length) * 2 * Math.PI - Math.PI / 2;
        const r = R + 26, large = a1 - a0 > Math.PI ? 1 : 0, am = (a0 + a1) / 2;
        return <g key={b}>
          <path d={`M${cx + r * Math.cos(a0)},${cy + r * Math.sin(a0)} A${r},${r} 0 ${large} 1 ${cx + r * Math.cos(a1)},${cy + r * Math.sin(a1)}`} fill="none" stroke={BANK_COLOR[b]} strokeWidth={5} strokeLinecap="round" opacity={0.85} />
          <text x={cx + (r + 18) * Math.cos(am)} y={cy + (r + 18) * Math.sin(am)} textAnchor="middle" fontSize={12} fontWeight={600} fill={BANK_COLOR[b]}>{bn(b, true)}</text>
        </g>;
      })}
      {links.map((l, i) => {
        const [x1, y1] = pos.get(l.a)!, [x2, y2] = pos.get(l.b)!;
        const on = !hover || l.a === hover || l.b === hover;
        const cross = c.members.find((m) => m.id === l.a)?.bank !== c.members.find((m) => m.id === l.b)?.bank;
        return <path key={i} d={`M${x1},${y1} Q${cx},${cy} ${x2},${y2}`} fill="none" stroke={cross ? "#d03b3b" : "var(--c-axis)"} strokeWidth={on ? 1.6 : 0.6} opacity={on ? 0.75 : 0.15} />;
      })}
      {order.map((m) => {
        const [x, y] = pos.get(m.id)!;
        return <g key={m.id} transform={`translate(${x},${y})`} onMouseEnter={() => setHover(m.id)} onMouseLeave={() => setHover(null)} style={{ cursor: "pointer" }} opacity={lit(m.id) ? 1 : 0.25}>
          <circle r={m.status === "confirmed" ? 7 : 5.5} fill={m.status === "confirmed" ? BANK_COLOR[m.bank] : "var(--c-surface)"} stroke={BANK_COLOR[m.bank]} strokeWidth={2.2} />
        </g>;
      })}
      <text x={cx} y={cy - 6} textAnchor="middle" fontSize={26} fontWeight={700} fill="var(--c-ink)">{c.size}</text>
      <text x={cx} y={cy + 14} textAnchor="middle" fontSize={11} fill="var(--c-muted)">linked accounts{c.members.length > 60 ? " (60 shown)" : ""}</text>
    </svg>
  );
}

export default function Supervisor() {
  const [d, setD] = useState<any>(null);
  const [advs, setAdvs] = useState<Adv[]>([]);
  const [sel, setSel] = useState(0);
  const [hover, setHover] = useState<string | null>(null);
  const [only, setOnly] = useState<"all" | "open">("all");
  const [action, setAction] = useState("review");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string>();
  useEffect(() => { get("/rbi/overview").then(setD).catch((e) => setErr(e.message)); get<Adv[]>("/advisories").then(setAdvs).catch(() => {}); }, []);
  const cl: Cluster[] = d?.clusters ?? [];
  const issued = useMemo(() => new Set(advs.map((a) => a.cluster)), [advs]);
  const list = cl.map((c, i) => ({ c, i })).filter(({ c }) => only === "all" || !issued.has(c.cluster));
  if (err) return <div className="card p-6 text-critical">⚠ {err}</div>;
  if (!d) return <div className="card p-10 text-center text-ink-muted">Building the cross-bank view…</div>;
  const c = cl[sel];
  const counts = (x: Cluster) => x.members.reduce<Record<string, number>>((a, m) => ((a[m.bank] = (a[m.bank] ?? 0) + 1), a), {});
  const conf = (x: Cluster) => x.members.filter((m) => m.status === "confirmed").length;
  const cross = c.links.filter((l) => c.members.find((m) => m.id === l.a)?.bank !== c.members.find((m) => m.id === l.b)?.bank).length;
  const banks = Object.keys(d.per_bank);
  const hm = hover ? c.members.find((m) => m.id === hover) : null;

  async function issue() {
    setBusy(true);
    try { const r = await post<Adv>("/rbi/advisory", { cluster: c.cluster, action, note }); setAdvs((a) => [r, ...a]); setNote(""); }
    catch (e: any) { setErr(e.message); }
    setBusy(false);
  }

  const allConf = cl.reduce((a, x) => a + conf(x), 0);
  const allAcc = cl.reduce((a, x) => a + x.size, 0);
  return (
    <div className="h-full flex flex-col gap-3 min-h-0">
    {/* what this page is for: the decision, why only the supervisor can make it, and its impact */}
    <div className="grid grid-cols-1 md:grid-cols-4 gap-3 shrink-0">
      <div className="card p-3"><div className="label">What you see</div><div className="text-[12.5px] mt-1"><b>{cl.length} rings</b>, {allAcc.toLocaleString("en-IN")} accounts, each spanning 2+ banks. Linked by rare shared counterparties, computed on hashed ids.</div></div>
      <div className="card p-3"><div className="label">Why only you can see it</div><div className="text-[12.5px] mt-1">Each bank sees just its own slice of a ring. Only the network view joins the slices, without revealing any bank's customers to another bank.</div></div>
      <div className="card p-3"><div className="label">Your decision</div><div className="text-[12.5px] mt-1">Pick a ring and choose the response: <b>review and freeze</b>, <b>monitor</b> or <b>inform</b>. Prioritise rings with confirmed mules and high risk.</div></div>
      <div className="card p-3"><div className="label">Impact</div><div className="text-[12.5px] mt-1">{allConf} ring members are already confirmed mules; the rest are the <b>next hops</b> still moving money. One advisory reaches every bank in the ring at once, instead of each bank finding its piece months later.</div></div>
    </div>
    <div className="flex-1 grid grid-cols-1 xl:grid-cols-[300px_1fr_330px] gap-3 min-h-0">
      {/* rings */}
      <section className="card p-3 flex flex-col min-h-0">
        <div className="font-semibold text-sm">Cross-bank mule rings</div>
        <div className="text-[11px] text-ink-muted">Accounts at different banks linked by rare shared counterparties. No single bank can see these.</div>
        <div className="flex gap-1 mt-2 text-xs">{(["all", "open"] as const).map((k) => <button key={k} onClick={() => setOnly(k)} className={`px-2 py-0.5 rounded-full border ${only === k ? "bg-brand text-white border-brand" : "border-line"}`}>{k === "all" ? `All ${cl.length}` : `No advisory yet (${cl.length - issued.size})`}</button>)}</div>
        <div className="flex-1 min-h-0 overflow-y-auto mt-2 -mx-1 px-1 space-y-1">
          {list.map(({ c: x, i }) => {
            const n = counts(x);
            return (
              <button key={x.cluster} onClick={() => setSel(i)} className={`w-full text-left rounded-lg border px-2.5 py-2 ${i === sel ? "border-brand bg-brand/5" : "border-line hover:bg-raised"}`}>
                <div className="flex items-center text-xs"><span className="font-semibold">Ring {i + 1}</span><span className="ml-2 text-ink-muted">{x.size} accounts</span>
                  {issued.has(x.cluster) && <span className="ml-auto text-[10px] text-good">✓ advisory sent</span>}</div>
                <div className="flex h-1.5 rounded-full overflow-hidden mt-1.5">{Object.entries(n).map(([b, v]) => <div key={b} style={{ width: `${(v / x.members.length) * 100}%`, background: BANK_COLOR[b] }} />)}</div>
                <div className="text-[10.5px] text-ink-muted mt-1">{conf(x)} confirmed · {x.members.length - conf(x)} flagged only · top risk {Math.round((x.max_score ?? Math.max(...x.members.map((m) => m.score))) * 100)}%</div>
              </button>);
          })}
        </div>
      </section>

      {/* selected ring */}
      <section className="card p-4 flex flex-col min-h-0">
        <div className="flex items-baseline gap-3 flex-wrap">
          <div className="font-semibold">Ring {sel + 1}</div>
          <div className="text-xs text-ink-muted">{c.banks.length} banks · {c.links.length} links, <b className="text-critical">{cross}</b> of them across banks · ids hashed</div>
        </div>
        <div className="flex-1 min-h-0 mt-1"><Ring c={c} hover={hover} setHover={setHover} /></div>
        <div className="flex flex-wrap items-center gap-4 text-[11px] text-ink-2">
          <span className="inline-flex items-center gap-1"><svg width="12" height="12"><circle cx="6" cy="6" r="5" fill="#888" /></svg>confirmed mule</span>
          <span className="inline-flex items-center gap-1"><svg width="12" height="12"><circle cx="6" cy="6" r="4.5" fill="none" stroke="#888" strokeWidth="2" /></svg>flagged by the model</span>
          <span className="inline-flex items-center gap-1"><span className="w-4 h-0.5 bg-critical" />link across banks</span>
          <span className="ml-auto">{hm ? <>{hm.id} · {bn(hm.bank, true)} · risk {Math.round(hm.score * 100)}% · {hm.status}{hm.sources.length ? ` · ${hm.sources.join(", ")}` : ""}</> : "Hover an account to see its links"}</span>
        </div>
      </section>

      {/* act */}
      <section className="flex flex-col gap-3 min-h-0">
        <div className="card p-4">
          <div className="font-semibold text-sm">Issue an advisory for Ring {sel + 1}</div>
          <div className="text-[11px] text-ink-muted">Each bank is told only how many of <i>its own</i> accounts are in the ring.</div>
          <div className="mt-2 space-y-1">
            {Object.entries(ACTIONS).map(([k, a]) => (
              <label key={k} className={`flex gap-2 rounded-md border px-2 py-1.5 cursor-pointer text-xs ${action === k ? "border-brand bg-brand/5" : "border-line"}`}>
                <input type="radio" checked={action === k} onChange={() => setAction(k)} className="mt-0.5" /><span><b>{a.l}</b><br /><span className="text-ink-muted">{a.d}</span></span></label>))}
          </div>
          <div className="grid grid-cols-3 gap-1.5 mt-2 text-center text-[11px]">
            {Object.entries(counts(c)).map(([b, v]) => <div key={b} className="rounded-md bg-raised py-1.5"><div className="font-semibold" style={{ color: BANK_COLOR[b] }}>{bn(b, true)}</div>{v} account{v > 1 ? "s" : ""}</div>)}
          </div>
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note to banks (optional)" className="w-full mt-2 rounded-md border border-line bg-surface px-2 py-1.5 text-xs" />
          <button className="btn-primary w-full mt-2 text-xs" disabled={busy || issued.has(c.cluster)} onClick={issue}>{issued.has(c.cluster) ? "Advisory already issued" : busy ? "Sending…" : "Issue advisory"}</button>
        </div>
        <div className="card p-4 flex-1 min-h-0 flex flex-col">
          <div className="font-semibold text-sm">Bank response</div>
          <div className="text-[11px] text-ink-muted mb-2">Open alerts on held-out accounts per bank, and advisories issued</div>
          {banks.map((b) => (
            <div key={b} className="flex items-center gap-2 text-xs py-1 border-b border-line last:border-0">
              <span className="w-2 h-2 rounded-full" style={{ background: BANK_COLOR[b] }} /><span>{bn(b, true)}</span>
              <span className="ml-auto tabular-nums">{d.per_bank[b].alerts} alerts</span>
              <span className="w-20 text-right tabular-nums text-ink-muted">{advs.filter((a) => a.per_bank[b]).length} advisories</span></div>))}
          <div className="label mt-3 mb-1">Advisory log</div>
          <div className="flex-1 min-h-0 overflow-y-auto space-y-1">
            {advs.map((a) => <div key={a.ts} className="text-[11px] rounded-md bg-raised px-2 py-1"><b>Ring {cl.findIndex((x) => x.cluster === a.cluster) + 1}</b> · {ACTIONS[a.action]?.l ?? a.action} · {new Date(a.ts).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })}{a.note && <div className="text-ink-muted truncate">{a.note}</div>}</div>)}
            {!advs.length && <div className="text-[11px] text-ink-muted">None yet.</div>}
          </div>
        </div>
      </section>
    </div>
    </div>
  );
}
