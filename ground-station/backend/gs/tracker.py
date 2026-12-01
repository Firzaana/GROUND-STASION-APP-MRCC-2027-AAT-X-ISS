"""Statistik yang dihitung ground station dari aliran paket (bukan dikirim CanSat)."""
from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass

from .packet import Packet


@dataclass
class TempThresholds:
    """Batas suhu di dalam CanSat (°C). Nilai awal = usulan, belum hasil uji."""
    warn_high: float = 45.0
    danger_high: float = 60.0
    warn_low: float = 0.0
    danger_low: float = -10.0


def temp_status(t: float | None, th: TempThresholds) -> str | None:
    if t is None:
        return None
    if t > th.danger_high or t < th.danger_low:
        return "bahaya"
    if t > th.warn_high or t < th.warn_low:
        return "waspada"
    return "aman"


class Tracker:
    def __init__(self, thresholds: TempThresholds | None = None):
        self.thresholds = thresholds or TempThresholds()
        self.reset()

    def reset(self, period: float = 1.0) -> None:
        self.period = period       # selang antar paket (detik): 1,0 lomba, 0,02 latihan
        self.received = 0          # paket yang benar-benar sampai (aturan G16)
        self.lost = 0              # dari lompatan PACKET_COUNT
        self.rejected = 0          # paket rusak (gagal di-parse)
        self.last_count: int | None = None
        # (PACKET_COUNT, altitude): 3 paket pada 1 Hz, +-2 detik pada laju lebih rapat
        self._alts: deque[tuple[int, float]] = deque(maxlen=max(3, round(2 / period) + 1))
        self.apogee: float | None = None
        self.descent_rate: float | None = None
        self.temp_min: float | None = None
        self.temp_max: float | None = None
        self._temps: deque[tuple[float, float]] = deque()  # (waktu, suhu) 60 detik terakhir
        self.temp_rate: float | None = None  # °C per menit
        self.rssi: int | None = None
        self.snr: int | None = None
        self.last_rx_time: float | None = None

    def on_packet(self, pkt: Packet, now: float, rssi: int | None = None,
                  snr: int | None = None) -> list[int]:
        """Catat paket; kembalikan daftar PACKET_COUNT yang hilang sebelum paket ini."""
        v = pkt.values
        count = pkt.count
        missing: list[int] = []
        if self.last_count is not None and count > self.last_count + 1:
            self.lost += count - self.last_count - 1
            # tampilkan paling banyak 20 baris HILANG supaya log tidak banjir
            missing = list(range(max(self.last_count + 1, count - 20), count))
        if self.last_count is not None and count <= self.last_count:
            self._alts.clear()  # penghitung direset: jangan hitung kecepatan lintas reset
        self.received += 1
        self.rssi, self.snr, self.last_rx_time = rssi, snr, now

        alt = v.get("ALTITUDE")
        if isinstance(alt, float):
            self.apogee = alt if self.apogee is None else max(self.apogee, alt)
            self._alts.append((count, alt))
            c0, a0 = self._alts[0]
            if count > c0:
                # rata-rata beberapa paket terakhir supaya noise barometer tidak membuat angkanya
                # loncat-loncat; selisih nomor paket x periode = selisih detik
                self.descent_rate = round((a0 - alt) / ((count - c0) * self.period), 2)
        self.last_count = count

        t = v.get("TEMPERATURE")
        if isinstance(t, float):
            self.temp_min = t if self.temp_min is None else min(self.temp_min, t)
            self.temp_max = t if self.temp_max is None else max(self.temp_max, t)
            self._temps.append((now, t))
            while self._temps and now - self._temps[0][0] > 60:
                self._temps.popleft()
            t0, v0 = self._temps[0]
            self.temp_rate = round((t - v0) / (now - t0) * 60, 2) if now - t0 >= 10 else None
        return missing

    @property
    def loss_percent(self) -> float | None:
        total = self.received + self.lost
        return round(self.lost / total * 100, 1) if total else None

    def snapshot(self, last_temp: float | None = None) -> dict:
        return {
            "received": self.received,
            "lost": self.lost,
            "rejected": self.rejected,
            "loss_percent": self.loss_percent,
            "apogee": self.apogee,
            "descent_rate": self.descent_rate,
            "temp_min": self.temp_min,
            "temp_max": self.temp_max,
            "temp_rate": self.temp_rate,
            "temp_status": temp_status(last_temp, self.thresholds),
            "thresholds": asdict(self.thresholds),
            "rssi": self.rssi,
            "snr": self.snr,
            "last_rx_time": self.last_rx_time,
        }
