# 5. Status proyek dan langkah lanjutan

Kondisi per **Desember 2026**. Perbarui file ini setiap ada perubahan besar, supaya orang berikutnya tidak
menebak-nebak.

## Sudah jadi dan sudah dites

| Bagian | Status | Cara dites |
|---|---|---|
| Parser paket format AAS + field tambahan | ✅ | pytest |
| File CSV juri (header, arsip file lama, tahan file terkunci Excel) | ✅ | pytest |
| Simulator CanSat (1 Hz dan 20 ms, menjawab perintah) | ✅ | pytest + browser |
| Statistik: paket diterima/hilang/ditolak, apogee, kec. turun, suhu | ✅ | pytest |
| Perintah CX, ST, CAL, SIM/SIMP, MEC BUZZER + konfirmasi CMD_ECHO + kirim ulang | ✅ | pytest + simulator |
| Orientasi (complementary filter) untuk roket 3D | ✅ | pytest + browser |
| Dashboard web: semua panel, roket 3D, grafik, lintasan GPS, penghalusan 1 Hz | ✅ | browser dengan simulator |
| Firmware `gcs_bridge` (E32 ↔ USB) | ✅ kompilasi | belum dengan radio asli |
| Firmware `cansat` (paket, perintah, state machine, SD, NVS) | ✅ kompilasi | uji meja USB sebagian |
| Dashboard desktop `cansatv3.py` versi disesuaikan | ✅ | port serial palsu |

## Belum diuji dengan hardware asli

Ini prioritas begitu hardware tersedia:

1. **Rantai radio lengkap**: CanSat E32 → E32 ground station → ESP32 `gcs_bridge` → USB → dashboard.
   Cek tidak ada karakter rusak, paket tidak terpotong, dan perintah sampai ke CanSat (half-duplex).
2. **Jarak**: 300 m, 500 m, 1 km, termasuk CanSat di **atas** ground station (antena vertikal lemah ke arah atas).
   Catat packet loss di panel Link & sensor.
3. **Airtime**: paket ±150–200 byte pada 1 Hz harus muat di air rate E32. Kalau sering hilang, naikkan air rate
   atau perpendek paket.
4. **Sumbu sensor**: arah roll/pitch/yaw di roket 3D harus cocok dengan CanSat asli. Atur `AXIS_SIGN` di firmware.
5. **Uji panas**: suhu di dalam CanSat saat dijemur, untuk menentukan batas Waspada/Bahaya yang sebenarnya.
6. **Baterai**: berapa lama CanSat tahan menyala di landasan + terbang.

## Keterbatasan yang diketahui

| Keterbatasan | Penjelasan | Jalan keluar |
|---|---|---|
| Panel LIVE DATA memakai **tab** | Aturan AAS G15 melarang tab (semua data harus tampil sekaligus). Tab dipertahankan supaya tata letak sama dengan dashboard Python tim | Sebelum lomba, ubah jadi dua panel berdampingan kalau rulebook MRCC juga melarang |
| RSSI/SNR selalu "n/a" | Modul E32 tidak melaporkan RSSI/SNR dalam mode transparan | Opsional: `gcs_bridge` menambahkan RSSI kalau modul mendukung |
| VOLTAGE kosong | Pembagi tegangan baterai belum dipasang (`VBAT_PIN -1` di firmware) | Pasang resistor pembagi ke pin ADC, isi `VBAT_PIN` dan rasionya. **Wajib menurut AAS** |
| CURRENT kosong | Belum ada INA219 di daftar komponen | Tambah INA219, atau hapus field |
| HUMIDITY kosong kalau modul BMP280 | BMP280 tidak punya sensor kelembaban | Pastikan modul yang dibeli benar BME280 (chip ID 0x60) |
| MAG kosong | MPU6050 tidak punya magnetometer | Tambah magnetometer (mis. QMC5883L) atau ganti ke IMU 9-sumbu |
| Yaw bergeser (drift) | Yaw dari integrasi gyro tanpa magnetometer | Tombol RESET YAW; solusi permanen = magnetometer |
| Label panel suhu menulis "TMP117" | TEMPERATURE sekarang dari BME280/BMP280; TMP117 belum ada di daftar komponen | Ganti label di `Panels.tsx` atau tambah TMP117 |
| Mekanisme release belum ada | Ada `TODO` di state RELEASE di `cansat.ino` | Isi setelah desain mekanik release jadi |
| Mode 20 ms hanya simulator | Radio asli tidak sanggup 50 paket/detik, dan lomba mewajibkan 1 Hz | Disengaja |
| Tidak ada peta dasar | Tile OpenStreetMap tidak boleh diunduh massal untuk offline. GPS TRACK hanya menggambar lintasan relatif ke home | Buat tile sendiri dari data OSM (Geofabrik → PMTiles/MBTiles), lalu tampilkan dengan Leaflet/MapLibre |
| Belum ada replay | Belum bisa memutar ulang file CSV hasil terbang | Lihat langkah lanjutan |
| Parser RAK3172 tidak terpakai | Dulu radio direncanakan RAK3172, sekarang E32 | Biarkan (dites) atau hapus kalau pasti tidak dipakai |
| Frontend belum punya tes otomatis | Hanya pengecekan tipe saat build | Tambah Vitest untuk logika (thin, GPS, format angka) |

