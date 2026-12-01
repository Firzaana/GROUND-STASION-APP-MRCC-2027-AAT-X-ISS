// Grafik garis SVG ringan. Garis & sumbu sengaja tebal supaya terbaca di bawah matahari (aturan G14).
// Lebar SVG mengikuti lebar kotak (ResizeObserver) supaya teks sumbu tidak ikut melar.
import { useEffect, useRef, useState } from "react";

export type Series = { values: (number | null)[]; color: string; dash?: string };

type Props = {
  series: Series[];
  height?: number;
  showAxis?: boolean; // angka sumbu Y & label waktu (untuk grafik besar)
  threshold?: { value: number; color: string };
  markMax?: boolean; // tandai titik tertinggi (apogee) dan titik terakhir
  ariaLabel: string;
};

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

export function LineChart({ series, height = 80, showAxis = false, threshold, markMax, ariaLabel }: Props) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const H = height;
  const padL = showAxis ? 62 : 2;
  const padB = showAxis ? 32 : 3;
  const padT = 10;
  const padR = 8;

  const all = series.flatMap((s) => s.values.filter((v): v is number => v !== null));
  if (threshold) all.push(threshold.value);

  let body: JSX.Element;
  if (all.length === 0) {
    body = <text x={W / 2} y={H / 2 + 6} textAnchor="middle" className="chart-empty">belum ada data</text>;
  } else {
    let min = Math.min(...all);
    let max = Math.max(...all);
    if (max - min < 1e-6) { min -= 1; max += 1; }
    const n = Math.max(...series.map((s) => s.values.length), 2);
    const x = (i: number) => padL + (i / (n - 1)) * (W - padL - padR);
    const y = (v: number) => padT + (1 - (v - min) / (max - min)) * (H - padT - padB);

    const paths = series.map((s) => {
      let d = "";
      s.values.forEach((v, i) => {
        if (v === null) return;
        d += `${i === 0 || s.values[i - 1] === null ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
      });
      return d;
    });

    let peakI = -1;
    series[0].values.forEach((v, i) => {
      if (v !== null && (peakI < 0 || v > (series[0].values[peakI] as number))) peakI = i;
    });
    const lastI = series[0].values.length - 1;
    const lastV = series[0].values[lastI];

    body = (
      <>
        {showAxis && (
          <>
            <line x1={padL} y1={padT} x2={padL} y2={H - padB} className="axis" />
            <text x={padL - 8} y={y(max) + 7} textAnchor="end" className="axis-label">{max.toFixed(0)}</text>
            <text x={padL - 8} y={y(min) + 2} textAnchor="end" className="axis-label">{min.toFixed(0)}</text>
            <text x={padL} y={H - 6} className="axis-label">awal</text>
            <text x={W - padR} y={H - 6} textAnchor="end" className="axis-label">sekarang</text>
          </>
        )}
        <line x1={padL} y1={H - padB} x2={W - padR} y2={H - padB} className="axis" />
        {threshold && (
          <line x1={padL} x2={W - padR} y1={y(threshold.value)} y2={y(threshold.value)}
            stroke={threshold.color} strokeWidth={2} strokeDasharray="6 4" />
        )}
        {paths.map((d, i) => (
          <path key={i} d={d} fill="none" stroke={series[i].color} strokeDasharray={series[i].dash}
            strokeWidth={series.length > 1 ? 2.5 : 3} strokeLinejoin="round" />
        ))}
        {markMax && peakI >= 0 && <circle cx={x(peakI)} cy={y(series[0].values[peakI] as number)} r={6} fill="#C2410C" />}
        {markMax && lastV !== null && lastV !== undefined && <circle cx={x(lastI)} cy={y(lastV)} r={6} fill={series[0].color} />}
      </>
    );
  }

  return (
    <div ref={ref} className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label={ariaLabel}>{body}</svg>
    </div>
  );
}
