import { useEffect, useState } from "react";
import { NavLink, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { ROLE_ACCENT, Session, bn, get, session, setSession } from "./api";
import { Icon, Logo } from "./components/icons";
import Console from "./pages/Console";
import Federation from "./pages/Federation";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import Pipeline from "./pages/Pipeline";
import Stream from "./pages/Stream";
import Supervisor from "./pages/Supervisor";
import Theatre from "./pages/Theatre";
import Simulator from "./pages/Simulator";
import Proof from "./pages/Proof";
import Datasets from "./pages/Datasets";
import Processing from "./pages/Processing";
import FeatureStore from "./pages/FeatureStore";
import FraudMap from "./pages/FraudMap";
import { Fit } from "./components/layout";
import Story from "./pages/Story";
import FihDesk from "./pages/FihDesk";
import FihResults from "./pages/FihResults";
import FihNetwork from "./pages/FihNetwork";
import Deployment from "./pages/Deployment";
import { PartnerStrip } from "./components/Brand";
import { SpeakerNotes, useNotes } from "./components/Notes";

type Item = { to: string; label: string; icon: string; el: JSX.Element; hint: string; full?: boolean };
type Group = { title: string; items: Item[] };

// Three menus: Overview · Operate (the role's daily tools) · How it works (four pages)
const OVERVIEW: Item = { to: "/", label: "Overview", icon: "home", el: <Overview />, hint: "What FedShield does and the headline results", full: true };
const STORY: Item = { to: "/story", label: "Pitch story", icon: "spark", el: <Story />, hint: "Problem → today → what we do → local training → federated training → impact", full: true };
const SHARED: Record<string, Item> = {
  stream: { to: "/stream", label: "Live transactions", icon: "pulse", el: <Stream />, hint: "Payments checked as they happen", full: true },
  map: { to: "/fraud-map", label: "Fraud map", icon: "network", el: <FraudMap />, hint: "Where mule accounts operate across India", full: true },
  sim: { to: "/scam-simulator", label: "Scam simulator", icon: "spark", el: <Simulator />, hint: "Random real scams: each bank alone vs with FedShield", full: true },
  fs: { to: "/feature-store", label: "Feature store", icon: "layers", el: <FeatureStore />, hint: "Every feature, its formula and how it separates mules", full: true },
};
const HOW: Item[] = [
  { to: "/how-it-works", label: "Training together", icon: "play", el: <Theatre />, hint: "Animated: how banks train one model without sharing data", full: true },
  { to: "/running-in-india", label: "Running in India", icon: "network", el: <Deployment />, hint: "Banks train at home; only masked totals and trees travel over INFINET (IFTAS, for RBI)", full: true },
  { to: "/data-sources", label: "Data sources", icon: "layers", el: <Datasets />, hint: "The datasets, how each plugs into the same federation, and its results", full: true },
  { to: "/data-processing", label: "Data processing", icon: "cpu", el: <Processing />, hint: "Step by step: raw transactions to one row per account", full: true },
  { to: "/results", label: "What it achieves", icon: "chart", el: <Proof />, hint: "Gains per bank, wins and losses, privacy, safety", full: true },
];
const OPERATE: Record<Session["role"], Item[]> = {
  bank: [
    { to: "/alerts", label: "Triage desk", icon: "inbox", el: <Console />, hint: "Work the queue: evidence, explanation and decision on one screen", full: true },
    SHARED.stream, SHARED.map, SHARED.sim, SHARED.fs,
  ],
  admin: [
    { to: "/training", label: "Run federation", icon: "cpu", el: <Pipeline />, hint: "Launch a live federated training round", full: true },
    { to: "/network", label: "Network health", icon: "network", el: <Federation />, hint: "Member banks, gates, privacy budget", full: true },
    SHARED.stream, SHARED.map, SHARED.sim, SHARED.fs,
  ],
  rbi: [
    { to: "/supervision", label: "Supervisory view", icon: "building", el: <Supervisor />, hint: "Cross-bank mule clusters and audit trail", full: true },
    SHARED.stream, SHARED.map, SHARED.sim, SHARED.fs,
  ],
};
// FIH26 member network (5 banks): its bank logins get their own pages; operator and RBI get one network page
const FIH: Record<string, Item> = {
  desk: { to: "/", label: "Triage desk", icon: "inbox", el: <FihDesk />, hint: "Your bank's alerts today and the backtest, with reasons", full: true },
  results: { to: "/fih26/results", label: "Your results", icon: "chart", el: <FihResults />, hint: "Your bank alone vs FedShield vs pooled, on the holdout date", full: true },
  network: { to: "/fih26/network", label: "FIH26 network", icon: "network", el: <FihNetwork />, hint: "5-bank FIH26 network: members, PSI coverage and results (aggregates only)", full: true },
};
OPERATE.admin.splice(2, 0, FIH.network);
OPERATE.rbi.splice(1, 0, FIH.network);
const ROLE_NAME = { bank: "Bank fraud officer", admin: "Network operator", rbi: "RBI supervisor" };

// Presentation mode: a captioned auto-tour that doubles as the backup if a live demo fails
const TOUR = [
  { to: "/", ms: 11000, cap: "The problem: mule money crosses banks, but each bank only sees its own accounts." },
  { to: "/scam-simulator", ms: 14000, cap: "A random real scam: each bank alone vs with FedShield, including the ones FedShield loses." },
  { to: "/how-it-works?autoplay", ms: 34000, cap: "Banks train together and only masked summaries move." },
  { to: "/results", ms: 10000, cap: "What it achieves: every bank improves, wins and losses shown honestly." },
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
  const [notes, toggleNotes] = useNotes();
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
  const fih = s.dataset === "fih26";
  const fihOps: Record<string, Item[]> = {
    bank: [FIH.desk, FIH.results, SHARED.stream, SHARED.map, SHARED.sim, SHARED.fs],
    admin: [{ ...FIH.network, to: "/" }, FIH.results, ...OPERATE.admin.filter((i) => ["/training", "/network"].includes(i.to)), SHARED.stream, SHARED.map, SHARED.sim, SHARED.fs],
    rbi: [{ ...FIH.network, to: "/" }, FIH.results, ...OPERATE.rbi.filter((i) => i.to === "/supervision"), SHARED.stream, SHARED.map, SHARED.sim, SHARED.fs],
  };
  const groups: Group[] = fih
    ? [{ title: "", items: [OVERVIEW, STORY] }, { title: "Operate", items: fihOps[s.role].map((i) => (i.to === "/" ? { ...i, to: i === FIH.desk ? "/fih26/desk" : "/fih26/network-home" } : i)) }, { title: "How it works", items: HOW }]
    : [
      { title: "", items: [OVERVIEW, STORY] },
      { title: "Operate", items: OPERATE[s.role] },
      { title: "How it works", items: HOW },
    ];
  const all = groups.flatMap((g) => g.items);
  const current = all.find((i) => i.to === loc.pathname) ?? (fih ? all[0] : OVERVIEW);

  async function runProbe() {
    const t = me?.probe_target;
    if (!t) return;
    try { await get(t.dataset === "fih26" ? `/fih26/accounts/${t.account_id}?snap=T4` : `/accounts/${t.account_id}`); setProbe(`Unexpected: ${bn(t.bank)} account was returned`); }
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
        <div className="px-4 py-2 border-t border-line"><PartnerStrip net={fih ? "fih26" : "nfpc"} compact /></div>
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
              <span className="text-[11px] px-2 py-1 rounded-md border border-line text-ink-2">{fih ? "FIH26 · 5 banks · synthetic data" : "NFPC Phase-2 · 96,091 accounts · fictional banks"}</span>
              {s.role === "bank" && (
                <span className={`text-[11px] px-2 py-1 rounded-md border ${me?.deployed ? "border-good/50 text-good bg-good/5" : "border-line text-ink-2"}`}>
                  {me?.deployed ? "● Federated model live" : "○ Local model only"}
                </span>
              )}
              {s.role === "rbi" && <span className="text-[11px] px-2 py-1 rounded-md border border-line text-ink-2">Read-only</span>}
              {s.role === "bank" && <button className="btn text-xs" onClick={runProbe} title="Ask the server for another bank's account">Privacy probe</button>}
              <button className={`btn text-xs ${notes ? "border-brand text-brand" : ""}`} onClick={toggleNotes} title="Show talking points for this page">Notes</button>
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
        {notes && tour == null && <SpeakerNotes path={loc.pathname} onClose={toggleNotes} />}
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
