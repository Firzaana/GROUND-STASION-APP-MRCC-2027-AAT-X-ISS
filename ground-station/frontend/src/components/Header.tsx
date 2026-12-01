// Header persis cansatv3.py: judul + subjudul di kiri, MISSION TIME di tengah, lampu + status di kanan.
import type { PacketEntry, Status } from "../types";

type Props = { online: boolean; status: Status | null; last: PacketEntry | null; now: number };

const STALE_SECONDS = 2.5; // 1 Hz lewat radio: anggap putus kalau 2,5 s tanpa paket

export function Header({ online, status, last, now }: Props) {
  const age = status?.stats?.last_rx_time ? now - status.stats.last_rx_time : null;

  let link: { cls: string; text: string };
  if (!online) link = { cls: "bad", text: "SERVER OFFLINE" };
  else if (!status?.connected) link = { cls: "bad", text: "OFFLINE" };
  else if (age === null || age > STALE_SECONDS) link = { cls: "warn", text: "WAITING FOR DATA" };
  else link = { cls: "ok pulse", text: "LINK ACTIVE" };

  return (
    <header className="app-header">
      <div className="title-box">
        <h1><span className="accent">CANSAT</span> GROUND STATION</h1>
        <div className="sub">LIVE TELEMETRY · ATTITUDE · ALTITUDE · GPS</div>
      </div>
      <div className="clock-box">
        <div className="sub">MISSION TIME</div>
        <div className="clock mono">{last?.values.MISSION_TIME ?? "--:--:--"}</div>
      </div>
      <div className="status-box">
        <span className={`led ${link.cls}`} aria-hidden="true" />
        <span className={`status-text ${link.cls}`}>{link.text}</span>
      </div>
    </header>
  );
}
