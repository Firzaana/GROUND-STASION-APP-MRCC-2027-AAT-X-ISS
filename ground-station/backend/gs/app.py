"""Server ground station: terima paket → validasi → simpan CSV → kirim ke browser lewat WebSocket.

Jalankan:  uvicorn gs.app:app --port 8000   (dari folder backend)
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .commands import CommandError, CommandTracker, build_command, parse_sim_profile
from .csvlog import CsvLogger
from .links import SerialLink, SimLink
from .orientation import OrientationFilter
from .packet import PacketError, parse_packet
from .simulator import SimConfig, Simulator
from .tracker import TempThresholds, Tracker

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data"
FRONTEND_DIST = BASE.parent / "frontend" / "dist"


class Hub:
    def __init__(self, data_dir: Path = DATA_DIR):
        self.data_dir = Path(data_dir)
        self.config_path = self.data_dir / "config.json"
        self.team_id = "1000"
        self.thresholds = TempThresholds()
        self._load_config()
        self.tracker = Tracker(self.thresholds)
        self.period = 1.0  # selang antar paket (detik): 1,0 lomba, 0,02 latihan
        self.history: deque[dict] = deque(maxlen=900)  # ±15 menit pada 1 Hz, ±1 menit pada 20 ms
        self.events: deque[dict] = deque(maxlen=100)
        self.clients: set[WebSocket] = set()
        self.link = None
        self.task: asyncio.Task | None = None
        self.logger: CsvLogger | None = None
        self.mode: str | None = None
        self.port: str | None = None
        self.radio: str | None = None
        self.last_values: dict | None = None
        self.commands = CommandTracker()
        self.cmd_task: asyncio.Task | None = None
        self.orient = OrientationFilter()
        # mode simulasi: deret tekanan dari CSV panitia, dikirim sebagai SIMP 1 kali per detik
        self.sim_profile: list[int] = []
        self.sim_name: str | None = None
        self.sim_index = 0
        self.simp_task: asyncio.Task | None = None

    # ---------- konfigurasi ----------
    def _load_config(self) -> None:
        if self.config_path.exists():
            cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
            self.team_id = str(cfg.get("team_id", self.team_id))
            self.thresholds = TempThresholds(**cfg.get("thresholds", {}))

    def save_config(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(
            {"team_id": self.team_id, "thresholds": asdict(self.thresholds)}, indent=2),
            encoding="utf-8")

    # ---------- siaran ke browser ----------
    async def broadcast(self, msg: dict) -> None:
        dead = []
        for ws in self.clients:
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def note(self, text: str, level: str = "info") -> None:
        ev = {"time": time.time(), "level": level, "text": text}
        self.events.append(ev)
        await self.broadcast({"type": "event", "event": ev})

    def stats(self) -> dict:
        temp = self.last_values.get("TEMPERATURE") if self.last_values else None
        return self.tracker.snapshot(temp)

    def status(self) -> dict:
        return {
            "connected": self.task is not None and not self.task.done(),
            "mode": self.mode,
            "port": self.port,
            "radio": self.radio,
            "period_ms": round(self.period * 1000),
            "team_id": self.team_id,
            "command": self.commands.current.as_dict() if self.commands.current else None,
            "sim": {"name": self.sim_name, "count": len(self.sim_profile), "sent": self.sim_index,
                    "running": self.simp_task is not None and not self.simp_task.done()},
            "csv_path": str(self.logger.path) if self.logger else None,
            "csv_rows": self.logger.rows if self.logger else 0,
            "stats": self.stats(),
        }

    # ---------- alur paket ----------
    async def on_rx(self, text: str, rssi: int | None, snr: int | None) -> None:
        now = time.time()
        try:
            pkt = parse_packet(text)
        except PacketError as exc:
            self.tracker.rejected += 1
            await self.note(f"Paket ditolak ({exc}): {text[:80]}", "warn")
            await self.broadcast({"type": "status", "status": self.status()})
            return
        if str(pkt.values["TEAM_ID"]) != self.team_id:
            pkt.warnings.append(f"TEAM_ID {pkt.values['TEAM_ID']} ≠ {self.team_id}")

        missing = self.tracker.on_packet(pkt, now, rssi, snr)
        if self.logger:
            self.logger.write(pkt.raw)
        self.last_values = pkt.values
        done = self.commands.on_echo(pkt.values.get("CMD_ECHO"), now)
        if done:
            await self.note(f"Perintah terkonfirmasi lewat CMD_ECHO: {done.echo}")
        for c in missing:
            self.history.append({"kind": "missing", "count": c, "time": now})
        entry = {"kind": "packet", "values": pkt.values, "rssi": rssi, "snr": snr,
                 "time": now, "warnings": pkt.warnings,
                 "orientation": self.orient.update(pkt.values, self.period)}
        self.history.append(entry)
        await self.broadcast({"type": "packet", "packet": entry, "missing": missing,
                              "status": self.status()})

    async def _run(self) -> None:
        try:
            await self.link.run(self.on_rx, self.note)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self.note(f"Koneksi berhenti: {exc}", "error")
            await self.broadcast({"type": "status", "status": self.status()})

    async def connect(self, mode: str, port: str | None, baud: int, radio: str,
                      speed: float, period_ms: int = 1000) -> None:
        await self.disconnect()
        period = period_ms / 1000
        if mode == "sim":
            self.link = SimLink(Simulator(SimConfig(team_id=self.team_id)), speed=speed, period=period)
            folder = self.data_dir / "simulasi"
        else:
            if not port:
                raise HTTPException(400, "Pilih port serial dulu")
            try:
                self.link = SerialLink(port, baud, radio)
            except Exception as exc:
                raise HTTPException(400, f"Gagal membuka {port}: {exc}") from exc
            folder = self.data_dir / "flight"
        self.mode, self.port = mode, port
        self.radio = "sim" if mode == "sim" else radio
        self.period = period
        self.tracker.reset(period)
        self.history = deque(maxlen=900 if period >= 1 else 3000)
        self.last_values = None
        self.commands = CommandTracker()
        self.orient.reset()
        self.logger = CsvLogger(folder, self.team_id)
        self.logger.open()
        self.task = asyncio.create_task(self._run())
        self.cmd_task = asyncio.create_task(self._watch_commands())
        await self.note(f"Terhubung: {'simulator' if mode == 'sim' else port}. "
                        f"CSV: {self.logger.path}")
        if self.logger.warning:
            await self.note(self.logger.warning, "warn")
        await self.broadcast({"type": "reset", "status": self.status()})

    # ---------- perintah ke CanSat ----------
    async def send_command(self, cmd: str, arg: str | None) -> str:
        if not self.status()["connected"] or self.link is None:
            raise HTTPException(409, "Hubungkan ke CanSat dulu")
        try:
            line, echo = build_command(self.team_id, cmd, arg)
        except CommandError as exc:
            raise HTTPException(400, str(exc)) from exc
        await self.link.send(line)
        name, a = cmd.strip().upper(), (arg or "").strip().upper()
        if name != "SIMP":  # SIMP dikirim tiap detik, tidak perlu dilacak satu per satu
            self.commands.sent(line, echo, time.time())
        await self.note(f"Kirim: {line}")
        if name == "SIM" and a == "ACTIVATE":
            await self._start_simp()
        elif name == "SIM" and a == "DISABLE":
            await self._stop(self.simp_task)
            self.simp_task = None
        await self.broadcast({"type": "status", "status": self.status()})
        return line

    async def _watch_commands(self) -> None:
        while True:
            await asyncio.sleep(0.5)
            result = self.commands.check(time.time())
            if not result:
                continue
            kind, c = result
            if kind == "ulang":
                await self.link.send(c.line)
                await self.note(f"Belum ada CMD_ECHO, kirim ulang ({c.tries}/{self.commands.max_tries}): {c.line}", "warn")
            else:
                await self.note(f"Perintah tidak terkonfirmasi setelah {c.tries} kali kirim: {c.line}", "error")
            await self.broadcast({"type": "status", "status": self.status()})

    async def _start_simp(self) -> None:
        if not self.sim_profile:
            await self.note("SIM ACTIVATE terkirim, tapi file tekanan belum dipilih", "warn")
            return
        await self._stop(self.simp_task)
        self.sim_index = 0
        self.simp_task = asyncio.create_task(self._simp_loop())

    async def _simp_loop(self) -> None:
        interval = getattr(self.link, "second", 1.0)  # 1 detik misi; simulator yang dipercepat ikut dipercepat
        await self.note(f"Mulai kirim tekanan simulasi: {len(self.sim_profile)} nilai, 1 per detik")
        while self.sim_index < len(self.sim_profile):
            line, _ = build_command(self.team_id, "SIMP", str(self.sim_profile[self.sim_index]))
            await self.link.send(line)
            self.sim_index += 1
            if self.sim_index % 5 == 0 or self.sim_index == len(self.sim_profile):
                await self.broadcast({"type": "status", "status": self.status()})
            await asyncio.sleep(interval)
        await self.note("Semua tekanan simulasi sudah dikirim")

    @staticmethod
    async def _stop(task: asyncio.Task | None) -> None:
        if task and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

    async def disconnect(self) -> None:
        for t in (self.cmd_task, self.simp_task):
            await self._stop(t)
        self.cmd_task = self.simp_task = None
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except (asyncio.CancelledError, Exception):
                pass
            self.task = None
        if self.link:
            await asyncio.to_thread(self.link.close)
            self.link = None
        if self.logger:
            self.logger.close()
        await self.broadcast({"type": "status", "status": self.status()})


# ---------- API ----------
hub = Hub()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    await hub.disconnect()  # tutup port serial & file CSV saat server berhenti


app = FastAPI(title="Ground Station CanSat", lifespan=lifespan)


class ConnectReq(BaseModel):
    mode: Literal["sim", "serial"]
    port: str | None = None
    baud: int = 115200
    radio: Literal["rak3172", "raw"] = "rak3172"
    speed: float = 1.0
    # selang antar paket: 1000 ms = laju lomba (1 Hz), 20 ms = latihan/kalibrasi (50 paket/detik).
    # Untuk port serial, firmware harus mengirim dengan laju yang sama.
    period_ms: Literal[1000, 20] = 1000


class CommandReq(BaseModel):
    cmd: str
    arg: str | None = None


class SimProfileReq(BaseModel):
    name: str = "simulasi.csv"
    text: str


class ConfigReq(BaseModel):
    team_id: str | None = None
    thresholds: dict | None = None


@app.get("/api/status")
async def get_status():
    return {**hub.status(), "events": list(hub.events)}


@app.get("/api/ports")
async def get_ports():
    from serial.tools import list_ports
    return [{"device": p.device, "description": p.description} for p in list_ports.comports()]


@app.post("/api/connect")
async def post_connect(req: ConnectReq):
    await hub.connect(req.mode, req.port, req.baud, req.radio, req.speed, req.period_ms)
    return hub.status()


@app.post("/api/disconnect")
async def post_disconnect():
    await hub.disconnect()
    return hub.status()


@app.post("/api/command")
async def post_command(req: CommandReq):
    line = await hub.send_command(req.cmd, req.arg)
    return {"line": line, **hub.status()}


@app.post("/api/orientation/reset-yaw")
async def post_reset_yaw():
    # yaw hanya dari integrasi gyro (tanpa magnetometer) -> bergeser, operator bisa menolkan
    hub.orient.reset_yaw()
    await hub.note("Yaw di-nol-kan")
    return {"ok": True}


@app.post("/api/sim/profile")
async def post_sim_profile(req: SimProfileReq):
    if hub.simp_task is not None and not hub.simp_task.done():
        raise HTTPException(409, "Kirim SIM DISABLE dulu sebelum mengganti file")
    try:
        values = parse_sim_profile(req.text)
    except CommandError as exc:
        raise HTTPException(400, str(exc)) from exc
    hub.sim_profile, hub.sim_name, hub.sim_index = values, req.name, 0
    await hub.note(f"File tekanan simulasi dimuat: {req.name} ({len(values)} nilai)")
    await hub.broadcast({"type": "status", "status": hub.status()})
    return hub.status()


@app.get("/api/config")
async def get_config():
    return {"team_id": hub.team_id, "thresholds": asdict(hub.thresholds)}


@app.put("/api/config")
async def put_config(req: ConfigReq):
    if req.team_id is not None:
        if hub.status()["connected"]:
            raise HTTPException(409, "Putuskan koneksi dulu sebelum mengganti Team ID")
        if not req.team_id.isdigit():
            raise HTTPException(400, "Team ID harus angka")
        hub.team_id = req.team_id
    if req.thresholds is not None:
        th = TempThresholds(**{**asdict(hub.thresholds), **req.thresholds})
        if not (th.danger_low < th.warn_low < th.warn_high < th.danger_high):
            raise HTTPException(400, "Urutan batas harus: bahaya bawah < waspada bawah < "
                                     "waspada atas < bahaya atas")
        hub.thresholds = th
        hub.tracker.thresholds = th
    hub.save_config()
    await hub.broadcast({"type": "status", "status": hub.status()})
    return await get_config()


@app.get("/api/csv")
async def get_csv():
    if not hub.logger or not hub.logger.path.exists():
        raise HTTPException(404, "Belum ada file CSV")
    return FileResponse(hub.logger.path, media_type="text/csv",
                        filename=hub.logger.path.name)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    hub.clients.add(ws)
    await ws.send_json({"type": "snapshot", "status": hub.status(),
                        "history": list(hub.history), "events": list(hub.events)})
    try:
        while True:
            await ws.receive_text()  # browser tidak mengirim apa-apa; ini menjaga koneksi
    except WebSocketDisconnect:
        hub.clients.discard(ws)


if FRONTEND_DIST.exists():
    # build frontend (npm run build) disajikan langsung: cukup satu server saat lomba
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
