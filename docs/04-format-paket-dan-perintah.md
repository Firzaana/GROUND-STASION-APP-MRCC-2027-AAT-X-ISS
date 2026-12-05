# 4. Format paket, CSV, dan perintah

"Kontrak" antara firmware CanSat dan ground station. Kalau salah satu sisi diubah, sisi lain **harus** ikut diubah.
Sumber kebenaran di kode: [`backend/gs/packet.py`](../ground-station/backend/gs/packet.py) dan
[`backend/gs/commands.py`](../ground-station/backend/gs/commands.py).

Acuan sementara: [AAS CanSat Mission Guide 2026](https://cansatcompetition.com/docs/CanSat_Mission_Guide_2026.pdf),
karena rulebook MRCC belum didapat.

## Paket telemetri (CanSat → ground station)

- Teks ASCII, satu paket per baris, field dipisah koma, **tidak boleh ada koma di dalam field**.
- Diakhiri satu carriage return (`\r`). Ground station juga menerima `\r\n`.
- **1 paket per detik** saat lomba.
- Field yang belum ada nilainya (misalnya GPS belum fix) dikirim **kosong**, bukan dihapus, supaya posisi kolom
  tetap sama. Parser membaca per posisi kolom.
- Field tambahan tim ditaruh **setelah dua koma** di akhir (format AAS `[,,OPTIONAL_DATA]`).

### Field wajib (urutan AAS)

| # | Field | Satuan | Desimal | Contoh | Sumber di firmware |
|---|---|---|---|---|---|
| 1 | TEAM_ID | – | – | `1000` | konstanta |
| 2 | MISSION_TIME | hh:mm:ss UTC | – | `13:14:02` | jam internal, diset lewat perintah ST |
| 3 | PACKET_COUNT | – | 0 | `42` | penghitung, reset oleh CAL |
| 4 | MODE | `F` = flight, `S` = simulasi | – | `F` | |
| 5 | STATE | lihat daftar state | – | `DESCENT` | state machine |
| 6 | ALTITUDE | m, relatif ke landasan | 1 | `512.4` | BME280/BMP280, nol saat CAL |
| 7 | TEMPERATURE | °C | 1 | `27.4` | BME280/BMP280 (TMP117 belum ada) |
| 8 | PRESSURE | **kPa** | 1 | `94.9` | BME280/BMP280, atau SIMP saat mode S |
| 9 | VOLTAGE | V | 1 | `7.6` | pembagi tegangan baterai (**belum dipasang** → kosong) |
| 10–12 | GYRO_R, GYRO_P, GYRO_Y | **°/s** | 1 | `12.0` | MPU6050 |
| 13–15 | ACCEL_R, ACCEL_P, ACCEL_Y | m/s² | 2 | `0.30` | MPU6050 |
| 16–18 | MAG_R, MAG_P, MAG_Y | gauss | 2 | kosong | MPU6050 tidak punya magnetometer |
| 19 | GPS_TIME | hh:mm:ss UTC | – | `13:14:02` | NEO-6M |
| 20 | GPS_ALTITUDE | m di atas muka laut | 1 | `1212.4` | NEO-6M |
| 21 | GPS_LATITUDE | ° desimal | 4 | `-6.9733` | NEO-6M |
| 22 | GPS_LONGITUDE | ° desimal | 4 | `107.6309` | NEO-6M |
| 23 | GPS_SATS | – | 0 | `11` | NEO-6M |
| 24 | CMD_ECHO | – | – | `CXON` | perintah terakhir yang diterima |

### Field tambahan tim (setelah `,,`)

| # | Field | Satuan | Desimal | Keterangan |
|---|---|---|---|---|
| 26 | CURRENT | A | 2 | Butuh INA219, **belum ada** → kosong |
| 27 | HUMIDITY | %RH | 1 | Hanya ada kalau modulnya BME280 (BMP280 tidak punya) |
| 28 | GPS_SPEED | m/s | 1 | Kecepatan darat dari GPS |
| 29 | GPS_HEADING | ° (0 = Utara, searah jarum jam) | 0 | Arah gerak dari GPS |

(Kolom 25 adalah kolom kosong dari `,,`.)

### Contoh paket lengkap

```
1000,13:14:02,42,F,DESCENT,512.4,27.4,94.9,7.6,12.0,-4.0,31.0,0.30,0.10,9.90,0.21,-0.05,0.38,13:14:02,1212.4,-6.9733,107.6309,11,CXON,,0.41,68.0,4.2,68
```

### State misi

`LAUNCH_PAD → ASCENT → APOGEE → DESCENT → RELEASE → LANDED`

State lain tetap diterima, tetapi muncul peringatan "STATE tidak dikenal". Kalau rulebook MRCC punya state
berbeda, ubah `STATES` di `packet.py` dan state machine di firmware.

### Kapan paket ditolak

Paket **ditolak** (tidak masuk CSV, dihitung di "Paket rusak/ditolak") kalau:

- kosong, atau jumlah field kurang dari 24;
- kolom ke-25 (setelah CMD_ECHO) tidak kosong;
- field angka berisi bukan angka (misalnya `ALTITUDE` = `abc`);
- `PACKET_COUNT` kosong.

Paket **diterima dengan peringatan** kalau jumlah field tambahan bukan 4, STATE tidak dikenal, atau TEAM_ID
berbeda dengan pengaturan.

### Baris catatan dari firmware

Baris yang diawali `#` bukan paket. Ground station menampilkannya sebagai catatan (di daftar kejadian dan
footer "FIRMWARE: ..."), tidak masuk CSV. Firmware CanSat mencetak catatan ini **hanya ke USB** (status sensor
saat boot, perubahan STATE, perintah diterima/ditolak, mode hemat), jadi hanya terlihat saat uji meja lewat kabel,
tidak lewat radio.

## File CSV untuk juri

- Nama `Flight_<TEAM_ID>.csv`, baris akhir `\r\n` (seperti ekspor Excel), UTF-8.
- Baris pertama = header: 24 nama field wajib, satu kolom kosong, lalu 4 field tambahan:

```
TEAM_ID,MISSION_TIME,PACKET_COUNT,MODE,STATE,ALTITUDE,TEMPERATURE,PRESSURE,VOLTAGE,GYRO_R,GYRO_P,GYRO_Y,ACCEL_R,ACCEL_P,ACCEL_Y,MAG_R,MAG_P,MAG_Y,GPS_TIME,GPS_ALTITUDE,GPS_LATITUDE,GPS_LONGITUDE,GPS_SATS,CMD_ECHO,,CURRENT,HUMIDITY,GPS_SPEED,GPS_HEADING
```

- Baris berikutnya = paket **persis seperti diterima** (hanya yang lolos parser).
- Paket yang hilang di udara **tidak** dibuat barisnya; terlihat dari PACKET_COUNT yang melompat.
- Kejadian aplikasi (peringatan suhu, perintah, dll.) **tidak** ditulis ke CSV ini, supaya format tetap sesuai aturan.

## Perintah (ground station → CanSat)

Format: `CMD,<TEAM_ID>,<PERINTAH>[,<ARG>...]` diakhiri `\r\n`.

| Perintah | Contoh baris | CMD_ECHO yang diharapkan | Fungsi |
|---|---|---|---|
| CX | `CMD,1000,CX,ON` / `CMD,1000,CX,OFF` | `CXON` / `CXOFF` | Telemetri nyala / mati |
| ST | `CMD,1000,ST,13:35:59` | `ST13:35:59` | Set waktu misi ke jam UTC laptop |
| ST | `CMD,1000,ST,GPS` | `STGPS` | Set waktu misi dari GPS |
| CAL | `CMD,1000,CAL` | `CAL` | Altitude = 0, PACKET_COUNT direset (di landasan) |
| SIM | `CMD,1000,SIM,ENABLE` / `ACTIVATE` / `DISABLE` | `SIMENABLE` / ... | Mode simulasi tekanan |
| SIMP | `CMD,1000,SIMP,101325` | `SIMP101325` | Satu nilai tekanan simulasi (Pa, 1000–120000) |
| MEC | `CMD,1000,MEC,BUZZER,ON` | `MECBUZZERON` | Uji mekanisme (sekarang hanya BUZZER) |

Aturan CMD_ECHO: **nama perintah + argumen digabung tanpa koma**. Ground station menganggap perintah berhasil kalau
CMD_ECHO di paket berikutnya sama persis. Kalau 3 detik tidak ada, dikirim ulang (maksimal 3 kali total).
SIMP tidak dilacak satu per satu karena dikirim tiap detik.

### Urutan mode simulasi (AAS)

1. `SIM,ENABLE` – CanSat siap masuk mode simulasi.
2. `SIM,ACTIVATE` – hanya berlaku setelah ENABLE. CanSat mulai memakai tekanan dari SIMP, `MODE` di paket menjadi `S`.
   Ground station mulai mengirim `SIMP` 1 nilai per detik dari file yang dipilih.
3. `SIM,DISABLE` – kembali ke sensor asli, `MODE` = `F`.

### Format file tekanan (untuk tombol "Pilih file CSV")

Diambil **angka terakhir di setiap baris**, nilai yang dipakai hanya 1.000–120.000 Pa. Baris kosong, baris
diawali `#`, dan baris yang ujungnya bukan angka (header) dilewati. Pemisah `,` atau `;`. Jadi semua bentuk ini
diterima:

```
# satu angka per baris
101325
101298
101270
```

```
CMD,$,SIMP,101325
CMD,$,SIMP,101298
```

```
waktu;tekanan_pa
0;101325
1;101298
```
