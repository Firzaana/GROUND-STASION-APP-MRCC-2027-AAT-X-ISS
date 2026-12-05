# 2. Cara menggunakan

Panduan memakai dashboard sehari-hari: latihan dengan simulator, menyambung ke CanSat asli, mengirim perintah,
dan mengambil file CSV untuk juri. Instalasi ada di [01-instalasi.md](01-instalasi.md).

## Menjalankan server

Setiap kali mau memakai aplikasi, buka PowerShell lalu:

```powershell
cd <folder-repo>\ground-station\backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000
```

Buka **http://127.0.0.1:8000** di Chrome atau Edge. Jendela PowerShell harus tetap terbuka selama aplikasi dipakai;
menutupnya = mematikan server. Hentikan dengan **Ctrl + C**.

> Server hanya bisa diakses dari laptop itu sendiri (`127.0.0.1`). Ini disengaja: tidak ada orang lain di jaringan
> yang bisa mengirim perintah ke CanSat.

## A. Latihan tanpa hardware (simulator)

1. PORT → pilih **SIMULATOR** (paling bawah di daftar).
2. Opsional, klik **⚙** untuk mengatur:
   - **Team ID** – angka tim; menentukan nama file `Flight_<TEAM_ID>.csv` dan isi perintah `CMD,<TEAM_ID>,...`.
   - **Laju data simulator** – **1 Hz** (sama dengan lomba, tampilan dihaluskan) atau **20 ms** (50 paket/detik,
     untuk latihan dan mengecek respons grafik/roket 3D; tanpa penghalusan).
   - **Kecepatan simulator** – 1×, 5×, 20× (mempercepat jalannya misi, berguna untuk melihat seluruh
     penerbangan dalam ±10 detik).
3. Klik **CONNECT**.

Simulator memainkan satu penerbangan lengkap (±3 menit pada 1×): diam di landasan ±15 detik, motor menyala,
naik ke ±1 km, puncak, turun dengan parasut ±8 m/s, CanSat dilepas di 500 m, turun ±5 m/s, mendarat.
Sekitar 2% paket sengaja "hilang" supaya penghitung paket hilang bisa dicek. Simulator juga menjawab semua
perintah (CX, CAL, SIM, dst.), jadi panel perintah bisa dilatih.

Data simulator disimpan di `ground-station/backend/data/simulasi/`, terpisah dari data terbang asli.

## B. Dengan CanSat asli

Rangkaian: CanSat (ESP32 + E32) ⇢ radio ⇢ E32 ground station + ESP32 DevKit (`gcs_bridge`) ⇢ kabel USB ⇢ laptop.
Untuk uji meja, ESP32 CanSat juga bisa langsung dicolok USB ke laptop (paket yang sama juga dicetak ke USB).

1. Colok ESP32 ke laptop. Di PORT klik **⟳** untuk memuat ulang daftar, lalu pilih port-nya (misalnya `COM5`).
   Port berlabel *(Bluetooth)* adalah port bawaan Windows, **bukan** ESP32. Kalau ragu, buka *Device Manager →
   Ports (COM & LPT)*: ESP32 biasanya muncul sebagai *Silicon Labs CP210x* atau *USB-SERIAL CH340*.
2. **⚙** → **Radio** = *Teks per baris (E32 / USB)*, **Baud** = *115200* (sesuai firmware).
   Pilihan *RAK3172 (AT)* hanya untuk modul RAK3172, yang saat ini tidak dipakai.
3. Klik **CONNECT**. Kalau CanSat baru dinyalakan, ia dalam keadaan siaga: tekan **Telemetri ON** di panel
   *Perintah ke CanSat* supaya paket mulai dikirim.

Data asli disimpan di `ground-station/backend/data/flight/`.

## Membaca layar

Urutan dari atas ke bawah:

