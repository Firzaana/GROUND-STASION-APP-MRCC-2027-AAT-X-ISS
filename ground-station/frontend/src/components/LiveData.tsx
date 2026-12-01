// Panel kanan persis cansatv3.py: "LIVE DATA · TELEMETRY / GPS" dengan dua tab,
// TELEMETRY (gyroscope di atas, altitude di bawah) dan GPS TRACK.
import { useMemo, useState } from "react";
import type { Series } from "./LineChart";
import type { PacketEntry } from "../types";
import { GpsTrackView, type Fix } from "./GpsTrack";
import { LineChart } from "./LineChart";

const AX = { x: "#B91C1C", y: "#15803D", z: "#1D4ED8" };

type Props = {
  pkts: PacketEntry[];
  track: Fix[];
  home: Fix | null;
  last: PacketEntry | null;
};

export function LiveData({ pkts, track, home, last }: Props) {
  const [tab, setTab] = useState<"tel" | "gps">("tel");
  // GPS altitude (MSL) dibuat relatif ke fix pertama supaya sebanding dengan altitude barometer
  // Disimpan (memo) supaya grafik hanya dihitung ulang saat ada paket baru, bukan tiap detik jam berjalan.
  const { gyro, alt } = useMemo(() => {
    const col = (f: (p: PacketEntry) => number | null) => pkts.map(f);
    const gps0 = pkts.find((p) => p.values.GPS_ALTITUDE != null)?.values.GPS_ALTITUDE ?? null;
    const gyro: Series[] = [
      { values: col((p) => p.values.GYRO_R), color: AX.x },
      { values: col((p) => p.values.GYRO_P), color: AX.y },
      { values: col((p) => p.values.GYRO_Y), color: AX.z },
    ];
    const alt: Series[] = [
      { values: col((p) => p.values.ALTITUDE), color: "var(--cyan)" },
      { values: col((p) => (p.values.GPS_ALTITUDE != null && gps0 != null ? p.values.GPS_ALTITUDE - gps0 : null)),
        color: "var(--amber)", dash: "6 4" },
    ];
    return { gyro, alt };
  }, [pkts]);

  return (
    <section className="panel live-panel">
      <div className="panel-head green"><h2>LIVE DATA · TELEMETRY / GPS</h2></div>
      <div className="tabs" role="tablist" aria-label="Live data">
        <button type="button" role="tab" aria-selected={tab === "tel"} className={tab === "tel" ? "on" : ""} onClick={() => setTab("tel")}>TELEMETRY</button>
        <button type="button" role="tab" aria-selected={tab === "gps"} className={tab === "gps" ? "on" : ""} onClick={() => setTab("gps")}>GPS TRACK</button>
      </div>

      {tab === "tel" ? (
        <div role="tabpanel" className="tab-body">
          <div className="chart-block">
            <div className="chart-title" style={{ color: "var(--cyan)" }}>GYROSCOPE <span className="unit">°/s</span></div>
            <LineChart height={118} showAxis ariaLabel="Grafik gyroscope tiga sumbu"
              series={gyro} />
            <div className="legend">
              <span><i style={{ background: AX.x }} />X</span>
              <span><i style={{ background: AX.y }} />Y</span>
              <span><i style={{ background: AX.z }} />Z</span>
            </div>
          </div>
          <div className="chart-block">
            <div className="chart-title" style={{ color: "var(--green)" }}>ALTITUDE <span className="unit">m</span></div>
            <LineChart height={118} showAxis markMax ariaLabel="Grafik altitude barometer dan GPS"
              series={alt} />
            <div className="legend">
              <span><i style={{ background: "var(--cyan)" }} />BARO</span>
              <span><i className="dash" style={{ borderColor: "var(--amber)" }} />GPS</span>
            </div>
          </div>
        </div>
      ) : (
        <div role="tabpanel" className="tab-body">
          <GpsTrackView track={track} home={home} sats={last?.values.GPS_SATS ?? null}
            speed={last?.values.GPS_SPEED ?? null} heading={last?.values.GPS_HEADING ?? null} />
        </div>
      )}
    </section>
  );
}
