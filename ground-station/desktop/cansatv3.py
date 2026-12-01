import tkinter as tk
from tkinter import ttk, simpledialog
import serial
from serial.tools import list_ports
import threading
import time
import math
import json
import os
import io
import re
import numpy as np

from collections import deque

try:
    import requests
except ImportError:
    requests = None
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.colors import to_rgb
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

# =====================================
# CONFIGURATION
# =====================================

PORT = "COM5"
BAUD = 115200

OLD_FIELDS = 19           # format lama MCU CANSAT.ino: millis + 6 imu + 4 baro + 5 gps + 3 flags
AAS_FIELDS = 24           # paket AAS (firmware/cansat): 24 field wajib, lalu ",," + field tambahan
TIME_RE = re.compile(r"^\d{2}:\d{2}:\d{2}$")

ORIENT_TAU = 2.45         # s, konstanta filter orientasi (sama dengan alpha 0.98 pada 20 Hz)
ALT_MIN_DT = 0.25         # s, jarak minimum antar titik grafik altitude

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
AAS_HEADER = [
    "TEAM_ID", "MISSION_TIME", "PACKET_COUNT", "MODE", "STATE", "ALTITUDE",
    "TEMPERATURE", "PRESSURE", "VOLTAGE", "GYRO_R", "GYRO_P", "GYRO_Y",
    "ACCEL_R", "ACCEL_P", "ACCEL_Y", "MAG_R", "MAG_P", "MAG_Y", "GPS_TIME",
    "GPS_ALTITUDE", "GPS_LATITUDE", "GPS_LONGITUDE", "GPS_SATS", "CMD_ECHO",
    "", "CURRENT", "HUMIDITY", "GPS_SPEED", "GPS_HEADING",
]
OLD_HEADER = [
    "millis", "ax", "ay", "az", "gx", "gy", "gz", "mpuTemp", "bmpTemp",
    "pressure_hPa", "altitude", "lat", "lon", "gpsAlt", "speed_kmh", "sats",
    "gpsValid", "mpuOK", "bmpOK",
]

UI_INTERVAL = 20          # ms, tick utama UI
CARD_INTERVAL = 0.05      # s  -> 20 Hz update angka
ORIENT_INTERVAL = 0.04    # s  -> 25 FPS model 3D
PLOT_INTERVAL = 0.12      # s  -> ~8 FPS grafik
TRACK_INTERVAL = 0.5      # s  -> update peta GPS

GYRO_SAMPLES = 250        # ~12 detik @ 20 Hz, ~4 menit @ 1 Hz
ALT_SAMPLES = 600         # ~2,5 menit @ 4 Hz, ~10 menit @ 1 Hz
TRACK_SAMPLES = 3000

MIN_SATS = 4              # minimal satelit supaya titik GPS dipakai

MAP_IMAGE = "map.png"     # dibuat oleh build_map.py
MAP_META = "map.json"
MAP_RADIUS_M = 600        # setengah lebar peta (m) dari titik tengah
MAP_ZOOM = 17             # 17 = cukup tajam, 18 = 4x lebih banyak tile
MAP_MAX_TILES = 100

# =====================================
# THEME (terang: teks gelap di latar terang, terbaca di bawah matahari)
# Warna aksen dibuat lebih gelap dari versi tema gelap supaya kontras di atas putih.
# =====================================

BG = "#EEF1F5"
HEADER = "#FFFFFF"
PANEL = "#FFFFFF"
PANEL2 = "#F3F5F8"
BORDER = "#D1D6DE"
VIEW3D_BG = "#E4E9F0"     # latar model 3D, sedikit gelap supaya roket putih tetap terlihat

TEXT = "#111827"
MUTED = "#4B5563"

CYAN = "#0369A1"
GREEN = "#15803D"
AMBER = "#B45309"
RED = "#B91C1C"
BLUE = "#1D4ED8"
MAGENTA = "#A21CAF"

FONT_TITLE = ("Segoe UI", 20, "bold")
FONT_SUB = ("Segoe UI", 8)
FONT_LABEL = ("Segoe UI", 8, "bold")
FONT_VALUE = ("Consolas", 24, "bold")
FONT_VALUE_SM = ("Consolas", 17, "bold")
FONT_UNIT = ("Segoe UI", 9)
FONT_BTN = ("Segoe UI", 9, "bold")
FONT_MONO = ("Consolas", 10, "bold")
FONT_CLOCK = ("Consolas", 18, "bold")

# =====================================
# STATE
# =====================================

ser = None
running = False
error_title = ""

data_lock = threading.Lock()

latest_data = None
latest_orientation = (0.0, 0.0, 0.0)

roll = 0.0
pitch = 0.0
yaw = 0.0
yaw_reset_requested = False

last_time = None

packet_count = 0
last_packet_time = 0.0
connect_time = 0.0

# paket AAS
lost_count = 0                  # dari lompatan PACKET_COUNT
last_pkt_no = None
last_alt_t = 0.0
fw_note = ""                    # catatan terakhir dari firmware (baris "#")

# CSV
csv_file = None
csv_rows = 0
csv_name = ""

hist_t = deque(maxlen=GYRO_SAMPLES)
hist_gx = deque(maxlen=GYRO_SAMPLES)
hist_gy = deque(maxlen=GYRO_SAMPLES)
hist_gz = deque(maxlen=GYRO_SAMPLES)

alt_t = deque(maxlen=ALT_SAMPLES)
alt_v = deque(maxlen=ALT_SAMPLES)
alt_gps_v = deque(maxlen=ALT_SAMPLES)

# GPS
trk_lat = deque(maxlen=TRACK_SAMPLES)
trk_lon = deque(maxlen=TRACK_SAMPLES)
home = None                     # (lat, lon)
home_reset_requested = False
last_gps_key = None
map_status = "MAP: --"
map_busy = False
map_ready = False
gps_version = 0                 # naik tiap track berubah
gps_info = {
    "lat": 0.0, "lon": 0.0, "sats": 0, "fix": 0,
    "alt": 0.0, "speed": 0.0, "dist": 0.0,
    "mpu_ok": 0, "bmp_ok": 0,
}

# status / rate
prev_count = 0
prev_rate_t = time.monotonic()
rate_hz = 0.0
status_state = None
pulse_state = None
clock_text = ""

# throttle UI
last_cards_t = 0.0
last_orient_t = 0.0
last_plot_t = 0.0
last_track_t = 0.0
last_orient_count = -1
last_plot_count = -1
last_track_version = -1

# =====================================
# AXIS REMAPPING
# MPU X -> CANSAT Z (NOSE)
#
# Harus rotasi murni (det = +1).
# Kalau mengubah tanda, ubah DUA sekaligus.
#
# Berdiri tegak (hidung ke atas) harus: az ~ +9.8
#   - Atas/bawah terbalik   -> AXIS_SIGN = (1, 1, 1)
#   - Miring kebalik        -> AXIS_SIGN = (1, -1, -1)
# =====================================

AXIS_SOURCE = (1, 2, 0)
AXIS_SIGN = (-1, 1, -1)

_names = "XYZ"
AXIS_MAP_TEXT = "    ".join(
    f"CAN {_names[i]} = {'+' if AXIS_SIGN[i] > 0 else '-'}MPU {_names[AXIS_SOURCE[i]]}"
    for i in range(3)
)


def remap(x, y, z):
    s = (x, y, z)
    return (
        s[AXIS_SOURCE[0]] * AXIS_SIGN[0],
        s[AXIS_SOURCE[1]] * AXIS_SIGN[1],
        s[AXIS_SOURCE[2]] * AXIS_SIGN[2],
    )