| Bagian | Isi |
|---|---|
| **Header** | Judul, MISSION TIME (dari paket CanSat), lampu status: LINK ACTIVE (hijau, paket masuk dalam 2,5 detik terakhir), WAITING FOR DATA (kuning), OFFLINE / SERVER OFFLINE (merah) |
| **Bar koneksi** | PORT, ⟳, ⚙, CONNECT, DISCONNECT, lalu tombol peta/grafik (lihat tabel berikutnya) |
| **15 kartu** | ALTITUDE, PRESSURE, TEMPERATURE, G-FORCE, LINK RATE, ROLL, PITCH, YAW, SPIN, TILT, LATITUDE, LONGITUDE, SATELLITES, GROUND SPEED, DIST FROM HOME |
| **ATTITUDE · 3D ORIENTATION** | Roket 3D mengikuti roll/pitch/yaw. Hidung roket ke atas = +Z |
| **LIVE DATA** | Tab **TELEMETRY** (grafik gyro + altitude) dan **GPS TRACK** (lintasan, titik home, jarak) |
| **Perintah ke CanSat** | Tombol perintah + status konfirmasi CMD_ECHO (lihat di bawah) |
| **Monitoring suhu CanSat** | Suhu sekarang, status Aman / Waspada / Bahaya, min/maks, laju °C/menit, tombol **Atur batas** |
| **Link & sensor** | Paket diterima / hilang / ditolak, packet loss %, RSSI/SNR (hanya untuk RAK3172), daftar kejadian |
| **Grafik sensor** | Tegangan, arus, percepatan, suhu (dengan garis batas), tekanan, kelembaban |
| **Telemetri lengkap (teks)** | Semua field paket terakhir + satuan, dan "paket terakhir · x s lalu" |
| **Log paket & file CSV** | Tabel paket terbaru (baris oranye = paket hilang), tombol **Unduh CSV (untuk USB juri)** |
| **Footer** | Jumlah paket & yang hilang, GPS LOCKED / NO FIX, MPU/BMP OK, nama file CSV + jumlah baris, STATE, ECHO, suhu, catatan firmware terakhir, peringatan laju 20 ms |

Tombol di kanan bar koneksi:

| Tombol | Fungsi |
|---|---|
| DOWNLOAD MAP | Nonaktif. Tile OpenStreetMap tidak boleh diunduh massal untuk offline (lihat docs/05) |
| SET HOME | Posisi GPS bagus berikutnya (≥ 4 satelit) dijadikan titik home; jarak dihitung dari sini |
| CLEAR TRACK | Hapus lintasan GPS di layar (data CSV tidak berubah) |
| CLEAR GRAPH | Mulai grafik dari sekarang (data CSV tidak berubah) |
| RESET YAW | Nol-kan yaw. Yaw dihitung dari integrasi gyro, jadi pelan-pelan bergeser (drift) |

Semua tombol "CLEAR" hanya memengaruhi tampilan. File CSV untuk juri **tidak pernah** diubah oleh tampilan.

## Mengirim perintah

Panel **Perintah ke CanSat**. Setiap perintah dikirim sebagai `CMD,<TEAM_ID>,...` lalu ditunggu balasannya di
field `CMD_ECHO` paket berikutnya:

- **Menunggu CMD_ECHO** (kuning) → belum ada balasan.
- **Terkonfirmasi** (hijau) → CanSat menerima perintah.
- Kalau 3 detik tanpa balasan, perintah **dikirim ulang otomatis**, maksimal 3 kali. Setelah itu statusnya
  **Tidak terkonfirmasi** (merah) dan tercatat di daftar kejadian.

| Tombol | Perintah yang dikirim | Kapan dipakai |
|---|---|---|
| Telemetri ON / OFF | `CX,ON` / `CX,OFF` | Mulai / berhenti kirim paket |
| Kalibrasi altitude = 0 | `CAL` | **Hanya di landasan.** Altitude jadi 0 dan nomor paket direset |
| Set waktu (UTC laptop) | `ST,hh:mm:ss` | Menyamakan jam CanSat dengan jam laptop |
| Set waktu dari GPS | `ST,GPS` | Menyamakan jam CanSat dengan waktu GPS |
| Buzzer ON / OFF | `MEC,BUZZER,ON/OFF` | Uji buzzer manual |
| SIM ENABLE / ACTIVATE / DISABLE | `SIM,...` | Mode simulasi juri (lihat berikutnya) |

Tombol yang berisiko (Telemetri OFF, Kalibrasi) meminta konfirmasi dulu.

### Mode simulasi juri (SIM + SIMP)

Pada lomba gaya AAS, juri memberi file CSV berisi deret tekanan. CanSat harus memakai tekanan itu (bukan sensor)
untuk menjalankan logika misinya.

1. **Pilih file CSV** → pilih file dari panitia. Dashboard mengambil angka terakhir di setiap baris
   (nilai 1.000–120.000 Pa); baris komentar `#` dan header diabaikan. Jumlah nilai yang terbaca ditampilkan.
2. **SIM ENABLE** → tunggu Terkonfirmasi.
3. **SIM ACTIVATE** → dashboard mulai mengirim `CMD,<TEAM_ID>,SIMP,<Pa>` satu nilai per detik.
   Progres terlihat di "Tekanan terkirim: n/total".
4. **SIM DISABLE** untuk berhenti.

Format file lebih rinci ada di [04-format-paket-dan-perintah.md](04-format-paket-dan-perintah.md).

## Batas suhu

