# Ground Station App – MRCC 2027 (AAT × ISS)

Aplikasi ground station untuk memantau CanSat di **Malaysia Rocket CanSat Competition (MRCC) 2027**,
kategori Roket 1 km + CanSat. Proyek kolaborasi **Aether Aerospace Team (AAT)** dan **ISS**, Telkom University.

Aplikasi berjalan **lokal di laptop**: radio penerima dicolok lewat USB, data diolah backend Python, lalu
ditampilkan di browser. Lokasi peluncuran biasanya tanpa internet, jadi aplikasi ini tidak membutuhkannya.

## Alur data

```mermaid
flowchart LR
  S["Sensor<br/>BNO055 · BME280 · TMP117 · NEO-M8N"] --> E["ESP32"]
  E -->|UART| R1["RAK3172<br/>LoRa 921,5 MHz"]
  R1 -.->|radio · 1 paket/detik| R2["RAK3172 Evaluation Board<br/>(ground station)"]
  R2 -->|USB serial| B["Backend Python<br/>FastAPI"]
  B -->|WebSocket| F["Dashboard<br/>React di browser"]
  B --> C[("Flight_TEAMID.csv<br/>untuk juri")]
```

## Fitur

| Bagian | Status |
|---|---|
| Baca paket telemetri (format teks dipisah koma, field tambahan setelah `,,`) | Sudah |
| Sumber data: simulator CanSat (tanpa hardware) | Sudah |
| Sumber data: radio RAK3172 lewat port serial (mode AT, LoRa P2P) | Sudah, belum diuji dengan modul asli |
| Simpan `Flight_<TEAM_ID>.csv` otomatis tiap paket + unduh untuk USB juri | Sudah |
| Header: status koneksi, waktu misi, paket diterima/hilang, state | Sudah |
| Altitude + puncak + kecepatan turun | Sudah |
| Monitoring suhu di dalam CanSat (Aman / Waspada / Bahaya, batas bisa diatur) | Sudah |
| 7 grafik real time (tegangan, arus, percepatan, laju rotasi, suhu, tekanan, kelembaban) | Sudah |
| Kualitas link: RSSI, SNR, packet loss | Sudah |
| Telemetri lengkap (teks) dan log paket dengan penanda paket hilang | Sudah |
| Perintah ke CanSat (CX, CAL, ST, SIM/SIMP dari file CSV, buzzer) + konfirmasi CMD_ECHO | Sudah |
| Firmware CanSat (paket 1 Hz lewat E32) dan jembatan ground station | Sudah dikompilasi, belum diuji di hardware |
| Orientasi 3D (dashboard desktop `ground-station/desktop/cansatv3.py`, model roket) | Sudah, di dashboard desktop |
| Peta GPS offline | Belum |
| Replay penerbangan dari CSV | Belum |

Tampilan dirancang supaya terbaca di bawah terik matahari: teks gelap di latar terang, font minimal 14 pt,
garis grafik tebal, dan semua data tampil di satu halaman tanpa tab.

## Cara menjalankan

Butuh **Python 3.11+** dan **Node.js 18+**.

**Pertama kali (sekali saja):**

```powershell
cd ground-station\backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm install
npm run build
```

**Setiap kali dipakai:**

```powershell
cd ground-station\backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000
```

Buka **http://127.0.0.1:8000**, isi Team ID, pilih sumber data, lalu klik **Hubungkan**.

- **Simulator** – untuk latihan dan uji tampilan tanpa hardware. Kecepatan 20× memutar satu misi penuh dalam ±10 detik.
- **Radio lewat port serial** – colok RAK3172 Evaluation Board, pilih port COM, Radio = RAK3172, Baud = 115200.

File CSV tersimpan di `ground-station/backend/data/simulasi/` (simulator) atau `ground-station/backend/data/flight/`
(radio asli). File lama dengan nama sama tidak ditimpa, tetapi dipindah ke subfolder `arsip/`.

Panduan pengembangan (mode dev frontend, tes, struktur kode) ada di [ground-station/README.md](ground-station/README.md).

## Format paket telemetri

Satu paket per detik, teks ASCII dipisah koma, diakhiri carriage return. Urutan field wajib mengikuti
AAS CanSat Mission Guide; field tambahan tim diletakkan di akhir setelah dua koma:

```
TEAM_ID,MISSION_TIME,PACKET_COUNT,MODE,STATE,ALTITUDE,TEMPERATURE,PRESSURE,VOLTAGE,
GYRO_R,GYRO_P,GYRO_Y,ACCEL_R,ACCEL_P,ACCEL_Y,MAG_R,MAG_P,MAG_Y,
GPS_TIME,GPS_ALTITUDE,GPS_LATITUDE,GPS_LONGITUDE,GPS_SATS,CMD_ECHO,,
CURRENT,HUMIDITY,GPS_SPEED,GPS_HEADING
```

Contoh:

```
1000,13:14:02,42,F,DESCENT,512.4,27.4,94.9,7.6,12.0,-4.0,31.0,0.30,0.10,9.90,0.21,-0.05,0.38,13:14:02,1212.4,-6.9733,107.6309,11,CXON,,0.41,68.0,4.2,68
```

| Field tambahan | Satuan | Sumber |
|---|---|---|
| `CURRENT` | A | INA219 |
| `HUMIDITY` | %RH | BME280 |
| `GPS_SPEED` | m/s | NEO-M8N |
| `GPS_HEADING` | ° (0 = Utara) | NEO-M8N |

State: `LAUNCH_PAD → ASCENT → APOGEE → DESCENT → RELEASE → LANDED`.

Daftar field ada di satu tempat, [`ground-station/backend/gs/packet.py`](ground-station/backend/gs/packet.py).
Kalau rulebook MRCC menentukan format lain, cukup ubah file itu.

## Hardware

| Bagian | Komponen |
|---|---|
| Mikrokontroler | ESP32 |
| Orientasi | BNO055 |
| Tekanan, altitude, kelembaban | BME280 |
| Suhu di dalam CanSat | TMP117 |
| GPS | NEO-M8N |
| Radio | RAK3172 WisDuo, LoRa P2P 920–923 MHz |
| Penerima ground station | RAK3172 Evaluation Board (USB) |

## Spesifikasi tampilan

Penjelasan tiap panel dashboard ada di [`OBDH x APP_ISS (v2).pdf`](OBDH%20x%20APP_ISS%20(v2).pdf).

## Yang masih perlu dipastikan

- **Rulebook MRCC** belum didapat. Format paket, perintah, dan aturan tampilan sementara mengacu ke AAS CanSat Mission Guide 2026.
- **Jenis radio:** aturan AAS mewajibkan XBee; perlu dipastikan apakah MRCC mengizinkan LoRa.
- **Batas suhu** (waspada 45 °C, bahaya 60 °C) masih usulan dan perlu dicocokkan dengan datasheet radio dan baterai.
- **Format event RAK3172** (`+EVT:RXP2P:<RSSI>:<SNR>:<hex>`) perlu dicocokkan dengan firmware modul yang dipakai.
