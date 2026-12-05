# Penggunaan

## Pengaturan (⚙)

- **Team ID** – dipakai di nama `Flight_<TEAM_ID>.csv` dan di perintah `CMD,<TEAM_ID>,...`
- **Radio** – "Teks per baris (E32 / USB)". Opsi RAK3172 sisa rencana lama, nggak dipakai
- **Baud** – 115200 (sesuai firmware)
- **Laju data simulator** – 1 Hz (kayak lomba, tampilan dihaluskan) atau 20 ms (50 paket/s, buat latihan)
- **Kecepatan simulator** – 1×/5×/20×

Port berlabel (Bluetooth) itu bawaan Windows, bukan ESP32. ESP32 biasanya muncul sebagai CP210x atau CH340
di Device Manager.

## Layar

Atas ke bawah: header (MISSION TIME + status link), bar koneksi, 15 kartu angka, roket 3D, LIVE DATA
(tab TELEMETRY / GPS TRACK), lalu panel lomba: perintah, suhu, link & sensor, grafik sensor, telemetri teks,
log paket + tombol unduh CSV. Footer: jumlah paket, GPS, status sensor, nama CSV, state, echo, suhu.

Tombol kanan bar koneksi:

- **SET HOME** – fix GPS berikutnya (≥ 4 satelit) jadi titik home buat hitung jarak
- **CLEAR TRACK / CLEAR GRAPH** – cuma bersihin tampilan, CSV nggak berubah
- **RESET YAW** – nol-in yaw (yaw dari integrasi gyro, jadi drift)
- **DOWNLOAD MAP** – sengaja dimatiin, tile OSM nggak boleh didownload massal

## Perintah

Tiap perintah ditunggu balasannya di `CMD_ECHO`. Belum dibalas 3 detik → kirim ulang otomatis, maksimal 3×.

| Tombol | Dikirim |
|---|---|
| Telemetri ON / OFF | `CX,ON` / `CX,OFF` |
| Kalibrasi altitude = 0 | `CAL` (di landasan aja, PACKET_COUNT ikut reset) |
| Set waktu (UTC laptop) / dari GPS | `ST,hh:mm:ss` / `ST,GPS` |
| Buzzer ON / OFF | `MEC,BUZZER,ON/OFF` |
| SIM ENABLE / ACTIVATE / DISABLE | `SIM,...` |

Mode SIM: pilih file tekanan dari panitia → SIM ENABLE → SIM ACTIVATE. Setelah itu dashboard kirim
`SIMP,<Pa>` tiap detik. Format file di [format-paket.md](format-paket.md).

Batas suhu bisa diubah lewat **Atur batas** di panel suhu (default 45/60 °C atas, 0/−10 °C bawah, masih tebakan).
Tersimpan di `backend/data/config.json` bareng Team ID.

## CSV

- Disimpan di `backend/data/flight/` (ESP32) atau `backend/data/simulasi/` (simulator)
- File baru tiap CONNECT, yang lama dipindah ke `arsip/`
- Isinya paket mentah persis kayak yang diterima, ditulis tiap paket
- Kalau file lagi dibuka Excel, data masuk ke `Flight_<TEAM_ID>_<waktu>.csv` dan muncul warning.
  Jadi tutup Excel sebelum CONNECT

## Checklist lomba

- Sebelum berangkat: `git pull`, `npm run build`, tes pakai simulator, laptop full, matiin sleep, bawa kabel USB data + flashdisk
- Di lokasi: cek Team ID, tutup Excel, CONNECT, Telemetri ON, pastikan Terkonfirmasi
- Di landasan: Kalibrasi altitude, Set waktu, SET HOME setelah GPS lock
- Habis mendarat: Unduh CSV ke flashdisk juri sebelum ninggalin area

## Error umum

| Masalah | Solusi |
|---|---|
| `WinError 10048` waktu jalanin server | Port 8000 masih dipakai server lama. Tutup, atau pakai `--port 8001` |
| `Gagal membuka COMx: Access is denied` | Port dibuka program lain (Serial Monitor Arduino, cansatv3.py). Tutup dulu |
| CONNECT tapi WAITING FOR DATA terus | Belum Telemetri ON, baud salah, atau radio nggak nyampe |
| Banyak "Paket ditolak" | Format firmware nggak cocok, atau Radio kepilih RAK3172 |
| Warning `TEAM_ID x ≠ y` | Team ID di ⚙ beda sama firmware |
| Tampilan nggak berubah habis update | `npm run build` lalu Ctrl+F5 |
| `python` malah buka Microsoft Store | Python belum masuk PATH, install ulang dengan "Add to PATH" |
