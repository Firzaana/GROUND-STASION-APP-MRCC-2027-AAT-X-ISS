// Panel-panel dashboard. Semua data berasal dari paket yang diterima; tidak ada angka karangan.
import { useState } from "react";
import { api, fmt } from "../useGroundStation";
import type { Entry, GsEvent, PacketEntry, Stats, Thresholds, Values } from "../types";
import { LineChart } from "./LineChart";

const ACCENT = "#1D4ED8";
const AXIS = { r: "#1D4ED8", p: "#C2410C", y: "#4B5563" };

const col = (pkts: PacketEntry[], key: keyof Values) =>
  pkts.map((p) => (typeof p.values[key] === "number" ? (p.values[key] as number) : null));

function Tile({ label, value, big }: { label: string; value: string; big?: boolean }) {
  return (
    <div className="tile">
      <div className="muted">{label}</div>
      <div className={`mono ${big ? "huge" : "val"}`}>{value}</div>
    </div>
  );
}

// ---------- Altitude ----------
export function AltitudePanel({ pkts, stats }: { pkts: PacketEntry[]; stats?: Stats }) {
  const last = pkts.at(-1)?.values;
  const rate = stats?.descent_rate;
  return (
    <section className="card">
      <div className="card-head"><h2>Altitude</h2><span className="muted">BME280 · relatif ke landasan</span></div>
      <div className="tiles">
        <Tile label="Altitude" value={`${fmt(last?.ALTITUDE)} m`} big />
        <Tile label={rate !== null && rate !== undefined && rate < 0 ? "Kec. naik" : "Kec. turun"}
          value={`${fmt(rate === null || rate === undefined ? null : Math.abs(rate))} m/s`} />
        <Tile label="Puncak" value={`${fmt(stats?.apogee)} m`} />
      </div>
      <LineChart series={[{ values: col(pkts, "ALTITUDE"), color: ACCENT }]} height={220} showAxis markMax
        ariaLabel="Grafik altitude terhadap waktu" />
    </section>
  );
}

// ---------- Grafik real time ----------
export function PlotsPanel({ pkts, thresholds }: { pkts: PacketEntry[]; thresholds?: Thresholds }) {
  const last = pkts.at(-1)?.values;
  const plots: { title: string; value: string; series: { values: (number | null)[]; color: string }[]; th?: number }[] = [
    { title: "Tegangan baterai", value: `${fmt(last?.VOLTAGE)} V`, series: [{ values: col(pkts, "VOLTAGE"), color: ACCENT }] },
    { title: "Arus baterai", value: `${fmt(last?.CURRENT, 2)} A`, series: [{ values: col(pkts, "CURRENT"), color: ACCENT }] },
    { title: "Percepatan R/P/Y", value: "m/s²", series: [
      { values: col(pkts, "ACCEL_R"), color: AXIS.r }, { values: col(pkts, "ACCEL_P"), color: AXIS.p },
      { values: col(pkts, "ACCEL_Y"), color: AXIS.y }] },
    { title: "Laju rotasi R/P/Y", value: "°/s", series: [
      { values: col(pkts, "GYRO_R"), color: AXIS.r }, { values: col(pkts, "GYRO_P"), color: AXIS.p },
      { values: col(pkts, "GYRO_Y"), color: AXIS.y }] },
    { title: "Suhu (TMP117)", value: `${fmt(last?.TEMPERATURE)} °C`, series: [{ values: col(pkts, "TEMPERATURE"), color: ACCENT }],
      th: thresholds?.warn_high },
    { title: "Tekanan (BME280)", value: `${fmt(last?.PRESSURE)} kPa`, series: [{ values: col(pkts, "PRESSURE"), color: ACCENT }] },
    { title: "Kelembaban (BME280)", value: `${fmt(last?.HUMIDITY, 0)} %RH`, series: [{ values: col(pkts, "HUMIDITY"), color: ACCENT }] },
  ];
  return (
    <section className="card">
      <div className="card-head"><h2>Grafik real time</h2><span className="muted">satuan SI · ±15 menit terakhir</span></div>
      <div className="plots">
        {plots.map((p) => (
          <div key={p.title} className="plot">
            <div className="plot-head"><span className="muted">{p.title}</span><span className="mono val nowrap">{p.value}</span></div>
            <LineChart series={p.series} height={80} ariaLabel={`Grafik ${p.title}`}
              threshold={p.th !== undefined ? { value: p.th, color: "#C2410C" } : undefined} />
            {p.th !== undefined && <div className="th-note">- - - batas waspada {p.th} °C</div>}
          </div>
        ))}
      </div>
      <div className="legend">
        <span><i style={{ background: AXIS.r }} />Roll</span>
        <span><i style={{ background: AXIS.p }} />Pitch</span>
        <span><i style={{ background: AXIS.y }} />Yaw</span>
      </div>
    </section>
  );
}

