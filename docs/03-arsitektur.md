# 3. Arsitektur dan panduan pengembang

Dokumen ini untuk yang akan **mengubah kode**. Pemakaian biasa cukup [02-penggunaan.md](02-penggunaan.md).

## Gambaran besar

```mermaid
flowchart LR
  subgraph Laptop
    direction LR
    subgraph Backend["Backend Python · ground-station/backend/gs"]
      L["links.py<br/>SerialLink / SimLink"] --> H["app.py · Hub<br/>on_rx()"]
      H --> P["packet.py<br/>parse_packet()"]
      H --> T["tracker.py<br/>statistik"]
      H --> O["orientation.py<br/>roll/pitch/yaw"]
      H --> C["csvlog.py<br/>Flight_TEAMID.csv"]
      H --> K["commands.py<br/>CMD + CMD_ECHO"]
      K --> L
      S["simulator.py"] --> L
    end
    H <-->|"WebSocket /ws + REST /api"| F["Frontend React<br/>ground-station/frontend/src"]
  end
  U["ESP32 lewat USB<br/>(COMx)"] <--> L
```

- **Satu proses** saja: `uvicorn gs.app:app`. Backend sekaligus menyajikan hasil build frontend
  (`frontend/dist`), jadi di hari lomba cukup satu server di port 8000. Semua jalan **offline**.
- Backend adalah satu-satunya yang menyentuh port serial dan file CSV. Browser hanya menampilkan dan mengirim
  permintaan; kalau browser ditutup/di-refresh, data dan CSV tetap aman.
- Semua angka dihitung di backend (statistik, orientasi, paket hilang) supaya sama untuk semua tab browser yang
  terbuka, dan bisa dites dengan pytest.

## Struktur folder

```
ground-station/
├── backend/
│   ├── gs/
│   │   ├── app.py          # FastAPI: endpoint REST, WebSocket, class Hub (pusat alur data)
│   │   ├── packet.py       # SKEMA PAKET: daftar field, parse_packet(), format_packet(), CSV_HEADER, STATES
│   │   ├── links.py        # SimLink (simulator) dan SerialLink (port COM, thread pembaca)
│   │   ├── simulator.py    # CanSat palsu: profil terbang + menjawab perintah
│   │   ├── tracker.py      # paket diterima/hilang/ditolak, apogee, kec. turun, suhu min/maks/laju
│   │   ├── orientation.py  # complementary filter gyro+accel → roll/pitch/yaw, g-force, tilt, spin
│   │   ├── commands.py     # build_command(), CommandTracker (kirim ulang), parse_sim_profile()
│   │   ├── csvlog.py       # CsvLogger: tulis CSV juri, arsip file lama, fallback kalau terkunci
│   │   └── rak3172.py      # parser AT RAK3172 (belum terpakai, radio sekarang E32)
│   ├── tests/              # pytest
│   ├── data/               # (dibuat otomatis, tidak masuk git) config.json, simulasi/, flight/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx               # tata letak halaman + logika GPS (home, lintasan, jarak)
│   │   ├── useGroundStation.ts   # koneksi WebSocket + reducer state + helper api()
│   │   ├── useTween.ts           # animasi angka (penghalusan di 1 Hz)
│   │   ├── types.ts              # tipe data dari backend
│   │   ├── styles.css            # semua gaya (tema terang)
│   │   └── components/
│   │       ├── Header.tsx        # judul, MISSION TIME, status link
│   │       ├── ConnectionBar.tsx # PORT, ⚙ pengaturan, CONNECT, tombol peta/grafik
│   │       ├── Cards.tsx         # 15 kartu angka
│   │       ├── Rocket3D.tsx      # roket 3D (three.js), logo digambar di canvas
│   │       ├── LiveData.tsx      # tab TELEMETRY (gyro + altitude) / GPS TRACK
│   │       ├── GpsTrack.tsx      # gambar lintasan GPS (tanpa peta dasar)
│   │       ├── LineChart.tsx     # grafik garis SVG ringan buatan sendiri
│   │       ├── CommandPanel.tsx  # panel perintah ke CanSat
│   │       ├── Panels.tsx        # suhu, link, grafik sensor, telemetri teks, log CSV
│   │       └── Footer.tsx        # baris status bawah
│   ├── package.json / package-lock.json
│   └── vite.config.ts            # dev server 5173, proxy /api dan /ws ke 8000
├── firmware/                     # kode ESP32 (lihat firmware/README.md)
└── desktop/                      # dashboard Tkinter cansatv3.py (cadangan)
```

