// 15 kartu angka, susunan & warna sama dengan card_specs di cansatv3.py.
import { fmt } from "../useGroundStation";
import type { PacketEntry } from "../types";

type CardSpec = { key: string; title: string; unit: string; accent: string; value: string; small?: boolean; color?: string };

type Props = {
  last: PacketEntry | null;
  linkRate: number | null;
  distFromHome: number | null;
};

export function Cards({ last, linkRate, distFromHome }: Props) {
  const v = last?.values;
  const o = last?.orientation;
  const sats = v?.GPS_SATS ?? null;
  const fix = v?.GPS_LATITUDE != null && v?.GPS_LONGITUDE != null;
  const satColor = sats === null ? undefined : sats >= 6 ? "var(--green)" : sats >= 4 ? "var(--amber)" : "var(--red)";

  const cards: CardSpec[] = [
    { key: "alt", title: "ALTITUDE", unit: "m", accent: "cyan", value: fmt(v?.ALTITUDE) },
    { key: "pres", title: "PRESSURE", unit: "kPa", accent: "blue", value: fmt(v?.PRESSURE) },
    { key: "temp", title: "TEMPERATURE", unit: "°C", accent: "amber", value: fmt(v?.TEMPERATURE) },
    { key: "gforce", title: "G-FORCE", unit: "g", accent: "magenta", value: fmt(o?.gforce, 2) },
    { key: "link", title: "LINK RATE", unit: "Hz", accent: "green", value: fmt(linkRate, 1) },

    { key: "roll", title: "ROLL", unit: "°", accent: "red", value: signed(o?.roll) },
    { key: "pitch", title: "PITCH", unit: "°", accent: "green", value: signed(o?.pitch) },
    { key: "yaw", title: "YAW", unit: "°", accent: "blue", value: signed(o?.yaw) },
    { key: "spin", title: "SPIN (NOSE AXIS)", unit: "°/s", accent: "cyan", value: signed(o?.spin) },
    { key: "tilt", title: "TILT FROM VERTICAL", unit: "°", accent: "amber", value: fmt(o?.tilt) },

    { key: "lat", title: "LATITUDE", unit: "°", accent: "cyan", value: fix ? fmt(v?.GPS_LATITUDE, 4) : "--", small: true },
    { key: "lon", title: "LONGITUDE", unit: "°", accent: "cyan", value: fix ? fmt(v?.GPS_LONGITUDE, 4) : "--", small: true },
    { key: "sats", title: "SATELLITES", unit: "", accent: "amber", value: sats === null ? "--" : String(sats), color: satColor },
    { key: "speed", title: "GROUND SPEED", unit: "m/s", accent: "magenta", value: fix ? fmt(v?.GPS_SPEED) : "--" },
    { key: "dist", title: "DIST FROM HOME", unit: "m", accent: "green", value: fmt(distFromHome) },
  ];

  return (
    <section className="cards" aria-label="Ringkasan telemetri">
      {cards.map((c) => (
        <div key={c.key} className={`tcard ${c.accent}`}>
          <div className="tcard-title">{c.title}</div>
          <div className="tcard-row">
            <span className={`tcard-value mono ${c.small ? "small" : ""}`} style={c.color ? { color: c.color } : undefined}>{c.value}</span>
            {c.unit && <span className="tcard-unit">{c.unit}</span>}
          </div>
        </div>
      ))}
    </section>
  );
}

const signed = (n: number | null | undefined) => {
  const s = fmt(n);
  return s === "—" || s.startsWith("-") ? s : `+${s}`;
};
