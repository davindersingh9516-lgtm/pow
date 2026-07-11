import { useEffect, useRef, useState } from 'react';

/** Animates a numeric value toward `target` over `durationMs` — the wallet
 * balance's "money just arrived" moment (blueprint §7.3 celebration rule). */
export function useCountUp(target: number, durationMs = 600): number {
  const [value, setValue] = useState(target);
  const fromRef = useRef(target);
  const startRef = useRef<number | null>(null);

  useEffect(() => {
    if (target === fromRef.current) return;
    const from = fromRef.current;
    startRef.current = null;
    let raf: number;
    const step = (t: number) => {
      if (startRef.current === null) startRef.current = t;
      const progress = Math.min(1, (t - startRef.current) / durationMs);
      setValue(Math.round(from + (target - from) * progress));
      if (progress < 1) {
        raf = requestAnimationFrame(step);
      } else {
        fromRef.current = target;
      }
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target, durationMs]);

  return value;
}