## Alur satu paket

1. `SerialLink` membaca port COM di thread terpisah, satu baris per paket.
   Baris yang diawali `#` dianggap **catatan firmware** (bukan paket) dan diteruskan sebagai kejadian `"< ..."`.
2. `Hub.on_rx()` di `app.py`:
   1. `parse_packet()` – baca field per posisi kolom. Kalau rusak → `PacketError`, dihitung "ditolak", **tidak**
      ditulis ke CSV.
   2. Cek TEAM_ID sama dengan pengaturan (kalau beda: peringatan, paket tetap disimpan).
   3. `Tracker.on_packet()` – cari nomor paket yang lompat (= paket hilang), update apogee, kecepatan turun, suhu.
   4. `CsvLogger.write()` – tulis baris mentah apa adanya ke CSV juri.
   5. `CommandTracker.on_echo()` – kalau `CMD_ECHO` cocok dengan perintah yang ditunggu → terkonfirmasi.
   6. `OrientationFilter.update()` – hitung sudut untuk roket 3D.
   7. Disimpan di `history` (900 paket pada 1 Hz, 3000 pada 20 ms) dan dikirim ke semua browser lewat WebSocket.
3. Frontend (`useGroundStation.ts`) menampung pesan, lalu memperbarui state **sekali tiap 40 ms** (bukan per pesan)
   supaya mode 20 ms tidak membuat React render 50×/detik.

## API backend

REST (semua JSON):

| Method | Path | Isi | Keterangan |
|---|---|---|---|
| GET | `/api/status` | – | Status koneksi, Team ID, perintah aktif, statistik |
| GET | `/api/ports` | – | Daftar port COM `[{device, description}]` |
| POST | `/api/connect` | `{mode: "sim"\|"serial", port, baud, radio: "raw"\|"rak3172", speed, period_ms: 1000\|20}` | Mulai koneksi + file CSV baru. `period_ms` 20 hanya untuk simulator |
| POST | `/api/disconnect` | – | Putus, tutup CSV |
| POST | `/api/command` | `{cmd, arg}` | Kirim perintah (`CX`, `ST`, `CAL`, `SIM`, `SIMP`, `MEC`) |
| POST | `/api/orientation/reset-yaw` | – | Nol-kan yaw |
| POST | `/api/sim/profile` | `{name, text}` | Isi file tekanan untuk mode SIM |
| GET / PUT | `/api/config` | `{team_id, thresholds}` | Team ID (angka) dan batas suhu (harus berurutan) |
| GET | `/api/csv` | – | Unduh file CSV aktif |

Dokumentasi interaktif otomatis dari FastAPI tersedia di **http://127.0.0.1:8000/docs** saat server jalan.

WebSocket `/ws` (server → browser):

| `type` | Kapan | Isi |
|---|---|---|
| `snapshot` | Saat browser baru tersambung | status + seluruh `history` + `events` |
| `reset` | Setelah CONNECT | status (frontend mengosongkan data lama) |
| `packet` | Setiap paket valid | `packet` (values, orientation, rssi, snr, warnings), `missing` (nomor paket hilang), status |
| `status` | Status berubah (perintah, disconnect, dll.) | status |
| `event` | Ada kejadian/log | `{time, level: info\|warn\|error, text}` |

## Mode pengembangan frontend (hot reload)

Saat mengubah tampilan, lebih cepat memakai dev server Vite daripada `npm run build` berulang-ulang:

```powershell
# jendela 1: backend
cd ground-station\backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
# jendela 2: frontend
cd ground-station\frontend
npm run dev
```

Buka **http://localhost:5173**. Perubahan di `src/` langsung tampil. Vite meneruskan `/api` dan `/ws` ke
port 8000 (lihat `vite.config.ts`). Setelah selesai, jalankan `npm run build` supaya versi di port 8000 ikut
terbarui, dan commit kodenya (folder `dist` tidak di-commit).

## Tes

```powershell
cd ground-station\backend
.\.venv\Scripts\python -m pytest -q
```

