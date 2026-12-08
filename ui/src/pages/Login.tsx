import NetworkHero, { FIH_HERO } from "../components/NetworkHero";
import { useEffect, useState } from "react";
import { BANKS, BANK_COLOR, get, post, setSession } from "../api";
import { BankMark } from "../components/motion";
import { Icon, Logo } from "../components/icons";
import { ConsortiumMark, PartnerStrip, RbiLogo } from "../components/Brand";

type Persona = { user: string; role: string; bank: string | null; name: string; dataset?: string; scope: { can: string[]; cannot: string[] } };

const accent = (p: Persona) => (p.role === "bank" ? BANK_COLOR[p.bank!] : p.role === "admin" ? "var(--c-ink)" : "#d55181");
const GROUPS = [
  { role: "bank", title: "Member banks", icon: "bank", d: "Fraud officers see only their own bank's accounts" },
  { role: "admin", title: "Network operator", icon: "network", d: "Runs federated training; sees no customer rows" },
  { role: "rbi", title: "Regulator", icon: "building", d: "Pseudonymised cross-bank view and audit trail" },
];

export default function Login({ theme, toggleTheme }: { theme: string; toggleTheme: () => void }) {
  const [ps, setPs] = useState<Persona[]>([]);
  const [sel, setSel] = useState<Persona | null>(null);
  const pw = "fedshield";   // demo credential; scope is enforced server-side per role
  const [err, setErr] = useState<string>();
  const [busy, setBusy] = useState(false);
  // which member network the bank logins belong to: the NFPC demo (3 banks) or the FIH26 network (5 banks)
  const [pick, setNet] = useState<"nfpc" | "fih26">(() => (localStorage.getItem("fedshield.network") as any) || "fih26");
  // the FIH26 tab exists only when the server has the FIH26 data (a fresh clone has just the NFPC bundle)
  const hasFih = ps.some((p) => p.dataset === "fih26");
  const net = ps.length && !hasFih ? "nfpc" : pick;
  useEffect(() => { try { localStorage.setItem("fedshield.network", pick); } catch { /* private mode */ } }, [pick]);
  useEffect(() => { get<Persona[]>("/personas").then(setPs).catch((e) => setErr(String(e.message))); }, []);

  useEffect(() => {
    const vis = ps.filter((p) => (p.dataset ?? "nfpc") === net);
    const h = (e: KeyboardEvent) => {
      if (/INPUT|TEXTAREA|SELECT/.test((e.target as HTMLElement)?.tagName)) return;
      const i = sel ? vis.findIndex((p) => p.user === sel.user) : -1;
      if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); setSel(vis[Math.min(vis.length - 1, i + 1)] ?? null); }
      if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); setSel(vis[Math.max(0, i - 1)] ?? null); }
      if (e.key === "Enter" && sel && !busy) { e.preventDefault(); go(sel); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  });
  async function go(p: Persona) {
    setErr(undefined); setBusy(true);
    try { setSession(await post("/login", { username: p.user, password: pw })); }
    catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="h-screen overflow-hidden grid lg:grid-cols-[1fr_1.15fr]">
      {/* Brand panel */}
      <aside className="hidden lg:flex flex-col justify-between p-10 bg-[#0f1f4b] text-white relative overflow-hidden">
        <div className="absolute inset-0 opacity-[0.07]" aria-hidden
          style={{ backgroundImage: "radial-gradient(#fff 1px, transparent 1px)", backgroundSize: "22px 22px" }} />
        <div className="relative flex items-center gap-2.5">
          <svg width="28" height="28" viewBox="0 0 24 24" aria-hidden><path d="M12 2l8 3v6c0 5-3.4 9.4-8 11-4.6-1.6-8-6-8-11V5l8-3z" fill="#fff" /><path d="M8.5 12l2.5 2.5 4.5-5" stroke="#0f1f4b" strokeWidth="2" fill="none" strokeLinecap="round" /></svg>
          <span className="text-lg font-semibold tracking-tight">FedShield</span>
        </div>
        <div className="relative max-w-md">
          <div key={net} className="-ml-4 mb-4" style={{ animation: "fadein .8s ease both" }}>{net === "fih26" ? <NetworkHero dark height={200} banks={FIH_HERO} rounds={300} /> : <NetworkHero dark height={200} />}</div>
          <h1 className="text-3xl font-semibold leading-tight tracking-tight">Banks learn together.<br />Customer data stays home.</h1>
          <p key={`p-${net}`} className="text-white/70 mt-4 leading-relaxed" style={{ animation: "fadein .5s ease both" }}>{net === "fih26"
            ? "Five member banks (public-sector, private, small finance, urban co-op, payments) score every account for mule risk 6 months ahead, training one shared model without pooling a single row."
            : "Federated mule-account intelligence for India's banking network, designed to sit beside each bank's existing fraud and AML stack."}</p>
          <ul className="mt-8 space-y-3 text-sm">
            {(net === "fih26" ? [
              ["0 customer records shared", "only masked model updates leave a bank"],
              ["Ahead of working alone at all 5 banks", "closes 70% of the gap to pooling; clear (95% CI > 0) at Meridian and Swift"],
              ["Ranks mules well", "all banks: ROC-AUC 0.862 vs 0.830 alone; the top 1% holds 41% of mules, same as pooling"],
              ["Small banks gain the most", "Unnati 0.057 → 0.079 PR-AUC (+38%), new customers 0.140 → 0.212"],
            ] : [
              ["0 customer records shared", "only masked model updates leave a bank"],
              ["Matches pooled accuracy", "0.779 vs 0.778 AUC-PR, without pooling any data"],
              ["Small banks gain the most", "a bank with 25 confirmed mules: 0.42 → 0.80 AUC-PR"],
            ]).map(([a, b]) => (
              <li key={a} className="flex gap-3"><span className="mt-0.5 w-5 h-5 rounded-full bg-white/10 grid place-items-center"><Icon name="check" size={12} /></span>
                <span><span className="font-medium">{a}</span><span className="text-white/60"> — {b}</span></span></li>
            ))}
          </ul>
        </div>
        <div className="relative space-y-4">
          <PartnerStrip dark net={net} />
          <div className="text-xs text-white/50">{net === "fih26"
            ? "FIH26 network (RBIH FinTech Hackathon 2026, synthetic data) · 5 fictional member banks · ~1.1M accounts"
            : "Demo on the NFPC Phase-2 dataset (CC BY-NC-SA 4.0) · 96,091 accounts · 3 fictional member banks"}</div>
        </div>
      </aside>

      {/* Sign-in panel */}
      <main className="flex flex-col p-5 md:px-10 md:py-5 bg-page min-h-0 overflow-y-auto lg:overflow-hidden">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 lg:invisible"><Logo /><span className="font-semibold">FedShield</span></div>
          <div className="hidden md:block ml-auto mr-3"><PartnerStrip net={net} compact /></div>
          <button className="btn text-xs px-2" onClick={toggleTheme} aria-label="Toggle theme"><Icon name={theme === "light" ? "moon" : "sun"} /></button>
        </div>
        <div className="flex-1 min-h-0 flex flex-col justify-center max-w-2xl w-full mx-auto py-1">
          <h2 className="text-2xl font-semibold tracking-tight">Choose a role</h2>
          <p className="text-ink-2 text-sm mt-1">Each role sees a different, server-enforced slice of the system.</p>
          <details className="mt-3 text-xs text-ink-2">
            <summary className="cursor-pointer text-ink-muted hover:text-ink">{net === "fih26" ? "What is the FIH26 network?" : "Why three member banks?"}</summary>
            {net === "fih26" ? <p className="mt-1.5 leading-relaxed">Five fictional banks from the RBIH FinTech Hackathon 2026 synthetic dataset: a public-sector bank, a private bank, a small finance bank, an urban co-op and a payments bank. Each bank login sees only its own accounts; the operator sees training aggregates; RBI sees pseudonymised cross-bank rings.</p> :
            <p className="mt-1.5 leading-relaxed">Three is the smallest network where secure aggregation protects each bank: with two, either bank could subtract its own update from the sum and recover the other's. Each bank login shows that only its own accounts are visible. The banks are fictional; their data is the public NFPC Phase-2 dataset, split by state.</p>}
          </details>
          {err && !ps.length && <div className="card p-3 mt-4 text-sm text-critical">API unreachable: {err}</div>}

          {hasFih && <div className="mt-3 inline-flex rounded-lg border border-line p-0.5 bg-surface text-sm self-start" role="tablist" aria-label="Member network">
            {([["fih26", "FIH26 network · 5 banks"], ["nfpc", "NFPC demo · 3 banks"]] as const).map(([k, l]) => (
              <button key={k} role="tab" aria-selected={net === k} onClick={() => { setNet(k); setSel(null); }}
                className={`px-3 py-1 rounded-md transition-colors ${net === k ? "bg-brand text-white" : "text-ink-2 hover:text-ink"}`}>{l}</button>
            ))}
          </div>}

          <div className="mt-3 grid sm:grid-cols-2 gap-x-3 gap-y-2.5">
            {GROUPS.map((g) => {
              const items = ps.filter((p) => p.role === g.role && (p.dataset ?? "nfpc") === net);
              if (!items.length) return null;
              return (
                <div key={g.role} className={g.role === "bank" ? "sm:col-span-2" : "min-w-0"}>
                  <div className="flex items-center gap-2 mb-1.5 min-w-0">
                    <Icon name={g.icon} className="text-ink-muted" />
                    <span className="text-sm font-medium">{g.title}</span>
                    <span className="text-xs text-ink-muted truncate">· {g.role === "bank" ? g.d : g.d.split(";")[0]}</span>
                  </div>
                  <div className={`grid gap-2 ${g.role === "bank" ? (net === "fih26" ? "sm:grid-cols-2 md:grid-cols-3" : "sm:grid-cols-3") : "sm:grid-cols-1"}`}>
                    {items.map((p) => {
                      const on = sel?.user === p.user;
                      const b = p.bank ? BANKS[p.bank] : null;
                      return (
                        <button key={p.user} onClick={() => setSel(p)} aria-pressed={on}
                          className={`card relative text-left px-3.5 py-2 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md hover:border-axis ${on ? "ring-2 ring-brand border-brand bg-brand/10 shadow-md -translate-y-0.5" : ""}`}>
                          {on && <span className="absolute top-1.5 right-1.5 w-5 h-5 rounded-full bg-brand text-white grid place-items-center" style={{ animation: "fadein .2s ease both" }}><Icon name="check" size={12} /></span>}
                          {b ? (
                            <>
                              <div className="flex items-center gap-2.5">
                                <BankMark mono={b.mono} color={accent(p)} />
                                <div className="min-w-0">
                                  <div className="font-semibold text-sm leading-tight">{b.name}</div>
                                  <div className="text-[11px] text-ink-muted">{b.kind}</div>
                                </div>
                              </div>
                              <div className="text-[11px] text-ink-muted mt-1.5 truncate">Fraud risk officer · <span className="font-mono">{p.user}</span></div>
                            </>
                          ) : (
                            <div className="flex items-center gap-2.5">
                              {p.role === "admin" ? <ConsortiumMark size={30} n={net === "fih26" ? 5 : 3} /> : p.role === "rbi" ? <RbiLogo height={26} /> : <span className="w-2.5 h-2.5 rounded-full" style={{ background: accent(p) }} />}
                              <span className="font-medium text-sm truncate">{p.name.split(" · ")[0]}</span>
                            </div>
                          )}
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>

          {/* fixed-height action bar: choosing a role swaps its content, so the page never grows */}
          <div className={`card sticky bottom-0 z-10 mt-3 px-4 py-2.5 h-[122px] shrink-0 flex flex-col transition-colors shadow-lg ${sel ? "border-brand ring-1 ring-brand/40" : ""}`}>
            {sel ? (
              <div key={sel.user} className="flex flex-col h-full" style={{ animation: "fadein .25s ease both" }}>
                <div className="grid grid-cols-2 gap-4 flex-1 min-h-0 overflow-hidden">
                  <ul className="text-[12px] text-ink-2 space-y-0.5">
                    <li className="label mb-0.5">Can see</li>
                    {sel.scope.can.slice(0, 2).map((c) => <li key={c} className="flex gap-1.5 truncate"><Icon name="check" size={13} className="text-good mt-0.5 shrink-0" /><span className="truncate">{c}</span></li>)}
                  </ul>
                  <ul className="text-[12px] text-ink-2 space-y-0.5">
                    <li className="label mb-0.5">Cannot see</li>
                    {sel.scope.cannot.slice(0, 2).map((c) => <li key={c} className="flex gap-1.5 truncate"><Icon name="lock" size={13} className="text-ink-muted mt-0.5 shrink-0" /><span className="truncate">{c}</span></li>)}
                  </ul>
                </div>
                <div className="flex items-center gap-3 pt-2 border-t border-line">
                  <span className="text-[11px] text-ink-muted flex-1 truncate">Enter to sign in · arrows to switch role · scope enforced by the server</span>
                  {err && <span className="text-xs text-critical">{err}</span>}
                  <button className="btn-primary px-4 py-1.5 inline-flex items-center gap-1.5 shrink-0" disabled={busy} onClick={() => go(sel)}>
                    Sign in as {sel.bank ? BANKS[sel.bank]?.short ?? sel.name : sel.name.split(" · ")[0]} <Icon name="arrow" size={14} />
                  </button>
                </div>
              </div>
            ) : (
              <div className="h-full grid place-items-center text-sm text-ink-muted">Pick a role above to see what it can and cannot see, then sign in.</div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
