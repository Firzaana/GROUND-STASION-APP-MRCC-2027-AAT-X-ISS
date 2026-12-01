import { useState, type ChangeEvent } from "react";
import { api } from "../useGroundStation";
import type { Status } from "../types";

const STATUS_TEXT = { menunggu: "Menunggu CMD_ECHO", terkonfirmasi: "Terkonfirmasi", gagal: "Tidak terkonfirmasi" } as const;

/** Perintah ground station -> CanSat. Setiap perintah dicek lewat CMD_ECHO di paket berikutnya. */
export function CommandPanel({ status, lastEcho }: { status: Status | null; lastEcho: string | null }) {
  const connected = !!status?.connected;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cmd = status?.command;
  const sim = status?.sim;

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const send = (c: string, arg?: string, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    run(() => api("/api/command", { method: "POST", body: JSON.stringify({ cmd: c, arg }) }));
  };
  const loadProfile = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // supaya file yang sama bisa dipilih lagi
    if (!file) return;
    run(async () => {
      const text = await file.text();
      await api("/api/sim/profile", { method: "POST", body: JSON.stringify({ name: file.name, text }) });
    });
  };
  const off = !connected || busy;

  return (
    <section className="card">
      <div className="card-head"><h2>Perintah ke CanSat</h2><span className="muted">Team ID {status?.team_id ?? "—"}</span></div>
      {!connected && <p className="muted">Hubungkan ke CanSat atau simulator dulu untuk mengirim perintah.</p>}

      <div className="cmd-group">
        <div className="muted">Sebelum peluncuran</div>
        <div className="row">
          <button type="button" disabled={off} onClick={() => send("CX", "ON")}>Telemetri ON</button>
          <button type="button" disabled={off} onClick={() => send("CX", "OFF", "Matikan telemetri? CanSat berhenti mengirim data.")}>Telemetri OFF</button>
          <button type="button" disabled={off}
            onClick={() => send("CAL", undefined, "Kalibrasi altitude = 0 hanya saat CanSat di landasan. Nomor paket juga direset. Lanjutkan?")}>
            Kalibrasi altitude = 0
          </button>
          <button type="button" disabled={off} onClick={() => send("ST", "UTC")}>Set waktu (UTC laptop)</button>
          <button type="button" disabled={off} onClick={() => send("ST", "GPS")}>Set waktu dari GPS</button>
        </div>
      </div>

      <div className="cmd-group">
        <div className="muted">Mekanisme (uji manual)</div>
        <div className="row">
          <button type="button" disabled={off} onClick={() => send("MEC", "BUZZER,ON")}>Buzzer ON</button>
          <button type="button" disabled={off} onClick={() => send("MEC", "BUZZER,OFF")}>Buzzer OFF</button>
        </div>
      </div>

      <div className="cmd-group sep">
        <div className="muted">Mode simulasi (tekanan dari CSV panitia, 1 Hz)</div>
        <div className="row">
          <label className={`button ${busy || sim?.running ? "disabled" : ""}`}>
            Pilih file CSV
            <input type="file" accept=".csv,.txt" hidden onChange={loadProfile} disabled={busy || sim?.running} />
          </label>
          <span className="mono muted">{sim?.count ? `${sim.name} · ${sim.count} nilai` : "belum dipilih"}</span>
        </div>
        <div className="row">
          <button type="button" disabled={off} onClick={() => send("SIM", "ENABLE")}>SIM ENABLE</button>
          <button type="button" disabled={off || !sim?.count} onClick={() => send("SIM", "ACTIVATE")}>SIM ACTIVATE</button>
          <button type="button" disabled={off} onClick={() => send("SIM", "DISABLE")}>SIM DISABLE</button>
        </div>
        {sim && sim.sent > 0 && (
          <div className="muted">Tekanan terkirim: <b className="mono">{sim.sent}/{sim.count}</b>{sim.running ? " · berjalan" : ""}</div>
        )}
      </div>

      <div className="tile">
        <div className="muted">CMD_ECHO terakhir dari CanSat</div>
        <div className="mono val">{lastEcho || "—"}</div>
      </div>
      {cmd && (
        <div className="row">
          <span className="mono">{cmd.line}</span>
          <span className={`chip ${cmd.status}`}>{STATUS_TEXT[cmd.status]}</span>
          {cmd.tries > 1 && <span className="muted">dikirim {cmd.tries}×</span>}
        </div>
      )}
      {error && <span className="error" role="alert">{error}</span>}
    </section>
  );
}
