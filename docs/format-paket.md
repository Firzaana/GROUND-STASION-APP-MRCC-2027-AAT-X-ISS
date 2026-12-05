# Format paket, CSV, perintah

Sumber di kode: `backend/gs/packet.py` dan `backend/gs/commands.py`. Kalau ubah di sini, firmware juga harus ikut.
Acuan sementara AAS Mission Guide 2026.

## Paket

ASCII, dipisah koma, diakhiri `\r`, 1 paket/detik. Field kosong tetap dikirim kosong (posisi kolom dipakai).
Field tambahan tim ditaruh setelah `,,`.

| # | Field | Satuan | Desimal | Catatan |
|---|---|---|---|---|
| 1 | TEAM_ID | | | |
| 2 | MISSION_TIME | hh:mm:ss UTC | | diset lewat ST |
| 3 | PACKET_COUNT | | 0 | reset waktu CAL |
| 4 | MODE | F / S | | S = mode simulasi |
| 5 | STATE | | | lihat bawah |
| 6 | ALTITUDE | m | 1 | relatif landasan |
| 7 | TEMPERATURE | °C | 1 | BME280/BMP280 |
| 8 | PRESSURE | kPa | 1 | dari SIMP kalau MODE = S |
| 9 | VOLTAGE | V | 1 | kosong, pembagi tegangan belum ada |
| 10–12 | GYRO_R/P/Y | °/s | 1 | MPU6050 |
| 13–15 | ACCEL_R/P/Y | m/s² | 2 | MPU6050 |
| 16–18 | MAG_R/P/Y | gauss | 2 | kosong, MPU6050 nggak punya mag |
| 19 | GPS_TIME | hh:mm:ss | | NEO-6M |
| 20 | GPS_ALTITUDE | m MSL | 1 | |
| 21–22 | GPS_LATITUDE/LONGITUDE | ° | 4 | |
| 23 | GPS_SATS | | 0 | |
| 24 | CMD_ECHO | | | perintah terakhir |
| 25 | *(kosong)* | | | dari `,,` |
| 26 | CURRENT | A | 2 | kosong, belum ada INA219 |
| 27 | HUMIDITY | %RH | 1 | cuma kalau modulnya BME280 |
| 28 | GPS_SPEED | m/s | 1 | |
| 29 | GPS_HEADING | ° | 0 | 0 = utara |

Contoh:

```
1000,13:14:02,42,F,DESCENT,512.4,27.4,94.9,7.6,12.0,-4.0,31.0,0.30,0.10,9.90,0.21,-0.05,0.38,13:14:02,1212.4,-6.9733,107.6309,11,CXON,,0.41,68.0,4.2,68
```

State: `LAUNCH_PAD → ASCENT → APOGEE → DESCENT → RELEASE → LANDED`.

Ditolak (nggak masuk CSV) kalau: field < 24, kolom 25 nggak kosong, field angka isinya bukan angka, atau
PACKET_COUNT kosong. Diterima tapi ada warning kalau: field tambahan bukan 4, STATE nggak dikenal, TEAM_ID beda.

Baris diawali `#` = catatan firmware (cuma dikirim lewat USB, bukan radio), tampil di log/footer, nggak masuk CSV.

## CSV

`Flight_<TEAM_ID>.csv`, CRLF, header = 24 field wajib + kolom kosong + 4 field tambahan, terus satu baris per
paket persis kayak diterima. Paket hilang nggak dibikin barisnya (kelihatan dari PACKET_COUNT lompat).

## Perintah

`CMD,<TEAM_ID>,<PERINTAH>[,ARG...]`. CMD_ECHO = perintah + argumen digabung tanpa koma.

| Baris | CMD_ECHO |
|---|---|
| `CMD,1000,CX,ON` | `CXON` |
| `CMD,1000,ST,13:35:59` / `CMD,1000,ST,GPS` | `ST13:35:59` / `STGPS` |
| `CMD,1000,CAL` | `CAL` |
| `CMD,1000,SIM,ENABLE` (ACTIVATE, DISABLE) | `SIMENABLE` |
| `CMD,1000,SIMP,101325` (1000–120000 Pa) | `SIMP101325` |
| `CMD,1000,MEC,BUZZER,ON` | `MECBUZZERON` |

SIM ACTIVATE cuma berlaku setelah ENABLE. SIMP nggak dilacak echo-nya karena dikirim tiap detik.

## File tekanan buat mode SIM

Yang diambil angka terakhir tiap baris (1000–120000 Pa). Baris kosong, `#`, dan header dilewati. Pemisah `,` atau `;`.
Jadi `101325`, `CMD,$,SIMP,101325`, atau `0;101325` semua bisa.
