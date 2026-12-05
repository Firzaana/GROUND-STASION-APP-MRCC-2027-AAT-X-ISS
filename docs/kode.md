# Kode

Satu proses: `uvicorn gs.app:app`. Backend sekalian nyajiin `frontend/dist`, jadi pas lomba cukup satu server.
Semua hitungan (statistik, orientasi, paket hilang) di backend biar bisa dites pytest; frontend cuma nampilin.

## Backend (`ground-station/backend/gs/`)

| File | Isi |
|---|---|
| `app.py` | FastAPI + class `Hub` (pusat alur data), endpoint REST & WebSocket |
| `packet.py` | Daftar field paket, `parse_packet()`, `format_packet()`, header CSV, STATES. Ubah format paket di sini |
| `links.py` | `SerialLink` (baca COM di thread) dan `SimLink` (simulator) |
| `simulator.py` | CanSat palsu + jawab perintah. Profil terbang di `SimConfig` |
| `tracker.py` | Paket diterima/hilang/ditolak, apogee, kec. turun, suhu. Batas suhu default di `TempThresholds` |
| `orientation.py` | Complementary filter → roll/pitch/yaw, g-force, tilt, spin |
| `commands.py` | `build_command()`, `CommandTracker` (kirim ulang), `parse_sim_profile()` |
| `csvlog.py` | Tulis `Flight_<TEAM_ID>.csv`, arsip file lama, fallback kalau dikunci |
| `rak3172.py` | Parser AT RAK3172, nggak kepakai sejak ganti E32 |

Alur satu paket di `Hub.on_rx()`: parse → cek TEAM_ID → tracker → tulis CSV → cek CMD_ECHO → orientasi →
simpan di `history` → broadcast WebSocket. Paket rusak nggak masuk CSV. Baris yang diawali `#` dianggap
catatan firmware, bukan paket.

## Frontend (`ground-station/frontend/src/`)

- `App.tsx` – layout + logika GPS (home, track, jarak)
- `useGroundStation.ts` – WebSocket + state. Pesan dikumpulin dan di-apply tiap 40 ms biar mode 20 ms nggak berat
- `useTween.ts` – animasi angka (cuma aktif di 1 Hz)
- `components/` – `Header`, `ConnectionBar`, `Cards`, `Rocket3D`, `LiveData`, `GpsTrack`, `LineChart`,
  `CommandPanel`, `Panels` (suhu, link, grafik, telemetri teks, log), `Footer`

## API

| | Path | Body |
|---|---|---|
| GET | `/api/status`, `/api/ports`, `/api/csv` | |
| POST | `/api/connect` | `{mode: "sim"\|"serial", port, baud, radio: "raw"\|"rak3172", speed, period_ms: 1000\|20}` |
| POST | `/api/disconnect`, `/api/orientation/reset-yaw` | |
| POST | `/api/command` | `{cmd, arg}` |
| POST | `/api/sim/profile` | `{name, text}` |
| GET/PUT | `/api/config` | `{team_id, thresholds}` |

WebSocket `/ws` kirim `snapshot` (pas baru nyambung), `reset` (habis CONNECT), `packet`, `status`, `event`.
Docs otomatis FastAPI ada di http://127.0.0.1:8000/docs.

## Dev

```powershell
# terminal 1
cd ground-station\backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000 --reload
# terminal 2
cd ground-station\frontend
npm run dev
```

Sebelum commit: `pytest` lulus dan `npm run build` sukses. Frontend belum ada tes, cek manual pakai simulator.

## Nambah field paket

1. `packet.py` – tambah di `REQUIRED` (urut rulebook) atau `OPTIONAL` (setelah `,,`). Header CSV ikut otomatis
2. `simulator.py` – isi nilainya
3. `tests/test_core.py` – update `SAMPLE`
4. `types.ts` – tambah di `Values`, lalu tampilin di `Panels.tsx` / `Cards.tsx`
5. `firmware/cansat/cansat.ino` – `buildPacket()`

## Nambah perintah

`commands.py` (`build_command()` + echo) → `simulator.py` → tombol di `CommandPanel.tsx` →
`cansat.ino` → tes di `test_commands.py`.

## Catatan

- Jangan ada yang ngubah isi CSV dari tampilan; paket ditulis mentah
- Tetap offline: jangan pakai CDN, Google Fonts, atau peta online sebagai fitur wajib
- Tile OSM nggak boleh didownload massal; peta offline harus dari tile bikinan sendiri (Geofabrik → PMTiles)
- Versi library dikunci, jangan `npm update` dekat lomba
- `backend/data/`, `.venv/`, `node_modules/`, `dist/` nggak di-commit
- `.gitignore` root pakai whitelist: file/folder baru di root harus ditambah di situ biar ikut ke-commit
