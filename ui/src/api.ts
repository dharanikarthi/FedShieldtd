// API location: same origin by default; set VITE_API_BASE (e.g. https://fedshield-api.example.com) for a
// static deployment such as Vercel where the API runs elsewhere.
export const API_BASE: string = ((import.meta as any).env?.VITE_API_BASE || "").replace(/\/$/, "");
export const wsUrl = (path: string) => {
  const base = API_BASE || `${location.protocol}//${location.host}`;
  return base.replace(/^http/, "ws") + path;
};
export type Session = {
  token: string; user: string; role: "bank" | "admin" | "rbi"; bank: string | null; name: string; dataset?: "nfpc" | "fih26";
  scope: { can: string[]; cannot: string[] };
};
const KEY = "fedshield.session";
export const session = (): Session | null => {
  try { return JSON.parse(localStorage.getItem(KEY) || "null"); } catch { return null; }
};
export const setSession = (s: Session | null) => {
  if (s) localStorage.setItem(KEY, JSON.stringify(s)); else localStorage.removeItem(KEY);
  window.dispatchEvent(new Event("fedshield-session"));
};
export class ApiError extends Error {
  constructor(public status: number, msg: string) { super(msg); }
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const s = session();
  const r = await fetch(`${API_BASE}/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(s ? { Authorization: `Bearer ${s.token}` } : {}) },
  });
  if (r.status === 401 && s) setSession(null);
  if (!r.ok) {
    let d = `${r.status}`;
    try { d = (await r.json()).detail ?? d; } catch { /* not json */ }
    throw new ApiError(r.status, d);
  }
  return r.json();
}
export const get = <T = any>(path: string) => call<T>(path);
export const post = <T = any>(path: string, body: unknown = {}) => call<T>(path, { method: "POST", body: JSON.stringify(body) });

export const pct = (v?: number | null, d = 1) => (v == null || isNaN(v) ? "—" : `${(v * 100).toFixed(d)}%`);
export const num = (v?: number | null, d = 3) => (v == null || isNaN(v) ? "—" : v.toFixed(d));
export const inr = (v: number) =>
  v >= 1e7 ? `₹${(v / 1e7).toFixed(2)} Cr` : v >= 1e5 ? `₹${(v / 1e5).toFixed(2)} L` : `₹${Math.round(v).toLocaleString("en-IN")}`;
// categorical slots (dark, validated): banks / model families
export const SERIES = ["#3987e5", "#d95926", "#199e70"];
export const BANK_COLOR: Record<string, string> = { "Bank-A": SERIES[0], "Bank-B": SERIES[1], "Bank-C": SERIES[2],
  // FIH26 member network (5 banks)
  BNK_1HVW7FN4W8: "#3987e5", BNK_39NSYXAQ6V: "#d95926", BNK_3KC40AK69X: "#199e70", BNK_0D317PCJEW: "#9b59d0", BNK_1DKTCR5W5B: "#c2a000" };
/** FIH26 bank ids in display order, and the key the evaluation files use for each. */
export const FIH_BANKS = ["BNK_1HVW7FN4W8", "BNK_39NSYXAQ6V", "BNK_3KC40AK69X", "BNK_0D317PCJEW", "BNK_1DKTCR5W5B"];
export const FIH_METRIC_KEY: Record<string, string> = { BNK_1HVW7FN4W8: "A_Sahyadri", BNK_39NSYXAQ6V: "B_Meridian",
  BNK_3KC40AK69X: "C_Unnati", BNK_0D317PCJEW: "D_Deccan", BNK_1DKTCR5W5B: "E_Swift" };
// role accents: banks wear their series colour, aggregator neutral, RBI slot 5 (validated)
export const ROLE_ACCENT = (s: Session | null) =>
  !s ? "var(--c-muted)" : s.role === "bank" ? BANK_COLOR[s.bank!] : s.role === "admin" ? "var(--c-ink)" : "#d55181";
// Resolve a theme variable to a concrete colour (for libraries that can't read CSS vars, e.g. cytoscape)
export const cssColor = (v: string) =>
  v.replace(/var\((--[\w-]+)\)/g, (_, n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim() || "#888");

// Fictional member banks (display only; internal ids stay "Bank-A" etc.). Not real institutions.
export type BankProfile = { name: string; short: string; kind: string; city: string; tier: string; mono: string };
export const BANKS: Record<string, BankProfile> = {
  "Bank-A": { name: "Aster Bank", short: "Aster", kind: "Large private bank", city: "Delhi NCR", tier: "Tier 1 · 38k accounts", mono: "AS" },
  "Bank-B": { name: "Banyan Bank", short: "Banyan", kind: "Public-sector bank", city: "Odisha", tier: "Tier 1 · 33k accounts", mono: "BN" },
  "Bank-C": { name: "Cedar Co-operative Bank", short: "Cedar Co-op", kind: "Urban co-operative bank", city: "Karnataka", tier: "Small bank · few labelled mules", mono: "CD" },
  "Bank-D": { name: "Deodar Bank", short: "Deodar", kind: "Regional bank", city: "simulated", tier: "", mono: "DD" },
  "Bank-E": { name: "Elm Small Finance Bank", short: "Elm SFB", kind: "Small finance bank", city: "simulated", tier: "", mono: "EL" },
  // FIH26 (RBIH FinTech Hackathon 2026, synthetic data): fictional banks of the dataset
  BNK_1HVW7FN4W8: { name: "Sahyadri Bank", short: "Sahyadri", kind: "Public-sector bank", city: "FIH26 network", tier: "~474k accounts", mono: "SH" },
  BNK_39NSYXAQ6V: { name: "Meridian Bank", short: "Meridian", kind: "Private bank", city: "FIH26 network", tier: "~334k accounts", mono: "MR" },
  BNK_3KC40AK69X: { name: "Unnati Small Finance Bank", short: "Unnati SFB", kind: "Small finance bank", city: "FIH26 network", tier: "~135k accounts", mono: "UN" },
  BNK_0D317PCJEW: { name: "Deccan Urban Co-op Bank", short: "Deccan UCB", kind: "Urban co-operative bank", city: "FIH26 network", tier: "~58k accounts · few mules", mono: "DC" },
  BNK_1DKTCR5W5B: { name: "Swift Payments Bank", short: "Swift PB", kind: "Payments bank", city: "FIH26 network", tier: "~144k accounts", mono: "SW" },
};
/** Display name for an internal bank id; passes anything else through. */
export const bn = (id?: string | null, short = false) => (id && BANKS[id] ? (short ? BANKS[id].short : BANKS[id].name) : id ?? "");
