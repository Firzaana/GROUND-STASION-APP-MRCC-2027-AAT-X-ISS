"""CanSat palsu untuk menguji ground station tanpa hardware.

Menghasilkan paket berformat sama persis dengan paket asli (lewat packet.format_packet),
dengan profil terbang kasar roket 1 km: landasan → naik → apogee → turun → release → mendarat.
Angka-angkanya hanya untuk uji tampilan, bukan prediksi performa roket.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

from .packet import format_packet

G = 9.81


@dataclass
class SimConfig:
    team_id: str = "1000"
    pad_seconds: float = 15.0        # menunggu di landasan
    burn_seconds: float = 2.0
    burn_accel: float = 65.0         # m/s², menghasilkan apogee ±1 km
    descent_rate: float = 8.0        # m/s dengan parasut
    release_altitude: float = 500.0  # CanSat lepas dari roket
    release_descent_rate: float = 5.0
    loss_probability: float = 0.02   # peluang paket hilang di udara
    origin_lat: float = -6.9733      # contoh: Telkom University, ganti dengan lokasi lomba
    origin_lon: float = 107.6309
    ground_msl: float = 700.0        # ketinggian landasan dari muka laut (m)
    seed: int | None = None


def _pressure_kpa(alt_m: float, ground_msl: float) -> float:
    """Atmosfer standar: tekanan pada ketinggian (ground_msl + alt)."""
    h = ground_msl + alt_m
    return 101.325 * (1 - 2.25577e-5 * h) ** 5.25588


class Simulator:
    def __init__(self, cfg: SimConfig | None = None):
        self.cfg = cfg or SimConfig()
        self.rng = random.Random(self.cfg.seed)
        self.t = 0.0
        self.count = 0
        self.alt = 0.0
        self.vel = 0.0
        self.state = "LAUNCH_PAD"
        self.east = 0.0   # posisi relatif landasan (m)
        self.north = 0.0
        self.temp_inside = 31.0
        self.voltage = 8.2
        self.cmd_echo = "CXON"
        self.start_wall = time.time()  # waktu misi = mulai + detik simulasi (ikut dipercepat)

    # ---------- fisika sederhana per detik ----------
    def _step(self, dt: float) -> None:
        c = self.cfg
        self.t += dt
        flight_t = self.t - c.pad_seconds
        if self.state == "LAUNCH_PAD":
            if flight_t >= 0:
                self.state = "ASCENT"
        elif self.state == "ASCENT":
            accel = c.burn_accel if flight_t <= c.burn_seconds else -G
            self.vel += accel * dt
            self.alt += self.vel * dt
            if self.vel <= 0:
                self.state = "APOGEE"
        elif self.state == "APOGEE":
            self.vel = -c.descent_rate
            self.state = "DESCENT"
        if self.state in ("DESCENT", "RELEASE"):
            if self.state == "DESCENT" and self.alt <= c.release_altitude:
                self.state = "RELEASE"
            rate = c.descent_rate if self.state == "DESCENT" else c.release_descent_rate
            self.vel = -rate
            self.alt = max(0.0, self.alt + self.vel * dt)
            # angin dari barat daya: CanSat hanyut ke timur laut
            self.east += 2.8 * dt
            self.north += 1.1 * dt
            if self.alt <= 0.0:
                self.state = "LANDED"
                self.vel = 0.0

        # suhu dalam CanSat: naik pelan di landasan (matahari), turun saat terbang tinggi
        target = 36.0 if self.state == "LAUNCH_PAD" else 30.0 - self.alt * 0.004
        self.temp_inside += (target - self.temp_inside) * 0.02 * dt
        self.voltage -= 0.0006 * dt

    def next_packet(self, dt: float = 1.0, now: float | None = None) -> tuple[str | None, int, int]:
        """Maju dt detik; kembalikan (teks paket atau None kalau 'hilang', RSSI, SNR)."""
        self._step(dt)
        self.count += 1
        c, r = self.cfg, self.rng
        now = self.start_wall + self.t if now is None else now
        hhmmss = time.strftime("%H:%M:%S", time.gmtime(now))

        burning = self.state == "ASCENT" and (self.t - c.pad_seconds) <= c.burn_seconds
        accel_axis = (c.burn_accel if burning else (0.0 if self.state == "ASCENT" else G))
        spinning = self.state in ("ASCENT", "DESCENT", "RELEASE")
        lat = c.origin_lat + self.north / 111_320
        lon = c.origin_lon + self.east / (111_320 * math.cos(math.radians(c.origin_lat)))
        speed = math.hypot(2.8, 1.1) if self.state in ("DESCENT", "RELEASE") else 0.0
        heading = (math.degrees(math.atan2(2.8, 1.1)) % 360) if speed else 0.0
        current = 0.25 + (0.6 if self.state == "RELEASE" and self.alt > c.release_altitude - 10 else 0.0)

        values = {
            "TEAM_ID": c.team_id,
            "MISSION_TIME": hhmmss,
            "PACKET_COUNT": self.count,
            "MODE": "F",
            "STATE": self.state,
            "ALTITUDE": self.alt + r.gauss(0, 0.3),
            "TEMPERATURE": self.temp_inside + r.gauss(0, 0.05),
            "PRESSURE": _pressure_kpa(self.alt, c.ground_msl),
            "VOLTAGE": self.voltage - (0.3 if burning else 0.0),
            "GYRO_R": r.gauss(0, 25 if spinning else 0.5),
            "GYRO_P": r.gauss(0, 10 if spinning else 0.5),
            "GYRO_Y": r.gauss(0, 10 if spinning else 0.5),
            "ACCEL_R": r.gauss(0, 0.3),
            "ACCEL_P": r.gauss(0, 0.3),
            "ACCEL_Y": accel_axis + r.gauss(0, 0.3),
            "MAG_R": 0.21 + r.gauss(0, 0.01),
            "MAG_P": -0.05 + r.gauss(0, 0.01),
            "MAG_Y": 0.38 + r.gauss(0, 0.01),
            "GPS_TIME": hhmmss,
            "GPS_ALTITUDE": c.ground_msl + self.alt + r.gauss(0, 2),
            "GPS_LATITUDE": lat,
            "GPS_LONGITUDE": lon,
            "GPS_SATS": 9 + r.randint(0, 3),
            "CMD_ECHO": self.cmd_echo,
            "CURRENT": current + r.gauss(0, 0.02),
            "HUMIDITY": 70.0 - self.alt * 0.01 + r.gauss(0, 0.3),
            "GPS_SPEED": speed,
            "GPS_HEADING": heading,
        }

        # sinyal melemah dengan jarak (kasar, hanya untuk tampilan)
        dist = max(10.0, math.sqrt(self.alt ** 2 + self.east ** 2 + self.north ** 2))
        rssi = int(-50 - 20 * math.log10(dist / 10) + r.gauss(0, 2))
        snr = int(max(-15, min(12, 12 - (-rssi - 80) / 2.5 + r.gauss(0, 1))))
        if r.random() < c.loss_probability:
            return None, rssi, snr
        return format_packet(values), rssi, snr
