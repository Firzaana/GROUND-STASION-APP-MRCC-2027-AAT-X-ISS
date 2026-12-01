// Bentuk data yang dikirim backend (gs/app.py) lewat WebSocket.

export type Values = {
  TEAM_ID: string;
  MISSION_TIME: string;
  PACKET_COUNT: number;
  MODE: string;
  STATE: string;
  ALTITUDE: number | null;
  TEMPERATURE: number | null;
  PRESSURE: number | null;
  VOLTAGE: number | null;
  GYRO_R: number | null;
  GYRO_P: number | null;
  GYRO_Y: number | null;
  ACCEL_R: number | null;
  ACCEL_P: number | null;
  ACCEL_Y: number | null;
  MAG_R: number | null;
  MAG_P: number | null;
  MAG_Y: number | null;
  GPS_TIME: string | null;
  GPS_ALTITUDE: number | null;
  GPS_LATITUDE: number | null;
  GPS_LONGITUDE: number | null;
  GPS_SATS: number | null;
  CMD_ECHO: string | null;
  CURRENT: number | null;
  HUMIDITY: number | null;
  GPS_SPEED: number | null;
  GPS_HEADING: number | null;
};

export type Orientation = {
  roll: number;
  pitch: number;
  yaw: number;
  gforce: number;
  tilt: number | null;
  spin: number | null; // °/s di sumbu hidung
};

export type PacketEntry = {
  kind: "packet";
  values: Values;
  rssi: number | null;
  snr: number | null;
  time: number;
  warnings: string[];
  orientation: Orientation | null;
};

export type MissingEntry = { kind: "missing"; count: number; time: number };
export type Entry = PacketEntry | MissingEntry;

export type Thresholds = {
  warn_high: number;
  danger_high: number;
  warn_low: number;
  danger_low: number;
};

export type Stats = {
  received: number;
  lost: number;
  rejected: number;
  loss_percent: number | null;
  apogee: number | null;
  descent_rate: number | null;
  temp_min: number | null;
  temp_max: number | null;
  temp_rate: number | null;
  temp_status: "aman" | "waspada" | "bahaya" | null;
  thresholds: Thresholds;
  rssi: number | null;
  snr: number | null;
  last_rx_time: number | null;
};

export type CommandState = {
  line: string;
  echo: string;
  status: "menunggu" | "terkonfirmasi" | "gagal";
  tries: number;
  sent_at: number;
};

export type SimState = { name: string | null; count: number; sent: number; running: boolean };

export type Status = {
  connected: boolean;
  mode: "sim" | "serial" | null;
  port: string | null;
  radio: "sim" | "rak3172" | "raw" | null;
  period_ms: number; // selang antar paket: 1000 = lomba (1 Hz), 20 = latihan
  team_id: string;
  command: CommandState | null;
  sim: SimState;
  csv_path: string | null;
  csv_rows: number;
  stats: Stats;
};

export type GsEvent = { time: number; level: "info" | "warn" | "error"; text: string };

export const STATES = ["LAUNCH_PAD", "ASCENT", "APOGEE", "DESCENT", "RELEASE", "LANDED"];
