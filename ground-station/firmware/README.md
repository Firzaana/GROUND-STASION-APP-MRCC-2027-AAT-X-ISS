# Firmware

| Folder | Board | Fungsi |
|---|---|---|
| `cansat/` | ESP32 di dalam CanSat | Baca sensor, kirim paket format AAS 1 Hz lewat E32 (dan salinan ke USB), terima perintah, simpan cadangan ke SD |
| `gcs_bridge/` | ESP32 DevKit di ground station | Teruskan paket E32 → USB laptop dan perintah laptop → E32 |

## Library (Arduino Library Manager)

Adafruit MPU6050, Adafruit BME280 Library, Adafruit BMP280 Library, TinyGPSPlus. Board: **ESP32 Dev Module**.

Firmware mencoba BME280 dulu (ada kelembaban), lalu BMP280. Pesan saat menyala memberi tahu sensor mana yang terdeteksi.

## Kabel (bisa diubah di bagian konfigurasi tiap file)

| Perangkat | Pin ESP32 |
|---|---|
| MPU6050 + BME280 (I2C) | SDA 21, SCL 22 |
| GPS NEO-6M | TX GPS → 16, RX GPS ← 17 (9600 baud) |
| E32-900T20D | TXD → 26, RXD ← 27, M0 → 32, M1 → 33, AUX → 25 |
| SD card (SPI) | CS 5, SCK 18, MISO 19, MOSI 23 |
| Buzzer aktif | 13 |
| Pembagi tegangan baterai | atur `VBAT_PIN` (mis. 35) dan `VBAT_RATIO`; selama -1, VOLTAGE dikirim kosong |

## Sebelum dipakai

1. Ganti `TEAM_ID` di `cansat.ino` dengan Team ID dari panitia (sama dengan di aplikasi).
2. Samakan pengaturan kedua modul E32 (channel/frekuensi, air data rate, alamat) dengan library atau
   tool konfigurasi EBYTE. Paket ±150 karakter per detik: pakai air data rate minimal 4,8 kbps.
3. Cek pemetaan sumbu `AXIS_SOURCE` / `AXIS_SIGN` (diambil dari `cansatv3.py`): CanSat berdiri tegak → ACCEL sumbu hidung ≈ +9,8.

## Cara uji tanpa radio

Colok ESP32 CanSat ke laptop lewat USB, buka dashboard (http://127.0.0.1:8000), pilih port COM-nya di **PORT**,
buka **⚙** dan pilih Radio = **Teks per baris (E32 / USB)**, Baud **115200**, lalu klik **CONNECT**.
Klik **Telemetri ON** di panel *Perintah ke CanSat*: CanSat mulai mengirim paket, dan perintah dari aplikasi
juga diterima lewat USB. (Tutup Serial Monitor Arduino dulu, karena port COM hanya bisa dibuka satu program.)

Baris yang diawali `#` adalah catatan firmware (sensor terdeteksi, perubahan state, mode hemat), bukan paket.

## Perilaku penting

- Sebelum `CX ON`, CanSat **tidak memancar** (mode siaga, lebih dingin). Status CX, nomor paket, state,
  dan tekanan landasan disimpan di flash, jadi tetap benar kalau ESP32 restart di udara.
- `CAL` menjadikan tekanan sekarang sebagai altitude 0 dan mereset nomor paket.
- Mode hemat panas hanya di LAUNCH_PAD: masuk di atas 45 °C, keluar di bawah 43 °C (buzzer mati, SD ditulis tiap 30 s).
  CPU 80 MHz di landasan, 240 MHz setelah meluncur.
- State: LAUNCH_PAD → ASCENT (> 15 m) → APOGEE (5 m di bawah puncak) → DESCENT → RELEASE (≤ 500 m) → LANDED
  (< 5 m dan diam 5 detik, buzzer berbunyi). Angka-angka ini perlu dicocokkan dengan rulebook dan uji terbang.
- Belum ada: mekanisme release (ditandai `TODO` di `updateState`), magnetometer (MPU6050 tidak punya), sensor arus.
