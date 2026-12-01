// Grafik garis SVG ringan. Garis & sumbu sengaja tebal supaya terbaca di bawah matahari (aturan G14).
// Lebar SVG mengikuti lebar kotak (ResizeObserver) supaya teks sumbu tidak ikut melar.
//
// Animasi: data datang 1 Hz, jadi tiap paket baru grafik dianimasikan ±0,8 s: skala X/Y bergeser
// halus dan ruas terakhir "tumbuh" ke titik baru. Garis disimpan dalam koordinat data dan dipetakan
// ke layar dengan satu transform, jadi tiap frame animasi hanya mengubah transform (murah).
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { easeOut, reducedMotion } from "../useTween";

export type Series = { values: (number | null)[]; color: string; dash?: string };

type Props = {
  series: Series[];
  height?: number;
  showAxis?: boolean; // angka sumbu Y & label waktu (untuk grafik besar)
  threshold?: { value: number; color: string };
  markMax?: boolean; // tandai titik tertinggi (apogee) dan titik terakhir
  ariaLabel: string;
};

type View = { min: number; max: number; n: number }; // rentang Y dan jumlah titik (skala X)

export function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(400);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(120, Math.round(e.contentRect.width))));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

/** Garis tanpa titik terakhir, langsung dalam koordinat layar. */
function screenPath(values: (number | null)[], x: (i: number) => number, y: (v: number) => number) {
  let d = "";
  for (let i = 0; i < values.length - 1; i++) {
    const v = values[i];
    if (v === null) continue;
    d += `${i === 0 || values[i - 1] === null ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
  }
  return d;
}

const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const lerpView = (a: View, b: View, k: number): View => ({ min: lerp(a.min, b.min, k), max: lerp(a.max, b.max, k), n: lerp(a.n, b.n, k) });

export function LineChart({ series, height = 80, showAxis = false, threshold, markMax, ariaLabel }: Props) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const H = height;
  const padL = showAxis ? 62 : 2;
  const padB = showAxis ? 32 : 3;
  const padT = 10;
  const padR = 8;
  const thValue = threshold?.value;

  // Tujuan tampilan untuk data sekarang
  const goal = useMemo<View | null>(() => {
    let min = Infinity, max = -Infinity;
    for (const s of series) for (const v of s.values) if (v !== null) { if (v < min) min = v; if (v > max) max = v; }
    if (thValue !== undefined) { min = Math.min(min, thValue); max = Math.max(max, thValue); }
    if (!Number.isFinite(min)) return null;
    if (max - min < 1e-6) { min -= 1; max += 1; }
    return { min, max, n: Math.max(...series.map((s) => s.values.length), 2) };
  }, [series, thValue]);

  // Garis tanpa titik terakhir, dalam koordinat data (x = indeks, y = nilai). Titik terakhir digambar sebagai "ekor".
  const bodies = useMemo(() => series.map((s) => {
    let d = "";
    for (let i = 0; i < s.values.length - 1; i++) {
      const v = s.values[i];
      if (v === null) continue;
      d += `${i === 0 || s.values[i - 1] === null ? "M" : "L"}${i},${v}`;
    }
    return d;
  }), [series]);

  // ---- animasi ----
  const sig = series.map((s) => `${s.values.length}:${s.values.at(-1)}`).join("|");
  const anim = useRef<{ from: View; to: View; t0: number; dur: number } | null>(null);
  const lastSig = useRef<string | null>(null);
  const lastAt = useRef(0);
  const lastGoal = useRef<View | null>(null); // tampilan akhir paket sebelumnya
  const raf = useRef(0);
  const [, setFrame] = useState(0);

  const progress = (t: number) => {
    const a = anim.current;
    return a ? Math.min(1, (t - a.t0) / a.dur) : 1;
  };
  const viewAt = (t: number): View | null => {
    const a = anim.current;
    if (!a || !goal) return goal;
    return lerpView(a.from, goal, easeOut(progress(t)));
  };

  // useLayoutEffect: animasi disiapkan sebelum browser menggambar, jadi tidak ada satu frame yang melompat.
  useLayoutEffect(() => {
    const t = performance.now();
    const prevSig = lastSig.current;
    lastSig.current = sig;
    if (sig === prevSig) return;
    const prevGoal = lastGoal.current;
    lastGoal.current = goal;
    const gap = t - lastAt.current;
    lastAt.current = t;
    const from = anim.current && goal ? lerpView(anim.current.from, anim.current.to, easeOut(progress(t))) : null;
    cancelAnimationFrame(raf.current);
    if (!goal || !prevGoal || prevSig === null || gap > 5000 || reducedMotion()) {
      anim.current = null; // data pertama / jeda lama: langsung tampil
      setFrame((f) => f + 1);
      return;
    }
    anim.current = { from: from ?? prevGoal ?? goal, to: goal, t0: t, dur: Math.min(800, gap * 0.8) };
    const step = () => {
      setFrame((f) => f + 1);
      if (progress(performance.now()) < 1) raf.current = requestAnimationFrame(step);
    };
    raf.current = requestAnimationFrame(step);
  }, [sig]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => cancelAnimationFrame(raf.current), []);

  const now = performance.now();
  const view = viewAt(now);
  const k = easeOut(progress(now));

  let body: JSX.Element;
  if (!view) {
    body = <text x={W / 2} y={H / 2 + 6} textAnchor="middle" className="chart-empty">belum ada data</text>;
  } else {
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const sx = plotW / Math.max(1, view.n - 1);
    const sy = plotH / (view.max - view.min);
    const x = (i: number) => padL + i * sx;
    const y = (v: number) => padT + (view.max - v) * sy;
    const transform = `matrix(${sx} 0 0 ${-sy} ${padL} ${padT + view.max * sy})`;

    // Ekor: dari titik kedua terakhir ke titik terakhir, tumbuh sesuai progres animasi
    const tails = series.map((s) => {
      const n = s.values.length;
      const a = s.values[n - 2], b = s.values[n - 1];
      if (b === null || b === undefined) return null;
      if (a === null || a === undefined || n < 2) return { x1: x(n - 1), y1: y(b), x2: x(n - 1), y2: y(b), end: [x(n - 1), y(b)] as const };
      const ex = x(n - 2 + k), ey = y(lerp(a, b, k));
      return { x1: x(n - 2), y1: y(a), x2: ex, y2: ey, end: [ex, ey] as const };
    });

    let peakI = -1;
    series[0].values.forEach((v, i) => {
      if (v !== null && (peakI < 0 || v > (series[0].values[peakI] as number))) peakI = i;
    });
    const peakShown = peakI >= 0 && (peakI < series[0].values.length - 1 || k >= 1);
    const tail0 = tails[0];

    body = (
      <>
        {showAxis && goal && (
          <>
            <line x1={padL} y1={padT} x2={padL} y2={H - padB} className="axis" />
            <text x={padL - 8} y={y(view.max) + 7} textAnchor="end" className="axis-label">{goal.max.toFixed(0)}</text>
            <text x={padL - 8} y={y(view.min) + 2} textAnchor="end" className="axis-label">{goal.min.toFixed(0)}</text>
            <text x={padL} y={H - 6} className="axis-label">awal</text>
            <text x={W - padR} y={H - 6} textAnchor="end" className="axis-label">sekarang</text>
          </>
        )}
        <line x1={padL} y1={H - padB} x2={W - padR} y2={H - padB} className="axis" />
        {threshold && (
          <line x1={padL} x2={W - padR} y1={y(threshold.value)} y2={y(threshold.value)}
            stroke={threshold.color} strokeWidth={2} strokeDasharray="6 4" />
        )}
        {bodies.map((d, i) => (
          // Garis putus-putus digambar langsung di koordinat layar: pola putus-putusnya ikut
          // ter-skala kalau memakai transform. Hanya dipakai garis GPS altitude, jadi tetap ringan.
          <path key={i} d={series[i].dash ? screenPath(series[i].values, x, y) : d}
            transform={series[i].dash ? undefined : transform} vectorEffect="non-scaling-stroke" fill="none"
            stroke={series[i].color} strokeDasharray={series[i].dash}
            strokeWidth={series.length > 1 ? 2.5 : 3} strokeLinejoin="round" strokeLinecap="round" />
        ))}
        {tails.map((t, i) => t && (
          <line key={`t${i}`} x1={t.x1} y1={t.y1} x2={t.x2} y2={t.y2} stroke={series[i].color}
            strokeDasharray={series[i].dash} strokeWidth={series.length > 1 ? 2.5 : 3} strokeLinecap="round" />
        ))}
        {markMax && peakShown && <circle cx={x(peakI)} cy={y(series[0].values[peakI] as number)} r={6} fill="#C2410C" />}
        {markMax && tail0 && <circle cx={tail0.end[0]} cy={tail0.end[1]} r={6} fill={series[0].color} />}
      </>
    );
  }

  return (
    <div ref={ref} className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label={ariaLabel}>{body}</svg>
    </div>
  );
}