| File | Menguji |
|---|---|
| `test_core.py` | parser paket, format CSV, RAK3172, tracker, simulator, CsvLogger |
| `test_commands.py` | format perintah, kirim ulang, file profil SIM |
| `test_app.py` | endpoint REST + WebSocket lewat `TestClient` (simulator dipercepat) |
| `test_orientation.py` | complementary filter |

Frontend belum punya tes otomatis; `npm run build` setidaknya memeriksa tipe TypeScript. Cek tampilan dengan
simulator di browser.

**Biasakan:** setiap mengubah backend, jalankan pytest; setiap mengubah frontend, jalankan `npm run build`.
Keduanya harus lolos sebelum commit.

## Resep perubahan yang sering dibutuhkan

### Menambah / mengubah field paket

Kalau rulebook MRCC keluar dengan daftar field berbeda:

1. `backend/gs/packet.py` – ubah `REQUIRED` (field wajib, urut sesuai rulebook) atau `OPTIONAL` (field tambahan
   tim, ditaruh setelah `,,`). Tiap field: `(nama, tipe, jumlah_desimal)`. Header CSV ikut berubah otomatis.
2. `backend/gs/simulator.py` – isi nilai field baru di `next_packet()` supaya simulator tetap valid.
3. `backend/tests/test_core.py` – perbarui `SAMPLE` dan indeks kolom di tes.
4. `frontend/src/types.ts` – tambah nama field di tipe `Values`.
5. Tampilkan di `Panels.tsx` (telemetri teks / grafik) atau `Cards.tsx`.
6. `firmware/cansat/cansat.ino` – fungsi yang menyusun paket harus mengikuti urutan yang sama.

### Menambah perintah

1. `backend/gs/commands.py` – tambah cabang di `build_command()`: validasi argumen + isi `CMD_ECHO` yang diharapkan.
2. `backend/gs/simulator.py` – buat simulator menjawab perintah itu (isi `CMD_ECHO`).
3. `frontend/src/components/CommandPanel.tsx` – tambah tombol `send("NAMA", "ARG")`.
4. `firmware/cansat/cansat.ino` – tangani perintah dan isi `CMD_ECHO`.
5. Tambah tes di `test_commands.py`.

### Mengubah batas suhu bawaan

`TempThresholds` di `backend/gs/tracker.py`. (Nilai yang sudah disimpan pengguna ada di `data/config.json`
dan menang atas nilai bawaan.)

### Mengubah profil simulator

`SimConfig` di `backend/gs/simulator.py`: lama di landasan, percepatan motor, kecepatan turun, ketinggian
pelepasan, peluang paket hilang.

## Catatan desain yang perlu dijaga

- **CSV juri tidak boleh diubah tampilan.** Tombol CLEAR hanya menyaring data di browser. Paket ditulis apa adanya
  (raw), bukan hasil format ulang.
- **Offline.** Jangan menambah library dari CDN, font dari Google Fonts, atau peta online sebagai fitur wajib.
  Semua dependensi dibundel saat `npm run build`.
- **Tile peta OpenStreetMap tidak boleh diunduh massal** (kebijakan tile OSMF). Peta offline harus dibuat dari
  data OSM sendiri (mis. ekstrak Geofabrik → PMTiles/MBTiles) atau penyedia yang mengizinkan.
- **Versi library dikunci** (`package-lock.json`, versi pasti di `package.json`). Jangan `npm update` menjelang lomba.
- **Penghalusan animasi hanya di 1 Hz.** Di 20 ms datanya sudah rapat, penghalusan justru membuat tampilan terlambat.
- **Keterbacaan di bawah matahari** (aturan AAS G14): latar terang, teks gelap, font ≥ 16 px, garis plot tebal.
- Komentar kode dan teks UI berbahasa Indonesia; nama field paket mengikuti aturan lomba (bahasa Inggris, huruf besar).

## Git

- Branch utama: `main`. Untuk perubahan besar, buat branch baru lalu Pull Request.
- Yang **tidak** di-commit (sudah di `.gitignore`): `.venv/`, `node_modules/`, `frontend/dist/`, `backend/data/`
  (berisi CSV terbang dan konfigurasi lokal), `desktop/data/`.
- `.gitignore` di root memakai daftar putih: hanya `README.md`, `docs/`, `ground-station/`, dan PDF rancangan UI
  yang ikut repo. File/folder baru di root harus ditambahkan ke daftar itu kalau ingin di-commit.
