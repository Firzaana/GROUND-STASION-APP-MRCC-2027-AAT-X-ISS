// 15 kartu angka, susunan & warna sama dengan card_specs di cansatv3.py.
// Angka bergulir halus ke nilai paket terbaru (useTweened); nilai akhirnya tetap persis data paket.
import { fmt } from "../useGroundStation";
import { useTweened } from "../useTween";
import type { PacketEntry } from "../types";

type CardSpec = {
  key: string; title: string; unit: string; accent: string;
  num: number | null | undefined; digits?: number;
  signed?: boolean; angle?: boolean; still?: boolean; // still = tanpa animasi (bilangan bulat)
  empty?: string; small?: boolean; color?: string;
};

type Props = {
  last: PacketEntry | null;
  linkRate: number | null;
  distFromHome: number | null;
  smooth?: boolean; // false di mode latihan 20 ms: data sudah rapat, tampilkan angka mentah
};

export function Cards({ last, linkRate, distFromHome, smooth = true }: Props) {
  const v = last?.values;
  const o = last?.orientation;
  const sats = v?.GPS_SATS ?? null;
  const fix = v?.GPS_LATITUDE != null && v?.GPS_LONGITUDE != null;
  const satColor = sats === null ? undefined : sats >= 6 ? "var(--green)" : sats >= 4 ? "var(--amber)" : "var(--red)";
  const gps = (n: number | null | undefined) => (fix ? n : null);

  const cards: CardSpec[] = [
    { key: "alt", title: "ALTITUDE", unit: "m", accent: "cyan", num: v?.ALTITUDE },
    { key: "pres", title: "PRESSURE", unit: "kPa", accent: "blue", num: v?.PRESSURE },
    { key: "temp", title: "TEMPERATURE", unit: "°C", accent: "amber", num: v?.TEMPERATURE },
    { key: "gforce", title: "G-FORCE", unit: "g", accent: "magenta", num: o?.gforce, digits: 2 },
    { key: "link", title: "LINK RATE", unit: "Hz", accent: "green", num: linkRate },

    { key: "roll", title: "ROLL", unit: "°", accent: "red", num: o?.roll, signed: true, angle: true },
    { key: "pitch", title: "PITCH", unit: "°", accent: "green", num: o?.pitch, signed: true, angle: true },
    { key: "yaw", title: "YAW", unit: "°", accent: "blue", num: o?.yaw, signed: true, angle: true },
    { key: "spin", title: "SPIN (NOSE AXIS)", unit: "°/s", accent: "cyan", num: o?.spin, signed: true },
    { key: "tilt", title: "TILT FROM VERTICAL", unit: "°", accent: "amber", num: o?.tilt },

    { key: "lat", title: "LATITUDE", unit: "°", accent: "cyan", num: gps(v?.GPS_LATITUDE), digits: 4, empty: "--", small: true },
    { key: "lon", title: "LONGITUDE", unit: "°", accent: "cyan", num: gps(v?.GPS_LONGITUDE), digits: 4, empty: "--", small: true },
    { key: "sats", title: "SATELLITES", unit: "", accent: "amber", num: sats, digits: 0, still: true, empty: "--", color: satColor },
    { key: "speed", title: "GROUND SPEED", unit: "m/s", accent: "magenta", num: gps(v?.GPS_SPEED), empty: "--" },
    { key: "dist", title: "DIST FROM HOME", unit: "m", accent: "green", num: distFromHome },
  ];

  return (
    <section className="cards" aria-label="Ringkasan telemetri">
      {cards.map((c) => (
        <div key={c.key} className={`tcard ${c.accent}`}>
          <div className="tcard-title">{c.title}</div>
          <div className="tcard-row">
            <CardValue spec={c} ms={smooth ? 600 : 0} />
            {c.unit && <span className="tcard-unit">{c.unit}</span>}
          </div>
        </div>
      ))}
    </section>
  );
}

function CardValue({ spec: c, ms }: { spec: CardSpec; ms: number }) {
  const tween = useTweened(c.still ? null : c.num, ms, c.angle);
  const n = c.still ? c.num : tween;
  let s = n == null ? (c.empty ?? "—") : fmt(n, c.digits ?? 1);
  if (c.signed && n != null && !s.startsWith("-")) s = `+${s}`;
  return <span className={`tcard-value mono ${c.small ? "small" : ""}`} style={c.color ? { color: c.color } : undefined}>{s}</span>;
}
