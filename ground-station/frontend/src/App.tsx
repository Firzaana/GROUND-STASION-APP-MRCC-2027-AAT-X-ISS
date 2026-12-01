import { useMemo } from "react";
import { CommandPanel } from "./components/CommandPanel";
import { ConnectionBar } from "./components/ConnectionBar";
import { Header } from "./components/Header";
import { AltitudePanel, LinkPanel, LogPanel, PlotsPanel, TelemetryText, TemperaturePanel } from "./components/Panels";
import { packetsOnly, useGroundStation, useNow } from "./useGroundStation";

export default function App() {
  const { online, status, entries, events } = useGroundStation();
  const now = useNow();
  const pkts = useMemo(() => packetsOnly(entries), [entries]);
  const last = pkts.at(-1) ?? null;
  const stats = status?.stats;

  // Semua data tampil sekaligus dalam satu halaman, tanpa tab (aturan G15).
  return (
    <main className="page">
      <Header online={online} status={status} last={last} now={now} />
      <ConnectionBar status={status} />
      <div className="row-grid two">
        <AltitudePanel pkts={pkts} stats={stats} />
        <TemperaturePanel last={last} stats={stats} />
      </div>
      <div className="row-grid two">
        <PlotsPanel pkts={pkts} thresholds={stats?.thresholds} />
        <CommandPanel status={status} lastEcho={last?.values.CMD_ECHO ?? null} />
      </div>
      <div className="row-grid two">
        <TelemetryText last={last} now={now} />
        <LinkPanel stats={stats} events={events} radio={status?.radio ?? null} />
      </div>
      <LogPanel entries={entries} csvPath={status?.csv_path ?? null} csvRows={status?.csv_rows ?? 0} />
    </main>
  );
}
