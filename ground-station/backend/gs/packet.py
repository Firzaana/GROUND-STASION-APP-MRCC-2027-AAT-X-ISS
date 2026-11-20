"""Skema paket telemetri: satu sumber kebenaran untuk parser, simulator, dan CSV.

Format mengikuti AAS CanSat Mission Guide (ASCII, dipisah koma, diakhiri CR).
Field tambahan tim dikirim di akhir paket setelah dua koma: ``...,CMD_ECHO,,CURRENT,...``.
Kalau rulebook MRC berbeda, cukup ubah daftar di file ini.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# (nama, tipe, jumlah desimal saat diformat)
REQUIRED: list[tuple[str, type, int]] = [
    ("TEAM_ID", str, 0),
    ("MISSION_TIME", str, 0),
    ("PACKET_COUNT", int, 0),
    ("MODE", str, 0),
    ("STATE", str, 0),
    ("ALTITUDE", float, 1),
    ("TEMPERATURE", float, 1),
    ("PRESSURE", float, 1),
    ("VOLTAGE", float, 1),
    ("GYRO_R", float, 1),
    ("GYRO_P", float, 1),
    ("GYRO_Y", float, 1),
    ("ACCEL_R", float, 2),
    ("ACCEL_P", float, 2),
    ("ACCEL_Y", float, 2),
    ("MAG_R", float, 2),
    ("MAG_P", float, 2),
    ("MAG_Y", float, 2),
    ("GPS_TIME", str, 0),
    ("GPS_ALTITUDE", float, 1),
    ("GPS_LATITUDE", float, 4),
    ("GPS_LONGITUDE", float, 4),
    ("GPS_SATS", int, 0),
    ("CMD_ECHO", str, 0),
]

OPTIONAL: list[tuple[str, type, int]] = [
    ("CURRENT", float, 2),
    ("HUMIDITY", float, 1),
    ("GPS_SPEED", float, 1),
    ("GPS_HEADING", float, 0),
]

REQUIRED_NAMES = [f[0] for f in REQUIRED]
OPTIONAL_NAMES = [f[0] for f in OPTIONAL]
# Kolom CSV: field wajib, satu kolom kosong (dari ",,"), lalu field tambahan.
CSV_HEADER = REQUIRED_NAMES + [""] + OPTIONAL_NAMES

STATES = ["LAUNCH_PAD", "ASCENT", "APOGEE", "DESCENT", "RELEASE", "LANDED"]


class PacketError(ValueError):
    """Paket tidak bisa dibaca; pesannya ditampilkan ke operator."""


@dataclass
class Packet:
    values: dict[str, object]
    raw: str
    warnings: list[str] = field(default_factory=list)

    @property
    def count(self) -> int:
        return int(self.values["PACKET_COUNT"])


def _convert(name: str, kind: type, text: str) -> object:
    text = text.strip()
    if text == "":
        return None  # mis. GPS belum fix
    if kind is str:
        return text
    try:
        return kind(text) if kind is float else int(float(text))
    except ValueError as exc:
        raise PacketError(f"{name} bukan angka: {text!r}") from exc


def parse_packet(line: str) -> Packet:
    """Ubah satu baris teks paket menjadi :class:`Packet`. Lempar PacketError kalau rusak."""
    raw = line.strip()
    if not raw:
        raise PacketError("paket kosong")

    # Dibaca per posisi kolom, BUKAN dipotong di ",," pertama: field wajib yang kosong
    # (mis. GPS belum fix) juga menghasilkan ",," di tengah paket.
    parts = raw.split(",")
    n = len(REQUIRED)
    if len(parts) < n:
        raise PacketError(f"jumlah field {len(parts)}, seharusnya minimal {n}")

    values: dict[str, object] = {}
    for (name, kind, _), text in zip(REQUIRED, parts[:n]):
        values[name] = _convert(name, kind, text)

    warnings: list[str] = []
    extra_parts: list[str] = []
    if len(parts) > n:
        if parts[n].strip() != "":
            raise PacketError(f"setelah CMD_ECHO harus ada kolom kosong (',,'), "
                              f"ditemukan {parts[n]!r}")
        extra_parts = parts[n + 1:]
        if len(extra_parts) != len(OPTIONAL):
            warnings.append(f"field tambahan {len(extra_parts)}, seharusnya {len(OPTIONAL)}")
    for i, (name, kind, _) in enumerate(OPTIONAL):
        text = extra_parts[i] if i < len(extra_parts) else ""
        try:
            values[name] = _convert(name, kind, text)
        except PacketError as exc:
            values[name] = None
            warnings.append(str(exc))

    if values["PACKET_COUNT"] is None:
        raise PacketError("PACKET_COUNT kosong")
    if values["STATE"] not in STATES:
        warnings.append(f"STATE tidak dikenal: {values['STATE']}")
    return Packet(values=values, raw=raw, warnings=warnings)


def _fmt(value: object, kind: type, decimals: int) -> str:
    if value is None:
        return ""
    if kind is float:
        return f"{float(value):.{decimals}f}"
    return str(value)


def format_packet(values: dict[str, object]) -> str:
    """Kebalikan parse_packet: dipakai simulator (dan nanti firmware sebagai acuan)."""
    main = ",".join(_fmt(values.get(n), k, d) for n, k, d in REQUIRED)
    extra = ",".join(_fmt(values.get(n), k, d) for n, k, d in OPTIONAL)
    return f"{main},,{extra}"