## Keputusan yang masih terbuka

1. **Rulebook MRCC 2027** belum didapat. Begitu ada, cocokkan: daftar & urutan field, laju paket, daftar perintah,
   state misi, aturan tampilan (tab, ukuran font), format nama file CSV. Hampir semua cukup diubah di
   `packet.py` + `commands.py` + firmware (lihat [03-arsitektur.md](03-arsitektur.md)).
2. **Jenis radio wajib?** Lomba AAS mewajibkan XBee. Kalau MRCC juga mewajibkan, E32/LoRa tidak boleh dipakai.
   Pastikan sebelum membeli/memasang.
3. **Batas suhu** 45 °C / 60 °C masih usulan. Cocokkan dengan datasheet radio dan baterai + hasil uji panas.
4. **Dokumen divisi belum sinkron dengan daftar komponen (BOM).** Beberapa dokumen lama menyebut BNO055, TMP117,
   NEO-M8N, RAK3172, MS5611, sedangkan BOM terbaru memakai MPU6050, BME280, NEO-6M, E32-900T20D. Kode mengikuti BOM.
   Kalau tim kembali ke komponen lama, firmware perlu diubah (aplikasi web hampir tidak terpengaruh).
5. Frekuensi radio: pastikan pita yang dipakai legal di Malaysia (sumber sekunder menyebut 919–923 MHz).

## Langkah lanjutan yang disarankan (urut prioritas)

1. **Uji hardware** sesuai daftar "Belum diuji" di atas, terutama rantai radio dan perintah.
2. **Pembagi tegangan baterai** → field VOLTAGE terisi (wajib AAS).
3. **Ganti tab LIVE DATA jadi tampilan berdampingan** (aturan G15) kalau rulebook MRCC melarang tab.
4. **Replay dari CSV**: pilih file `Flight_*.csv`, putar ulang di dashboard (bisa memakai `SimLink`
   dengan sumber baris dari file). Berguna untuk evaluasi setelah terbang dan presentasi.
5. **Peta offline** dari tile buatan sendiri + tombol "Buka di Google Maps" (link biasa, tanpa cache tile).
6. **Mekanisme release** di firmware + perintah `MEC,RELEASE,ON` dan tombolnya.
7. Tes frontend (Vitest) dan CI GitHub Actions sederhana (`pytest` + `npm run build`).
8. Opsional: bungkus jadi aplikasi desktop (Tauri/Electron) supaya cukup klik dua kali.

## Hari pertama untuk pengelola baru

1. Ikuti [01-instalasi.md](01-instalasi.md) sampai simulator jalan.
2. Main-main dengan semua tombol di [02-penggunaan.md](02-penggunaan.md), termasuk mode SIM dengan file tekanan
   buatan sendiri.
3. Baca [03-arsitektur.md](03-arsitektur.md), lalu buka `backend/gs/app.py` (class `Hub`) dan `frontend/src/App.tsx`.
   Dua file itu adalah "pusat" aplikasi.
4. Coba ubah sesuatu yang kecil (misalnya teks judul di `Header.tsx`), jalankan `npm run dev`, lihat hasilnya.
5. Jalankan `pytest` dan `npm run build`, commit, push. Kalau keduanya lolos, kamu siap melanjutkan.