// ---------- Telemetri lengkap ----------
const TEXT_FIELDS: [string, (v: Values) => string][] = [
  ["TEAM_ID", (v) => v.TEAM_ID], ["MISSION_TIME", (v) => v.MISSION_TIME],
  ["PACKET_COUNT", (v) => String(v.PACKET_COUNT)], ["MODE", (v) => v.MODE], ["STATE", (v) => v.STATE],
  ["ALTITUDE", (v) => `${fmt(v.ALTITUDE)} m`], ["TEMPERATURE", (v) => `${fmt(v.TEMPERATURE)} °C`],
  ["PRESSURE", (v) => `${fmt(v.PRESSURE)} kPa`], ["VOLTAGE", (v) => `${fmt(v.VOLTAGE)} V`],
  ["GYRO_R/P/Y", (v) => `${fmt(v.GYRO_R)} / ${fmt(v.GYRO_P)} / ${fmt(v.GYRO_Y)} °/s`],
  ["ACCEL_R/P/Y", (v) => `${fmt(v.ACCEL_R, 2)} / ${fmt(v.ACCEL_P, 2)} / ${fmt(v.ACCEL_Y, 2)} m/s²`],
  ["MAG_R/P/Y", (v) => `${fmt(v.MAG_R, 2)} / ${fmt(v.MAG_P, 2)} / ${fmt(v.MAG_Y, 2)} G`],
  ["GPS_TIME", (v) => v.GPS_TIME ?? "—"], ["GPS_ALTITUDE", (v) => `${fmt(v.GPS_ALTITUDE)} m`],
  ["GPS_LAT / LON", (v) => `${fmt(v.GPS_LATITUDE, 4)} / ${fmt(v.GPS_LONGITUDE, 4)}`],
  ["GPS_SATS", (v) => (v.GPS_SATS ?? "—").toString()], ["CMD_ECHO", (v) => v.CMD_ECHO ?? "—"],
];
const EXTRA_FIELDS: [string, (v: Values) => string][] = [
  ["CURRENT", (v) => `${fmt(v.CURRENT, 2)} A`], ["HUMIDITY", (v) => `${fmt(v.HUMIDITY, 0)} %RH`],
  ["GPS_SPEED", (v) => `${fmt(v.GPS_SPEED)} m/s`], ["GPS_HEADING", (v) => `${fmt(v.GPS_HEADING, 0)}°`],
];

export function TelemetryText({ last, now }: { last: PacketEntry | null; now: number }) {
  const v = last?.values;
  return (
    <section className="card">
      <div className="card-head">
        <h2>Telemetri lengkap (teks)</h2>
        <span className="muted">{last ? `paket terakhir · ${Math.max(0, now - last.time).toFixed(1)} s lalu` : "belum ada paket"}</span>
      </div>
      {v ? (
        <div className="fields mono">
          {TEXT_FIELDS.map(([k, f]) => <div key={k}><span className="muted">{k}</span> <b>{f(v)}</b></div>)}
          <div className="fields-sep">Field tambahan tim (setelah ",," di akhir paket)</div>
          {EXTRA_FIELDS.map(([k, f]) => <div key={k}><span className="muted">{k}</span> <b>{f(v)}</b></div>)}
        </div>
      ) : <p className="muted">Hubungkan simulator atau radio untuk melihat data.</p>}
      {last && last.warnings.length > 0 && <p className="warn-text">Peringatan paket: {last.warnings.join("; ")}</p>}
    </section>
  );
}

