import { useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { ROLE_ACCENT, Session, bn, get, session, setSession } from "./api";
import { Icon, Logo } from "./components/icons";
import Console from "./pages/Console";
import Federation from "./pages/Federation";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Pipeline from "./pages/Pipeline";
import Results from "./pages/Results";
import Stream from "./pages/Stream";
import Supervisor from "./pages/Supervisor";
import Theatre from "./pages/Theatre";
import Simulator from "./pages/Simulator";
import Trust from "./pages/Trust";
import Datasets from "./pages/Datasets";
import Lab from "./pages/Lab";
import Intel from "./pages/Intel";
import FeatureStore from "./pages/FeatureStore";
import Processing from "./pages/Processing";
import Impact from "./pages/Impact";
import Onboarding from "./pages/Onboarding";
import Roi from "./pages/Roi";
import FraudMap from "./pages/FraudMap";
import { Fit } from "./components/layout";

type Item = { to: string; label: string; icon: string; el: JSX.Element; hint: string; full?: boolean };
type Group = { title: string; items: Item[] };

// Information architecture: Overview (why) → Operate (the role's daily work) → Understand (how + proof)
const OVERVIEW: Item = { to: "/", label: "Overview", icon: "home", el: <Overview />, hint: "What FedShield does and the headline results", full: true };
const UNDERSTAND: Item[] = [
  { to: "/fraud-map", label: "Fraud map", icon: "network", el: <FraudMap />, hint: "Where mule accounts operate across India, pinned from NFPC transaction GPS", full: true },
  { to: "/scam-simulator", label: "Scam simulator", icon: "spark", el: <Simulator />, hint: "Follow a real scam across three banks: alone vs FedShield", full: true },
  { to: "/simulation-lab", label: "Simulation lab", icon: "flask", el: <Lab />, hint: "Replay attacks, scam waves and onboarding failures, step by step" },
  { to: "/how-it-works", label: "How it works", icon: "play", el: <Theatre />, hint: "Animated federated training, replayed from real runs", full: true },
  { to: "/impact", label: "Impact", icon: "chart", el: <Impact />, hint: "Few labels, days earlier, money stopped, cross-bank links, contribution credits", full: true },
  { to: "/onboarding", label: "Onboarding", icon: "check", el: <Onboarding />, hint: "A new bank joins: contract, quality gate, label check, shadow mode, go live", full: true },
  { to: "/roi", label: "ROI calculator", icon: "spark", el: <Roi />, hint: "What FedShield is worth to a bank of your size, from the measured results", full: true },
  { to: "/feature-store", label: "Feature store", icon: "layers", el: <FeatureStore />, hint: "Every feature: family, formula, per-bank statistics, and how it separates mules", full: true },
  { to: "/data-processing", label: "Data processing", icon: "cpu", el: <Processing />, hint: "Step by step: how each dataset was turned into one row per account", full: true },
  { to: "/data-sources", label: "Data sources", icon: "layers", el: <Datasets />, hint: "How NFPC, AMLworld and BAF plug into the same federation", full: true },
  { to: "/evidence", label: "Evidence", icon: "chart", el: <Results />, hint: "Every experiment, metric and limitation", full: true },
  { to: "/trust", label: "Deployment & trust", icon: "lock", el: <Trust />, hint: "Architecture, stress tests, threat model, governance, cost", full: true },
];
const OPERATE: Record<Session["role"], Item[]> = {
  bank: [
    { to: "/alerts", label: "Triage desk", icon: "inbox", el: <Console />, hint: "Work the queue: evidence, explanation and decision on one screen", full: true },
    { to: "/intelligence", label: "Intelligence sources", icon: "layers", el: <Intel />, hint: "Outside lists your bank plugs in: hashed, weighted by how often they are right", full: true },
    { to: "/stream", label: "Live transactions", icon: "pulse", el: <Stream />, hint: "Real-time scoring of incoming payments", full: true },
  ],
  admin: [
    { to: "/training", label: "Run federation", icon: "cpu", el: <Pipeline />, hint: "Launch a live federated training round", full: true },
    { to: "/network", label: "Network health", icon: "network", el: <Federation />, hint: "Member banks, gates, privacy budget", full: true },
    { to: "/intelligence", label: "Intelligence sources", icon: "layers", el: <Intel />, hint: "External feeds connected to the network and their learned trust", full: true },
  ],
  rbi: [
    { to: "/supervision", label: "Supervisory view", icon: "building", el: <Supervisor />, hint: "Cross-bank mule clusters and audit trail", full: true },
    { to: "/intelligence", label: "Intelligence sources", icon: "layers", el: <Intel />, hint: "External feeds and what each one contributes (counts only)", full: true },
  ],
};
const pick = (paths: string[]) => paths.map((p) => UNDERSTAND.find((i) => i.to === p)!).filter(Boolean);
const ROLE_NAME = { bank: "Bank fraud officer", admin: "Network operator", rbi: "RBI supervisor" };

// Presentation mode: a captioned auto-tour that doubles as the backup if a live demo fails
const TOUR = [
  { to: "/", ms: 11000, cap: "The problem: mule money crosses banks, but each bank only sees its own accounts." },
  { to: "/scam-simulator?autoplay", ms: 11000, cap: "A real scam, two outcomes: each bank alone vs the same banks with FedShield." },
  { to: "/simulation-lab", ms: 9000, cap: "Simulation lab: a member bank turns malicious, and the gates exclude it in the same round." },
  { to: "/how-it-works?autoplay", ms: 34000, cap: "How it works: banks train together and only masked summaries move. A small bank gets the network's model on day one." },
  { to: "/evidence", ms: 9000, cap: "Every number is reproducible, and the limitations are reported too." },
  { to: "/trust", ms: 10000, cap: "Deployment: who runs it, what it survives, what it does not protect, and what it costs." },
];

function useTheme() {
  const [t, setT] = useState<string>(() => { try { return localStorage.getItem("fedshield.theme") || "light"; } catch { return "light"; } });
  useEffect(() => {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("fedshield.theme", t); } catch { /* private mode */ }
  }, [t]);
  return [t, () => setT(t === "light" ? "dark" : "light")] as const;
}

