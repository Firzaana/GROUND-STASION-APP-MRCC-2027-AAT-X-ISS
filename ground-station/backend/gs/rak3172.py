"""Penerjemah AT command RAK3172 (firmware RUI3, mode LoRa P2P).

Paket masuk dari modul berbentuk ``+EVT:RXP2P:<RSSI>:<SNR>:<payload hex>``.
Format ini dari dokumentasi RAKwireless untuk RUI3; firmware lama bisa berbeda,
jadi cocokkan dulu dengan modul yang dipakai sebelum lomba.
"""
from __future__ import annotations

from dataclasses import dataclass

RX_PREFIX = "+EVT:RXP2P:"


@dataclass
class RadioConfig:
    frequency_hz: int = 921_500_000
    spreading_factor: int = 7
    bandwidth_khz: int = 125
    coding_rate: int = 0  # 0 = 4/5
    preamble: int = 8
    tx_power_dbm: int = 14

    def init_commands(self) -> list[str]:
        p2p = (f"AT+P2P={self.frequency_hz}:{self.spreading_factor}:{self.bandwidth_khz}:"
               f"{self.coding_rate}:{self.preamble}:{self.tx_power_dbm}")
        return ["AT+NWM=0", p2p, "AT+PRECV=65534"]


@dataclass
class RxEvent:
    rssi: int
    snr: int
    text: str


def parse_line(line: str) -> RxEvent | None:
    """Kembalikan RxEvent untuk baris paket masuk, None untuk baris lain (OK, timeout, dll.)."""
    line = line.strip()
    if not line.startswith(RX_PREFIX) or "TIMEOUT" in line:
        return None
    parts = line[len(RX_PREFIX):].split(":", 2)
    if len(parts) != 3:
        return None
    rssi_s, snr_s, payload_hex = parts
    try:
        payload = bytes.fromhex(payload_hex.strip())
        return RxEvent(rssi=int(rssi_s), snr=int(snr_s),
                       text=payload.decode("ascii", errors="replace").strip())
    except ValueError:
        return None


def send_commands(text: str) -> list[str]:
    """Urutan AT untuk mengirim satu perintah: berhenti terima, kirim, terima lagi (half-duplex)."""
    return ["AT+PRECV=0", f"AT+PSEND={text.encode('ascii').hex().upper()}", "AT+PRECV=65534"]
