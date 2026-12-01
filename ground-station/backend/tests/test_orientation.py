import pytest

from gs.orientation import OrientationFilter


def pkt(count, acc=(0.0, 0.0, 9.81), gyro=(0.0, 0.0, 0.0)):
    return {"PACKET_COUNT": count, "ACCEL_R": acc[0], "ACCEL_P": acc[1], "ACCEL_Y": acc[2],
            "GYRO_R": gyro[0], "GYRO_P": gyro[1], "GYRO_Y": gyro[2]}


def test_upright_cansat_is_level():
    o = OrientationFilter().update(pkt(1))
    assert o["roll"] == pytest.approx(0) and o["pitch"] == pytest.approx(0)
    assert o["gforce"] == pytest.approx(1.0, abs=0.01) and o["tilt"] == pytest.approx(0)


def test_first_packet_uses_accelerometer_tilt():
    # gravitasi di sumbu P: miring 90° di roll
    o = OrientationFilter().update(pkt(1, acc=(0.0, 9.81, 0.0)))
    assert o["roll"] == pytest.approx(90) and o["tilt"] == pytest.approx(90)


def test_yaw_integrates_gyro_over_packet_gaps():
    f = OrientationFilter()
    f.update(pkt(1))
    f.update(pkt(2, gyro=(0, 0, 10.0)))         # 10 °/s × 1 s
    o = f.update(pkt(4, gyro=(0, 0, 10.0)))     # paket 3 hilang: 10 °/s × 2 s
    assert o["yaw"] == pytest.approx(30.0)
    assert o["spin"] == 10.0
    f.reset_yaw()
    assert f.update(pkt(5))["yaw"] == pytest.approx(0)


def test_long_gap_restarts_from_accelerometer():
    f = OrientationFilter()
    f.update(pkt(1))
    f.update(pkt(2, gyro=(50.0, 0, 0)))  # roll ikut gyro
    o = f.update(pkt(20, acc=(0.0, 0.0, 9.81)))  # jeda 18 s > 5 s
    assert o["roll"] == pytest.approx(0)


def test_missing_accelerometer_returns_none():
    v = pkt(1)
    v["ACCEL_R"] = None
    assert OrientationFilter().update(v) is None


def test_fast_mode_uses_packet_period():
    # mode latihan 20 ms: 50 paket x 10 deg/s x 0,02 s = 10 deg
    f = OrientationFilter()
    f.update(pkt(1), period=0.02)
    for c in range(2, 52):
        o = f.update(pkt(c, gyro=(0, 0, 10.0)), period=0.02)
    assert o["yaw"] == pytest.approx(10.0)
