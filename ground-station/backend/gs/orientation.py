"""Orientasi CanSat dari accelerometer + gyroscope (MPU6050 tidak menghitung sudut sendiri).

Complementary filter yang sama dengan cansatv3.py tim: roll/pitch dari gyro dikoreksi pelan-pelan
oleh accelerometer, yaw hanya dari integrasi gyro (MPU6050 tidak punya magnetometer, jadi yaw akan
bergeser seiring waktu; ada tombol reset). Sumbu sudah dipetakan di firmware: R = X, P = Y, Y = hidung.
"""
from __future__ import annotations

import math

G = 9.80665


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


class OrientationFilter:
    def __init__(self, tau: float = 2.45, max_gap: float = 5.0):
        # tau 2,45 s setara alpha 0,98 pada 20 Hz (nilai di cansatv3.py)
        self.tau = tau
        self.max_gap = max_gap
        self.reset()

    def reset(self) -> None:
        self.roll = self.pitch = self.yaw = 0.0
        self.last_count: int | None = None
        self.ready = False

    def reset_yaw(self) -> None:
        self.yaw = 0.0

    def update(self, v: dict, period: float = 1.0) -> dict | None:
        """Perbarui dari satu paket; kembalikan sudut & besaran turunan, atau None kalau accel kosong.

        period = selang antar paket (detik): 1,0 saat lomba, 0,02 di mode latihan 20 ms.
        """
        ax, ay, az = v.get("ACCEL_R"), v.get("ACCEL_P"), v.get("ACCEL_Y")
        gx, gy, gz = v.get("GYRO_R"), v.get("GYRO_P"), v.get("GYRO_Y")  # °/s
        count = v.get("PACKET_COUNT")

        # selisih nomor paket x periode = selisih waktu (paket hilang ikut terhitung)
        dt = None
        if self.last_count is not None and isinstance(count, int) and count > self.last_count:
            dt = float(count - self.last_count) * period
        self.last_count = count if isinstance(count, int) else None

        if not all(_num(a) for a in (ax, ay, az)):
            return None

        acc_roll = math.degrees(math.atan2(ay, az))
        acc_pitch = math.degrees(math.atan2(-ax, math.hypot(ay, az)))
        gyro_ok = all(_num(g) for g in (gx, gy, gz))

        if not self.ready or dt is None or dt > self.max_gap or not gyro_ok:
            # paket pertama, jeda panjang, atau penghitung direset: mulai lagi dari accelerometer
            self.roll, self.pitch = acc_roll, acc_pitch
            self.ready = True
        else:
            alpha = self.tau / (self.tau + dt)
            self.roll = alpha * (self.roll + gx * dt) + (1 - alpha) * acc_roll
            self.pitch = alpha * (self.pitch + gy * dt) + (1 - alpha) * acc_pitch
            self.yaw += gz * dt

        norm = math.sqrt(ax * ax + ay * ay + az * az)
        tilt = math.degrees(math.acos(max(-1.0, min(1.0, az / norm)))) if norm > 1e-6 else None
        yaw_wrapped = (self.yaw + 180.0) % 360.0 - 180.0
        return {
            "roll": round(self.roll, 2),
            "pitch": round(self.pitch, 2),
            "yaw": round(yaw_wrapped, 2),
            "gforce": round(norm / G, 3),
            "tilt": round(tilt, 2) if tilt is not None else None,
            "spin": gz if gyro_ok else None,  # laju putar di sumbu hidung (°/s)
        }
