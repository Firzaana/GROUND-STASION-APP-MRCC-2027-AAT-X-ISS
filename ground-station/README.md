# ground-station/

Kode aplikasi ground station. Panduan lengkap ada di folder [`docs/`](../docs) di root repo:
[instalasi](../docs/01-instalasi.md) · [penggunaan](../docs/02-penggunaan.md) ·
[arsitektur](../docs/03-arsitektur.md) · [format paket & perintah](../docs/04-format-paket-dan-perintah.md) ·
[status & lanjutan](../docs/05-status-dan-lanjutan.md).

| Folder | Isi |
|---|---|
| `backend/` | Server Python (FastAPI): port serial, parser paket, CSV juri, perintah, simulator |
| `frontend/` | Dashboard React + TypeScript (Vite), roket 3D three.js |
| `firmware/` | ESP32: `cansat/` (di dalam CanSat) dan `gcs_bridge/` (radio darat → USB). Lihat [firmware/README.md](firmware/README.md) |
| `desktop/` | Dashboard Tkinter `cansatv3.py` buatan tim (cadangan). Lihat [desktop/README.md](desktop/README.md) |

## Ringkasan perintah (PowerShell)

Pertama kali:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm install
npm run build
```

Menjalankan (uji / lomba), lalu buka http://127.0.0.1:8000:

```powershell
cd backend
.\.venv\Scripts\python -m uvicorn gs.app:app --host 127.0.0.1 --port 8000
```

Mengembangkan tampilan (hot reload di http://localhost:5173, backend tetap jalan di 8000):

```powershell
cd frontend
npm run dev
```

Tes backend:

```powershell
cd backend
.\.venv\Scripts\python -m pytest -q
```
