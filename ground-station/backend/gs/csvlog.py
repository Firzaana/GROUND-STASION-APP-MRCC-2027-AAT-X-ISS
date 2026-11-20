"""Penulis file CSV untuk juri: Flight_<TEAM_ID>.csv, satu baris per paket yang diterima."""
from __future__ import annotations

import os
import time
from pathlib import Path

from .packet import CSV_HEADER


class CsvLogger:
    def __init__(self, folder: Path, team_id: str):
        self.folder = Path(folder)
        self.team_id = team_id
        self.path = self.folder / f"Flight_{team_id}.csv"
        self._fh = None
        self.rows = 0

    def open(self) -> None:
        """Mulai file baru. File lama dengan nama sama dipindah ke arsip/, tidak ditimpa."""
        self.folder.mkdir(parents=True, exist_ok=True)
        if self.path.exists() and self.path.stat().st_size > 0:
            archive = self.folder / "arsip"
            archive.mkdir(exist_ok=True)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            self.path.replace(archive / f"Flight_{self.team_id}_{stamp}.csv")
        # newline="" + "\r\n" manual: sama seperti CSV ekspor Excel
        self._fh = open(self.path, "w", encoding="utf-8", newline="")
        self._fh.write(",".join(CSV_HEADER) + "\r\n")
        self._flush()
        self.rows = 0

    def write(self, raw_packet: str) -> None:
        """Tulis paket persis seperti diterima (hanya paket yang lolos parser)."""
        if self._fh is None:
            raise RuntimeError("CsvLogger belum dibuka")
        self._fh.write(raw_packet.strip() + "\r\n")
        self._flush()
        self.rows += 1

    def _flush(self) -> None:
        # Paksa ke disk tiap paket supaya data aman kalau laptop mati mendadak.
        self._fh.flush()
        os.fsync(self._fh.fileno())

    def close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None