export default function App() {
  const [s, setS] = useState<Session | null>(session());
  const [me, setMe] = useState<any>(null);
  const [probe, setProbe] = useState<string>();
  const [theme, toggle] = useTheme();
  const [tour, setTour] = useState<number | null>(null);
  const loc = useLocation();
  const nav = useNavigate();
  useEffect(() => {
    const h = () => setS(session());
    window.addEventListener("fedshield-session", h);
    return () => window.removeEventListener("fedshield-session", h);
  }, []);
  useEffect(() => {
    if (tour == null) return;
    if (tour >= TOUR.length) { setTour(null); return; }
    nav(TOUR[tour].to);
    const h = window.setTimeout(() => setTour(tour + 1), TOUR[tour].ms);
    return () => window.clearTimeout(h);
  }, [tour]);
  useEffect(() => { if (s) get("/me").then(setMe).catch(() => {}); else setMe(null); }, [s?.token]);
  if (!s) return <Login theme={theme} toggleTheme={toggle} />;

  const accent = ROLE_ACCENT(s);
  const groups: Group[] = [
    { title: "", items: [OVERVIEW] },
    { title: "Operate", items: OPERATE[s.role] },
    { title: "Prove it", items: pick(["/impact", "/fraud-map", "/scam-simulator", "/simulation-lab", "/evidence"]) },
    { title: "How it works", items: pick(["/how-it-works", "/feature-store", "/data-processing", "/data-sources"]) },
    { title: "Adopt", items: pick(["/onboarding", "/roi", "/trust"]) },
  ];
  const all = groups.flatMap((g) => g.items);
  const current = all.find((i) => i.to === loc.pathname) ?? OVERVIEW;

  async function runProbe() {
    const t = me?.probe_target;
    if (!t) return;
    try { await get(`/accounts/${t.account_id}`); setProbe(`Unexpected: ${bn(t.bank)} account was returned`); }
    catch (e: any) { setProbe(`${e.status} Forbidden — ${bn(s!.bank)} asked for ${t.account_id} (${bn(t.bank)}) and the server refused.`); }
    setTimeout(() => setProbe(undefined), 7000);
  }

  return (
    <div className="h-screen flex overflow-hidden">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r border-line bg-surface hidden md:flex flex-col h-screen">
        <div className="h-16 px-5 flex items-center gap-2.5 border-b border-line">
          <Logo size={26} />
          <div className="leading-tight">
            <div className="font-semibold tracking-tight">FedShield</div>
            <div className="text-[11px] text-ink-muted">Federated mule intelligence</div>
          </div>
        </div>
        <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-3">
          {groups.map((g) => (
            <div key={g.title || "top"}>
              {g.title && <div className="label px-3 mb-1.5">{g.title}</div>}
              <div className="space-y-0.5">
                {g.items.map((n) => (
                  <NavLink key={n.to} to={n.to} end title={n.hint} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
                    <Icon name={n.icon} />{n.label}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>
        <div className="p-3 border-t border-line">
          <div className="rounded-lg bg-raised p-3">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full" style={{ background: accent }} />
              <span className="text-sm font-medium truncate">{s.name}</span>
            </div>
            <div className="text-[11px] text-ink-muted mt-0.5">{ROLE_NAME[s.role]} · <span className="font-mono">{s.user}</span></div>
            <details className="mt-2 text-[11px] text-ink-2">
              <summary className="cursor-pointer text-ink-muted hover:text-ink">What this role can see</summary>
              <div className="mt-1.5 space-y-1 max-h-40 overflow-y-auto">
                {s.scope.can.map((x) => <div key={x}><span className="text-good">✓</span> {x}</div>)}
                {s.scope.cannot.map((x) => <div key={x}><span className="text-critical">✕</span> {x}</div>)}
                <div className="text-ink-muted">Enforced on the server.</div>
              </div>
            </details>
            <button className="btn text-xs w-full mt-2.5" onClick={() => setSession(null)}>Switch role</button>
          </div>
        </div>
      </aside>

      {/* Main column */}
      <div className="flex-1 min-w-0 flex flex-col h-screen">
        <header className="h-14 shrink-0 border-b border-line bg-surface/90 backdrop-blur z-20">
          <div className="h-full px-6 flex items-center gap-4">
            <div className="min-w-0">
              <h1 className="text-[15px] font-semibold truncate">{current.label}</h1>
              <p className="text-xs text-ink-muted truncate">{current.hint}</p>
            </div>
            {/* mobile nav */}
            <select className="sel md:hidden ml-auto max-w-[45%]" value={current.to} onChange={(e) => nav(e.target.value)} aria-label="Navigate">
              {all.map((n) => <option key={n.to} value={n.to}>{n.label}</option>)}
            </select>
            <div className="ml-auto hidden md:flex items-center gap-2">
              <span className="text-[11px] px-2 py-1 rounded-md border border-line text-ink-2">NFPC Phase-2 · 96,091 accounts · fictional banks</span>
              {s.role === "bank" && (
                <span className={`text-[11px] px-2 py-1 rounded-md border ${me?.deployed ? "border-good/50 text-good bg-good/5" : "border-line text-ink-2"}`}>
                  {me?.deployed ? "● Federated model live" : "○ Local model only"}
                </span>
              )}
              {s.role === "rbi" && <span className="text-[11px] px-2 py-1 rounded-md border border-line text-ink-2">Read-only</span>}
              {s.role === "bank" && <button className="btn text-xs" onClick={runProbe} title="Ask the server for another bank's account">Privacy probe</button>}
              <button className="btn-primary text-xs inline-flex items-center gap-1" onClick={() => setTour(tour == null ? 0 : null)} title="Auto-play a 1-minute guided tour">
                <Icon name="play" size={13} />{tour == null ? "Present" : "Stop"}
              </button>
              <button className="btn text-xs px-2" onClick={toggle} aria-label="Toggle theme" title="Toggle light / dark">
                <Icon name={theme === "light" ? "moon" : "sun"} />
              </button>
            </div>
          </div>
        </header>
        {probe && (
          <div className="fixed top-16 right-6 z-40 max-w-lg" style={{ animation: "fadein .3s ease both" }}>
            <div className="card p-3 shadow-xl text-sm border-good/50 flex gap-2 items-start">
              <Icon name="shield" className="text-good mt-0.5" /><div><span className="text-good font-medium">Scope enforced.</span> <span className="text-ink-2">{probe}</span></div>
            </div>
          </div>
        )}
        <main className="flex-1 min-h-0 px-6 py-4 w-full">
          <Routes>
            {all.map((n) => <Route key={n.to} path={n.to} element={n.full ? <div key={n.to} className="h-full" style={{ animation: "fadein .3s ease both" }}>{n.el}</div> : <Fit key={n.to}>{n.el}</Fit>} />)}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        {tour != null && tour < TOUR.length && (
          <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-40 w-[min(760px,92vw)]">
            <div className="rounded-xl bg-[#0f1f4b] text-white shadow-2xl px-5 py-3.5 flex items-center gap-4">
              <span className="text-xs font-mono text-white/60">{tour + 1}/{TOUR.length}</span>
              <span className="text-sm flex-1">{TOUR[tour].cap}</span>
              <button className="text-xs text-white/70 hover:text-white" onClick={() => setTour(tour + 1)}>Next →</button>
              <button className="text-xs text-white/70 hover:text-white" onClick={() => setTour(null)}>Stop</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
