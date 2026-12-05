# 1. Instalasi

Panduan memasang aplikasi ground station di laptop Windows dari nol. Cukup dilakukan **sekali** per laptop.
Setelah itu, cara menjalankannya ada di [02-penggunaan.md](02-penggunaan.md).

## Yang perlu dipasang dulu

| Program | Versi | Untuk apa | Unduh |
|---|---|---|---|
| Git | terbaru | Mengambil kode dari GitHub | https://git-scm.com/download/win |
| Python | 3.11 atau lebih baru (sudah dicoba 3.13) | Backend | https://www.python.org/downloads/ |
| Node.js | 18 atau lebih baru (versi LTS) | Membangun tampilan (frontend) | https://nodejs.org/ |
| Arduino IDE 2 | terbaru | Hanya kalau ingin memasang firmware ke ESP32 | https://www.arduino.cc/en/software |

Saat memasang Python, **centang "Add python.exe to PATH"** di layar pertama installer.

Cek di PowerShell bahwa semuanya terpasang (tutup dan buka lagi PowerShell setelah instalasi):

```powershell
git --version
python --version
node --version
npm --version
```

Kalau `python` membuka Microsoft Store, berarti Python belum masuk PATH: pasang ulang dengan centang tadi,
atau matikan alias di *Settings → Apps → Advanced app settings → App execution aliases* (python.exe, python3.exe).

## Langkah 1 – Ambil kode

```powershell
cd $HOME\Documents
git clone https://github.com/Firzaana/GROUND-STASION-APP-MRCC-2027-AAT-X-ISS.git
cd GROUND-STASION-APP-MRCC-2027-AAT-X-ISS
```

Folder boleh di mana saja. Kalau path-nya mengandung spasi, selalu bungkus dengan tanda kutip, misalnya
`cd "C:\Users\nama\OneDrive\Folder Saya\repo"`.

## Langkah 2 – Backend (Python)

```powershell
cd ground-station\backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

- `python -m venv .venv` membuat *virtual environment*: folder `.venv` berisi Python khusus proyek ini,
  supaya library-nya tidak bercampur dengan proyek lain.
- Semua perintah Python proyek ini dijalankan lewat `.\.venv\Scripts\python`, jadi **tidak perlu** mengaktifkan
  venv (dan tidak perlu mengubah *execution policy* PowerShell).
- Library yang dipasang (lihat `requirements.txt`): FastAPI, Uvicorn, pySerial, plus pytest dan httpx untuk tes.

Cek backend dengan menjalankan tes:

```powershell
.\.venv\Scripts\python -m pytest -q
```

Hasil yang diharapkan: `65 passed` (angkanya bertambah kalau nanti ada tes baru).

## Langkah 3 – Frontend (tampilan)

```powershell
cd ..\frontend
npm install
npm run build
```

- `npm install` mengunduh library tampilan (React, Three.js, Vite, TypeScript) ke folder `node_modules`.
  Versinya dikunci di `package.json` dan `package-lock.json`, jadi hasilnya sama di semua laptop.
- `npm run build` memeriksa tipe TypeScript lalu menghasilkan folder `frontend/dist`. Folder inilah yang
  disajikan backend ke browser.
- Peringatan *"Some chunks are larger than 500 kB"* normal (Three.js memang besar) dan bisa diabaikan.
- Di npm versi baru bisa muncul `npm warn install-scripts ...`. Ini juga aman diabaikan, build tetap berhasil.
  Begitu pula pesan pip *"A new release of pip is available"* di Langkah 2.

**Penting:** setiap kali kode di `frontend/src` berubah (misalnya setelah `git pull`), jalankan lagi
`npm run build`, lalu tekan **Ctrl + F5** di browser. Kalau tidak, browser masih menampilkan versi lama.

## Langkah 4 – Coba jalankan

```powershell
cd ..\backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000
```

Tunggu sampai muncul `Uvicorn running on http://127.0.0.1:8000`, lalu buka **http://127.0.0.1:8000** di Chrome
atau Edge. Pilih PORT **SIMULATOR**, klik **CONNECT**. Kalau angka dan grafik mulai bergerak, instalasi berhasil.

Hentikan server dengan **Ctrl + C** di jendela PowerShell.

## Opsional – Firmware ESP32

Hanya untuk yang memegang hardware.

1. Buka Arduino IDE → *File → Preferences* → isi *Additional boards manager URLs* dengan
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`.
2. *Tools → Board → Boards Manager* → pasang **esp32 by Espressif Systems** (sudah dicoba versi 3.3.10).
3. *Tools → Manage Libraries* → pasang **Adafruit MPU6050**, **Adafruit BME280 Library**,
   **Adafruit BMP280 Library**, **TinyGPSPlus** (dependensinya ikut terpasang otomatis).
4. Buka `ground-station/firmware/cansat/cansat.ino` atau `gcs_bridge/gcs_bridge.ino`, pilih board
   **ESP32 Dev Module** dan port COM-nya, lalu **Upload**.

Kabel, konfigurasi, dan perilaku firmware ada di [`ground-station/firmware/README.md`](../ground-station/firmware/README.md).

## Opsional – Dashboard desktop (cansatv3.py)

```powershell
cd ground-station\desktop
python -m pip install pyserial numpy matplotlib requests pillow
python cansatv3.py
```

Lihat [`ground-station/desktop/README.md`](../ground-station/desktop/README.md).

## Masalah yang sering muncul saat instalasi

| Gejala | Penyebab | Solusi |
|---|---|---|
| `python` membuka Microsoft Store | Python belum di PATH | Pasang ulang Python dengan "Add to PATH", atau matikan App execution aliases |
| `npm` / `node` tidak dikenali | Node.js belum terpasang atau PowerShell belum dibuka ulang | Pasang Node.js LTS, tutup dan buka lagi PowerShell |
| `pip install` gagal (SSL / timeout) | Jaringan kampus memblokir atau lambat | Coba jaringan lain (hotspot), lalu ulangi perintahnya |
| `npm run build` gagal dengan error TypeScript | Ada kesalahan tipe di kode | Baca baris error (nama file + nomor baris), perbaiki, ulangi |
| Halaman http://127.0.0.1:8000 kosong / 404 | `npm run build` belum dijalankan, folder `frontend/dist` belum ada | Jalankan Langkah 3 |
| Tampilan tidak berubah setelah update kode | Browser memakai file lama | `npm run build` lalu **Ctrl + F5** |
