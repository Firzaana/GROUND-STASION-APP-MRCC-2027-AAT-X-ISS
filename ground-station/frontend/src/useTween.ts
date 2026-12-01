// Penghalus tampilan. Data datang 1 Hz (aturan lomba), jadi tanpa ini angka dan grafik melompat
// sekali per detik. Nilai akhir selalu sama persis dengan data paket; yang dihaluskan hanya perpindahannya.
import { useEffect, useRef, useState } from "react";

export const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);

export const reducedMotion = () =>
  typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const wrap180 = (v: number) => ((((v + 180) % 360) + 360) % 360) - 180;

/** Angka yang bergulir halus ke nilai baru. wrap = sudut ±180° (lewat jalur terpendek). */
export function useTweened(target: number | null | undefined, ms = 600, wrap = false): number | null {
  const goal = target != null && Number.isFinite(target) ? target : null;
  const [val, setVal] = useState<number | null>(goal);
  const cur = useRef<number | null>(goal);

  useEffect(() => {
    const from = cur.current;
    if (goal === null || from === null || ms <= 0 || reducedMotion()) {
      cur.current = goal;
      setVal(goal);
      return;
    }
    const delta = wrap ? wrap180(goal - from) : goal - from;
    if (delta === 0) return;
    const t0 = performance.now();
    let raf = 0;
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / ms);
      let v = k >= 1 ? goal : from + delta * easeOut(k);
      if (wrap) v = wrap180(v);
      cur.current = v;
      setVal(v);
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [goal, ms, wrap]);

  return val;
}
