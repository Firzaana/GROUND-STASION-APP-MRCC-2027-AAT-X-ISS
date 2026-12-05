# Status (Desember 2026)

## Udah jalan

- Backend: parser, CSV, simulator (1 Hz & 20 ms), statistik, perintah + echo + kirim ulang, orientasi – 65 tes pytest
- Dashboard web lengkap, dicoba pakai simulator
- Firmware `cansat` & `gcs_bridge` udah bisa dikompilasi, `cansat` udah dicoba sebagian lewat USB
- `desktop/cansatv3.py` udah disesuaiin ke format paket baru

## Belum dites sama hardware

- Rantai radio penuh: E32 → E32 → `gcs_bridge` → USB → dashboard, termasuk perintah balik ke CanSat
- Jarak 300 m / 500 m / 1 km, termasuk posisi CanSat di atas ground station
- Paket ±150–200 byte muat nggak di air rate E32 pada 1 Hz
- Arah sumbu roket 3D vs CanSat asli (`AXIS_SIGN` di firmware)
- Suhu di dalam CanSat waktu dijemur, sama daya tahan baterai

## Masalah yang udah diketahui

- LIVE DATA pakai tab, padahal AAS G15 ngelarang tab. Sengaja biar sama kayak cansatv3, ganti kalau MRCC juga ngelarang
- RSSI/SNR selalu n/a, E32 nggak ngasih info itu
- VOLTAGE kosong: pembagi tegangan belum dipasang (`VBAT_PIN -1`). Ini wajib di AAS
- CURRENT kosong (belum ada INA219), MAG kosong (MPU6050 nggak punya mag), HUMIDITY kosong kalau modulnya BMP280
- Yaw drift karena nggak ada magnetometer
- Panel suhu masih tulisan "TMP117", padahal sumbernya BME280
- Mekanisme release masih `TODO` di `cansat.ino`
- Belum ada peta dasar dan replay CSV
- Frontend belum ada tes

## Belum diputusin

- Rulebook MRCC belum ada. Nanti cocokin field, rate, perintah, state, aturan tampilan
- Kalau MRCC wajib XBee kayak AAS, E32 nggak bisa dipakai
- Batas suhu 45/60 °C masih tebakan
- Dokumen divisi lama masih nyebut BNO055/TMP117/NEO-M8N/RAK3172, BOM terbaru MPU6050/BME280/NEO-6M/E32. Kode ngikut BOM

## Next

1. Tes hardware (daftar di atas)
2. Pembagi tegangan → VOLTAGE
3. LIVE DATA tanpa tab kalau perlu
4. Replay dari CSV
5. Peta offline + tombol buka Google Maps
6. Release di firmware + tombolnya
7. CI GitHub Actions (pytest + build)
