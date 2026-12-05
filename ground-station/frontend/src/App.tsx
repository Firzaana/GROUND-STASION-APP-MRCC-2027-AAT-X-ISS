// Tata letak mengikuti cansatv3.py (header, bar koneksi, 15 kartu, panel 3D + live data, footer),
// ditambah panel wajib lomba (perintah, suhu, grafik sensor, telemetri teks, log CSV).
// Catatan: panel LIVE DATA memakai tab seperti versi Python, padahal aturan AAS G15 melarang tab (lihat docs/status.md).
import { useMemo, useState } from "react";
import { Cards } from "./components/Cards";
import { CommandPanel } from "./components/CommandPanel";
import { ConnectionBar } from "./components/ConnectionBar";
import { Footer } from "./components/Footer";
import type { Fix } from "./components/GpsTrack";
import { Header } from "./components/Header";
import { LiveData } from "./components/LiveData";
import { LinkPanel, LogPanel, PlotsPanel, TelemetryText, TemperaturePanel } from "./components/Panels";
import { Rocket3D } from "./components/Rocket3D";
import type { PacketEntry } from "./types";
import { packetsOnly, useGroundStation, useNow } from "./useGroundStation";

const MIN_SATS = 4;

const MAX_CHART_POINTS = 750;

/** Grafik cukup ±750 titik: di mode 20 ms (3000 paket) diambil tiap paket ke-k, ditambah paket terakhir. */
const thin = (pkts: PacketEntry[]) => {
  const k = Math.ceil(pkts.length / MAX_CHART_POINTS);
  if (k <= 1) return pkts;
  const out = pkts.filter((p) => (p.values.PACKET_COUNT ?? 0) % k === 0);
  const last = pkts[pkts.length - 1];
  if (out[out.length - 1] !== last) out.push(last);
  return out;
};

const goodFix = (p: PacketEntry) => {
  const { GPS_LATITUDE: lat, GPS_LONGITUDE: lon, GPS_SATS: sats } = p.values;
  return lat != null && lon != null && (sats ?? 0) >= MIN_SATS && !(lat === 0 && lon === 0);
};

const distance = (a: Fix, b: Fix) =>
  Math.hypot((a.lon - b.lon) * 111320 * Math.cos((b.lat * Math.PI) / 180), (a.lat - b.lat) * 110540);

export default function App() {
  const { online, status, entries, events } = useGroundStation();
  const now = useNow();
  const [homeAfter, setHomeAfter] = useState(0);   // SET HOME: home = fix bagus berikutnya
  const [trackAfter, setTrackAfter] = useState(0); // CLEAR TRACK
  const [graphAfter, setGraphAfter] = useState(0); // CLEAR GRAPH

  const all = useMemo(() => packetsOnly(entries), [entries]);
  const pkts = useMemo(() => thin(all.filter((p) => p.time >= graphAfter)), [all, graphAfter]);
  const last = all.at(-1) ?? null;
  const stats = status?.stats;

  const gps = useMemo(() => {
    const homePkt = all.find((p) => p.time >= homeAfter && goodFix(p));
    const home: Fix | null = homePkt ? { lat: homePkt.values.GPS_LATITUDE!, lon: homePkt.values.GPS_LONGITUDE! } : null;
    const track: Fix[] = [];
    for (const p of all) {
      if (p.time < Math.max(homeAfter, trackAfter) || !goodFix(p)) continue;
      const f = { lat: p.values.GPS_LATITUDE!, lon: p.values.GPS_LONGITUDE! };
      const prev = track.at(-1);
      if (!prev || prev.lat !== f.lat || prev.lon !== f.lon) track.push(f);
    }
    return { home, track };
  }, [all, homeAfter, trackAfter]);

  const cur = gps.track.at(-1) ?? null;
  const dist = cur && gps.home ? distance(cur, gps.home) : null;
  const linkRate = status?.connected ? all.filter((p) => p.time > now - 5).length / 5 : null;
  const o = last?.orientation;
  const smooth = (status?.period_ms ?? 1000) >= 1000; // efek halus hanya untuk laju 1 Hz

  return (
    <>
      <Header online={online} status={status} last={last} now={now} />
      <main className="page">
        <ConnectionBar status={status}
          onSetHome={() => setHomeAfter(Date.now() / 1000)}
          onClearTrack={() => setTrackAfter(Date.now() / 1000)}
          onClearGraph={() => setGraphAfter(Date.now() / 1000)} />
        <Cards last={last} linkRate={linkRate} distFromHome={dist} smooth={smooth} />

        <div className="main-grid">
          <section className="panel">
            <div className="panel-head cyan"><h2>ATTITUDE · 3D ORIENTATION</h2></div>
            <div className="rocket-wrap">
              <span className="ref-note">REF: UP = +Z (NOSE UP)</span>
              <Rocket3D roll={o?.roll ?? 0} pitch={o?.pitch ?? 0} yaw={o?.yaw ?? 0} height={340} smooth={smooth} />
            </div>
          </section>
          <LiveData pkts={pkts} track={gps.track} home={gps.home} last={last} />
        </div>

        {/* Di bawah layar utama: panel yang diwajibkan aturan lomba (tidak ada di versi Python). */}
        <h2 className="section-title">PANEL LOMBA · PERINTAH, SUHU, SENSOR, LOG CSV</h2>
        <div className="row-grid two">
          <CommandPanel status={status} lastEcho={last?.values.CMD_ECHO ?? null} />
          <div className="stack">
            <TemperaturePanel last={last} stats={stats} />
            <LinkPanel stats={stats} events={events} radio={status?.radio ?? null} />
          </div>
        </div>
        <PlotsPanel pkts={pkts} thresholds={stats?.thresholds} />
        <TelemetryText last={last} now={now} />
        <LogPanel entries={entries} csvPath={status?.csv_path ?? null} csvRows={status?.csv_rows ?? 0} />
      </main>
      <Footer status={status} last={last} events={events} />
    </>
  );
}
