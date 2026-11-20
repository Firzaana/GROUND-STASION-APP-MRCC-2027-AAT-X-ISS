import type { PacketEntry, Status } from "../types";
import { STATES } from "../types";

type Props = { online: boolean; status: Status | null; last: PacketEntry | null; now: number };

const STALE_SECONDS = 3; // lebih dari 3 detik tanpa paket = data berhenti

export function Header({ online, status, last, now }: Props) {
  const stats = status?.stats;
  const age = stats?.last_rx_time ? now - stats.last_rx_time : null;

  let link: { cls: string; text: string };
  if (!online) link = { cls: "bad", text: "Backend tidak tersambung" };
  else if (!status?.connected) link = { cls: "idle", text: "Belum terhubung ke radio" };
  else if (age === null) link = { cls: "warn", text: "Menunggu paket pertama…" };
  else if (age > STALE_SECONDS) link = { cls: "bad", text: `Data berhenti · ${age.toFixed(0)} s` };
  else link = { cls: "ok", text: `Terhubung · ${status.mode === "sim" ? "Simulator" : status.port} · 1 Hz` };

  const v = last?.values;
  const tStatus = stats?.temp_status;
  const mode = v?.MODE === "S" ? "SIM" : v?.MODE === "F" ? "FLIGHT" : "—";

  return (
    <header className="card header">
      <div className="title">
        <h1>Ground Station CanSat</h1>
        <span className="muted">MRCC · Roket 1 km + CanSat · Team ID <b className="mono">{status?.team_id ?? "—"}</b></span>
      </div>
      <div className={`pill ${link.cls}`}><span className="dot" />{link.text}</div>
      {tStatus && v?.TEMPERATURE != null && (
        <div className={`pill ${tStatus === "aman" ? "ok" : tStatus === "waspada" ? "warn" : "bad"}`}>
          <span className="dot" />Suhu CanSat {v.TEMPERATURE.toFixed(1)} °C · {tStatus[0].toUpperCase() + tStatus.slice(1)}
        </div>
      )}
      <div className="metrics">
        <div><div className="muted">Mission time (UTC)</div><div className="mono big">{v?.MISSION_TIME ?? "--:--:--"}</div></div>
        <div><div className="muted">Mode</div><div className="mono big">{mode}</div></div>
        <div><div className="muted">Paket diterima</div><div className="mono big">{stats?.received ?? 0}</div></div>
        <div><div className="muted">Paket hilang</div><div className="mono big lost">{stats?.lost ?? 0}</div></div>
      </div>
      <ol className="states" aria-label="State flight software">
        {STATES.map((s) => <li key={s} className={v?.STATE === s ? "active" : ""}>{s}</li>)}
        {v && !STATES.includes(v.STATE) && <li className="active">{v.STATE}</li>}
      </ol>
    </header>
  );
}
