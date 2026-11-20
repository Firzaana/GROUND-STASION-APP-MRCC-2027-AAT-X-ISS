import { useEffect, useState } from "react";
import { api } from "../useGroundStation";
import type { Status } from "../types";

type Port = { device: string; description: string };

/** Pilih sumber data: simulator (tanpa hardware) atau port serial RAK3172. */
export function ConnectionBar({ status }: { status: Status | null }) {
  const connected = !!status?.connected;
  const [mode, setMode] = useState<"sim" | "serial">("sim");
  const [ports, setPorts] = useState<Port[]>([]);
  const [port, setPort] = useState("");
  const [radio, setRadio] = useState<"rak3172" | "raw">("rak3172");
  const [baud, setBaud] = useState(115200);
  const [speed, setSpeed] = useState(1);
  const [teamId, setTeamId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => { if (status && !teamId) setTeamId(status.team_id); }, [status, teamId]);

  const loadPorts = async () => {
    try {
      const list = await api<Port[]>("/api/ports");
      setPorts(list);
      if (list.length && !list.some((p) => p.device === port)) setPort(list[0].device);
    } catch (e) { setError((e as Error).message); }
  };
  useEffect(() => { if (mode === "serial") loadPorts(); }, [mode]); // eslint-disable-line react-hooks/exhaustive-deps

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true); setError(null);
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  const connect = () => run(async () => {
    if (teamId !== status?.team_id) {
      await api("/api/config", { method: "PUT", body: JSON.stringify({ team_id: teamId }) });
    }
    await api("/api/connect", { method: "POST", body: JSON.stringify({ mode, port, baud, radio, speed }) });
  });
  const disconnect = () => run(() => api("/api/disconnect", { method: "POST" }));

  return (
    <section className="card connbar" aria-label="Koneksi">
      <label>Team ID
        <input className="mono" value={teamId} disabled={connected} inputMode="numeric" size={6}
          onChange={(e) => setTeamId(e.target.value.trim())} />
      </label>
      <label>Sumber data
        <select value={mode} disabled={connected} onChange={(e) => setMode(e.target.value as "sim" | "serial")}>
          <option value="sim">Simulator (tanpa hardware)</option>
          <option value="serial">Radio lewat port serial</option>
        </select>
      </label>
      {mode === "serial" ? (
        <>
          <label>Port
            <select value={port} disabled={connected} onChange={(e) => setPort(e.target.value)}>
              {ports.length === 0 && <option value="">tidak ada port</option>}
              {ports.map((p) => <option key={p.device} value={p.device}>{p.device} – {p.description}</option>)}
            </select>
          </label>
          <button type="button" disabled={connected} onClick={loadPorts}>Muat ulang port</button>
          <label>Radio
            <select value={radio} disabled={connected} onChange={(e) => setRadio(e.target.value as "rak3172" | "raw")}>
              <option value="rak3172">RAK3172 (AT, LoRa P2P)</option>
              <option value="raw">Teks mentah per baris</option>
            </select>
          </label>
          <label>Baud
            <select value={baud} disabled={connected} onChange={(e) => setBaud(Number(e.target.value))}>
              {[9600, 57600, 115200].map((b) => <option key={b} value={b}>{b}</option>)}
            </select>
          </label>
        </>
      ) : (
        <label>Kecepatan
          <select value={speed} disabled={connected} onChange={(e) => setSpeed(Number(e.target.value))}>
            <option value={1}>1× (waktu nyata)</option>
            <option value={5}>5×</option>
            <option value={20}>20×</option>
          </select>
        </label>
      )}
      {connected
        ? <button type="button" className="danger" disabled={busy} onClick={disconnect}>Putuskan</button>
        : <button type="button" className="primary" disabled={busy || (mode === "serial" && !port)} onClick={connect}>Hubungkan</button>}
      {error && <span className="error" role="alert">{error}</span>}
    </section>
  );
}
