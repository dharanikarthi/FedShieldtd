import { useEffect, useState } from "react";
import { BANKS, BANK_COLOR, FIH_BANKS, FIH_METRIC_KEY, get, pct } from "../api";
import { BankMark } from "../components/motion";
import { Section, Stat } from "../components/ui";
import FihResults from "./FihResults";

// Network operator / RBI view of the FIH26 network: aggregates only, never an account.
export default function FihNetwork() {
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState<string>();
  useEffect(() => { get("/fih26/network").then(setD).catch((e) => setErr(e.message)); }, []);
  if (err) return <div className="card p-4 text-sm text-critical">{err}</div>;
  if (!d) return <div className="text-ink-muted">Loading…</div>;
  const banks = FIH_BANKS.filter((b) => d.banks[b]);
  const cov: any[] = d.psi_coverage ?? [];
  const demo = d.run_log?.psi_demo;
  const tot = (k: string) => banks.reduce((a, b) => a + (d.banks[b][k] ?? 0), 0);

  return (
    <div className="h-full overflow-y-auto space-y-3">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Stat label="Member banks" value={banks.length} sub="FIH26 network · synthetic data" />
        <Stat label="Accounts scored today" value={tot("accounts_T4")} sub="31 Dec 2025, all members" />
        <Stat label="Backtest mules" value={tot("mules_T3")} sub="flagged Mar–Sep 2025" />
        <Stat label="PSI check" value={demo ? (demo.all_identical ? "identical" : "MISMATCH") : "—"}
          sub={demo ? `${demo.pairs} bank pairs · ${Math.round(demo.bytes_per_item)} bytes per ID` : "not run"} />
      </div>

      <Section title="Members" sub="Counts only. The operator never sees an account, label or a single bank's model update.">
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-2">
          {banks.map((b) => {
            const x = d.banks[b];
            return (
              <div key={b} className="rounded-lg border border-line px-3 py-2.5">
                <div className="flex items-center gap-2"><BankMark mono={BANKS[b]?.mono ?? "?"} color={BANK_COLOR[b]} size={28} />
                  <div className="min-w-0"><div className="text-sm font-semibold truncate">{BANKS[b]?.short}</div><div className="text-[11px] text-ink-muted truncate">{x.kind}</div></div></div>
                <div className="text-xs text-ink-2 mt-2 space-y-0.5">
                  <div>{x.accounts_T4.toLocaleString("en-IN")} accounts today</div>
                  <div>{x.mules_T3} backtest mules</div>
                  <div>alerts today: alone {x.alerts_T4.L ?? "—"} · FedShield {x.alerts_T4.F ?? "—"}</div>
                </div>
              </div>);
          })}
        </div>
      </Section>

      <Section title="Cross-bank signal coverage (PSI)" sub="Share of each bank's holdout accounts with at least one match at another bank, found by private set intersection on hashed PAN / Aadhaar / mobile and payee IDs.">
        <table className="w-full text-sm">
          <thead className="text-xs text-ink-muted"><tr><th className="text-left py-1 font-medium">Bank</th>
            <th className="text-right font-medium">Same PAN</th><th className="text-right font-medium">Same Aadhaar</th><th className="text-right font-medium">Same mobile</th>
            <th className="text-right font-medium">Payee at 2+ banks</th><th className="text-right font-medium">Any cross-bank signal</th></tr></thead>
          <tbody>{cov.map((r) => {
            const b = Object.keys(FIH_METRIC_KEY).find((x) => FIH_METRIC_KEY[x] === r.bank);
            return (<tr key={r.bank} className="border-t border-line">
              <td className="py-1.5">{b ? BANKS[b]?.name : r.bank}</td>
              <td className="text-right">{pct(r.net_n_other_banks_pan)}</td><td className="text-right">{pct(r.net_n_other_banks_aadhaar)}</td>
              <td className="text-right">{pct(r.net_n_other_banks_mobile)}</td><td className="text-right">{pct(r.net_max_payee_n_banks)}</td>
              <td className="text-right font-medium">{pct(r.any_network)}</td></tr>);
          })}</tbody>
        </table>
      </Section>

      <FihResults />
    </div>
  );
}
