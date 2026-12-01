// Bar koneksi persis cansatv3.py:
//   kiri : PORT [pilihan] [⟳] [CONNECT] [DISCONNECT]
//   kanan: [DOWNLOAD MAP] [SET HOME] [CLEAR TRACK] [CLEAR GRAPH] [RESET YAW]
// Pengaturan tambahan versi web (radio, baud, Team ID, kecepatan simulator) ada di tombol ⚙,
// tertutup secara bawaan supaya tampilan sama dengan versi Python.
import { useEffect, useState } from "react";
import { api } from "../useGroundStation";
import type { Status } from "../types";

type Port = { device: string; description: string };
type Props = { status: Status | null; onSetHome: () => void; onClearTrack: () => void; onClearGraph: () => void };

export function ConnectionBar({ status, onSetHome, onClearTrack, onClearGraph }: Props) {
  const connected = !!status?.connected;
  const [ports, setPorts] = useState<Port[]>([]);
  const [port, setPort] = useState("");
  const [radio, setRadio] = useState<"raw" | "rak3172">("raw");
  const [baud, setBaud] = useState(115200);
  const [speed, setSpeed] = useState(1);
  const [periodMs, setPeriodMs] = useState<1000 | 20>(1000);
  const [teamId, setTeamId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isSim = port === "__sim";

  useEffect(() => { if (status && !teamId) setTeamId(status.team_id); }, [status, teamId]);

  const loadPorts = async () => {
    try {
      const list = await api<Port[]>("/api/ports");
      setPorts(list);
      if (!port || (port !== "__sim" && !list.some((p) => p.device === port))) {
        // port Bluetooth bawaan Windows bukan ESP/radio; kalau tidak ada port lain, pilih simulator
        const usb = list.filter((p) => !/bluetooth/i.test(p.description));
        setPort(usb.find((p) => p.device === "COM5")?.device ?? usb[0]?.device ?? "__sim");
      }
    } catch (e) { setError((e as Error).message); }
  };
  useEffect(() => { loadPorts(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const connect = () => run(async () => {
    if (teamId && teamId !== status?.team_id) {
      await api("/api/config", { method: "PUT", body: JSON.stringify({ team_id: teamId }) });
    }
    await api("/api/connect", {
      method: "POST",
      body: JSON.stringify({ mode: isSim ? "sim" : "serial", port: isSim ? null : port, baud, radio, speed,
        period_ms: isSim ? periodMs : 1000 }),
    });
  });

  return (
    <section className="connbar" aria-label="Koneksi">
      <label className="inline">PORT
        <select value={port} disabled={connected} onChange={(e) => setPort(e.target.value)} className="mono">
          {ports.map((p) => <option key={p.device} value={p.device}>{p.device}{/bluetooth/i.test(p.description) ? " (Bluetooth)" : ""}</option>)}
          <option value="__sim">SIMULATOR</option>
        </select>
      </label>
      <button type="button" className="ghost icon" disabled={connected} onClick={loadPorts} aria-label="Muat ulang daftar port" title="Muat ulang daftar port">⟳</button>
      <details className="settings">
        <summary className="button ghost icon" aria-label="Pengaturan koneksi" title="Pengaturan koneksi">⚙</summary>
        <div className="settings-pop">
          <label>Team ID
            <input className="mono" value={teamId} disabled={connected} inputMode="numeric" onChange={(e) => setTeamId(e.target.value.trim())} />
          </label>
          <label>Radio
            <select value={radio} disabled={connected} onChange={(e) => setRadio(e.target.value as "raw" | "rak3172")}>
              <option value="raw">Teks per baris (E32 / USB)</option>
              <option value="rak3172">RAK3172 (AT)</option>
            </select>
          </label>
          <label>Baud
            <select value={baud} disabled={connected} onChange={(e) => setBaud(Number(e.target.value))}>
              {[9600, 57600, 115200].map((b) => <option key={b} value={b}>{b}</option>)}
            </select>
          </label>
          <label>Laju data simulator
            <select value={periodMs} disabled={connected} onChange={(e) => setPeriodMs(Number(e.target.value) as 1000 | 20)}>
              <option value={1000}>1 Hz (sama dengan lomba)</option>
              <option value={20}>20 ms · 50 paket/detik (latihan & kalibrasi)</option>
            </select>
          </label>
          <label>Kecepatan simulator
            <select value={speed} disabled={connected} onChange={(e) => setSpeed(Number(e.target.value))}>
              <option value={1}>1×</option><option value={5}>5×</option><option value={20}>20×</option>
            </select>
          </label>
        </div>
      </details>
      <button type="button" className="primary" disabled={busy || connected || !port} onClick={connect}>CONNECT</button>
      <button type="button" className="danger" disabled={busy || !connected}
        onClick={() => run(() => api("/api/disconnect", { method: "POST" }))}>DISCONNECT</button>
      {error && <span className="error" role="alert">{error}</span>}

      <div className="connbar-right">
        <button type="button" className="ghost" disabled
          title="Belum tersedia: tile OpenStreetMap tidak boleh diunduh untuk offline. Peta perlu dibuat dari data OSM sendiri.">
          DOWNLOAD MAP
        </button>
        <button type="button" className="ghost" onClick={onSetHome}>SET HOME</button>
        <button type="button" className="ghost" onClick={onClearTrack}>CLEAR TRACK</button>
        <button type="button" className="ghost" onClick={onClearGraph}>CLEAR GRAPH</button>
        <button type="button" className="ghost" disabled={!connected}
          onClick={() => run(() => api("/api/orientation/reset-yaw", { method: "POST" }))}>RESET YAW</button>
      </div>
    </section>
  );
}
