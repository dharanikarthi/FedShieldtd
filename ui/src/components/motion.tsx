import { ReactNode, useEffect, useRef, useState } from "react";

const reduced = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** True once the element has scrolled into view (fires once). */
export function useInView<T extends Element>(margin = "0px 0px -10% 0px") {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    if (!ref.current || seen) return;
    if (!("IntersectionObserver" in window)) { setSeen(true); return; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); io.disconnect(); } }, { rootMargin: margin });
    io.observe(ref.current);
    return () => io.disconnect();
  }, [seen]);
  return [ref, seen] as const;
}

/** Animated number that counts up from 0 when it first becomes visible. */
export function CountUp({ to, decimals = 0, ms = 1100, prefix = "", suffix = "", className = "" }:
  { to: number; decimals?: number; ms?: number; prefix?: string; suffix?: string; className?: string }) {
  const [ref, seen] = useInView<HTMLSpanElement>();
  const [v, setV] = useState(0);
  const cur = useRef(0);                         // later changes glide from the current value, not from 0
  useEffect(() => {
    if (!seen) return;
    if (reduced()) { setV(to); cur.current = to; return; }
    let raf = 0; const t0 = performance.now(); const from = cur.current;
    const dur = from === 0 ? ms : Math.min(ms, 400);
    const tick = (t: number) => {
      const k = Math.min(1, (t - t0) / dur);
      const x = from + (to - from) * (1 - Math.pow(1 - k, 3));
      cur.current = x; setV(x);
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [seen, to]);
  const s = decimals ? v.toFixed(decimals) : Math.round(v).toLocaleString("en-IN");
  return <span ref={ref} className={`tabular-nums ${className}`}>{prefix}{s}{suffix}</span>;
}

/** Fade + rise in when scrolled into view. */
export function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const [ref, seen] = useInView<HTMLDivElement>();
  return (
    <div ref={ref} className={`transition-all duration-700 ease-out ${seen ? "opacity-100 translate-y-0" : "opacity-0 translate-y-3"} ${className}`}
      style={{ transitionDelay: `${delay}ms` }}>{children}</div>
  );
}

/** Horizontal bar that grows to its value when visible. */
export function GrowBar({ value, max = 1, color, height = 10, delay = 0, label }:
  { value: number; max?: number; color: string; height?: number; delay?: number; label?: string }) {
  const [ref, seen] = useInView<HTMLDivElement>();
  const w = Math.max(0, Math.min(100, (value / max) * 100));
  return (
    <div ref={ref} className="w-full rounded-full bg-raised overflow-hidden" style={{ height }} role="img" aria-label={label ?? `${value}`}>
      <div className="h-full rounded-full" style={{ width: seen ? `${w}%` : "0%", background: color, transition: `width 1s cubic-bezier(.2,.7,.2,1) ${delay}ms` }} />
    </div>
  );
}

/** Step player: advances 0..n-1 every `ms` while playing. */
export function useStepper(n: number, ms = 1600) {
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    if (!playing) return;
    if (i >= n - 1) { setPlaying(false); return; }
    const h = window.setTimeout(() => setI(i + 1), ms);
    return () => window.clearTimeout(h);
  }, [playing, i, n, ms]);
  return {
    i, playing,
    play: () => { if (i >= n - 1) setI(0); setPlaying(true); },
    pause: () => setPlaying(false),
    reset: () => { setPlaying(false); setI(0); },
    go: (k: number) => { setPlaying(false); setI(Math.max(0, Math.min(n - 1, k))); },
  };
}

/** Bank monogram badge (fictional banks). */
export function BankMark({ mono, color, size = 36 }: { mono: string; color: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden>
      <rect x="1" y="1" width="38" height="38" rx="10" fill={color} />
      <path d="M8 15 L20 8 L32 15 Z" fill="#fff" fillOpacity=".9" />
      <rect x="10" y="29" width="20" height="2.5" rx="1" fill="#fff" fillOpacity=".9" />
      <text x="20" y="26" textAnchor="middle" fontSize="10.5" fontWeight="700" fill="#fff" fontFamily="Inter, system-ui, sans-serif" letterSpacing=".5">{mono}</text>
    </svg>
  );
}
