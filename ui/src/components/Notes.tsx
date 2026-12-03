import { useEffect, useState } from "react";

/** Presenter talking points per page: what this page shows, what to say, which decision it supports. */
const NOTES: Record<string, { what: string; say: string[]; decision?: string }> = {
  "/": { what: "Headline: the problem and the one-number result.", say: ["Mule money crosses banks; each bank sees one hop.", "FedShield: banks train one model together, no data leaves.", "Every bank improves; federated ≈ pooled quality without pooling."] },
  "/story": { what: "The full pitch in six steps. Use ↑/↓ to move.", say: ["Problem → today → what we do → local → federated → impact.", "Each step has a 'Show it live' button to jump into the platform."] },
  "/how-it-works": { what: "Animated federated round.", say: ["Each bank computes error tables for the current node.", "Masks cancel in the sum: the aggregator sees only the network total.", "No row, no label, no single bank's table is ever readable."] },
  "/data-sources": { what: "Datasets and how each plugs into the same federation.", say: ["Same pipeline, different data: proves it is not tuned to one dataset."] },
  "/data-processing": { what: "Raw transactions → one clean row per account. The biggest part of the work.", say: ["Common schema, then label cleaning, then about 180 features.", "Label cleaning removes flags that cannot be true (e.g. before the account opened)."] },
  "/feature-store": { what: "Every feature with formula and how well it separates mules.", say: ["Strongest signals: pass-through speed, many counterparties, in/out balance, night and burst activity.", "Each alert shows which of these drove the score: that is the explanation."] },
  "/results": { what: "Gains per bank, honestly including losses.", say: ["Local 0.764 → federated 0.787 average precision on each bank's own test set.", "Smallest bank gains most: it borrows patterns it has too few labels to learn."], decision: "Should a bank join? Yes: every bank's own test score goes up." },
  "/scam-simulator": { what: "A real scam path: each bank alone vs with FedShield.", say: ["Watch where the money exits before a lone bank would react.", "We also show the cases FedShield misses."] },
  "/alerts": { what: "Bank fraud officer's queue.", say: ["Score + top reasons + transaction evidence on one screen.", "Officer decides: freeze, monitor or clear. Feedback improves the next round."], decision: "Freeze, monitor or clear this account." },
  "/stream": { what: "Payments scored as they arrive.", say: ["The shared model runs inside each bank in real time."] },
  "/fraud-map": { what: "Where flagged mule accounts transact across India.", say: ["Hotspots help target field investigations."] },
  "/training": { what: "Network operator launches a live federated round.", say: ["Watch gates check every member before its numbers are used."], decision: "Run a round; admit or hold back a member." },
  "/network": { what: "Member health, quality gates, privacy budget.", say: ["A bank with reversed labels or a broken feed is caught and excluded automatically."], decision: "Which members are fit to join this round." },
  "/supervision": { what: "Cross-bank mule rings only the network can see.", say: ["40 rings, 853 accounts, every ring spans more than one bank.", "The supervisor picks a ring and issues an advisory.", "Each bank learns only how many of its own accounts are involved: no other bank's customers are revealed."], decision: "Which ring gets an advisory, and how urgent: review and freeze, monitor, or for information." },
};

export function useNotes() {
  const [on, setOn] = useState<boolean>(() => { try { return localStorage.getItem("fedshield.notes") === "1"; } catch { return false; } });
  useEffect(() => { try { localStorage.setItem("fedshield.notes", on ? "1" : "0"); } catch { /* private mode */ } }, [on]);
  return [on, () => setOn(!on)] as const;
}

export function SpeakerNotes({ path, onClose }: { path: string; onClose: () => void }) {
  const n = NOTES[path];
  if (!n) return null;
  return (
    <div className="fixed bottom-5 right-5 z-30 w-[340px] card shadow-xl p-4 text-[12.5px]" style={{ animation: "fadein .3s ease both" }}>
      <div className="flex items-center"><span className="label">Speaker notes</span><button className="ml-auto text-ink-muted hover:text-ink text-xs" onClick={onClose} aria-label="Hide notes">✕</button></div>
      <div className="font-medium mt-1.5">{n.what}</div>
      <ul className="mt-2 space-y-1 list-disc pl-4 text-ink-2">{n.say.map((s) => <li key={s}>{s}</li>)}</ul>
      {n.decision && <div className="mt-2 rounded-md bg-brand/5 border border-brand/30 px-2 py-1.5"><b>Decision here:</b> {n.decision}</div>}
    </div>
  );
}