// ---------- Link & sensor ----------
const RADIO_LABEL = {
  sim: "Simulator",
  rak3172: "RAK3172 · LoRa 921.5 MHz",
  raw: "Radio teks (mis. E32) · RSSI/SNR tidak dilaporkan",
} as const;

export function LinkPanel({ stats, events, radio }: { stats?: Stats; events: GsEvent[]; radio: keyof typeof RADIO_LABEL | null }) {
  const noSignalInfo = radio === "raw";
  return (
    <section className="card">
      <div className="card-head"><h2>Link &amp; sensor</h2><span className="muted">{radio ? RADIO_LABEL[radio] : "belum terhubung"}</span></div>
      <div className="tiles three">
        <Tile label="RSSI" value={noSignalInfo ? "n/a" : `${fmt(stats?.rssi, 0)} dBm`} />
        <Tile label="SNR" value={noSignalInfo ? "n/a" : `${fmt(stats?.snr, 0)} dB`} />
        <Tile label="Packet loss" value={`${fmt(stats?.loss_percent)}%`} />
      </div>
      <div className="muted">Paket rusak/ditolak: <b className="mono">{stats?.rejected ?? 0}</b></div>
      <div className="events" aria-label="Catatan radio">
        {events.slice(-5).reverse().map((e, i) => (
          <div key={i} className={`event ${e.level}`}>
            <span className="mono">{new Date(e.time * 1000).toLocaleTimeString("id-ID")}</span> {e.text}
          </div>
        ))}
      </div>
    </section>
  );
}

// ---------- Monitoring suhu ----------
const STATUS_LABEL = { aman: "Aman", waspada: "Waspada", bahaya: "Bahaya" } as const;

export function TemperaturePanel({ last, stats }: { last: PacketEntry | null; stats?: Stats }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState<Thresholds | null>(null);
  const [error, setError] = useState<string | null>(null);
  const th = stats?.thresholds;
  const t = last?.values.TEMPERATURE ?? null;
  const st = stats?.temp_status;

  // skala: -20..70 °C dipetakan ke 0..100%
  const pos = (v: number) => `${Math.min(100, Math.max(0, ((v + 20) / 90) * 100))}%`;

  const save = async () => {
    if (!draft) return;
    try {
      await api("/api/config", { method: "PUT", body: JSON.stringify({ thresholds: draft }) });
      setEditing(false); setError(null);
    } catch (e) { setError((e as Error).message); }
  };

  return (
    <section className="card">
      <div className="card-head"><h2>Monitoring suhu CanSat</h2><span className="muted">TMP117 · di dalam CanSat</span></div>
      <div className="temp-now">
        <span className="mono huge">{fmt(t)} °C</span>
        {st && <span className={`chip ${st}`}>{STATUS_LABEL[st]}</span>}
      </div>
      <div className="tiles three">
        <Tile label="Min" value={`${fmt(stats?.temp_min)} °C`} />
        <Tile label="Maks" value={`${fmt(stats?.temp_max)} °C`} />
        <Tile label="Laju" value={`${fmt(stats?.temp_rate)} °C/mnt`} />
      </div>
      {th && (
        <div>
          <div className="muted">Batas (usulan awal, bisa diatur)</div>
          <div className="scale" role="img"
            aria-label={`Bahaya di bawah ${th.danger_low}, waspada sampai ${th.warn_low}, aman sampai ${th.warn_high}, waspada sampai ${th.danger_high}, bahaya di atasnya`}>
            <div className="seg bahaya" style={{ left: 0, width: pos(th.danger_low) }} />
            <div className="seg waspada" style={{ left: pos(th.danger_low), width: `calc(${pos(th.warn_low)} - ${pos(th.danger_low)})` }} />
            <div className="seg aman" style={{ left: pos(th.warn_low), width: `calc(${pos(th.warn_high)} - ${pos(th.warn_low)})` }} />
            <div className="seg waspada" style={{ left: pos(th.warn_high), width: `calc(${pos(th.danger_high)} - ${pos(th.warn_high)})` }} />
            <div className="seg bahaya" style={{ left: pos(th.danger_high), right: 0 }} />
            {t !== null && <div className="marker" style={{ left: pos(t) }} />}
          </div>
          <div className="scale-labels">
            {[th.danger_low, th.warn_low, th.warn_high, th.danger_high].map((v, i) => (
              <span key={i} style={{ left: pos(v) }}>{v}</span>
            ))}
          </div>
        </div>
      )}
      {editing && draft ? (
        <div className="th-form">
          {([["danger_low", "Bahaya bawah"], ["warn_low", "Waspada bawah"], ["warn_high", "Waspada atas"], ["danger_high", "Bahaya atas"]] as const).map(([k, label]) => (
            <label key={k}>{label} (°C)
              <input type="number" value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: Number(e.target.value) })} />
            </label>
          ))}
          <div className="row">
            <button type="button" className="primary" onClick={save}>Simpan</button>
            <button type="button" onClick={() => setEditing(false)}>Batal</button>
          </div>
          {error && <span className="error" role="alert">{error}</span>}
        </div>
      ) : (
        <div className="row spread">
          <span className="muted">Panas berlebih mengganggu radio &amp; baterai.</span>
          <button type="button" disabled={!th} onClick={() => { setDraft(th ?? null); setEditing(true); }}>Atur batas</button>
        </div>
      )}
    </section>
  );
}