Di panel **Monitoring suhu CanSat**, klik **Atur batas** untuk mengubah batas Waspada/Bahaya (bawah dan atas).
Nilai awal: Waspada > 45 °C, Bahaya > 60 °C, Waspada < 0 °C, Bahaya < −10 °C. Nilai awal ini **usulan**, belum dari
datasheet/uji. Batas dan Team ID disimpan di `ground-station/backend/data/config.json`.

## File CSV untuk juri

- Nama: `Flight_<TEAM_ID>.csv`, dibuat saat CONNECT, satu baris per paket yang lolos pengecekan, persis seperti
  diterima. Ditulis ke disk tiap paket, jadi aman kalau laptop mati mendadak.
- Lokasi: `backend/data/flight/` (CanSat asli) atau `backend/data/simulasi/` (simulator). Path lengkapnya
  tampil di panel Log dan footer.
- Saat CONNECT berikutnya, file lama **tidak ditimpa**: dipindah ke subfolder `arsip/` dengan tanggal-jam di namanya.
- Kalau file sedang dibuka Excel, Windows mengunci file itu. Dashboard tidak gagal, tetapi menulis ke
  `Flight_<TEAM_ID>_<tanggal-jam>.csv` dan memberi peringatan. **Tutup Excel sebelum CONNECT di hari lomba.**
- Untuk juri: klik **Unduh CSV (untuk USB juri)**, atau salin langsung file dari folder di atas ke flashdisk.

## Checklist hari lomba

Sebelum berangkat:

- [ ] `git pull`, `npm run build`, lalu tes sekali dengan SIMULATOR.
- [ ] Baterai laptop penuh (lokasi tanpa listrik; aturan AAS: laptop tahan ≥ 2 jam). Matikan sleep otomatis.
- [ ] Bawa kabel USB data (bukan kabel charge saja), flashdisk untuk juri.

Di lokasi:

- [ ] Jalankan server, buka dashboard, **⚙ → Team ID** benar, Radio = Teks per baris, Baud 115200.
- [ ] Tutup Excel / program lain yang membuka file CSV.
- [ ] CONNECT ke port ESP32 ground station → **Telemetri ON** → pastikan paket masuk dan Terkonfirmasi.
- [ ] Di landasan: **Kalibrasi altitude = 0**, **Set waktu**, **SET HOME** (setelah GPS ≥ 4 satelit).
- [ ] Cek suhu Aman, packet loss rendah.
- [ ] Setelah mendarat: **Unduh CSV** / salin `Flight_<TEAM_ID>.csv` ke flashdisk juri **sebelum meninggalkan area**.

## Masalah yang sering muncul

| Gejala | Penyebab | Solusi |
|---|---|---|
| `[WinError 10048] ... only one usage of each socket address` saat menjalankan server | Port 8000 masih dipakai server lain (jendela PowerShell lama, atau proses lain) | Tutup jendela server lama / Ctrl + C. Atau jalankan dengan `--port 8001` dan buka http://127.0.0.1:8001 |
| Halaman tidak bisa dibuka | Server belum jalan / sudah tertutup | Jalankan lagi perintah uvicorn, tunggu "Uvicorn running" |
| Daftar PORT hanya berisi COM Bluetooth | ESP32 belum tercolok / driver belum terpasang / kabel cuma untuk charge | Ganti kabel USB, pasang driver CP210x atau CH340, klik ⟳ |
| `Gagal membuka COM5: ... Access is denied` | Port dipakai program lain (Arduino Serial Monitor, cansatv3.py) | Tutup program itu, CONNECT lagi |
| Sudah CONNECT tapi status WAITING FOR DATA terus | CanSat dalam mode siaga, baud salah, atau radio tidak sampai | Tekan **Telemetri ON**; cek Baud 115200; cek daftar kejadian di panel Link |
| Banyak "Paket ditolak" di daftar kejadian | Format paket dari firmware tidak sesuai, atau Radio dipilih RAK3172 padahal E32 | Pilih Radio = Teks per baris; cocokkan firmware dengan [04-format](04-format-paket-dan-perintah.md) |
| Peringatan "TEAM_ID x ≠ y" | Team ID di ⚙ berbeda dengan yang dikirim CanSat | Samakan Team ID di ⚙ dan di firmware |
| Peringatan "sedang dibuka program lain (Excel?)" | File CSV lama terkunci | Tutup Excel, DISCONNECT lalu CONNECT lagi |
| Tampilan aneh / fitur baru tidak muncul setelah update | Browser memakai file lama | `npm run build` di folder frontend, lalu **Ctrl + F5** |
| Yaw pelan-pelan berputar padahal CanSat diam | Drift integrasi gyro (MPU6050 tidak punya magnetometer) | **RESET YAW** |
