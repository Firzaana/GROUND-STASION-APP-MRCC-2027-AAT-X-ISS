import pytest

from gs import rak3172
from gs.csvlog import CsvLogger
from gs.packet import CSV_HEADER, PacketError, format_packet, parse_packet
from gs.simulator import SimConfig, Simulator
from gs.tracker import TempThresholds, Tracker, temp_status

SAMPLE = ("1000,13:14:02,42,F,DESCENT,512.4,27.4,94.9,7.6,12.0,-4.0,31.0,0.30,0.10,9.90,"
          "0.21,-0.05,0.38,13:14:02,1212.4,-6.9733,107.6309,11,CXON,,0.41,68.0,4.2,68")


# ---------- packet ----------
def test_parse_sample_packet():
    p = parse_packet(SAMPLE + "\r")
    v = p.values
    assert v["TEAM_ID"] == "1000" and v["PACKET_COUNT"] == 42 and v["STATE"] == "DESCENT"
    assert v["ALTITUDE"] == 512.4 and v["GPS_SATS"] == 11 and v["CMD_ECHO"] == "CXON"
    assert v["CURRENT"] == 0.41 and v["GPS_HEADING"] == 68.0
    assert p.warnings == []


def test_roundtrip_format_parse():
    v = parse_packet(SAMPLE).values
    assert format_packet(v) == SAMPLE


def test_empty_gps_fields_become_none():
    parts = SAMPLE.split(",")
    for i in (19, 20, 21):  # GPS_ALTITUDE, LAT, LON belum fix
        parts[i] = ""
    v = parse_packet(",".join(parts)).values
    assert v["GPS_LATITUDE"] is None and v["GPS_ALTITUDE"] is None


def test_packet_without_optional_fields_is_accepted():
    main = SAMPLE.split(",,")[0]
    p = parse_packet(main)
    assert p.values["HUMIDITY"] is None and p.warnings == []


@pytest.mark.parametrize("bad, reason", [
    ("", "kosong"),
    ("1000,13:14:02,42", "jumlah field"),
    (SAMPLE.replace("CXON,,", "CXON,X,"), "kolom kosong"),
    (SAMPLE.replace(",512.4,", ",abc,"), "ALTITUDE bukan angka"),
])
def test_bad_packets_raise(bad, reason):
    with pytest.raises(PacketError, match=reason):
        parse_packet(bad)


def test_csv_header_has_blank_column_between_required_and_optional():
    assert CSV_HEADER[23] == "CMD_ECHO" and CSV_HEADER[24] == "" and CSV_HEADER[25] == "CURRENT"
    # jumlah kolom header = jumlah kolom paket mentah
    assert len(CSV_HEADER) == len(SAMPLE.split(","))


# ---------- RAK3172 ----------
def test_rak_event_decodes_hex_payload():
    line = f"+EVT:RXP2P:-87:9:{SAMPLE.encode().hex().upper()}\r\n"
    ev = rak3172.parse_line(line)
    assert ev.rssi == -87 and ev.snr == 9 and ev.text == SAMPLE


@pytest.mark.parametrize("line", ["OK", "+EVT:RXP2P RECEIVE TIMEOUT", "+EVT:RXP2P:-80:5:ZZ", ""])
def test_rak_non_packet_lines_ignored(line):
    assert rak3172.parse_line(line) is None


def test_rak_send_is_half_duplex():
    cmds = rak3172.send_commands("CMD,1000,CX,ON")
    assert cmds[0] == "AT+PRECV=0" and cmds[2] == "AT+PRECV=65534"
    assert bytes.fromhex(cmds[1].split("=")[1]).decode() == "CMD,1000,CX,ON"


def test_rak_init_uses_p2p_at_921_5_mhz():
    assert "AT+P2P=921500000:7:125:0:8:14" in rak3172.RadioConfig().init_commands()


# ---------- tracker ----------
def _pkt(count, alt=100.0, temp=30.0):
    v = parse_packet(SAMPLE).values
    v.update(PACKET_COUNT=count, ALTITUDE=alt, TEMPERATURE=temp)
    return parse_packet(format_packet(v))


def test_tracker_counts_lost_packets_from_gaps():
    t = Tracker()
    assert t.on_packet(_pkt(1), 0) == []
    assert t.on_packet(_pkt(2), 1) == []
    assert t.on_packet(_pkt(5), 4) == [3, 4]
    assert (t.received, t.lost, t.loss_percent) == (3, 2, 40.0)


