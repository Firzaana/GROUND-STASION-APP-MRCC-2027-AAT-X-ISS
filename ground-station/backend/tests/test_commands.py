import time

import pytest
from fastapi.testclient import TestClient

import gs.app as app_module
from gs.app import Hub
from gs.commands import CommandError, CommandTracker, build_command, parse_sim_profile
from gs.packet import parse_packet
from gs.simulator import SimConfig, Simulator


# ---------- format perintah ----------
@pytest.mark.parametrize("cmd, arg, line, echo", [
    ("CX", "on", "CMD,1000,CX,ON", "CXON"),
    ("cal", None, "CMD,1000,CAL", "CAL"),
    ("ST", "13:35:59", "CMD,1000,ST,13:35:59", "ST13:35:59"),
    ("ST", "GPS", "CMD,1000,ST,GPS", "STGPS"),
    ("SIM", "ENABLE", "CMD,1000,SIM,ENABLE", "SIMENABLE"),
    ("SIMP", "101325", "CMD,1000,SIMP,101325", "SIMP101325"),
    ("MEC", "buzzer,on", "CMD,1000,MEC,BUZZER,ON", "MECBUZZERON"),
])
def test_build_command(cmd, arg, line, echo):
    assert build_command("1000", cmd, arg) == (line, echo)


def test_set_time_uses_ground_station_utc_clock():
    noon = 12 * 3600 + 34 * 60 + 56  # 12:34:56 UTC pada 1 Jan 1970
    assert build_command("1000", "ST", "UTC", now=noon) == ("CMD,1000,ST,12:34:56", "ST12:34:56")


@pytest.mark.parametrize("cmd, arg", [
    ("CX", "MAYBE"), ("ST", "25:00:00"), ("SIM", "START"), ("SIMP", "abc"),
    ("SIMP", "500"), ("MEC", "BUZZER"), ("FOO", None),
])
def test_invalid_commands_rejected(cmd, arg):
    with pytest.raises(CommandError):
        build_command("1000", cmd, arg)


# ---------- pelacakan CMD_ECHO ----------
def test_tracker_confirms_on_matching_echo():
    t = CommandTracker()
    t.sent("CMD,1000,CX,ON", "CXON", now=0)
    assert t.on_echo("CAL", now=1) is None
    assert t.on_echo("CXON", now=1).status == "terkonfirmasi"
    assert t.check(now=10) is None  # sudah terkonfirmasi, tidak dikirim ulang


def test_tracker_retries_then_gives_up():
    t = CommandTracker(timeout=3, max_tries=3)
    t.sent("CMD,1000,CAL", "CAL", now=0)
    assert t.check(now=2) is None
    assert t.check(now=3)[0] == "ulang"
    assert t.check(now=6)[0] == "ulang"
    kind, c = t.check(now=9)
    assert kind == "gagal" and c.tries == 3 and c.status == "gagal"


# ---------- file tekanan simulasi ----------
def test_parse_sim_profile_accepts_plain_and_command_lines():
    text = "# file panitia\nPRESSURE\n101325\nCMD,$,SIMP,101200\n\n100950;\n"
    assert parse_sim_profile(text) == [101325, 101200, 100950]


def test_parse_sim_profile_without_numbers_fails():
    with pytest.raises(CommandError):
        parse_sim_profile("tekanan\nabc\n")


# ---------- simulator meniru firmware ----------
def test_simulator_cx_off_stops_packets_without_skipping_count():
    sim = Simulator(SimConfig(seed=1, loss_probability=0.0))
    first = parse_packet(sim.next_packet(now=0)[0]).values["PACKET_COUNT"]
    assert sim.handle_command("CMD,1000,CX,OFF")
    assert sim.next_packet(now=0)[0] is None
    sim.handle_command("CMD,1000,CX,ON")
    v = parse_packet(sim.next_packet(now=0)[0]).values
    assert v["PACKET_COUNT"] == first + 1 and v["CMD_ECHO"] == "CXON"


def test_simulator_simulation_mode_uses_simp_pressure():
    sim = Simulator(SimConfig(seed=1, loss_probability=0.0))
    assert not sim.handle_command("CMD,1000,SIM,ACTIVATE")  # harus ENABLE dulu
    sim.handle_command("CMD,1000,SIM,ENABLE")
    sim.handle_command("CMD,1000,SIM,ACTIVATE")
    sim.handle_command("CMD,1000,SIMP,85000")
    v = parse_packet(sim.next_packet(now=0)[0]).values
    assert v["MODE"] == "S" and v["PRESSURE"] == 85.0 and v["CMD_ECHO"] == "SIMP85000"
    assert v["ALTITUDE"] > 500  # 85 kPa jauh di atas landasan


def test_simulator_ignores_other_team():
    sim = Simulator(SimConfig(seed=1))
    assert not sim.handle_command("CMD,2000,CX,OFF")
    assert sim.tx_on


# ---------- ujung ke ujung lewat API ----------
def _wait_status(ws, pred, limit=200):
    for _ in range(limit):
        msg = ws.receive_json()
        if "status" in msg and pred(msg["status"]):
            return msg["status"]
    raise AssertionError("status yang ditunggu tidak muncul")


def test_command_confirmed_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "hub", Hub(tmp_path))
    with TestClient(app_module.app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.receive_json()
            assert client.post("/api/command", json={"cmd": "CX", "arg": "ON"}).status_code == 409
            client.post("/api/connect", json={"mode": "sim", "speed": 50})
            r = client.post("/api/command", json={"cmd": "MEC", "arg": "BUZZER,ON"})
            assert r.status_code == 200 and r.json()["line"] == "CMD,1000,MEC,BUZZER,ON"
            st = _wait_status(ws, lambda s: (s.get("command") or {}).get("status") == "terkonfirmasi")
            assert st["command"]["echo"] == "MECBUZZERON"
            assert client.post("/api/command", json={"cmd": "CX", "arg": "X"}).status_code == 400
        client.post("/api/disconnect")


def test_simulation_profile_streams_simp(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "hub", Hub(tmp_path))
    with TestClient(app_module.app) as client:
        with client.websocket_connect("/ws") as ws:
            ws.receive_json()
            assert client.post("/api/sim/profile", json={"name": "p.csv", "text": "x"}).status_code == 400
            prof = client.post("/api/sim/profile", json={"name": "p.csv", "text": "90000\n89000\n88000\n"})
            assert prof.json()["sim"]["count"] == 3
            client.post("/api/connect", json={"mode": "sim", "speed": 50})
            client.post("/api/command", json={"cmd": "SIM", "arg": "ENABLE"})
            client.post("/api/command", json={"cmd": "SIM", "arg": "ACTIVATE"})
            for _ in range(300):
                msg = ws.receive_json()
                if msg["type"] == "packet" and msg["packet"]["values"]["MODE"] == "S" \
                        and msg["packet"]["values"]["PRESSURE"] == 88.0:
                    break
            else:
                raise AssertionError("paket mode simulasi dengan tekanan terakhir tidak muncul")
            st = _wait_status(ws, lambda s: s["sim"]["sent"] == 3)
            assert st["sim"]["count"] == 3
        client.post("/api/disconnect")
