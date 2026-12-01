"""Sumber paket: simulator (tanpa hardware) atau port serial (RAK3172 / teks mentah)."""
from __future__ import annotations

import asyncio
import threading
import time
from typing import Awaitable, Callable

from . import rak3172
from .simulator import Simulator

# on_rx(teks_paket, rssi, snr); on_note(teks_info) untuk baris radio yang bukan paket
OnRx = Callable[[str, "int | None", "int | None"], Awaitable[None]]
OnNote = Callable[[str], Awaitable[None]]


class SimLink:
    """CanSat palsu. speed > 1 mempercepat waktu (1 paket = 1 detik misi)."""

    def __init__(self, sim: Simulator, speed: float = 1.0):
        self.sim = sim
        self.interval = 1.0 / max(speed, 0.01)

    async def run(self, on_rx: OnRx, on_note: OnNote) -> None:
        await on_note("Simulator aktif: paket palsu 1 Hz")
        while True:
            text, rssi, snr = self.sim.next_packet(dt=1.0)
            if text is not None:
                await on_rx(text, rssi, snr)
            await asyncio.sleep(self.interval)

    async def send(self, text: str) -> None:
        self.sim.handle_command(text)

    def close(self) -> None:
        pass


class SerialLink:
    """Baca port serial di thread terpisah supaya server tidak macet."""

    def __init__(self, port: str, baud: int = 115200, radio: str = "rak3172",
                 radio_cfg: rak3172.RadioConfig | None = None):
        import serial  # pyserial; diimpor di sini supaya tes tanpa port tetap jalan

        self.radio = radio
        self.radio_cfg = radio_cfg or rak3172.RadioConfig()
        self.ser = serial.Serial(port, baud, timeout=0.5)
        self._stop = threading.Event()
        self._write_lock = threading.Lock()

    def _write(self, line: str) -> None:
        with self._write_lock:
            self.ser.write((line + "\r\n").encode("ascii"))
            self.ser.flush()

    async def run(self, on_rx: OnRx, on_note: OnNote) -> None:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[str] = asyncio.Queue()

        def reader() -> None:
            buf = b""
            while not self._stop.is_set():
                try:
                    chunk = self.ser.read(self.ser.in_waiting or 1)
                except Exception as exc:  # kabel dicabut, dll.
                    loop.call_soon_threadsafe(queue.put_nowait, f"!ERROR {exc}")
                    return
                if not chunk:
                    continue
                buf += chunk
                # paket AAS diakhiri CR; RAK3172 memakai CRLF → pecah di keduanya
                while True:
                    idx = min((i for i in (buf.find(b"\r"), buf.find(b"\n")) if i >= 0), default=-1)
                    if idx < 0:
                        break
                    line, buf = buf[:idx], buf[idx + 1:]
                    if line.strip():
                        loop.call_soon_threadsafe(queue.put_nowait,
                                                  line.decode("ascii", errors="replace"))

        threading.Thread(target=reader, daemon=True).start()

        if self.radio == "rak3172":
            for cmd in self.radio_cfg.init_commands():
                await asyncio.to_thread(self._write, cmd)
                await on_note(f"> {cmd}")
                await asyncio.sleep(0.3)

        while True:
            line = await queue.get()
            if line.startswith("!ERROR"):
                await on_note(f"Port serial terputus: {line[7:]}")
                raise ConnectionError(line[7:])
            if self.radio == "rak3172":
                ev = rak3172.parse_line(line)
                if ev is None:
                    await on_note(f"< {line.strip()}")  # OK, timeout, error modul
                else:
                    await on_rx(ev.text, ev.rssi, ev.snr)
            elif line.lstrip().startswith("#"):
                # catatan dari firmware CanSat / jembatan GCS, bukan paket
                await on_note(f"< {line.strip()}")
            else:
                await on_rx(line, None, None)

    async def send(self, text: str) -> None:
        cmds = rak3172.send_commands(text) if self.radio == "rak3172" else [text]
        for cmd in cmds:
            await asyncio.to_thread(self._write, cmd)
            await asyncio.sleep(0.05)

    def close(self) -> None:
        self._stop.set()
        time.sleep(0.6)  # beri waktu thread pembaca keluar
        self.ser.close()
