# Ground Station CanSat – MRCC 2027 (AAT × ISS)

Aplikasi ground station untuk memantau CanSat di **Malaysia Rocket CanSat Competition (MRCC) 2027**,
kategori Roket 1 km + CanSat. Proyek kolaborasi **Aether Aerospace Team (AAT)** dan **ISS**, Telkom University.

Aplikasi ini **web lokal**: server Python berjalan di laptop, membaca radio penerima lewat USB, menyimpan data
untuk juri, lalu menampilkan semuanya secara real time di browser. Tidak butuh internet, karena lokasi peluncuran
biasanya tanpa sinyal.

## Isi repo

| Folder | Isi | Dipakai untuk |
|---|---|---|
| [`ground-station/backend/`](ground-station/backend) | Server Python (FastAPI): baca port serial, cek paket, tulis CSV, kirim perintah, simulator | Aplikasi utama |
| [`ground-station/frontend/`](ground-station/frontend) | Dashboard React + TypeScript (Vite), roket 3D (Three.js) | Aplikasi utama |
| [`ground-station/firmware/`](ground-station/firmware) | Kode ESP32: `cansat/` (di dalam CanSat) dan `gcs_bridge/` (radio darat → USB) | Hardware |
| [`ground-station/desktop/`](ground-station/desktop) | Dashboard desktop Tkinter buatan tim (`cansatv3.py`), cadangan dan uji meja | Cadangan |
| [`docs/`](docs) | Panduan lengkap (lihat di bawah) | Semua orang |
| `OBDH x APP_ISS (v2).pdf` | Rancangan awal tampilan, satu slide per panel | Referensi |

## Mulai dari sini

| Kalau kamu ingin… | Baca |
|---|---|
| Memasang aplikasi di laptop baru | [docs/01-instalasi.md](docs/01-instalasi.md) |
| Menjalankan dan memakai dashboard (simulator atau CanSat asli) | [docs/02-penggunaan.md](docs/02-penggunaan.md) |
| Memahami dan mengubah kode | [docs/03-arsitektur.md](docs/03-arsitektur.md) |
| Mengetahui format paket telemetri, CSV, dan perintah | [docs/04-format-paket-dan-perintah.md](docs/04-format-paket-dan-perintah.md) |
| Tahu apa yang sudah jadi, belum diuji, dan harus dikerjakan berikutnya | [docs/05-status-dan-lanjutan.md](docs/05-status-dan-lanjutan.md) |
| Memasang firmware ke ESP32 | [ground-station/firmware/README.md](ground-station/firmware/README.md) |

## Mencoba dalam 5 menit

Butuh **Git**, **Python 3.11 atau lebih baru**, dan **Node.js 18 atau lebih baru**. Perintah di bawah untuk
PowerShell (Windows).

```powershell
git clone https://github.com/Firzaana/GROUND-STASION-APP-MRCC-2027-AAT-X-ISS.git
cd GROUND-STASION-APP-MRCC-2027-AAT-X-ISS\ground-station\backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm install
npm run build
cd ..\backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000
```

Buka **http://127.0.0.1:8000**, pilih PORT **SIMULATOR**, klik **CONNECT**. Data palsu satu penerbangan
(±3 menit) mulai mengalir. Penjelasan setiap langkah ada di [docs/01-instalasi.md](docs/01-instalasi.md).

## Alur data

```mermaid
flowchart LR
  S["Sensor<br/>MPU6050 · BME280 · NEO-6M"] --> E["ESP32<br/>firmware/cansat"]
  E -->|UART| R1["E32-900T20D<br/>LoRa"]
  R1 -.->|radio · 1 paket/detik| R2["E32-900T20D<br/>ground station"]
  R2 -->|UART| G["ESP32 DevKit<br/>firmware/gcs_bridge"]
  G -->|USB serial| B["Backend Python<br/>FastAPI"]
  B -->|WebSocket| F["Dashboard<br/>React di browser"]
  B --> C[("Flight_TEAMID.csv<br/>untuk juri")]
```

Perintah dari dashboard (misalnya `CX ON`) berjalan ke arah sebaliknya: browser → backend → USB → radio → CanSat.
CanSat membalas lewat field `CMD_ECHO` di paket berikutnya.

## Fitur utama

- Tata letak mengikuti dashboard Python tim: header + waktu misi, bar koneksi, 15 kartu angka,
  roket 3D, grafik gyro & altitude, lintasan GPS.
- Panel lomba: perintah ke CanSat (CX, CAL, ST, SIM/SIMP, buzzer) dengan konfirmasi `CMD_ECHO` dan kirim ulang
  otomatis, monitoring suhu (Aman / Waspada / Bahaya), packet loss, grafik sensor, telemetri lengkap, log paket.
- `Flight_<TEAM_ID>.csv` ditulis otomatis setiap paket, siap diserahkan ke juri.
- Simulator CanSat untuk latihan tanpa hardware, dengan laju 1 Hz (sama dengan lomba) atau 20 ms (latihan).
- 65 tes otomatis untuk backend.

Status lengkap, keterbatasan, dan yang belum diuji ada di [docs/05-status-dan-lanjutan.md](docs/05-status-dan-lanjutan.md).

## Aturan lomba

Rulebook MRCC belum didapat. Sementara ini format paket, perintah, dan aturan tampilan mengacu ke
[AAS CanSat Mission Guide 2026](https://cansatcompetition.com/docs/CanSat_Mission_Guide_2026.pdf).
Begitu rulebook MRCC keluar, cocokkan lagi (lihat daftar di docs/05).
