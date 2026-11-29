import NetworkHero from "../components/NetworkHero";
import { useEffect, useState } from "react";
import { BANKS, BANK_COLOR, get, post, setSession } from "../api";
import { BankMark } from "../components/motion";
import { Icon, Logo } from "../components/icons";

type Persona = { user: string; role: string; bank: string | null; name: string; scope: { can: string[]; cannot: string[] } };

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
  useEffect(() => { get<Persona[]>("/personas").then(setPs).catch((e) => setErr(String(e.message))); }, []);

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
          <div className="-ml-4 mb-4" style={{ animation: "fadein .8s ease both" }}><NetworkHero dark height={200} /></div>
          <h1 className="text-3xl font-semibold leading-tight tracking-tight">Banks learn together.<br />Customer data stays home.</h1>
          <p className="text-white/70 mt-4 leading-relaxed">Federated mule-account intelligence for India's banking network, designed to sit beside each bank's existing fraud and AML stack.</p>
          <ul className="mt-8 space-y-3 text-sm">
            {[
              ["0 customer records shared", "only masked model updates leave a bank"],
              ["Matches pooled accuracy", "0.779 vs 0.778 AUC-PR, without pooling any data"],
              ["Small banks gain the most", "a bank with 25 confirmed mules: 0.42 → 0.80 AUC-PR"],
            ].map(([a, b]) => (
              <li key={a} className="flex gap-3"><span className="mt-0.5 w-5 h-5 rounded-full bg-white/10 grid place-items-center"><Icon name="check" size={12} /></span>
                <span><span className="font-medium">{a}</span><span className="text-white/60"> — {b}</span></span></li>
            ))}
          </ul>
        </div>
        <div className="relative text-xs text-white/50">Demo on the NFPC Phase-2 dataset (CC BY-NC-SA 4.0) · 96,091 accounts · 3 fictional member banks</div>
      </aside>

      {/* Sign-in panel */}
      <main className="flex flex-col p-6 md:px-10 md:py-7 bg-page min-h-0 overflow-y-auto">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 lg:invisible"><Logo /><span className="font-semibold">FedShield</span></div>
          <button className="btn text-xs px-2" onClick={toggleTheme} aria-label="Toggle theme"><Icon name={theme === "light" ? "moon" : "sun"} /></button>
        </div>
        <div className="flex-1 flex flex-col justify-center max-w-2xl w-full mx-auto py-3">
          <h2 className="text-2xl font-semibold tracking-tight">Choose a role</h2>
          <p className="text-ink-2 text-sm mt-1">Each role sees a different, server-enforced slice of the system.</p>
          <details className="mt-3 text-xs text-ink-2">
            <summary className="cursor-pointer text-ink-muted hover:text-ink">Why three member banks?</summary>
            <p className="mt-1.5 leading-relaxed">Three is the smallest network where secure aggregation protects each bank: with two, either bank could subtract its own update from the sum and recover the other's. Each bank login shows that only its own accounts are visible. The banks are fictional; their data is the public NFPC Phase-2 dataset, split by state.</p>
          </details>
          {err && !ps.length && <div className="card p-3 mt-4 text-sm text-critical">API unreachable: {err}</div>}

          <div className="mt-4 space-y-4">
            {GROUPS.map((g) => {
              const items = ps.filter((p) => p.role === g.role);
              if (!items.length) return null;
              return (
                <div key={g.role}>
                  <div className="flex items-center gap-2 mb-2">
                    <Icon name={g.icon} className="text-ink-muted" />
                    <span className="text-sm font-medium">{g.title}</span>
                    <span className="text-xs text-ink-muted">· {g.d}</span>
                  </div>
                  <div className={`grid gap-2 ${g.role === "bank" ? "sm:grid-cols-3" : "sm:grid-cols-1"}`}>
                    {items.map((p) => {
                      const on = sel?.user === p.user;
                      const b = p.bank ? BANKS[p.bank] : null;
                      return (
                        <button key={p.user} onClick={() => setSel(p)} aria-pressed={on}
                          className={`card text-left px-4 py-3 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md hover:border-axis ${on ? "ring-2 ring-brand border-brand" : ""}`}>
                          {b ? (
                            <>
                              <div className="flex items-center gap-2.5">
                                <BankMark mono={b.mono} color={accent(p)} />
                                <div className="min-w-0">
                                  <div className="font-semibold text-sm leading-tight">{b.name}</div>
                                  <div className="text-[11px] text-ink-muted">{b.kind}</div>
                                </div>
                              </div>
                              <div className="text-[11px] text-ink-2 mt-2">{b.city} · {b.tier}</div>
                              <div className="text-[11px] text-ink-muted mt-0.5">Fraud risk officer · <span className="font-mono">{p.user}</span></div>
                            </>
                          ) : (
                            <div className="flex items-center gap-2.5">
                              <span className="w-2.5 h-2.5 rounded-full" style={{ background: accent(p) }} />
                              <span className="font-medium text-sm">{p.name}</span>
                              <span className="text-[11px] text-ink-muted font-mono ml-auto">{p.user}</span>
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
          <div className={`card mt-4 px-4 py-3 h-[132px] flex flex-col transition-colors ${sel ? "border-brand/40" : ""}`}>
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
                  <span className="text-[11px] text-ink-muted flex-1 truncate">One-click demo sign-in · scope enforced by the server on every request</span>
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
