// Jejak GPS gaya cansatv3.py (mode tanpa peta): titik HOME (bintang), lintasan, posisi sekarang.
// Skala meter sama di kedua sumbu, zoom otomatis mengikuti jejak.
import { fmt } from "../useGroundStation";
import { useWidth } from "./LineChart";

export type Fix = { lat: number; lon: number };

const toXY = (p: Fix, h: Fix) => ({
  x: (p.lon - h.lon) * 111320 * Math.cos((h.lat * Math.PI) / 180),
  y: (p.lat - h.lat) * 110540,
});

const COMPASS = ["U", "TL", "T", "TG", "S", "BD", "B", "BL"];

type Props = { track: Fix[]; home: Fix | null; sats: number | null; speed: number | null; heading: number | null };

export function GpsTrackView({ track, home, sats, speed, heading }: Props) {
  const [ref, W] = useWidth<HTMLDivElement>();
  const H = 380;
  const cur = track.at(-1) ?? null;
  const dist = cur && home ? Math.hypot(toXY(cur, home).x, toXY(cur, home).y) : null;

  let body: JSX.Element;
  if (!home || !cur) {
    body = <text x={W / 2} y={H / 2} textAnchor="middle" className="chart-empty">menunggu fix GPS (minimal 4 satelit)…</text>;
  } else {
    const pts = track.map((p) => toXY(p, home));
    const xs = pts.map((p) => p.x).concat(0), ys = pts.map((p) => p.y).concat(0);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    // sama dengan versi Python: rentang minimal 15 m, beri ruang 30%
    const span = Math.max(15, Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)) * 0.65;
    const scale = Math.min(W, H) / (2 * span);
    const sx = (x: number) => W / 2 + (x - cx) * scale;
    const sy = (y: number) => H / 2 - (y - cy) * scale;
    const last = pts.at(-1)!;
    const barM = niceBar(span);
    body = (
      <>
        <path d={pts.map((p, i) => `${i ? "L" : "M"}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join("")}
          fill="none" stroke="var(--cyan)" strokeWidth={3} strokeLinejoin="round" />
        <path d={star(sx(0), sy(0), 13)} fill="var(--amber)" stroke="#fff" strokeWidth={1.5} />
        <text x={sx(0) + 16} y={sy(0) + 6} className="map-label">HOME</text>
        {heading != null && speed != null && speed > 0.3 && (
          <line x1={sx(last.x)} y1={sy(last.y)}
            x2={sx(last.x) + 34 * Math.sin((heading * Math.PI) / 180)} y2={sy(last.y) - 34 * Math.cos((heading * Math.PI) / 180)}
            stroke="var(--text)" strokeWidth={3} markerEnd="url(#gps-arrow)" />
        )}
        <circle cx={sx(last.x)} cy={sy(last.y)} r={9} fill="var(--green)" stroke="#fff" strokeWidth={2} />
        <line x1={14} x2={14 + barM * scale} y1={H - 16} y2={H - 16} stroke="var(--text)" strokeWidth={3} />
        <text x={14} y={H - 24} className="map-label">{barM} m</text>
        <text x={W - 14} y={30} textAnchor="end" className="map-label">U ↑</text>
      </>
    );
  }

  const mapsUrl = cur ? `https://www.google.com/maps/search/?api=1&query=${cur.lat.toFixed(6)},${cur.lon.toFixed(6)}` : null;

  return (
    <div className="gps-view">
      <div className="chart-title" style={{ color: "var(--amber)" }}>GPS TRACK <span className="unit">tanpa peta · skala meter dari HOME</span></div>
      <div ref={ref} className="gps-canvas">
        <svg viewBox={`0 0 ${W} ${H}`} width={W} height={H} role="img" aria-label="Jejak GPS relatif terhadap titik home">
          <defs>
            <marker id="gps-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">
              <path d="M0,0 L10,5 L0,10 z" fill="var(--text)" />
            </marker>
          </defs>
          {body}
        </svg>
      </div>
      <div className="gps-info">
        <div><span className="muted">SATELIT</span> <b className="mono">{sats ?? "--"}</b></div>
        <div><span className="muted">HEADING</span> <b className="mono">{heading == null ? "--" : `${heading.toFixed(0)}° ${COMPASS[Math.round(heading / 45) % 8]}`}</b></div>
        <div><span className="muted">JARAK DARI HOME</span> <b className="mono">{fmt(dist)} m</b></div>
        {mapsUrl && <a className="button" href={mapsUrl} target="_blank" rel="noreferrer">Buka di Google Maps</a>}
      </div>
    </div>
  );
}

function niceBar(span: number) {
  const target = span / 2;
  const p = Math.pow(10, Math.floor(Math.log10(target)));
  return [1, 2, 5, 10].map((m) => m * p).filter((v) => v <= target).at(-1) ?? p;
}

function star(cx: number, cy: number, r: number) {
  let d = "";
  for (let i = 0; i < 10; i++) {
    const a = (Math.PI / 5) * i - Math.PI / 2, rr = i % 2 ? r * 0.45 : r;
    d += `${i ? "L" : "M"}${(cx + rr * Math.cos(a)).toFixed(1)},${(cy + rr * Math.sin(a)).toFixed(1)}`;
  }
  return d + "Z";
}
