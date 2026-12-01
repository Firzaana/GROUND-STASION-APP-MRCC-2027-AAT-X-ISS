// Footer persis cansatv3.py (PACKETS · GPS · MPU/BMP · MAP), ditambah CSV, STATE, dan suhu
// yang diwajibkan aturan lomba. Catatan firmware terakhir di kanan.
import type { GsEvent, PacketEntry, Status } from "../types";

export function Footer({ status, last, events }: { status: Status | null; last: PacketEntry | null; events: GsEvent[] }) {
  const s = status?.stats;
  const v = last?.values;
  const fix = v?.GPS_LATITUDE != null && v?.GPS_LONGITUDE != null && (v?.GPS_SATS ?? 0) >= 4;
  const mpuOk = v?.ACCEL_R != null;
  const bmpOk = v?.PRESSURE != null;
  const csv = status?.csv_path ? status.csv_path.split(/[\\/]/).pop() : null;
  const note = [...events].reverse().find((e) => e.text.startsWith("< "));
  const temp = s?.temp_status;

  return (
    <footer className="app-footer">
      <span>PACKETS  <b className="mono">{s?.received ?? 0}</b>{s?.lost ? <span className="warn-text">  HILANG {s.lost}</span> : null}</span>
      <span className={fix ? "ok-text" : "bad-text"}>GPS  {fix ? "LOCKED" : "NO FIX"}</span>
      <span className={!last ? "" : mpuOk && bmpOk ? "ok-text" : "bad-text"}>
        MPU {last ? (mpuOk ? "OK" : "FAIL") : "--"}   BMP {last ? (bmpOk ? "OK" : "FAIL") : "--"}
      </span>
      <span>MAP: --</span>
      {status?.connected && status.period_ms < 1000 && (
        <span className="warn-text">LAJU {status.period_ms} ms (LATIHAN)</span>
      )}
      <span>CSV: <b className="mono">{csv ? `${csv} (${status?.csv_rows})` : "--"}</b></span>
      <span>STATE <b className="mono">{v?.STATE ?? "--"}</b>  ECHO <b className="mono">{v?.CMD_ECHO || "--"}</b></span>
      {temp && v?.TEMPERATURE != null && (
        <span className={temp === "aman" ? "ok-text" : temp === "waspada" ? "warn-text" : "bad-text"}>
          SUHU {v.TEMPERATURE.toFixed(1)} °C {temp.toUpperCase()}
        </span>
      )}
      {note && <span className="muted note">{note.text.replace(/^< #?\s*/, "FIRMWARE: ")}</span>}
    </footer>
  );
}
