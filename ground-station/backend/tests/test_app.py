"""Uji ujung ke ujung: simulator → server → WebSocket → CSV."""
from fastapi.testclient import TestClient

import gs.app as app_module
from gs.app import Hub


def test_simulator_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "hub", Hub(tmp_path))
    with TestClient(app_module.app) as client:
        with client.websocket_connect("/ws") as ws:
            assert ws.receive_json()["type"] == "snapshot"
            r = client.post("/api/connect", json={"mode": "sim", "speed": 50})
            assert r.status_code == 200 and r.json()["connected"]

            packets = []
            while len(packets) < 20:
                msg = ws.receive_json()
                if msg["type"] == "packet":
                    packets.append(msg)
            last = packets[-1]
            assert last["packet"]["values"]["TEAM_ID"] == "1000"
            assert last["packet"]["rssi"] is not None
            assert last["status"]["stats"]["received"] >= 20

        csv = client.get("/api/csv")
        assert csv.status_code == 200
        lines = csv.text.strip().splitlines()
        assert lines[0].startswith("TEAM_ID,MISSION_TIME") and len(lines) >= 21

        assert client.post("/api/disconnect").json()["connected"] is False
    assert (tmp_path / "simulasi" / "Flight_1000.csv").exists()


def test_config_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "hub", Hub(tmp_path))
    with TestClient(app_module.app) as client:
        assert client.put("/api/config", json={"team_id": "abc"}).status_code == 400
        bad = {"thresholds": {"warn_high": 70}}  # di atas batas bahaya 60
        assert client.put("/api/config", json=bad).status_code == 400
        ok = client.put("/api/config", json={"team_id": "2042", "thresholds": {"warn_high": 50}})
        assert ok.json() == {"team_id": "2042", "thresholds": {
            "warn_high": 50, "danger_high": 60.0, "warn_low": 0.0, "danger_low": -10.0}}
    assert Hub(tmp_path).team_id == "2042"  # tersimpan di config.json


def test_rejected_packet_is_reported_not_logged(tmp_path, monkeypatch):
    hub = Hub(tmp_path)
    monkeypatch.setattr(app_module, "hub", hub)
    import asyncio
    asyncio.run(hub.on_rx("sampah,tidak,valid", None, None))
    assert hub.tracker.rejected == 1
    assert "Paket ditolak" in hub.events[-1]["text"]


def test_simulator_fast_mode_20ms(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(app_module, "hub", Hub(tmp_path))
    with TestClient(app_module.app) as client:
        with client.websocket_connect("/ws") as ws:
            assert ws.receive_json()["type"] == "snapshot"
            r = client.post("/api/connect", json={"mode": "sim", "period_ms": 20})
            assert r.status_code == 200 and r.json()["period_ms"] == 20
            t0, n = time.monotonic(), 0
            while n < 100:
                if ws.receive_json()["type"] == "packet":
                    n += 1
            elapsed = time.monotonic() - t0
            # 100 paket x 20 ms = 2 s (beri kelonggaran untuk paket hilang & laptop lambat)
            assert 1.5 < elapsed < 3.5
        assert client.post("/api/connect", json={"mode": "sim", "period_ms": 50}).status_code == 422
        client.post("/api/disconnect")
