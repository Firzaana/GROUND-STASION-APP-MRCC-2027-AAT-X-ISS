# Ground Station CanSat – MRCC 2027 (AAT × ISS)

Ground station buat CanSat MRCC 2027. Bentuknya web lokal: server Python di laptop baca data dari ESP32 lewat USB,
simpan CSV buat juri, terus tampil di browser. Nggak butuh internet.

```
CanSat (ESP32 + sensor) --E32 LoRa--> E32 + ESP32 (gcs_bridge) --USB--> backend Python --> browser
```

## Isi repo

- `ground-station/backend/` – server FastAPI: baca serial, parser paket, CSV, perintah, simulator
- `ground-station/frontend/` – dashboard React + TypeScript (Vite), roket 3D pakai three.js
- `ground-station/firmware/` – kode ESP32: `cansat/` dan `gcs_bridge/` ([README](ground-station/firmware/README.md))
- `ground-station/desktop/` – dashboard Tkinter lama (`cansatv3.py`), cadangan
- `docs/` – catatan lain (lihat bawah)
- `OBDH x APP_ISS (v2).pdf` – rancangan awal UI

## Install

Butuh Git, Python 3.11+ (centang "Add to PATH" pas install), Node.js 18+.

```powershell
git clone https://github.com/Firzaana/GROUND-STASION-APP-MRCC-2027-AAT-X-ISS.git
cd GROUND-STASION-APP-MRCC-2027-AAT-X-ISS\ground-station\backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -q
cd ..\frontend
npm install
npm run build
```

pytest harusnya 65 passed. Warning chunk > 500 kB pas build itu normal.

## Jalanin

```powershell
cd ground-station\backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000
```

Buka http://127.0.0.1:8000 → PORT pilih **SIMULATOR** → **CONNECT**. Simulator muter satu penerbangan ±3 menit.

Kalau pakai ESP32: pilih COM-nya, di ⚙ set Radio = "Teks per baris (E32 / USB)" dan Baud 115200, CONNECT,
terus klik **Telemetri ON** (CanSat diam dulu sampai dapat CX ON).

Habis ubah kode frontend, `npm run build` lagi lalu Ctrl+F5 di browser. Buat ngoding tampilan lebih enak pakai
`npm run dev` (http://localhost:5173, backend tetap jalan di 8000).

## Docs

- [docs/penggunaan.md](docs/penggunaan.md) – tombol & panel, perintah, mode SIM, CSV, checklist lomba, error umum
- [docs/kode.md](docs/kode.md) – struktur kode, alur paket, API, cara nambah field/perintah
- [docs/format-paket.md](docs/format-paket.md) – field paket, CSV, perintah + CMD_ECHO
- [docs/status.md](docs/status.md) – yang udah/belum, masalah yang diketahui, next step

Rulebook MRCC belum keluar, jadi format dan aturan sementara ngikut
[AAS CanSat Mission Guide 2026](https://cansatcompetition.com/docs/CanSat_Mission_Guide_2026.pdf).