def remap_accel(ax, ay, az):
    return remap(ax, ay, az)


def remap_gyro(gx, gy, gz):
    return remap(gx, gy, gz)


def latlon_to_xy(lat, lon, lat0, lon0):
    x = (lon - lon0) * 111320.0 * math.cos(math.radians(lat0))
    y = (lat - lat0) * 110540.0
    return x, y

# =====================================
# MAIN WINDOW
# =====================================

root = tk.Tk()
root.title("CANSAT | GROUND STATION")
root.geometry("1440x900")
root.minsize(1200, 760)
root.configure(bg=BG)

style = ttk.Style()
style.theme_use("clam")

style.configure(
    "Accent.TButton",
    font=FONT_BTN, padding=(16, 8),
    background=CYAN, foreground="#FFFFFF", borderwidth=0
)
style.map(
    "Accent.TButton",
    background=[("active", "#075985"), ("disabled", "#CBD5E1")],
    foreground=[("disabled", MUTED)]
)

style.configure(
    "Danger.TButton",
    font=FONT_BTN, padding=(16, 8),
    background="#FEE2E2", foreground=RED, borderwidth=0
)
style.map(
    "Danger.TButton",
    background=[("active", "#FECACA")]
)

style.configure(
    "Ghost.TButton",
    font=FONT_BTN, padding=(14, 8),
    background=PANEL2, foreground=TEXT, borderwidth=0
)
style.map(
    "Ghost.TButton",
    background=[("active", "#E2E8F0")]
)

style.configure(
    "TCombobox",
    fieldbackground=PANEL2, background=PANEL2, foreground=TEXT,
    arrowcolor=CYAN, bordercolor=BORDER,
    lightcolor=PANEL2, darkcolor=PANEL2, padding=6
)
style.map(
    "TCombobox",
    fieldbackground=[("readonly", PANEL2)],
    foreground=[("readonly", TEXT)],
    selectbackground=[("readonly", PANEL2)],
    selectforeground=[("readonly", TEXT)]
)
root.option_add("*TCombobox*Listbox.background", PANEL2)
root.option_add("*TCombobox*Listbox.foreground", TEXT)
root.option_add("*TCombobox*Listbox.selectBackground", CYAN)
root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

# Notebook (tab) dark theme
style.configure("TNotebook", background=PANEL, borderwidth=0, tabmargins=0)
style.configure(
    "TNotebook.Tab",
    background=PANEL2, foreground=MUTED,
    font=FONT_LABEL, padding=(16, 6), borderwidth=0
)
style.map(
    "TNotebook.Tab",
    background=[("selected", PANEL), ("active", "#E2E8F0")],
    foreground=[("selected", CYAN)]
)

# =====================================
# HEADER
# =====================================

header = tk.Frame(root, bg=HEADER)
header.pack(fill="x")
header.columnconfigure(1, weight=1)

title_box = tk.Frame(header, bg=HEADER)
title_box.grid(row=0, column=0, padx=22, pady=12, sticky="w")

title_row = tk.Frame(title_box, bg=HEADER)
title_row.pack(anchor="w")

tk.Label(
    title_row, text="CANSAT", font=FONT_TITLE, fg=CYAN, bg=HEADER
).pack(side="left")
tk.Label(
    title_row, text=" GROUND STATION", font=FONT_TITLE, fg=TEXT, bg=HEADER
).pack(side="left")

tk.Label(
    title_box,
    text="LIVE TELEMETRY   ·   ATTITUDE   ·   ALTITUDE   ·   GPS",
    font=FONT_SUB, fg=MUTED, bg=HEADER
).pack(anchor="w")

clock_box = tk.Frame(header, bg=HEADER)
clock_box.grid(row=0, column=1)

tk.Label(
    clock_box, text="MISSION TIME", font=FONT_SUB, fg=MUTED, bg=HEADER
).pack()
clock = tk.Label(
    clock_box, text="T+ 00:00:00", font=FONT_CLOCK, fg=TEXT, bg=HEADER
)
clock.pack()

status_box = tk.Frame(header, bg=HEADER)
status_box.grid(row=0, column=2, padx=24, sticky="e")

led = tk.Canvas(
    status_box, width=18, height=18, bg=HEADER, highlightthickness=0
)
led.pack(side="left", padx=(0, 8))
led_dot = led.create_oval(3, 3, 15, 15, fill=RED, outline="")

status = tk.Label(
    status_box, text="OFFLINE", font=("Segoe UI", 11, "bold"),
    fg=RED, bg=HEADER
)
status.pack(side="left")

tk.Frame(root, bg=CYAN, height=2).pack(fill="x")

# =====================================
# CONNECTION BAR
# =====================================

connection = tk.Frame(root, bg=BG)
connection.pack(fill="x", padx=14, pady=(12, 6))

tk.Label(
    connection, text="PORT", font=FONT_LABEL, fg=MUTED, bg=BG
).pack(side="left", padx=(2, 8))

port_var = tk.StringVar(value=PORT)
port_box = ttk.Combobox(
    connection, textvariable=port_var, width=10, font=FONT_MONO
)
port_box.pack(side="left", padx=(0, 6))


def refresh_ports():
    ports = [p.device for p in list_ports.comports()]
    port_box["values"] = ports if ports else [PORT]
    if port_var.get() not in ports:
        if PORT in ports:
            port_var.set(PORT)
        elif ports:
            port_var.set(ports[0])
        else:
            port_var.set(PORT)


def clear_graphs():
    with data_lock:
        hist_t.clear()
        hist_gx.clear()
        hist_gy.clear()
        hist_gz.clear()
        alt_t.clear()
        alt_v.clear()
        alt_gps_v.clear()


def clear_track():
    global gps_version, last_gps_key
    with data_lock:
        trk_lat.clear()
        trk_lon.clear()
        last_gps_key = None
        gps_version += 1


def reset_yaw():
    global yaw_reset_requested
    yaw_reset_requested = True


def set_home():
    # titik HOME baru = fix GPS valid berikutnya
    global home_reset_requested
    home_reset_requested = True


def download_map():
    global map_status, map_busy

    if map_busy:
        return

    if requests is None:
        map_status = "MAP: pip install requests"
        return

    with data_lock:
        g = dict(gps_info)

    if (g["fix"] and g["sats"] >= MIN_SATS
            and not (g["lat"] == 0.0 and g["lon"] == 0.0)):
        lat, lon = g["lat"], g["lon"]
    else:
        txt = simpledialog.askstring(
            "Download Map",
            "Koordinat titik tengah peta (lat, lon)\n"
            "Copy dari Google Maps, contoh: -7.380123, 108.510456",
            parent=root
        )
        if not txt:
            return
        try:
            lat, lon = [float(v) for v in txt.replace(";", ",").split(",")]
            assert -85 < lat < 85 and -180 <= lon <= 180
        except Exception:
            map_status = "MAP: format koordinat salah"
            return

    map_busy = True
    map_status = "MAP: mulai download..."
    threading.Thread(
        target=build_map_worker, args=(lat, lon), daemon=True
    ).start()