def test_tracker_counter_reset_is_not_loss():
    t = Tracker()
    t.on_packet(_pkt(50), 0)
    t.on_packet(_pkt(0), 1)  # PACKET_COUNT direset di landasan
    t.on_packet(_pkt(1), 2)
    assert t.lost == 0


def test_tracker_apogee_and_descent_rate():
    t = Tracker()
    for i, alt in enumerate([900.0, 1000.0, 992.0, 976.0]):
        t.on_packet(_pkt(i + 1, alt=alt), i)
    assert t.apogee == 1000.0
    assert t.descent_rate == 12.0  # rata-rata 3 paket terakhir: (1000 - 976) / 2


def test_tracker_temperature_rate_and_extremes():
    t = Tracker()
    for i in range(31):
        t.on_packet(_pkt(i + 1, temp=30.0 + i * 0.1), float(i))  # naik 0,1 °C/detik
    assert t.temp_min == 30.0 and t.temp_max == 33.0
    assert t.temp_rate == pytest.approx(6.0, abs=0.01)  # °C per menit


@pytest.mark.parametrize("temp, status", [(27.4, "aman"), (50, "waspada"), (61, "bahaya"),
                                          (-5, "waspada"), (-11, "bahaya"), (None, None)])
def test_temp_status(temp, status):
    assert temp_status(temp, TempThresholds()) == status


# ---------- CSV ----------
def test_csv_logger_writes_header_rows_and_archives_old_file(tmp_path):
    log = CsvLogger(tmp_path, "1000")
    log.open()
    log.write(SAMPLE + "\r")
    log.close()
    text = (tmp_path / "Flight_1000.csv").read_bytes().decode()
    assert text.startswith("TEAM_ID,MISSION_TIME") and text.endswith(SAMPLE + "\r\n")

    log2 = CsvLogger(tmp_path, "1000")
    log2.open()  # sesi baru: file lama tidak boleh hilang
    log2.close()
    archived = list((tmp_path / "arsip").glob("Flight_1000_*.csv"))
    assert len(archived) == 1 and SAMPLE in archived[0].read_text()


# ---------- simulator ----------
def test_simulator_flies_full_mission_with_valid_packets():
    sim = Simulator(SimConfig(seed=1, loss_probability=0.0))
    states, alts = [], []
    for _ in range(400):
        text, rssi, snr = sim.next_packet(now=0)
        p = parse_packet(text)
        assert p.warnings == []
        states.append(p.values["STATE"])
        alts.append(p.values["ALTITUDE"])
        if states[-1] == "LANDED":
            break
    order = list(dict.fromkeys(states))
    assert order == ["LAUNCH_PAD", "ASCENT", "APOGEE", "DESCENT", "RELEASE", "LANDED"]
    assert 900 < max(alts) < 1100


def test_simulator_drops_some_packets():
    sim = Simulator(SimConfig(seed=2, loss_probability=0.5))
    results = [sim.next_packet(now=0)[0] for _ in range(100)]
    assert 20 < sum(r is None for r in results) < 80


def test_tracker_descent_rate_in_fast_mode():
    # 20 ms: altitude turun 0,1 m tiap paket = 5 m/s
    t = Tracker()
    t.reset(period=0.02)
    for i in range(200):
        t.on_packet(_pkt(i + 1, alt=500.0 - 0.1 * i), i * 0.02)
    assert t.descent_rate == pytest.approx(5.0)


def test_csv_logger_falls_back_when_old_file_is_locked(tmp_path, monkeypatch):
    # Windows: file yang dibuka Excel tidak bisa dipindah -> jangan gagal, tulis ke nama lain
    (tmp_path / "Flight_1000.csv").write_bytes(b"lama\r\n")
    from pathlib import Path

    def locked(self, target):
        raise PermissionError("dipakai proses lain")

    monkeypatch.setattr(Path, "replace", locked)
    log = CsvLogger(tmp_path, "1000")
    log.open()
    log.write(SAMPLE)
    log.close()
    assert log.path.name.startswith("Flight_1000_") and log.warning
    assert (tmp_path / "Flight_1000.csv").read_bytes() == b"lama\r\n"
