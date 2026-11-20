# Ground Station CanSat (MRC 2027)

Aplikasi lokal untuk memantau telemetri CanSat: radio (RAK3172) → USB → backend Python → browser.
Tidak butuh internet saat dipakai.

## Yang sudah jalan

- Membaca paket telemetri format AAS (ASCII, dipisah koma) termasuk field tambahan setelah `,,`.
- Dua sumber data: **Simulator** (tanpa hardware) dan **port serial** (RAK3172 mode AT LoRa P2P, atau teks mentah).
- File `Flight_<TEAM_ID>.csv` ditulis tiap paket (header + baris persis seperti diterima, CRLF seperti Excel).
  Simulator menulis ke `backend/data/simulasi/`, radio asli ke `backend/data/flight/`.
  File lama tidak ditimpa, dipindah ke subfolder `arsip/`.
- Dashboard: header (koneksi, waktu misi, paket diterima/hilang, state), altitude, monitoring suhu
  (batas bisa diatur), 7 grafik, link (RSSI/SNR/packet loss + catatan radio), telemetri teks, log paket + unduh CSV.

Belum dibuat: orientasi 3D, peta GPS, panel perintah (CX, CAL, ST, SIM/SIMP, MEC), replay.

## Pertama kali (sekali saja)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm install
npm run build
```

## Menjalankan (saat uji / lomba)

```powershell
cd backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000
```

Buka http://127.0.0.1:8000, isi Team ID, pilih **Simulator** atau **Radio lewat port serial**, lalu **Hubungkan**.

## Saat mengembangkan tampilan

Jalankan backend seperti di atas, lalu di terminal lain:

```powershell
cd frontend
npm run dev
```

Buka http://localhost:5173 (perubahan kode langsung terlihat).

## Tes

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
```

## Struktur

```
backend/gs/packet.py     skema paket (satu sumber kebenaran) + parser/formatter
backend/gs/rak3172.py    AT command RAK3172: +EVT:RXP2P:<rssi>:<snr>:<hex>, kirim half-duplex
backend/gs/csvlog.py     penulis Flight_<TEAM_ID>.csv
backend/gs/tracker.py    paket diterima/hilang, apogee, kecepatan turun, statistik & status suhu
backend/gs/simulator.py  CanSat palsu (profil terbang ±1 km)
backend/gs/links.py      sumber data: simulator / serial
backend/gs/app.py        server FastAPI + WebSocket /ws
frontend/src/            dashboard React
```

Catatan: format event RAK3172 diambil dari dokumentasi RUI3; cocokkan dengan firmware modul sebelum uji jarak.
