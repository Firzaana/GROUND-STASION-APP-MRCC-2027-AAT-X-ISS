# Dashboard desktop (cansatv3.py)

Dashboard Tkinter buatan tim: model roket 3D, orientasi, grafik gyro & altitude, peta jejak GPS.

## Menjalankan

```powershell
python -m pip install pyserial numpy matplotlib requests pillow
python cansatv3.py
```

Pilih port, klik **CONNECT**.

## Format yang dibaca

| Firmware | Format | Kecepatan | Lewat |
|---|---|---|---|
| `../firmware/cansat/cansat.ino` (baru) | paket AAS (TEAM_ID, MISSION_TIME, PACKET_COUNT, …) | 1 Hz | radio E32 lewat jembatan GCS, atau USB |
| `arsip/MCU_CANSAT_lama.ino` (lama) | 19 kolom (millis, ax, ay, …) | ±20 Hz | USB |

Format dikenali otomatis per baris. Baris yang diawali `#` adalah catatan firmware dan tampil di footer.

## Yang diubah dari versi lama (`arsip/cansatv3_lama.py`)

- **Membaca paket AAS.** Gyro °/s, tekanan kPa, dan kecepatan m/s diubah ke satuan internal yang sama
  seperti sebelumnya. Untuk paket AAS, sumbu **tidak** di-remap lagi karena firmware baru sudah memetakannya
  dengan konstanta yang sama (`AXIS_SOURCE` / `AXIS_SIGN`). Format lama tetap di-remap seperti dulu.
- **Tidak lagi membeku di 1 Hz.** Dulu paket dengan jeda > 0,5 s dibuang (`continue`), jadi lewat radio
  hanya paket pertama yang tampil. Sekarang data selalu disimpan; jeda waktu dihitung dari `PACKET_COUNT`
  (paket AAS) atau `millis` (format lama). Kalau jedanya tidak masuk akal (paket pertama, jeda > 5 s, restart),
  orientasi dimulai ulang dari accelerometer. Kekuatan filter disesuaikan dengan jeda (setara alpha 0,98 pada 20 Hz).
- **Menyimpan CSV** di folder `data/`: paket AAS ke `Flight_<TEAM_ID>.csv` (header + baris persis seperti
  diterima, untuk juri), format lama ke `uji_meja_<waktu>.csv`. File lama dengan nama sama dipindah ke `data/arsip/`.
- **Menghitung paket hilang** dari lompatan `PACKET_COUNT` (footer: `PACKETS … HILANG …`).
- Jam di header memakai `MISSION_TIME` dari CanSat kalau ada; footer menampilkan STATE, MODE, CMD_ECHO, nama CSV,
  dan catatan firmware.
- Status "LINK ACTIVE" bertahan sampai 2,5 s tanpa paket (sebelumnya 1 s, akan berkedip di 1 Hz).
- Kecepatan GPS ditampilkan dalam m/s (satuan SI). Field kosong di paket tampil `--`.
- **Tema terang** (latar putih/abu muda, teks gelap, warna aksen digelapkan supaya kontras). Model 3D memakai
  latar abu muda supaya roket putih tetap terlihat. Semua warna ada di bagian `THEME` di awal file.

## Catatan

- Aplikasi utama untuk lomba adalah web dashboard di `../backend` + `../frontend` (CSV juri, perintah ke CanSat,
  monitoring suhu, font besar). Tata letaknya meniru dashboard ini. Dashboard ini tetap berguna sebagai cadangan
  dan untuk uji di meja. Jangan buka port COM yang sama di dua aplikasi sekaligus.
- Tombol **DOWNLOAD MAP** mengunduh tile dari tile.openstreetmap.org untuk dipakai offline; kebijakan pemakaian
  tile OSMF tidak mengizinkan unduhan untuk offline. Sebaiknya peta dibuat dari data OSM sendiri atau dari
  penyedia yang mengizinkan.