def connect():

    global ser, running, error_title
    global last_time, roll, pitch, yaw
    global latest_data, latest_orientation
    global packet_count, last_packet_time, connect_time
    global prev_count, prev_rate_t
    global lost_count, last_pkt_no, last_alt_t, fw_note

    if running:
        return

    try:

        ser = serial.Serial(
            port_var.get().strip() or PORT,
            BAUD,
            timeout=0.05
        )

        ser.reset_input_buffer()

        error_title = ""
        last_time = None
        roll = pitch = yaw = 0.0

        packet_count = 0
        prev_count = 0
        prev_rate_t = time.monotonic()
        last_packet_time = 0.0
        connect_time = time.monotonic()
        lost_count = 0
        last_pkt_no = None
        last_alt_t = 0.0
        fw_note = ""

        clear_graphs()

        with data_lock:
            latest_data = None
            latest_orientation = (0.0, 0.0, 0.0)

        running = True

        threading.Thread(
            target=read_serial,
            daemon=True
        ).start()

    except Exception as e:

        error_title = "CONNECTION ERROR"
        print("Connection error:", e)


def disconnect():

    global running, ser, error_title

    running = False
    error_title = ""

    if ser and ser.is_open:
        ser.close()


ttk.Button(
    connection, text="⟳", style="Ghost.TButton", width=3,
    command=refresh_ports
).pack(side="left", padx=(0, 14))

ttk.Button(
    connection, text="CONNECT", style="Accent.TButton",
    command=connect
).pack(side="left", padx=4)

ttk.Button(
    connection, text="DISCONNECT", style="Danger.TButton",
    command=disconnect
).pack(side="left", padx=4)

ttk.Button(
    connection, text="RESET YAW", style="Ghost.TButton",
    command=reset_yaw
).pack(side="right", padx=4)

ttk.Button(
    connection, text="CLEAR GRAPH", style="Ghost.TButton",
    command=clear_graphs
).pack(side="right", padx=4)

ttk.Button(
    connection, text="CLEAR TRACK", style="Ghost.TButton",
    command=clear_track
).pack(side="right", padx=4)

ttk.Button(
    connection, text="SET HOME", style="Ghost.TButton",
    command=set_home
).pack(side="right", padx=4)

ttk.Button(
    connection, text="DOWNLOAD MAP", style="Ghost.TButton",
    command=download_map
).pack(side="right", padx=4)

# =====================================
# TELEMETRY CARDS
# =====================================

cards = tk.Frame(root, bg=BG)
cards.pack(fill="x", padx=10, pady=(2, 0))


