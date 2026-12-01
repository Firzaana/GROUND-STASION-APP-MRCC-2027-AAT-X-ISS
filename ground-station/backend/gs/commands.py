"""Perintah ground station -> CanSat (format AAS) dan pelacakan konfirmasi lewat CMD_ECHO.

CanSat membalas setiap perintah yang diterima dengan mengisi field CMD_ECHO di paket berikutnya,
berisi perintah + argumen tanpa koma, mis. "CXON", "CAL", "ST13:35:59", "MECBUZZERON".
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d:[0-5]\d$")


class CommandError(ValueError):
    """Perintah tidak valid; pesannya ditampilkan ke operator."""


def build_command(team_id: str, cmd: str, arg: str | None = None,
                  now: float | None = None) -> tuple[str, str]:
    """Kembalikan (baris perintah, CMD_ECHO yang diharapkan)."""
    cmd = cmd.strip().upper()
    arg = (arg or "").strip().upper()
    args: list[str]

    if cmd == "CX":
        if arg not in ("ON", "OFF"):
            raise CommandError("CX harus ON atau OFF")
        args = [arg]
    elif cmd == "ST":
        if arg in ("", "UTC"):
            # aturan AAS menyarankan waktu diambil dari jam ground station (UTC)
            arg = time.strftime("%H:%M:%S", time.gmtime(time.time() if now is None else now))
        elif arg != "GPS" and not TIME_RE.match(arg):
            raise CommandError("ST butuh waktu hh:mm:ss, UTC, atau GPS")
        args = [arg]
    elif cmd == "CAL":
        args = []
    elif cmd == "SIM":
        if arg not in ("ENABLE", "ACTIVATE", "DISABLE"):
            raise CommandError("SIM harus ENABLE, ACTIVATE, atau DISABLE")
        args = [arg]
    elif cmd == "SIMP":
        if not arg.isdigit() or not 1000 <= int(arg) <= 120000:
            raise CommandError("SIMP butuh tekanan dalam Pa (1000–120000)")
        args = [arg]
    elif cmd == "MEC":
        parts = [p.strip() for p in arg.split(",")]
        if len(parts) != 2 or not parts[0].isalnum() or parts[1] not in ("ON", "OFF"):
            raise CommandError("MEC butuh <PERANGKAT>,ON|OFF, mis. BUZZER,ON")
        args = parts
    else:
        raise CommandError(f"Perintah tidak dikenal: {cmd}")

    line = ",".join(["CMD", team_id, cmd, *args])
    return line, cmd + "".join(args)


@dataclass
class PendingCommand:
    line: str
    echo: str
    sent_at: float
    tries: int = 1
    status: str = "menunggu"  # menunggu | terkonfirmasi | gagal

    def as_dict(self) -> dict:
        return {"line": self.line, "echo": self.echo, "status": self.status,
                "tries": self.tries, "sent_at": self.sent_at}


class CommandTracker:
    """Satu perintah dilacak sampai CMD_ECHO cocok, dikirim ulang kalau belum ada balasan."""

    def __init__(self, timeout: float = 3.0, max_tries: int = 3):
        self.timeout = timeout
        self.max_tries = max_tries
        self.current: PendingCommand | None = None

    def sent(self, line: str, echo: str, now: float) -> PendingCommand:
        self.current = PendingCommand(line, echo, now)
        return self.current

    def on_echo(self, echo: str | None, now: float) -> PendingCommand | None:
        """Kembalikan perintah yang baru saja terkonfirmasi, kalau ada."""
        c = self.current
        if c and c.status == "menunggu" and echo == c.echo:
            c.status = "terkonfirmasi"
            return c
        return None

    def check(self, now: float) -> tuple[str, PendingCommand] | None:
        """('ulang', cmd) kalau perlu dikirim ulang, ('gagal', cmd) kalau menyerah."""
        c = self.current
        if not c or c.status != "menunggu" or now - c.sent_at < self.timeout:
            return None
        if c.tries >= self.max_tries:
            c.status = "gagal"
            return "gagal", c
        c.tries += 1
        c.sent_at = now
        return "ulang", c


def parse_sim_profile(text: str) -> list[int]:
    """Ambil deret tekanan (Pa) dari file CSV panitia.

    Menerima baris berisi angka saja ("101325") maupun baris perintah ("CMD,$,SIMP,101325"):
    yang dipakai angka terakhir di tiap baris. Baris kosong, komentar, dan header dilewati.
    """
    values = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tokens = [t.strip() for t in line.replace(";", ",").split(",") if t.strip()]
        last = tokens[-1] if tokens else ""
        try:
            v = float(last)
        except ValueError:
            continue  # header
        if 1000 <= v <= 120000:
            values.append(int(round(v)))
    if not values:
        raise CommandError("Tidak ada nilai tekanan (Pa) di file ini")
    return values
