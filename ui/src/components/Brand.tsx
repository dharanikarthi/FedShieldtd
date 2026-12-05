import { useState } from "react";

// Partner marks shown on the login page and in the app header.
// RBI: official logo file at ui/public/logos/rbi.png (seal + bilingual wordmark, from Wikimedia Commons).
// Consortium: optional artwork at ui/public/logos/consortium.png; otherwise a five-bank mark is drawn.
const FIVE = ["#3987e5", "#d95926", "#199e70", "#9b59d0", "#c2a000"];

/** Consortium mark: member banks around a shared shield (one colour per member bank). */
export function ConsortiumMark({ size = 28, dark = false, n = 5 }: { size?: number; dark?: boolean; n?: number }) {
  const [img, setImg] = useState(true);
  if (img) return <img src="/logos/consortium.png" alt="Consortium" width={size} height={size} style={{ objectFit: "contain" }} onError={() => setImg(false)} />;
  const c = 12, r = 9, cols = FIVE.slice(0, n);
  const pts = cols.map((_, i) => { const a = (-90 + i * (360 / n)) * Math.PI / 180; return [c + r * Math.cos(a), c + r * Math.sin(a)]; });
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-label="Consortium">
      {pts.map(([x, y], i) => <line key={`l${i}`} x1={c} y1={c} x2={x} y2={y} stroke={dark ? "rgba(255,255,255,.35)" : "var(--c-line)"} strokeWidth="1" />)}
      {pts.map(([x, y], i) => { const [x2, y2] = pts[(i + 1) % n]; return <line key={`r${i}`} x1={x} y1={y} x2={x2} y2={y2} stroke={dark ? "rgba(255,255,255,.25)" : "var(--c-line)"} strokeWidth="0.8" />; })}
      <path d="M12 7.5l3.6 1.3v2.7c0 2.3-1.5 4.2-3.6 4.9-2.1-.7-3.6-2.6-3.6-4.9V8.8L12 7.5z" fill={dark ? "#fff" : "var(--c-brand)"} />
      {pts.map(([x, y], i) => <circle key={`c${i}`} cx={x} cy={y} r="2.1" fill={cols[i]} stroke={dark ? "#0f1f4b" : "var(--c-surface)"} strokeWidth="0.8" />)}
    </svg>
  );
}

/** Official RBI logo on a white chip (its wordmark is dark); plain badge + label if the file is missing. */
export function RbiLogo({ height = 30, dark = false }: { height?: number; dark?: boolean }) {
  const [img, setImg] = useState(true);
  if (img) return (
    <span className="inline-flex items-center rounded-md bg-white" style={{ padding: `${Math.round(height * 0.12)}px ${Math.round(height * 0.22)}px`, boxShadow: dark ? "none" : "inset 0 0 0 1px var(--c-line)" }}>
      <img src="/logos/rbi.png" alt="Reserve Bank of India" style={{ height, width: "auto", display: "block" }} onError={() => setImg(false)} />
    </span>
  );
  return (
    <span className="inline-flex items-center gap-2">
      <span className="inline-grid place-items-center rounded-full font-semibold" style={{ width: height, height, fontSize: height * 0.3, border: `1.5px solid ${dark ? "rgba(255,255,255,.7)" : "var(--c-ink-2)"}`, color: dark ? "#fff" : "var(--c-ink-2)" }}>RBI</span>
      <span className={`text-xs font-medium ${dark ? "text-white" : "text-ink"}`}>Reserve Bank of India</span>
    </span>
  );
}

/** Logo slot for an existing system/organisation: shows ui/public/logos/<file> when present (official artwork,
 *  dropped in by the team), otherwise a neutral text badge. Nominative use only (naming the system we'd run on). */
export function LogoSlot({ file, label, sub, color = "var(--c-brand)", height = 28 }: { file: string; label: string; sub?: string; color?: string; height?: number }) {
  const [img, setImg] = useState(true);
  return (
    <span className="inline-flex items-center gap-2">
      {img ? (
        <span className="inline-flex items-center rounded-md bg-white" style={{ padding: "3px 6px", boxShadow: "inset 0 0 0 1px var(--c-line)" }}>
          <img src={`/logos/${file}`} alt={label} style={{ height, width: "auto", display: "block" }} onError={() => setImg(false)} />
        </span>
      ) : (
        <span className="inline-grid place-items-center rounded-md px-2 font-bold tracking-wide text-white" style={{ height, background: color, fontSize: height * 0.42 }}>{label}</span>
      )}
      {sub && <span className="text-[11px] leading-tight text-ink-2">{sub}</span>}
    </span>
  );
}

/** Partner strip: consortium + RBI. */
export function PartnerStrip({ dark = false, net = "nfpc", compact = false }: { dark?: boolean; net?: string; compact?: boolean }) {
  const sub = dark ? "text-white/60" : "text-ink-muted";
  const main = dark ? "text-white" : "text-ink";
  const fih = net === "fih26";
  return (
    <div className={`flex items-center ${compact ? "gap-3" : "gap-5"}`}>
      <div className="flex items-center gap-2" title={fih ? "FIH26 member-bank consortium (5 banks)" : "Member-bank consortium (3 banks)"}>
        <ConsortiumMark size={compact ? 22 : 30} dark={dark} n={fih ? 5 : 3} />
        {!compact && <div className="leading-tight"><div className={`text-xs font-medium ${main}`}>{fih ? "FIH26 member-bank consortium" : "Member-bank consortium"}</div><div className={`text-[10.5px] ${sub}`}>{fih ? "5 banks" : "3 banks"} · one shared model</div></div>}
      </div>
      <span className={`h-6 w-px ${dark ? "bg-white/20" : "bg-line"}`} />
      <RbiLogo height={compact ? 20 : 30} dark={dark} />
    </div>
  );
}