def make_card(parent, title, unit, accent, font=FONT_VALUE):

    frame = tk.Frame(
        parent,
        bg=PANEL,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    tk.Frame(frame, bg=accent, height=3).pack(fill="x")

    tk.Label(
        frame, text=title, fg=MUTED, bg=PANEL, font=FONT_LABEL
    ).pack(anchor="w", padx=14, pady=(9, 0))

    row = tk.Frame(frame, bg=PANEL)
    row.pack(anchor="w", padx=14, pady=(0, 11))

    value = tk.Label(
        row, text="--", fg=accent, bg=PANEL, font=font
    )
    value.pack(side="left")

    tk.Label(
        row, text=unit, fg=MUTED, bg=PANEL, font=FONT_UNIT
    ).pack(side="left", padx=(6, 0), pady=(10, 0))

    return frame, value


card_specs = [
    # key, title, unit, accent, font
    ("alt", "ALTITUDE", "m", CYAN, FONT_VALUE),
    ("pres", "PRESSURE", "hPa", BLUE, FONT_VALUE),
    ("temp", "TEMPERATURE", "°C", AMBER, FONT_VALUE),
    ("gforce", "G-FORCE", "g", MAGENTA, FONT_VALUE),
    ("link", "LINK RATE", "Hz", GREEN, FONT_VALUE),

    ("roll", "ROLL", "°", RED, FONT_VALUE),
    ("pitch", "PITCH", "°", GREEN, FONT_VALUE),
    ("yaw", "YAW", "°", BLUE, FONT_VALUE),
    ("spin", "SPIN (NOSE AXIS)", "°/s", CYAN, FONT_VALUE),
    ("tilt", "TILT FROM VERTICAL", "°", AMBER, FONT_VALUE),

    ("lat", "LATITUDE", "°", CYAN, FONT_VALUE_SM),
    ("lon", "LONGITUDE", "°", CYAN, FONT_VALUE_SM),
    ("sats", "SATELLITES", "", AMBER, FONT_VALUE),
    ("speed", "GROUND SPEED", "m/s", MAGENTA, FONT_VALUE),
    ("dist", "DIST FROM HOME", "m", GREEN, FONT_VALUE),
]

card_values = {}

for i, (key, title, unit, accent, fnt) in enumerate(card_specs):

    frame, value = make_card(cards, title, unit, accent, fnt)
    frame.grid(
        row=i // 5,
        column=i % 5,
        padx=5,
        pady=4,
        sticky="nsew"
    )
    card_values[key] = value

for c in range(5):
    cards.columnconfigure(c, weight=1, uniform="cards")

card_values["link"].config(text="0")

# =====================================
# MAIN AREA
# =====================================

main = tk.Frame(root, bg=BG)
main.pack(fill="both", expand=True, padx=10, pady=(4, 6))

main.columnconfigure(0, weight=5, uniform="main")
main.columnconfigure(1, weight=6, uniform="main")
main.rowconfigure(0, weight=1)


def make_panel(parent, title, accent=CYAN):

    outer = tk.Frame(
        parent,
        bg=PANEL,
        highlightbackground=BORDER,
        highlightthickness=1
    )

    head = tk.Frame(outer, bg=PANEL)
    head.pack(fill="x")

    tk.Frame(head, bg=accent, width=3, height=14).pack(
        side="left", padx=(12, 8), pady=9
    )

    tk.Label(
        head, text=title, fg=MUTED, bg=PANEL, font=FONT_LABEL
    ).pack(side="left")

    body = tk.Frame(outer, bg=PANEL)
    body.pack(fill="both", expand=True)

    return outer, body


panel3d, body3d = make_panel(main, "ATTITUDE  ·  3D ORIENTATION", CYAN)
panel3d.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

panelplot, bodyplot = make_panel(main, "LIVE DATA  ·  TELEMETRY / GPS", GREEN)
panelplot.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

# =====================================
# 3D VIEW
# Z+ = NOSE CONE, Z- = TAIL
# =====================================

fig3 = Figure(figsize=(5, 5), dpi=100, facecolor=VIEW3D_BG)
fig3.subplots_adjust(left=0, right=1, bottom=0, top=1)

ax3 = fig3.add_subplot(111, projection="3d", facecolor=VIEW3D_BG)
ax3.set_xlim(-1.7, 1.7)
ax3.set_ylim(-1.7, 1.7)
ax3.set_zlim(-1.7, 1.7)
ax3.view_init(elev=20, azim=-58)
ax3.set_axis_off()

try:
    ax3.set_box_aspect((1, 1, 1), zoom=1.4)
except Exception:
    pass

ring_t = np.linspace(0, 2 * np.pi, 120)

ax3.plot(
    1.3 * np.cos(ring_t), 1.3 * np.sin(ring_t),
    np.full_like(ring_t, -1.7),
    color=BORDER, linewidth=1.0
)
ax3.plot([-1.3, 1.3], [0, 0], [-1.7, -1.7], color=BORDER, linewidth=0.8)
ax3.plot([0, 0], [-1.3, 1.3], [-1.7, -1.7], color=BORDER, linewidth=0.8)
ax3.plot(
    [1.3, 1.3], [0, 0], [-1.7, 1.7],
    color=MUTED, linewidth=0.8, linestyle=":"
)
ax3.text(1.3, 0, 1.8, "UP", color=MUTED, fontsize=8, ha="center")

fig3.text(
    0.03, 0.96, "REF: UP = +Z (NOSE UP)",
    color=MUTED, fontsize=8, ha="left", va="top"
)

# =====================================
# MODEL ROKET
# =====================================

ROCKET_R = 0.30
N_SEG = 16
THETA = np.linspace(0, 2 * np.pi, N_SEG, endpoint=False)

C_WHITE = to_rgb("#F2F5F8")
C_RED = to_rgb("#E53935")
C_DARKRED = to_rgb("#B71C1C")
C_NAVY = to_rgb("#243B55")
C_METAL = to_rgb("#6B7A8F")

_faces = []
_colors = []
_two_sided = []


def add_revolve(profile, color):
    rings = [
        np.column_stack([
            r * np.cos(THETA), r * np.sin(THETA), np.full(N_SEG, z)
        ])
        for z, r in profile
    ]

    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(N_SEG):
            k2 = (k + 1) % N_SEG
            _faces.append(np.array([a[k], a[k2], b[k2], b[k]]))
            _colors.append(color)
            _two_sided.append(False)


add_revolve([(-1.35, 0.19), (-1.12, 0.10)], C_METAL)

for z0, z1, col in [
    (-1.12, -0.92, C_NAVY),
    (-0.92, -0.10, C_WHITE),
    (-0.10, 0.08, C_RED),
    (0.08, 0.45, C_WHITE),
]:
    add_revolve([(z0, ROCKET_R), (z1, ROCKET_R)], col)

_s = np.linspace(0, 1, 7)
add_revolve(
    [(0.45 + 0.95 * s, ROCKET_R * (1 - s ** 2) ** 0.6) for s in _s],
    C_RED
)

FIN_PROFILE = [
    (ROCKET_R - 0.01, -0.45),
    (ROCKET_R + 0.50, -1.00),
    (ROCKET_R + 0.50, -1.22),
    (ROCKET_R - 0.01, -1.12),
]

for phi in np.radians([45, 135, 225, 315]):
    c, s = math.cos(phi), math.sin(phi)
    _faces.append(
        np.array([[rho * c, rho * s, z] for rho, z in FIN_PROFILE])
    )
    _colors.append(C_DARKRED)
    _two_sided.append(True)

rocket_faces = np.array(_faces)
rocket_base = np.array(_colors)
rocket_two_sided = np.array(_two_sided)

rocket_normals = np.cross(
    rocket_faces[:, 1] - rocket_faces[:, 0],
    rocket_faces[:, 3] - rocket_faces[:, 0]
)
rocket_normals /= np.maximum(
    np.linalg.norm(rocket_normals, axis=1, keepdims=True), 1e-9
)

_centroid = rocket_faces.mean(axis=1)
_flip = (
    np.sum(rocket_normals[:, :2] * _centroid[:, :2], axis=1) < 0
) & ~rocket_two_sided
rocket_normals[_flip] *= -1

LIGHT = np.array([0.35, -0.55, 0.75])
LIGHT /= np.linalg.norm(LIGHT)


def shade_faces(rot_normals):

    d = rot_normals @ LIGHT
    d = np.where(rocket_two_sided, np.abs(d), np.maximum(d, 0.0))

    k = 0.35 + 0.75 * d
    cols = np.clip(rocket_base * k[:, None], 0.0, 1.0)

    return np.column_stack([cols, np.ones(len(cols))])


_c0 = shade_faces(rocket_normals)

rocket_poly = Poly3DCollection(
    list(rocket_faces),
    facecolors=_c0,
    edgecolors=_c0,
    linewidths=0.4
)
ax3.add_collection3d(rocket_poly)

AXIS_LENS = (1.05, 1.05, 1.6)
axes_colors = [RED, GREEN, BLUE]

axes_lc = Line3DCollection(
    [np.array([[0, 0, 0], [AXIS_LENS[0], 0, 0]]),
     np.array([[0, 0, 0], [0, AXIS_LENS[1], 0]]),
     np.array([[0, 0, 0], [0, 0, AXIS_LENS[2]]])],
    colors=axes_colors,
    linewidths=2.4
)
ax3.add_collection3d(axes_lc)

x_text = ax3.text(AXIS_LENS[0] + 0.2, 0, 0, "X", color=RED, fontsize=9, ha="center")
y_text = ax3.text(0, AXIS_LENS[1] + 0.2, 0, "Y", color=GREEN, fontsize=9, ha="center")
nose_text = ax3.text(0, 0, 1.8, "NOSE +Z", color=BLUE, fontsize=9, ha="center")
tail_text = ax3.text(0, 0, -1.6, "TAIL", color=RED, fontsize=9, ha="center")

canvas3 = FigureCanvasTkAgg(fig3, master=body3d)
canvas3.get_tk_widget().configure(bg=VIEW3D_BG, highlightthickness=0)
canvas3.get_tk_widget().pack(fill="both", expand=True)

# =====================================
# RIGHT PANEL: TABS
# =====================================

nb = ttk.Notebook(bodyplot)
nb.pack(fill="both", expand=True)

tab_tel = tk.Frame(nb, bg=PANEL)
tab_gps = tk.Frame(nb, bg=PANEL)
nb.add(tab_tel, text="  TELEMETRY  ")
nb.add(tab_gps, text="  GPS TRACK  ")


def style_axis(ax, title, ylabel, color):

    ax.set_facecolor(PANEL2)

    for spine in ax.spines.values():
        spine.set_color(BORDER)

    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(True, color=BORDER, alpha=0.7, linewidth=0.6)
    ax.set_title(
        title, color=color, fontsize=9, loc="left", fontweight="bold"
    )
    ax.set_ylabel(ylabel, color=MUTED, fontsize=8)


# ---------- TAB 1: gyro + altitude ----------

fig2 = Figure(figsize=(6, 5), dpi=100, facecolor=PANEL)
fig2.subplots_adjust(left=0.1, right=0.97, top=0.93, bottom=0.09, hspace=0.42)

ax_g = fig2.add_subplot(211)
ax_a = fig2.add_subplot(212)

style_axis(ax_g, "GYROSCOPE", "rad/s", CYAN)
style_axis(ax_a, "ALTITUDE", "m", GREEN)
ax_a.set_xlabel("seconds ago", color=MUTED, fontsize=8)

line_gx, = ax_g.plot([], [], color=RED, linewidth=1.3, label="X")
line_gy, = ax_g.plot([], [], color=GREEN, linewidth=1.3, label="Y")
line_gz, = ax_g.plot([], [], color=BLUE, linewidth=1.3, label="Z")
line_alt, = ax_a.plot([], [], color=CYAN, linewidth=1.8, label="BARO")
line_alt_gps, = ax_a.plot(
    [], [], color=AMBER, linewidth=1.2, linestyle="--", label="GPS"
)

ax_g.legend(
    loc="upper left", ncol=3, frameon=False,
    labelcolor=TEXT, fontsize=8
)
ax_a.legend(
    loc="upper left", ncol=2, frameon=False,
    labelcolor=TEXT, fontsize=8
)

canvas2 = FigureCanvasTkAgg(fig2, master=tab_tel)
canvas2.get_tk_widget().configure(bg=PANEL, highlightthickness=0)
canvas2.get_tk_widget().pack(fill="both", expand=True)

# ---------- TAB 2: GPS track (+ peta offline kalau ada) ----------

fig_g = Figure(figsize=(6, 5), dpi=100, facecolor=PANEL)
fig_g.subplots_adjust(left=0.13, right=0.97, top=0.93, bottom=0.10)

ax_t = fig_g.add_subplot(111)
style_axis(ax_t, "GPS TRACK", "latitude", AMBER)
ax_t.set_xlabel("longitude", color=MUTED, fontsize=8)
ax_t.tick_params(labelsize=7)
ax_t.ticklabel_format(useOffset=False, style="plain")

map_bounds = None
map_im = None


def deg2num(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def num2deg(x, y, z):
    n = 2 ** z
    lon = x / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lat, lon


def build_map_worker(lat_c, lon_c):
    # jalan di thread terpisah (butuh internet), hasil: map.png + map.json
    global map_status, map_busy, map_ready

    try:
        from PIL import Image

        z = MAP_ZOOM
        dlat = MAP_RADIUS_M / 110540.0
        dlon = MAP_RADIUS_M / (111320.0 * math.cos(math.radians(lat_c)))

        x0, y0 = deg2num(lat_c + dlat, lon_c - dlon, z)
        x1, y1 = deg2num(lat_c - dlat, lon_c + dlon, z)
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)

        cols, rows = x1 - x0 + 1, y1 - y0 + 1
        total = cols * rows

        if total > MAP_MAX_TILES:
            map_status = f"MAP: terlalu besar ({total} tile)"
            return

        img = Image.new("RGB", (cols * 256, rows * 256))
        headers = {"User-Agent": "cansat-groundstation/1.0 (personal use)"}
        done = 0

        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                r = requests.get(
                    f"https://tile.openstreetmap.org/{z}/{x}/{y}.png",
                    headers=headers, timeout=15
                )
                r.raise_for_status()
                tile = Image.open(io.BytesIO(r.content)).convert("RGB")
                img.paste(tile, ((x - x0) * 256, (y - y0) * 256))

                done += 1
                map_status = f"MAP: download {done}/{total}"
                time.sleep(0.3)

        north, west = num2deg(x0, y0, z)
        south, east = num2deg(x1 + 1, y1 + 1, z)

        img.save(MAP_IMAGE)
        with open(MAP_META, "w") as f:
            json.dump({"w": west, "e": east, "s": south, "n": north}, f)

        map_ready = True
        map_status = "MAP: selesai"

    except Exception as e:
        print("Map download error:", e)
        map_status = "MAP: gagal (cek internet)"

    finally:
        map_busy = False


def load_map():
    # baca map.png + map.json dan pasang sebagai background plot
    global map_bounds, map_im, map_status

    if not (os.path.exists(MAP_IMAGE) and os.path.exists(MAP_META)):
        return False

    try:
        from PIL import Image

        with open(MAP_META) as f:
            b = json.load(f)
        img = Image.open(MAP_IMAGE).convert("RGB")

        if map_im is not None:
            map_im.remove()

        map_im = ax_t.imshow(
            img,
            extent=(b["w"], b["e"], b["s"], b["n"]),
            zorder=0, alpha=0.9
        )
        ax_t.set_xlim(b["w"], b["e"])
        ax_t.set_ylim(b["s"], b["n"])

        lat_c = (b["n"] + b["s"]) / 2
        ax_t.set_aspect(
            1.0 / math.cos(math.radians(lat_c)), adjustable="box"
        )
        ax_t.set_title(
            "GPS TRACK  ·  OFFLINE MAP", color=AMBER, fontsize=9,
            loc="left", fontweight="bold"
        )

        for txt in list(ax_t.texts):
            txt.remove()

        map_bounds = b
        map_status = "MAP: loaded"
        canvas_g.draw_idle()
        return True

    except Exception as e:
        print("Map load error:", e)
        map_status = "MAP: file rusak"
        return False


line_trk, = ax_t.plot([], [], color=CYAN, linewidth=1.8, zorder=3)
dot_now, = ax_t.plot(
    [], [], "o", color=GREEN, markersize=9,
    markeredgecolor="#FFFFFF", zorder=5
)
home_pt, = ax_t.plot(
    [], [], marker="*", color=AMBER, markersize=15,
    markeredgecolor="#FFFFFF", linestyle="", zorder=4
)

canvas_g = FigureCanvasTkAgg(fig_g, master=tab_gps)
canvas_g.get_tk_widget().configure(bg=PANEL, highlightthickness=0)
canvas_g.get_tk_widget().pack(fill="both", expand=True)

if not load_map():
    ax_t.text(
        0.5, 0.5,
        "NO MAP\nklik DOWNLOAD MAP (butuh internet)\nmenunggu fix GPS...",
        color=MUTED, fontsize=9, ha="center", va="center",
        transform=ax_t.transAxes
    )

# =====================================
# FOOTER
# =====================================

footer = tk.Frame(root, bg=HEADER)
footer.pack(fill="x", side="bottom")

pkt_label = tk.Label(
    footer, text="PACKETS  0", font=FONT_MONO, fg=MUTED, bg=HEADER
)
pkt_label.pack(side="left", padx=16, pady=6)

gps_label = tk.Label(
    footer, text="GPS  NO FIX", font=FONT_MONO, fg=RED, bg=HEADER
)
gps_label.pack(side="left", padx=16)

sensor_label = tk.Label(
    footer, text="MPU --   BMP --", font=FONT_MONO, fg=MUTED, bg=HEADER
)
sensor_label.pack(side="left", padx=16)

map_label = tk.Label(
    footer, text="MAP: --", font=FONT_MONO, fg=MUTED, bg=HEADER
)
map_label.pack(side="left", padx=16)

mission_label = tk.Label(
    footer, text="STATE --", font=FONT_MONO, fg=MUTED, bg=HEADER
)
mission_label.pack(side="left", padx=16)

csv_label = tk.Label(
    footer, text="CSV: --", font=FONT_MONO, fg=MUTED, bg=HEADER
)
csv_label.pack(side="left", padx=16)

# baris kedua footer: catatan firmware + pemetaan sumbu (hanya untuk format lama;
# firmware baru sudah memetakan sumbu sendiri)
footer2 = tk.Frame(root, bg=HEADER)
footer2.pack(fill="x", side="bottom")

note_label = tk.Label(
    footer2, text="", font=FONT_MONO, fg=MUTED, bg=HEADER, anchor="w"
)
note_label.pack(side="left", padx=16, pady=(0, 6))

tk.Label(
    footer2, text=f"SUMBU FORMAT LAMA   {AXIS_MAP_TEXT}", font=FONT_MONO,
    fg=MUTED, bg=HEADER
).pack(side="right", padx=16, pady=(0, 6))

# =====================================
# ROTATION MATRIX
# =====================================

def get_rotation(rx, ry, rz):

    rx = math.radians(rx)
    ry = math.radians(ry)
    rz = math.radians(rz)

    sx, cx = math.sin(rx), math.cos(rx)
    sy, cy = math.sin(ry), math.cos(ry)
    sz, cz = math.sin(rz), math.cos(rz)

    Rx = np.array([
        [1, 0, 0],
        [0, cx, -sx],
        [0, sx, cx]
    ])

    Ry = np.array([
        [cy, 0, sy],
        [0, 1, 0],
        [-sy, 0, cy]
    ])

    Rz = np.array([
        [cz, -sz, 0],
        [sz, cz, 0],
        [0, 0, 1]
    ])

    return Rz @ Ry @ Rx


# =====================================
# PARSER PAKET
# Dua format diterima:
#  1. Paket AAS dari firmware/cansat (1 Hz, lewat radio E32 atau USB):
#     TEAM_ID, MISSION_TIME, PACKET_COUNT, MODE, STATE, ALTITUDE, TEMPERATURE,
#     PRESSURE (kPa), VOLTAGE, GYRO_R/P/Y (°/s), ACCEL_R/P/Y (m/s²), MAG_R/P/Y,
#     GPS_TIME, GPS_ALTITUDE, GPS_LATITUDE, GPS_LONGITUDE, GPS_SATS, CMD_ECHO,,
#     CURRENT, HUMIDITY, GPS_SPEED (m/s), GPS_HEADING
#     Sumbu sudah dipetakan di firmware, jadi di sini TIDAK di-remap lagi.
#  2. Format lama MCU CANSAT.ino (19 kolom, ±20 Hz, USB) untuk uji di meja:
#     millis, ax,ay,az, gx,gy,gz (rad/s), mpuT, bmpT, pres (hPa), alt,
#     lat, lon, gpsAlt, speed (km/h), sats, gpsValid, mpuOK, bmpOK
# Keduanya diubah ke satuan internal yang sama:
#   gyro rad/s, tekanan hPa, kecepatan m/s, nilai kosong = NaN.
# =====================================

def _num(s):
    s = s.strip()
    return float(s) if s else math.nan


def parse_line(text):
    parts = [p.strip() for p in text.strip().split(",")]

    try:
        if len(parts) >= AAS_FIELDS and TIME_RE.match(parts[1]):
            if len(parts) > AAS_FIELDS and parts[AAS_FIELDS] != "":
                return None  # setelah CMD_ECHO harus kolom kosong (",,")
            extra = parts[AAS_FIELDS + 1:] + [""] * 4
            lat, lon = _num(parts[20]), _num(parts[21])
            d = {
                "fmt": "AAS",
                "team": parts[0],
                "mission_time": parts[1],
                "count": int(parts[2]),
                "mode": parts[3],
                "state": parts[4],
                "alt": _num(parts[5]),
                "temp": _num(parts[6]),
                "pres": _num(parts[7]) * 10.0,          # kPa -> hPa
                "volt": _num(parts[8]),
                "gx": math.radians(_num(parts[9])),     # °/s -> rad/s
                "gy": math.radians(_num(parts[10])),
                "gz": math.radians(_num(parts[11])),
                "ax": _num(parts[12]),
                "ay": _num(parts[13]),
                "az": _num(parts[14]),
                "mpu_temp": math.nan,
                "gps_alt": _num(parts[19]),
                "lat": lat,
                "lon": lon,
                "sats": int(parts[22]) if parts[22] else 0,
                "fix": int(not (math.isnan(lat) or math.isnan(lon))),
                "echo": parts[23],
                "hum": _num(extra[1]),
                "speed": _num(extra[2]),
            }
            d["mpu_ok"] = int(not math.isnan(d["ax"]))
            d["bmp_ok"] = int(not math.isnan(d["pres"]))
            return d

        if len(parts) == OLD_FIELDS:
            v = [float(x) for x in parts]
            ax, ay, az = remap_accel(v[1], v[2], v[3])
            gx, gy, gz = remap_gyro(v[4], v[5], v[6])
            return {
                "fmt": "LAMA", "team": "", "mission_time": "", "count": None,
                "mode": "", "state": "", "echo": "", "millis": int(v[0]),
                "ax": ax, "ay": ay, "az": az, "gx": gx, "gy": gy, "gz": gz,
                "mpu_temp": v[7], "temp": v[8], "pres": v[9], "alt": v[10],
                "volt": math.nan, "hum": math.nan,
                "lat": v[11], "lon": v[12], "gps_alt": v[13],
                "speed": v[14] / 3.6,                   # km/h -> m/s
                "sats": int(v[15]), "fix": int(v[16]),
                "mpu_ok": int(v[17]), "bmp_ok": int(v[18]),
            }
    except (ValueError, IndexError):
        return None

    return None


# =====================================
# CSV
# Paket AAS -> data/Flight_<TEAM_ID>.csv (untuk juri: header + baris persis
# seperti diterima, CRLF). Format lama -> data/uji_meja_<waktu>.csv.
# File lama dengan nama sama dipindah ke data/arsip/, tidak ditimpa.
# =====================================

def csv_write(d, raw):
    global csv_file, csv_rows, csv_name

    if csv_file is None:
        os.makedirs(DATA_DIR, exist_ok=True)

        if d["fmt"] == "AAS":
            name, header = f"Flight_{d['team']}.csv", AAS_HEADER
        else:
            name, header = time.strftime("uji_meja_%Y%m%d-%H%M%S.csv"), OLD_HEADER

        path = os.path.join(DATA_DIR, name)

        if os.path.exists(path) and os.path.getsize(path) > 0:
            arsip = os.path.join(DATA_DIR, "arsip")
            os.makedirs(arsip, exist_ok=True)
            os.replace(
                path,
                os.path.join(arsip, f"{name[:-4]}_{time.strftime('%Y%m%d-%H%M%S')}.csv")
            )

        csv_file = open(path, "w", encoding="utf-8", newline="")
        csv_file.write(",".join(header) + "\r\n")
        csv_name = name
        csv_rows = 0

    csv_file.write(raw.strip() + "\r\n")
    csv_file.flush()

    if d["fmt"] == "AAS":
        os.fsync(csv_file.fileno())  # data juri: paksa ke disk tiap paket

    csv_rows += 1


def csv_close():
    global csv_file

    if csv_file is not None:
        try:
            csv_file.close()
        except OSError:
            pass
        csv_file = None


# =====================================
# SERIAL READER
# =====================================

def read_serial():

    global roll, pitch, yaw, last_time
    global latest_data, latest_orientation
    global packet_count, last_packet_time
    global yaw_reset_requested, running, error_title
    global home, home_reset_requested, last_gps_key, gps_version
    global lost_count, last_pkt_no, last_alt_t, fw_note

    try:
        while running:

            try:

                if ser is None or not ser.is_open:
                    break

                raw = ser.readline()

                if not raw:
                    continue

                text = raw.decode("utf-8", errors="ignore").strip()

                if not text:
                    continue

                if text.startswith("#"):
                    # catatan firmware (sensor terdeteksi, state, mode hemat)
                    fw_note = text[1:].strip()
                    continue

                d = parse_line(text)

                if d is None:
                    continue

                now = time.monotonic()

                # ---- dt & paket hilang ----
                # AAS: 1 paket = 1 detik, dihitung dari PACKET_COUNT (tahan jeda radio).
                # Format lama: dari millis MCU.
                counter_reset = False

                if d["fmt"] == "AAS":
                    t = now
                    n = d["count"]

                    if last_pkt_no is None:
                        dt = None
                    elif n > last_pkt_no:
                        lost_count += n - last_pkt_no - 1
                        dt = float(n - last_pkt_no)
                    else:
                        dt = None
                        counter_reset = True  # CAL atau CanSat restart

                    last_pkt_no = n

                else:
                    t = d["millis"] / 1000.0
                    dt = None if last_time is None else t - last_time
                    last_time = t

                # ---- orientasi (complementary filter) ----
                # Data TIDAK pernah dibuang: kalau dt tidak masuk akal (paket pertama,
                # jeda panjang, restart) orientasi dimulai ulang dari accelerometer.
                ax, ay, az = d["ax"], d["ay"], d["az"]
                gx, gy, gz = d["gx"], d["gy"], d["gz"]

                if all(math.isfinite(v) for v in (ax, ay, az)):

                    acc_roll = math.degrees(math.atan2(ay, az))
                    acc_pitch = math.degrees(
                        math.atan2(-ax, math.sqrt(ay * ay + az * az))
                    )

                    gyro_ok = all(math.isfinite(v) for v in (gx, gy, gz))

                    if dt is None or dt <= 0 or dt > 5.0 or not gyro_ok:
                        roll, pitch = acc_roll, acc_pitch
                    else:
                        alpha = ORIENT_TAU / (ORIENT_TAU + dt)
                        roll = alpha * (roll + math.degrees(gx) * dt) + (1 - alpha) * acc_roll
                        pitch = alpha * (pitch + math.degrees(gy) * dt) + (1 - alpha) * acc_pitch
                        yaw += math.degrees(gz) * dt

                if yaw_reset_requested:
                    yaw = 0.0
                    yaw_reset_requested = False

                with data_lock:

                    # ESP32 restart (millis mundur) atau PACKET_COUNT direset -> grafik baru
                    if counter_reset or (hist_t and t < hist_t[-1]):
                        hist_t.clear()
                        hist_gx.clear()
                        hist_gy.clear()
                        hist_gz.clear()
                        alt_t.clear()
                        alt_v.clear()
                        alt_gps_v.clear()
                        last_alt_t = 0.0

                    latest_data = {
                        "ax": ax, "ay": ay, "az": az,
                        "gx": gx, "gy": gy, "gz": gz,
                        "alt": d["alt"],
                        "pres": d["pres"],
                        "temp": d["temp"],
                        "mpu_temp": d["mpu_temp"],
                        "volt": d["volt"],
                        "hum": d["hum"],
                        "fmt": d["fmt"],
                        "state": d["state"],
                        "mode": d["mode"],
                        "echo": d["echo"],
                        "mission_time": d["mission_time"],
                    }

                    latest_orientation = (roll, pitch, yaw)

                    # ---- GPS ----
                    gps_lat, gps_lon = d["lat"], d["lon"]

                    gps_info["lat"] = gps_lat
                    gps_info["lon"] = gps_lon
                    gps_info["sats"] = d["sats"]
                    gps_info["fix"] = d["fix"]
                    gps_info["alt"] = d["gps_alt"]
                    gps_info["speed"] = d["speed"]
                    gps_info["mpu_ok"] = d["mpu_ok"]
                    gps_info["bmp_ok"] = d["bmp_ok"]

                    if home_reset_requested:
                        home = None
                        trk_lat.clear()
                        trk_lon.clear()
                        last_gps_key = None
                        gps_info["dist"] = 0.0
                        home_reset_requested = False
                        gps_version += 1

                    gps_good = (
                        d["fix"]
                        and d["sats"] >= MIN_SATS
                        and math.isfinite(gps_lat) and math.isfinite(gps_lon)
                        and not (gps_lat == 0.0 and gps_lon == 0.0)
                    )

                    key = (gps_lat, gps_lon)

                    if gps_good and key != last_gps_key:
                        last_gps_key = key

                        if home is None:
                            home = key

                        x, y = latlon_to_xy(gps_lat, gps_lon, home[0], home[1])
                        gps_info["dist"] = math.hypot(x, y)

                        trk_lat.append(gps_lat)
                        trk_lon.append(gps_lon)
                        gps_version += 1

                    # ---- history ----
                    hist_t.append(t)
                    hist_gx.append(gx)
                    hist_gy.append(gy)
                    hist_gz.append(gz)

                    packet_count += 1
                    last_packet_time = now

                    # altitude paling rapat tiap ALT_MIN_DT detik (20 Hz -> 4 Hz, 1 Hz -> 1 Hz)
                    if t - last_alt_t >= ALT_MIN_DT:
                        last_alt_t = t
                        alt_t.append(t)
                        alt_v.append(d["alt"])
                        alt_gps_v.append(d["gps_alt"] if gps_good else np.nan)

                csv_write(d, text)

            except (serial.SerialException, OSError) as e:

                if running:
                    print("Serial error:", e)
                    error_title = "SERIAL ERROR"

                running = False
                break

            except Exception as e:

                if running:
                    print("Reader error:", e)
                    error_title = "READER ERROR"

                running = False
                break

    finally:
        csv_close()


# =====================================
# UI UPDATE: STATUS
# =====================================

def set_status(text, color):
    status.config(text=text, fg=color)
    led.itemconfig(led_dot, fill=color)


def update_status(now):

    global prev_count, prev_rate_t, rate_hz
    global status_state, pulse_state, clock_text

    if now - prev_rate_t >= 1.0:

        rate_hz = (packet_count - prev_count) / (now - prev_rate_t)
        prev_count = packet_count
        prev_rate_t = now

        card_values["link"].config(text=f"{rate_hz:.0f}")
        pkt_label.config(
            text=f"PACKETS  {packet_count}   HILANG  {lost_count}",
            fg=AMBER if lost_count else MUTED
        )
        csv_label.config(
            text=f"CSV: {csv_name} ({csv_rows} baris)" if csv_name else "CSV: --",
            fg=GREEN if csv_name else MUTED
        )
        if note_label.cget("text") != fw_note:
            note_label.config(text=f"FIRMWARE: {fw_note}" if fw_note else "")

    if running:

        with data_lock:
            mt = latest_data.get("mission_time") if latest_data else ""

        if mt:
            # paket AAS membawa waktu misi (UTC) dari CanSat
            text = f"UTC {mt}"
        else:
            elapsed = int(now - connect_time)
            text = (
                f"T+ {elapsed // 3600:02d}:"
                f"{(elapsed % 3600) // 60:02d}:"
                f"{elapsed % 60:02d}"
            )

        if text != clock_text:
            clock.config(text=text)
            clock_text = text

        # 1 Hz lewat radio: anggap putus kalau 2,5 detik tidak ada paket
        receiving = packet_count > 0 and (now - last_packet_time) < 2.5
        state = "ACTIVE" if receiving else "WAIT"

        if state != status_state:

            if receiving:
                set_status("LINK ACTIVE", GREEN)
            else:
                set_status("WAITING FOR DATA", AMBER)

            status_state = state
            pulse_state = None

        if receiving:

            pulse = int(now * 3) % 2

            if pulse != pulse_state:
                led.itemconfig(
                    led_dot,
                    fill=GREEN if pulse else "#86EFAC"
                )
                pulse_state = pulse

    else:

        state = f"ERR:{error_title}" if error_title else "OFF"

        if state != status_state:

            if error_title:
                set_status(error_title, RED)
            else:
                set_status("OFFLINE", RED)

            status_state = state
            pulse_state = None


# =====================================
# UI UPDATE: CARDS
# =====================================

def update_cards():

    with data_lock:
        d = latest_data
        ori = latest_orientation
        g = dict(gps_info)

    if d is None:
        return

    def f(v, spec):
        # field kosong di paket (NaN) tampil sebagai "--"
        return format(v, spec) if isinstance(v, (int, float)) and math.isfinite(v) else "--"

    ax, ay, az = d["ax"], d["ay"], d["az"]
    norm = math.sqrt(ax * ax + ay * ay + az * az)  # NaN kalau accel kosong

    g_force = norm / 9.80665

    if math.isfinite(norm) and norm > 1e-6:
        tilt = math.degrees(
            math.acos(max(-1.0, min(1.0, az / norm)))
        )
    else:
        tilt = math.nan

    r, p, y = ori
    y = ((y + 180.0) % 360.0) - 180.0

    card_values["alt"].config(text=f(d["alt"], ".2f"))
    card_values["pres"].config(text=f(d["pres"], ".2f"))
    card_values["temp"].config(text=f(d["temp"], ".2f"))
    card_values["gforce"].config(text=f(g_force, ".2f"))

    card_values["roll"].config(text=f(r, "+.1f"))
    card_values["pitch"].config(text=f(p, "+.1f"))
    card_values["yaw"].config(text=f(y, "+.1f"))
    card_values["spin"].config(text=f(math.degrees(d["gz"]), "+.1f"))
    card_values["tilt"].config(text=f(tilt, ".1f"))

    if d["fmt"] == "AAS":
        mission_label.config(
            text=f"STATE {d['state']}   MODE {d['mode']}   ECHO {d['echo'] or '--'}",
            fg=TEXT
        )
    else:
        mission_label.config(text="FORMAT LAMA (uji meja)", fg=MUTED)

    # GPS cards
    sats = g["sats"]
    fix = g["fix"]

    if fix:
        card_values["lat"].config(text=f(g["lat"], ".6f"))
        card_values["lon"].config(text=f(g["lon"], ".6f"))
        card_values["speed"].config(text=f(g["speed"], ".1f"))
    else:
        card_values["lat"].config(text="--")
        card_values["lon"].config(text="--")
        card_values["speed"].config(text="--")

    card_values["sats"].config(
        text=str(sats),
        fg=GREEN if sats >= 6 else AMBER if sats >= MIN_SATS else RED
    )
    card_values["dist"].config(
        text=f"{g['dist']:.1f}" if home is not None else "--"
    )

    gps_label.config(
        text="GPS  LOCKED" if fix else "GPS  NO FIX",
        fg=GREEN if fix else RED
    )

    sensor_label.config(
        text=(
            f"MPU {'OK' if g['mpu_ok'] else 'FAIL'}   "
            f"BMP {'OK' if g['bmp_ok'] else 'FAIL'}"
        ),
        fg=GREEN if (g["mpu_ok"] and g["bmp_ok"]) else RED
    )


# =====================================
# UI UPDATE: 3D MODEL
# =====================================

def update_orientation():

    with data_lock:
        r, p, y = latest_orientation

    R = get_rotation(r, p, y)

    colors = shade_faces(rocket_normals @ R.T)

    rocket_poly.set_verts(list(rocket_faces @ R.T))
    rocket_poly.set_facecolor(colors)
    rocket_poly.set_edgecolor(colors)

    axes_lc.set_segments([
        np.array([[0, 0, 0], R[:, 0] * AXIS_LENS[0]]),
        np.array([[0, 0, 0], R[:, 1] * AXIS_LENS[1]]),
        np.array([[0, 0, 0], R[:, 2] * AXIS_LENS[2]]),
    ])

    px = R[:, 0] * (AXIS_LENS[0] + 0.2)
    py = R[:, 1] * (AXIS_LENS[1] + 0.2)
    pn = R @ np.array([0.0, 0.0, 1.8])
    pt = R @ np.array([0.0, 0.0, -1.6])

    for txt, pos in (
        (x_text, px), (y_text, py), (nose_text, pn), (tail_text, pt)
    ):
        txt.set_position((pos[0], pos[1]))
        txt.set_3d_properties(pos[2])

    canvas3.draw_idle()


# =====================================
# UI UPDATE: PLOTS
# =====================================

def update_plots():

    with data_lock:
        t = np.array(hist_t)
        gxs = np.array(hist_gx)
        gys = np.array(hist_gy)
        gzs = np.array(hist_gz)
        at = np.array(alt_t)
        av = np.array(alt_v)
        ag = np.array(alt_gps_v)

    if len(t) > 2:

        x = t - t[-1]

        line_gx.set_data(x, gxs)
        line_gy.set_data(x, gys)
        line_gz.set_data(x, gzs)

        if x[0] < 0:
            ax_g.set_xlim(x[0], 0)

        lo = min(gxs.min(), gys.min(), gzs.min())
        hi = max(gxs.max(), gys.max(), gzs.max())
        pad = max(0.2, (hi - lo) * 0.1)
        ax_g.set_ylim(lo - pad, hi + pad)

    if len(at) > 2:

        x = at - at[-1]

        line_alt.set_data(x, av)
        line_alt_gps.set_data(x, ag)

        if x[0] < 0:
            ax_a.set_xlim(x[0], 0)

        vals = av
        if np.isfinite(ag).any():
            vals = np.concatenate([av, ag[np.isfinite(ag)]])

        lo, hi = vals.min(), vals.max()
        pad = max(0.5, (hi - lo) * 0.1)
        ax_a.set_ylim(lo - pad, hi + pad)

    canvas2.draw_idle()


# =====================================
# UI UPDATE: GPS TRACK
# =====================================

def update_track():

    with data_lock:
        lats = np.array(trk_lat)
        lons = np.array(trk_lon)
        h = home

    if h is None or len(lats) == 0:
        line_trk.set_data([], [])
        dot_now.set_data([], [])
        home_pt.set_data([], [])
        canvas_g.draw_idle()
        return

    line_trk.set_data(lons, lats)
    dot_now.set_data([lons[-1]], [lats[-1]])
    home_pt.set_data([h[1]], [h[0]])

    if map_bounds is None:
        # tanpa peta: auto-zoom ke jejak, skala meter tetap sama
        lat0 = h[0]
        cos_l = max(0.01, math.cos(math.radians(lat0)))

        w_m = (lons.max() - lons.min()) * 111320.0 * cos_l
        h_m = (lats.max() - lats.min()) * 110540.0
        span = max(15.0, w_m, h_m) * 0.65

        cx = (lons.min() + lons.max()) / 2
        cy = (lats.min() + lats.max()) / 2

        dlat = span / 110540.0
        dlon = span / (111320.0 * cos_l)

        ax_t.set_aspect(1.0 / cos_l, adjustable="box")
        ax_t.set_xlim(cx - dlon, cx + dlon)
        ax_t.set_ylim(cy - dlat, cy + dlat)

        # hapus teks placeholder
        for txt in list(ax_t.texts):
            txt.remove()

    canvas_g.draw_idle()


# =====================================
# MAIN UI LOOP
# =====================================

def update_ui():

    global last_cards_t, last_orient_t, last_plot_t, last_track_t
    global last_orient_count, last_plot_count, last_track_version
    global map_ready

    now = time.monotonic()

    update_status(now)

    if map_ready:
        map_ready = False
        load_map()
        last_track_version = -1

    if map_label.cget("text") != map_status:
        map_label.config(
            text=map_status,
            fg=RED if "gagal" in map_status or "salah" in map_status
            or "rusak" in map_status or "besar" in map_status
            else GREEN if map_status.endswith(("selesai", "loaded"))
            else AMBER
        )

    if now - last_cards_t >= CARD_INTERVAL:
        update_cards()
        last_cards_t = now

    if (
        packet_count != last_orient_count
        and now - last_orient_t >= ORIENT_INTERVAL
    ):
        update_orientation()
        last_orient_t = now
        last_orient_count = packet_count

    # grafik berat: gambar hanya kalau tab-nya sedang tampil
    current_tab = nb.index(nb.select())

    if (
        current_tab == 0
        and packet_count != last_plot_count
        and now - last_plot_t >= PLOT_INTERVAL
    ):
        update_plots()
        last_plot_t = now
        last_plot_count = packet_count

    if (
        current_tab == 1
        and gps_version != last_track_version
        and now - last_track_t >= TRACK_INTERVAL
    ):
        update_track()
        last_track_t = now
        last_track_version = gps_version

    root.after(UI_INTERVAL, update_ui)


def on_tab_change(_event=None):
    # paksa gambar ulang pas pindah tab
    global last_plot_count, last_track_version
    last_plot_count = -1
    last_track_version = -1


nb.bind("<<NotebookTabChanged>>", on_tab_change)

# =====================================
# CLOSE APPLICATION
# =====================================

def close_app():

    global running

    running = False

    if ser and ser.is_open:
        ser.close()

    root.destroy()


root.protocol("WM_DELETE_WINDOW", close_app)

refresh_ports()
update_orientation()

root.after(UI_INTERVAL, update_ui)

root.mainloop()