// ---------- Log paket & CSV ----------
export function LogPanel({ entries, csvPath, csvRows }: { entries: Entry[]; csvPath: string | null; csvRows: number }) {
  const rows = entries.slice(-12).reverse();
  const name = csvPath ? csvPath.split(/[\\/]/).pop() : null;
  return (
    <section className="card">
      <div className="card-head">
        <h2>Log paket &amp; file CSV</h2>
        <div className="row">
          <span className="mono muted" title={csvPath ?? ""}>{name ? `${name} · ${csvRows} baris · tersimpan otomatis` : "CSV belum dibuat"}</span>
          <a className={`button ${name ? "" : "disabled"}`} href={name ? "/api/csv" : undefined} download={name ?? undefined}>
            Unduh CSV (untuk USB juri)
          </a>
        </div>
      </div>
      <div className="table-wrap">
        <table className="mono">
          <thead>
            <tr><th>PACKET</th><th>TIME</th><th>STATE</th><th>ALT (m)</th><th>V (V)</th><th>GYRO R/P/Y</th><th>SATS</th><th>RSSI</th><th>Cek</th></tr>
          </thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={9} className="muted">Belum ada paket.</td></tr>}
            {rows.map((e) => e.kind === "missing" ? (
              <tr key={`m${e.count}-${e.time}`} className="missing">
                <td>{e.count}</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td><td className="bad-text">HILANG</td>
              </tr>
            ) : (
              <tr key={`p${e.values.PACKET_COUNT}-${e.time}`}>
                <td>{e.values.PACKET_COUNT}</td><td>{e.values.MISSION_TIME}</td><td>{e.values.STATE}</td>
                <td>{fmt(e.values.ALTITUDE)}</td><td>{fmt(e.values.VOLTAGE)}</td>
                <td>{fmt(e.values.GYRO_R, 0)} / {fmt(e.values.GYRO_P, 0)} / {fmt(e.values.GYRO_Y, 0)}</td>
                <td>{e.values.GPS_SATS ?? "—"}</td><td>{fmt(e.rssi, 0)}</td>
                <td className={e.warnings.length ? "warn-text" : "ok-text"}>{e.warnings.length ? "PERIKSA" : "OK"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
