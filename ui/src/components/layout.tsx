import { ReactNode, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Icon } from "./icons";

/** Scales its content down (never up) so a page fits the viewport without scrolling.
 *  Below `min` it stops shrinking and lets the pane scroll internally instead of becoming unreadable. */
export function Fit({ children, min = 0.72 }: { children: ReactNode; min?: number }) {
  const outer = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const [k, setK] = useState(1);
  useLayoutEffect(() => {
    const o = outer.current, i = inner.current;
    if (!o || !i) return;
    let raf = 0, n = 0;
    const fit = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const h = i.scrollHeight, H = o.clientHeight;
        const next = h > H + 1 ? Math.max(min, Math.floor((H / h) * 100) / 100) : 1;
        // damp: ignore tiny changes and stop after a few adjustments (prevents reflow oscillation)
        setK((prev) => (next === prev || (next > prev && next - prev < 0.03) || n++ > 8 ? prev : next));
      });
    };
    const ro = new ResizeObserver(fit);
    ro.observe(o); ro.observe(i);
    fit();
    const reset = () => { n = 0; fit(); };
    window.addEventListener("resize", reset);
    return () => { ro.disconnect(); cancelAnimationFrame(raf); window.removeEventListener("resize", reset); };
  }, [min]);
  return (
    <div ref={outer} className={`h-full w-full overflow-x-hidden ${k <= min ? "overflow-y-auto" : "overflow-y-hidden"}`}>
      <div ref={inner} style={{ transform: k < 1 ? `scale(${k})` : undefined, transformOrigin: "top left", width: k < 1 ? `${100 / k}%` : "100%" }}>
        {children}
      </div>
    </div>
  );
}

export type Chapter = { key: string; title: string; icon?: string; sub?: string; body: ReactNode };

/** A page as a short sequence of full-height chapters (rail on the left, ←/→ keys), instead of one long scroll. */
export function Chapters({ chapters, initial = 0 }: { chapters: Chapter[]; initial?: number }) {
  const [i, setI] = useState(initial);
  const n = chapters.length;
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t && /INPUT|TEXTAREA|SELECT/.test(t.tagName)) return;
      if (e.key === "ArrowDown" || e.key === "PageDown") { setI((x) => Math.min(n - 1, x + 1)); e.preventDefault(); }
      if (e.key === "ArrowUp" || e.key === "PageUp") { setI((x) => Math.max(0, x - 1)); e.preventDefault(); }
    };
    const go = (e: Event) => setI(Math.max(0, Math.min(n - 1, (e as CustomEvent).detail)));
    window.addEventListener("keydown", h);
    window.addEventListener("fedshield-chapter", go);
    return () => { window.removeEventListener("keydown", h); window.removeEventListener("fedshield-chapter", go); };
  }, [n]);
  const c = chapters[Math.min(i, n - 1)];
  return (
    <div className="h-full grid grid-cols-[200px_1fr] gap-5 min-h-0">
      <nav className="flex flex-col gap-1 min-h-0" aria-label="Sections">
        {chapters.map((ch, j) => (
          <button key={ch.key} onClick={() => setI(j)}
            className={`group text-left rounded-lg px-3 py-2.5 border transition-all ${j === i ? "border-brand/40 bg-brand/5" : "border-transparent hover:bg-raised"}`}>
            <div className="flex items-center gap-2">
              <span className={`w-5 h-5 rounded-full grid place-items-center text-[10px] font-semibold ${j === i ? "bg-brand text-white" : j < i ? "bg-good/15 text-good" : "bg-raised text-ink-muted"}`}>
                {j < i ? "✓" : j + 1}
              </span>
              <span className={`text-sm ${j === i ? "font-semibold text-ink" : "text-ink-2"}`}>{ch.title}</span>
            </div>
            {ch.sub && j === i && <div className="text-[11px] text-ink-muted mt-1 pl-7 leading-snug">{ch.sub}</div>}
          </button>
        ))}
        <div className="mt-auto text-[10px] text-ink-muted px-3">↑ ↓ to move between sections</div>
      </nav>
      <div key={c.key} className="min-h-0 min-w-0" style={{ animation: "fadein .35s ease both" }}>
        <Fit>{c.body}</Fit>
      </div>
    </div>
  );
}

/** Compact segmented tabs for a pane. */
export function Tabs({ tabs, value, onChange }: { tabs: { key: string; label: string; icon?: string; badge?: ReactNode }[]; value: string; onChange: (k: string) => void }) {
  return (
    <div className="flex gap-1 border-b border-line" role="tablist">
      {tabs.map((t) => (
        <button key={t.key} role="tab" aria-selected={t.key === value} onClick={() => onChange(t.key)}
          className={`px-3 py-2 text-sm -mb-px border-b-2 inline-flex items-center gap-1.5 transition-colors ${t.key === value ? "border-brand text-ink font-medium" : "border-transparent text-ink-muted hover:text-ink"}`}>
          {t.icon && <Icon name={t.icon} size={14} />}{t.label}{t.badge}
        </button>
      ))}
    </div>
  );
}
