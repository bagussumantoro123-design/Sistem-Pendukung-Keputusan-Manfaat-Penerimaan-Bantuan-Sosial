import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import sqlite3
import hashlib
import secrets
import json
import math
import tkinter.font as tkfont


# =========================================================
# 1. KONFIGURASI APLIKASI
# =========================================================

APP_NAME = "SPK BANTUAN SOSIAL"
APP_VERSION = "2.1"
DB_NAME = "spk_bansos.db"

TEAL = "#006666"
DARK = "#004747"
LIGHT = "#008080"
BG = "#F3F8F8"
WHITE = "#FFFFFF"
TEXT = "#243B3B"
GRAY = "#718080"
BORDER = "#DCE8E8"
GREEN = "#198754"
AMBER = "#B7791F"
RED = "#C0392B"

FONT = "Segoe UI"

DEFAULT_WEIGHTS = {
    "umur": 0.10,
    "pendapatan": 0.10,
    "pekerjaan": 0.10,
    "perkawinan": 0.10,
    "desil": 0.10,
    "tempat_tinggal": 0.10,
    "tanggungan": 0.10,
    "pendidikan": 0.10,
    "disabilitas": 0.10,
    "aset": 0.10,
}

CRITERIA_LABELS = {
    "umur": "Umur",
    "pendapatan": "Pendapatan",
    "pekerjaan": "Pekerjaan",
    "perkawinan": "Status Perkawinan",
    "desil": "Desil",
    "tempat_tinggal": "Kondisi Tempat Tinggal",
    "tanggungan": "Jumlah Tanggungan",
    "pendidikan": "Pendidikan",
    "disabilitas": "Disabilitas",
    "aset": "Aset",
}

OPTIONS = {
    "pekerjaan": ["Tidak bekerja", "Buruh harian", "Petani", "Wiraswasta", "Karyawan"],
    "perkawinan": ["Belum menikah", "Menikah", "Cerai hidup", "Cerai mati"],
    "tempat_tinggal": ["Tidak layak", "Kurang layak", "Sederhana", "Layak", "Sangat layak"],
    "pendidikan": ["Tidak sekolah", "SD", "SMP", "SMA/SMK", "Perguruan tinggi"],
    "disabilitas": ["Tidak", "Ya"],
    "aset": [
        "Tidak memiliki aset",
        "Aset sangat terbatas",
        "Aset sederhana",
        "Aset cukup",
        "Aset banyak",
    ],
}


# =========================================================
# 1B. HELPER WARNA, GRADASI & KOMPONEN CANVAS
# =========================================================

MONTHS_ID = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def format_tanggal(dt=None):
    """Tanggal berbahasa Indonesia, contoh: 08 Desember 2026."""
    dt = dt or datetime.now()
    return f"{dt.day:02d} {MONTHS_ID[dt.month - 1]} {dt.year}"


def format_waktu(value):
    """Ubah timestamp database menjadi dd-mm-yyyy HH:MM."""
    text = str(value or "-")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).strftime("%d-%m-%Y %H:%M")
        except ValueError:
            continue
    return text


def hex_to_rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#%02x%02x%02x" % tuple(
        max(0, min(255, int(round(v)))) for v in rgb
    )


def blend(c1, c2, t):
    a, b = hex_to_rgb(c1), hex_to_rgb(c2)
    return rgb_to_hex([a[i] + (b[i] - a[i]) * t for i in range(3)])


def lighten(color, amount=0.2):
    return blend(color, "#FFFFFF", amount)


def darken(color, amount=0.2):
    return blend(color, "#000000", amount)


def gradient_color(colors, t):
    """Warna pada posisi t (0..1) dari daftar warna (multi-stop)."""
    if len(colors) == 1:
        return colors[0]
    t = max(0.0, min(1.0, t))
    seg = t * (len(colors) - 1)
    i = min(int(seg), len(colors) - 2)
    return blend(colors[i], colors[i + 1], seg - i)


def draw_gradient(canvas, x0, y0, x1, y1, colors, vertical=True,
                  tag="grad", step=None):
    """Menggambar gradasi pada canvas dengan potongan persegi tipis."""
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    if x1 <= x0 or y1 <= y0:
        return
    colors = list(colors)
    if vertical:
        size = y1 - y0
        step = step or 2
        for pos in range(0, size, step):
            canvas.create_rectangle(
                x0, y0 + pos, x1, min(y0 + pos + step, y1),
                fill=gradient_color(colors, pos / max(1, size - 1)),
                outline="", tags=tag,
            )
    else:
        size = x1 - x0
        step = step or 3
        for pos in range(0, size, step):
            canvas.create_rectangle(
                x0 + pos, y0, min(x0 + pos + step, x1), y1,
                fill=gradient_color(colors, pos / max(1, size - 1)),
                outline="", tags=tag,
            )


class GradientCanvas(tk.Canvas):
    """Canvas dasar yang otomatis menggambar ulang gradasi saat ukuran berubah."""

    def __init__(self, parent, colors, vertical=False, height=None,
                 width=None, bg=WHITE):
        options = {"highlightthickness": 0, "bd": 0, "bg": bg}
        if height:
            options["height"] = height
        if width:
            options["width"] = width
        super().__init__(parent, **options)
        self.colors = list(colors)
        self.vertical = vertical
        self.bind("<Configure>", lambda event: self.redraw())

    def redraw(self):
        self.delete("grad")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 2 or h < 2:
            return
        draw_gradient(self, 0, 0, w, h, self.colors, self.vertical, "grad")
        self.tag_lower("grad")
        self.draw_overlay(w, h)

    def draw_overlay(self, w, h):
        pass


class HeroBanner(GradientCanvas):
    """Banner judul halaman dengan gradasi, dekorasi lingkaran, dan tombol opsional."""

    def __init__(self, parent, title, subtitle="", height=104,
                 colors=None, title_size=21):
        super().__init__(
            parent,
            colors or ["#003F3F", "#006F6C", "#1AA89A"],
            vertical=False, height=height, bg=BG,
        )
        self.title_text = title
        self.subtitle_text = subtitle
        self.title_size = title_size
        self.right_widgets = []

    def draw_overlay(self, w, h):
        self.delete("ov")
        mid = gradient_color(self.colors, 0.65)
        self.create_oval(
            w - 230, -110, w + 40, h + 60,
            fill=blend(mid, "#FFFFFF", 0.08), outline="", tags="ov",
        )
        self.create_oval(
            w - 390, h - 70, w - 210, h + 90,
            fill=blend(mid, "#FFFFFF", 0.05), outline="", tags="ov",
        )

        x = w - 24
        for widget in reversed(self.right_widgets):
            self.create_window(
                x, h // 2, window=widget, anchor="e", tags="ov"
            )
            x -= widget.winfo_reqwidth() + 10
        right_space = (w - 24 - x) if self.right_widgets else 0
        text_w = max(220, w - 60 - right_space)

        title_y = h // 2 - (15 if self.subtitle_text else 0)
        self.create_text(
            28, title_y, text=self.title_text, anchor="w", fill=WHITE,
            font=(FONT, self.title_size, "bold"), tags="ov",
        )
        if self.subtitle_text:
            self.create_text(
                28, title_y + 36, text=self.subtitle_text, anchor="w",
                fill="#D4F1EE", font=(FONT, 9), width=text_w, tags="ov",
            )


class GradientCard(GradientCanvas):
    """Kartu statistik bergradasi (judul, angka besar, keterangan)."""

    def __init__(self, parent, title, value, subtitle, accent=TEAL,
                 height=122):
        super().__init__(
            parent,
            [darken(accent, 0.18), accent, lighten(accent, 0.30)],
            vertical=False, height=height, bg=BG,
        )
        self.accent = accent
        self.title_text = title
        self.value_text = str(value)
        self.subtitle_text = subtitle

    def draw_overlay(self, w, h):
        self.delete("ov")
        self.create_oval(
            w - 95, -45, w + 45, 95,
            fill=blend(self.accent, "#FFFFFF", 0.14), outline="", tags="ov",
        )
        self.create_oval(
            w - 60, h - 55, w + 30, h + 35,
            fill=blend(self.accent, "#FFFFFF", 0.09), outline="", tags="ov",
        )
        self.create_text(
            20, 22, text=self.title_text, anchor="w", fill="#E6F7F6",
            font=(FONT, 9, "bold"), tags="ov",
        )
        size = 26 if len(self.value_text) <= 8 else 19
        self.create_text(
            20, 56, text=self.value_text, anchor="w", fill=WHITE,
            font=(FONT, size, "bold"), tags="ov",
        )
        self.create_text(
            20, 94, text=self.subtitle_text, anchor="w", fill="#E6F7F6",
            font=(FONT, 9), width=max(100, w - 40), tags="ov",
        )


class GradientBar(tk.Canvas):
    """Bar progres dengan isi bergradasi."""

    def __init__(self, parent, pct, color, height=8, track="#E2ECEC",
                 bg=WHITE):
        super().__init__(
            parent, height=height, bg=bg, highlightthickness=0, bd=0
        )
        self.pct = pct
        self.color = color
        self.track = track
        self.bind("<Configure>", lambda event: self.redraw())

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 2:
            return
        self.create_rectangle(0, 0, w, h, fill=self.track, outline="")
        if self.pct > 0:
            fill_w = max(int(w * self.pct / 100), h)
            draw_gradient(
                self, 0, 0, fill_w, h,
                [darken(self.color, 0.1), lighten(self.color, 0.3)],
                vertical=False, tag="fill", step=2,
            )


class GradientButton(tk.Canvas):
    """Tombol bergradasi dengan efek hover dan tekan."""

    def __init__(self, parent, text, command, color=TEAL, font_size=10,
                 width=None, height=42, text_color=WHITE, light=False):
        self.btn_font = tkfont.Font(family=FONT, size=font_size, weight="bold")
        pixel_width = (
            width * 9 if width else self.btn_font.measure(text) + 44
        )
        super().__init__(
            parent, width=pixel_width, height=height,
            highlightthickness=0, bd=0, bg=color, cursor="hand2",
        )
        self.text = text
        self.command = command
        self.color = color
        self.text_color = TEAL if light else text_color
        self.light = light
        self.hover = False
        self.pressed = False

        self.bind("<Configure>", lambda event: self.redraw())
        self.bind("<Enter>", lambda event: self.set_state(hover=True))
        self.bind("<Leave>", lambda event: self.set_state(hover=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda event: self.set_state(pressed=True))
        self.bind("<ButtonRelease-1>", self.on_release)

    def set_state(self, hover=None, pressed=None):
        if hover is not None:
            self.hover = hover
        if pressed is not None:
            self.pressed = pressed
        self.redraw()

    def on_release(self, event):
        was_pressed = self.pressed
        self.set_state(pressed=False)
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        if was_pressed and inside and self.command:
            self.command()

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 2 or h < 2:
            return
        if self.light:
            colors = ["#FFFFFF", "#CBEDEA"] if self.hover else ["#FFFFFF", "#E1F4F2"]
        elif self.pressed:
            colors = [darken(self.color, 0.25), self.color]
        elif self.hover:
            colors = [self.color, lighten(self.color, 0.42)]
        else:
            colors = [darken(self.color, 0.10), lighten(self.color, 0.24)]
        draw_gradient(self, 0, 0, w, h, colors, vertical=False, tag="bg", step=3)
        self.create_line(0, h - 1, w, h - 1, fill=darken(colors[0], 0.2))
        self.create_text(
            w // 2, h // 2, text=self.text, fill=self.text_color,
            font=self.btn_font,
        )


def spaced_text(text):
    """Memberi jarak antar karakter agar tulisan tampil lebih renggang."""
    return "  ".join(list(text))


# =========================================================
# 2. DATABASE SQLITE
# =========================================================

def connect_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_columns(conn, table, columns):
    existing = {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table})")
    }

    for name, definition in columns.items():
        if name not in existing:
            conn.execute(
                f"ALTER TABLE {table} ADD COLUMN {name} {definition}"
            )


def init_database():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            email TEXT,
            role_title TEXT DEFAULT 'Petugas Verifikasi',
            phone TEXT DEFAULT '',
            wilayah TEXT DEFAULT '',
            last_login TEXT DEFAULT '',
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS applicants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            nama TEXT NOT NULL,
            kode_keluarga TEXT,
            umur INTEGER,
            pendapatan REAL,
            pekerjaan TEXT,
            perkawinan TEXT,
            desil INTEGER,
            tempat_tinggal TEXT,
            tanggungan INTEGER,
            pendidikan TEXT,
            disabilitas TEXT,
            aset TEXT,
            kategori TEXT DEFAULT 'Prioritas Sedang',
            catatan TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            setting_key TEXT NOT NULL,
            setting_value TEXT,
            UNIQUE(user_id, setting_key),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS calculations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            result_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)

    ensure_columns(conn, "users", {
        "full_name": "TEXT NOT NULL DEFAULT ''",
        "email": "TEXT",
        "role_title": "TEXT DEFAULT 'Petugas Verifikasi'",
        "phone": "TEXT DEFAULT ''",
        "wilayah": "TEXT DEFAULT ''",
        "last_login": "TEXT DEFAULT ''",
        "password_hash": "TEXT NOT NULL DEFAULT ''",
        "salt": "TEXT NOT NULL DEFAULT ''",
        "created_at": "TIMESTAMP",
    })

    ensure_columns(conn, "calculations", {
        "note": "TEXT DEFAULT ''",
    })

    ensure_columns(conn, "applicants", {
        "kode_keluarga": "TEXT",
        "umur": "INTEGER",
        "pendapatan": "REAL",
        "pekerjaan": "TEXT",
        "perkawinan": "TEXT",
        "desil": "INTEGER",
        "tempat_tinggal": "TEXT",
        "tanggungan": "INTEGER",
        "pendidikan": "TEXT",
        "disabilitas": "TEXT",
        "aset": "TEXT",
        "kategori": "TEXT DEFAULT 'Prioritas Sedang'",
        "catatan": "TEXT",
        "created_at": "TIMESTAMP",
    })

    conn.commit()
    conn.close()


# =========================================================
# 3. PASSWORD DAN AKUN
# =========================================================

def make_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)

    hashed = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200000,
    ).hex()

    return hashed, salt


def create_account(username, full_name, email, password):
    conn = connect_db()

    try:
        hashed, salt = make_password(password)

        conn.execute("""
            INSERT INTO users (username, full_name, email, password_hash, salt)
            VALUES (?, ?, ?, ?, ?)
        """, (username, full_name, email, hashed, salt))

        conn.commit()
        return True, "Akun berhasil dibuat."

    except sqlite3.IntegrityError:
        return False, "Username sudah digunakan."

    except Exception as error:
        return False, str(error)

    finally:
        conn.close()


def authenticate(username, password):
    conn = connect_db()

    user = conn.execute(
        "SELECT * FROM users WHERE username = ?",
        (username,),
    ).fetchone()

    if not user:
        conn.close()
        return None

    salt = user["salt"]

    if not salt or not user["password_hash"]:
        conn.close()
        return None

    hashed, _ = make_password(password, salt)

    if secrets.compare_digest(hashed, user["password_hash"]):
        now_str = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        conn.execute(
            "UPDATE users SET last_login = ? WHERE id = ?",
            (now_str, user["id"]),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user["id"],),
        ).fetchone()
        conn.close()
        return dict(updated) if updated else dict(user)

    conn.close()
    return None


def change_password(user_id, old_password, new_password):
    conn = connect_db()

    user = conn.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    if not user or not user["salt"]:
        conn.close()
        return False

    old_hash, _ = make_password(old_password, user["salt"])

    if not secrets.compare_digest(old_hash, user["password_hash"]):
        conn.close()
        return False

    new_hash, new_salt = make_password(new_password)

    conn.execute("""
        UPDATE users
        SET password_hash = ?, salt = ?
        WHERE id = ?
    """, (new_hash, new_salt, user_id))

    conn.commit()
    conn.close()
    return True


# =========================================================
# 4. FUNGSI PENGATURAN
# =========================================================

def save_setting(user_id, key, value):
    conn = connect_db()

    conn.execute("""
        INSERT INTO settings (user_id, setting_key, setting_value)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, setting_key)
        DO UPDATE SET setting_value = excluded.setting_value
    """, (user_id, key, str(value)))

    conn.commit()
    conn.close()


def read_setting(user_id, key, default=None):
    conn = connect_db()

    result = conn.execute("""
        SELECT setting_value FROM settings
        WHERE user_id = ? AND setting_key = ?
    """, (user_id, key)).fetchone()

    conn.close()

    if result:
        return result["setting_value"]

    return default


def load_weights(user_id):
    saved = read_setting(user_id, "saw_weights")

    if saved:
        try:
            weights = json.loads(saved)

            loaded = {
                key: float(weights.get(key, DEFAULT_WEIGHTS[key]))
                for key in DEFAULT_WEIGHTS
            }
            if sum(loaded.values()) > 0:
                return loaded

        except Exception:
            pass

    return DEFAULT_WEIGHTS.copy()


# =========================================================
# 5. FUNGSI DATA CALON PENERIMA
# =========================================================

def get_all_applicants(user_id):
    conn = connect_db()

    rows = conn.execute("""
        SELECT * FROM applicants
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,)).fetchall()

    conn.close()
    return [dict(row) for row in rows]


def get_one_applicant(user_id, applicant_id):
    conn = connect_db()

    row = conn.execute("""
        SELECT * FROM applicants
        WHERE id = ? AND user_id = ?
    """, (applicant_id, user_id)).fetchone()

    conn.close()
    return dict(row) if row else None


APPLICANT_FIELDS = [
    "nama", "kode_keluarga", "umur", "pendapatan", "pekerjaan",
    "perkawinan", "desil", "tempat_tinggal", "tanggungan",
    "pendidikan", "disabilitas", "aset", "kategori", "catatan",
]


def insert_applicant(user_id, data):
    conn = connect_db()

    conn.execute("""
        INSERT INTO applicants (
            user_id, nama, kode_keluarga, umur, pendapatan, pekerjaan,
            perkawinan, desil, tempat_tinggal, tanggungan, pendidikan,
            disabilitas, aset, kategori, catatan
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, *[data[field] for field in APPLICANT_FIELDS]))

    conn.commit()
    conn.close()


def update_applicant_db(user_id, applicant_id, data):
    conn = connect_db()

    conn.execute("""
        UPDATE applicants SET
            nama = ?, kode_keluarga = ?, umur = ?, pendapatan = ?,
            pekerjaan = ?, perkawinan = ?, desil = ?, tempat_tinggal = ?,
            tanggungan = ?, pendidikan = ?, disabilitas = ?, aset = ?,
            kategori = ?, catatan = ?
        WHERE id = ? AND user_id = ?
    """, (
        *[data[field] for field in APPLICANT_FIELDS],
        applicant_id,
        user_id,
    ))

    conn.commit()
    conn.close()


def delete_applicant_db(user_id, applicant_id):
    conn = connect_db()

    conn.execute("""
        DELETE FROM applicants
        WHERE id = ? AND user_id = ?
    """, (applicant_id, user_id))

    conn.commit()
    conn.close()


# =========================================================
# 6. METODE SAW & KLASIFIKASI KATEGORI
# =========================================================

def _safe_int(val, default=0):
    try:
        if val is None or str(val).strip() == "":
            return default
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return default


def _safe_float(val, default=0.0):
    try:
        if val is None or str(val).strip() == "":
            return default
        return float(str(val).strip())
    except (ValueError, TypeError):
        return default


def get_scores(data):
    umur = _safe_int(data.get("umur"), 0)

    if umur <= 5 or umur >= 60:
        score_umur = 5
    elif umur <= 17:
        score_umur = 4
    else:
        score_umur = 2

    pendapatan = _safe_float(data.get("pendapatan"), 0.0)

    if pendapatan < 1000000:
        score_pendapatan = 5
    elif pendapatan < 2000000:
        score_pendapatan = 4
    elif pendapatan < 3000000:
        score_pendapatan = 3
    elif pendapatan < 5000000:
        score_pendapatan = 2
    else:
        score_pendapatan = 1

    pekerjaan_scores = {
        "Tidak bekerja": 5,
        "Buruh harian": 4,
        "Petani": 4,
        "Wiraswasta": 3,
        "Karyawan": 2,
    }
    score_pekerjaan = pekerjaan_scores.get(data.get("pekerjaan"), 3)

    # Skor perkawinan dan pendidikan dibuat eksplisit agar kedua kriteria
    # benar-benar ikut memengaruhi SAW. Nilai ini adalah konfigurasi awal
    # akademik/contoh dan harus disesuaikan dengan pedoman instansi.
    perkawinan_scores = {
        "Belum menikah": 2,
        "Menikah": 3,
        "Cerai hidup": 5,
        "Cerai mati": 5,
    }
    score_perkawinan = perkawinan_scores.get(data.get("perkawinan"), 3)

    desil = _safe_int(data.get("desil"), 10)
    desil = max(1, min(10, desil))
    score_desil = max(1, min(5, 6 - math.ceil(desil / 2)))

    rumah_scores = {
        "Tidak layak": 5,
        "Kurang layak": 4,
        "Sederhana": 3,
        "Layak": 2,
        "Sangat layak": 1,
    }
    score_rumah = rumah_scores.get(data.get("tempat_tinggal"), 3)

    tanggungan = _safe_int(data.get("tanggungan"), 0)

    if tanggungan >= 6:
        score_tanggungan = 5
    elif tanggungan >= 4:
        score_tanggungan = 4
    elif tanggungan >= 2:
        score_tanggungan = 3
    elif tanggungan == 1:
        score_tanggungan = 2
    else:
        score_tanggungan = 1

    pendidikan_scores = {
        "Tidak sekolah": 5,
        "SD": 4,
        "SMP": 3,
        "SMA/SMK": 2,
        "Perguruan tinggi": 1,
    }
    score_pendidikan = pendidikan_scores.get(data.get("pendidikan"), 3)
    score_disabilitas = 5 if data.get("disabilitas") == "Ya" else 1

    aset_scores = {
        "Tidak memiliki aset": 5,
        "Aset sangat terbatas": 4,
        "Aset sederhana": 3,
        "Aset cukup": 2,
        "Aset banyak": 1,
    }
    score_aset = aset_scores.get(data.get("aset"), 3)

    return {
        "umur": score_umur,
        "pendapatan": score_pendapatan,
        "pekerjaan": score_pekerjaan,
        "perkawinan": score_perkawinan,
        "desil": score_desil,
        "tempat_tinggal": score_rumah,
        "tanggungan": score_tanggungan,
        "pendidikan": score_pendidikan,
        "disabilitas": score_disabilitas,
        "aset": score_aset,
    }


def classify_applicant_category(data, weights=None):
    active_weights = weights or DEFAULT_WEIGHTS
    total_weight = sum(active_weights.values())
    norm_weights = (
        {k: v / total_weight for k, v in active_weights.items()}
        if total_weight > 0
        else DEFAULT_WEIGHTS
    )

    scores = get_scores(data)
    weighted_avg = sum(scores[k] * norm_weights[k] for k in DEFAULT_WEIGHTS)
    desil = _safe_int(data.get("desil"), 10)

    if weighted_avg >= 3.40 or (desil <= 2 and weighted_avg >= 3.00):
        label = "Prioritas Utama"
        color = RED
        badge_bg = "#FDECEC"
        reason = "Tingkat kebutuhan & kerentanan tinggi (Desil rendah / skor tinggi)"
    elif weighted_avg >= 2.40:
        label = "Prioritas Sedang"
        color = AMBER
        badge_bg = "#FEF6E6"
        reason = "Tingkat kebutuhan menengah, perlu verifikasi lanjutan"
    else:
        label = "Prioritas Rendah"
        color = GREEN
        badge_bg = "#E8F6EE"
        reason = "Kondisi ekonomi/aset relatif lebih mampu dibanding prioritas atas"

    return {
        "label": label,
        "skor_rata": round(weighted_avg, 2),
        "color": color,
        "badge_bg": badge_bg,
        "reason": reason,
    }


def resolve_category_label(record):
    if record.get("kategori"):
        return record["kategori"]
    return classify_applicant_category(record)["label"]


def calculate_saw(records, weights):
    """
    SAW untuk seluruh kriteria yang sudah dikonversi menjadi skala 1..5,
    dengan skor lebih tinggi = kebutuhan/prioritas lebih tinggi (benefit).
    R = xij / max(xj), lalu Vi = sum(wj * rij).
    """
    if not records:
        return [], [], []

    missing = set(DEFAULT_WEIGHTS) - set(weights)
    if missing:
        raise ValueError("Bobot belum lengkap: " + ", ".join(sorted(missing)))

    clean_weights = {key: float(weights[key]) for key in DEFAULT_WEIGHTS}
    if any(value < 0 for value in clean_weights.values()):
        raise ValueError("Bobot tidak boleh negatif.")

    total_weight = sum(clean_weights.values())
    if total_weight <= 0:
        raise ValueError("Total bobot harus lebih besar dari nol.")

    normalized_weights = {
        key: value / total_weight for key, value in clean_weights.items()
    }

    matrix = []

    for record in records:
        scores = get_scores(record)
        matrix.append({
            "id": record.get("id"),
            "nama": record.get("nama") or "-",
            **scores,
        })

    column_max = {
        key: max(item[key] for item in matrix) for key in DEFAULT_WEIGHTS
    }

    normalized_matrix = []

    for row in matrix:
        normalized = {"id": row["id"], "nama": row["nama"]}

        for key in DEFAULT_WEIGHTS:
            # Semua skor kriteria telah dipetakan sehingga skor tinggi
            # menunjukkan kebutuhan lebih tinggi (atribut benefit).
            normalized[key] = (
                row[key] / column_max[key] if column_max[key] else 0.0
            )

        normalized_matrix.append(normalized)

    results = []

    for row in normalized_matrix:
        score = sum(
            row[key] * normalized_weights[key] for key in DEFAULT_WEIGHTS
        )

        results.append({
            "id": row["id"],
            "nama": row["nama"],
            "skor": round(score, 6),
        })

    results.sort(key=lambda x: x["skor"], reverse=True)

    for index, result in enumerate(results, start=1):
        result["peringkat"] = index

    return results, matrix, normalized_matrix


def save_calculation_db(user_id, results, note=""):
    conn = connect_db()

    conn.execute("""
        INSERT INTO calculations (user_id, result_json, note, created_at)
        VALUES (?, ?, ?, ?)
    """, (
        user_id,
        json.dumps(results, ensure_ascii=False),
        note,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    ))

    conn.commit()
    conn.close()


def delete_calculation_db(user_id, calculation_id):
    conn = connect_db()

    conn.execute("""
        DELETE FROM calculations
        WHERE id = ? AND user_id = ?
    """, (calculation_id, user_id))

    conn.commit()
    conn.close()


def build_saw_results(user_id):
    """Hitung SAW untuk seluruh data pengguna + lengkapi kategorinya."""
    records = get_all_applicants(user_id)
    if not records:
        return []

    results, _, _ = calculate_saw(records, load_weights(user_id))
    kategori_map = {r["id"]: resolve_category_label(r) for r in records}

    for result in results:
        result["kategori"] = kategori_map.get(result["id"], "-")

    return results


def record_saw_snapshot(user_id, note="", skip_if_same=True):
    """
    Simpan hasil SAW terbaru ke riwayat secara otomatis.
    Dipanggil setiap data ditambah / diubah / dihapus agar menu Riwayat
    selalu terisi tanpa harus menekan tombol simpan manual.
    Mengembalikan True jika riwayat baru benar-benar tersimpan.
    """
    try:
        results = build_saw_results(user_id)
    except Exception:
        return False

    if not results:
        return False

    if skip_if_same:
        history = get_calculation_history(user_id)
        if history:
            try:
                if json.loads(history[0]["result_json"]) == results:
                    return False
            except (TypeError, json.JSONDecodeError):
                pass

    save_calculation_db(user_id, results, note)
    return True


def get_calculation_history(user_id):
    conn = connect_db()

    rows = conn.execute("""
        SELECT * FROM calculations
        WHERE user_id = ?
        ORDER BY id DESC
    """, (user_id,)).fetchall()

    conn.close()
    return [dict(row) for row in rows]


# =========================================================
# 7. FUNGSI FORMAT RUPIAH
# =========================================================

def format_rupiah(value):
    try:
        return "Rp " + f"{int(float(value)):,}".replace(",", ".")
    except Exception:
        return "Rp 0"


# =========================================================
# 8. APLIKASI UTAMA
# =========================================================

class SPKBansosApp:

    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("1360x850")
        self.root.minsize(1120, 700)
        self.root.configure(bg=BG)

        self.current_user = None
        self.current_page = None
        self.nav_buttons = {}
        self.sidebar = None
        self.sidebar_hover = None
        self.sidebar_metrics = {}

        # Ikon sidebar: pakai Segoe MDL2 Assets (Windows 10/11) bila ada.
        families = set(tkfont.families(self.root))
        if "Segoe MDL2 Assets" in families:
            self.icon_font_name = "Segoe MDL2 Assets"
            icons = [
                "\uE80F", "\uE710", "\uE8EF", "\uE70F",
                "\uE8F1", "\uE81C", "\uE77B", "\uE713",
            ]
        else:
            self.icon_font_name = FONT
            icons = ["⌂", "＋", "∑", "✎", "▤", "◷", "♙", "⚙"]

        names = [
            "Dashboard", "Input Data", "Perhitungan SAW", "Edit Data",
            "Data Tersimpan", "Riwayat Perhitungan", "Profil Pengguna",
            "Pengaturan",
        ]
        self.menu_items = list(zip(icons, names))

        self.root.bind_all("<MouseWheel>", self.on_mousewheel)

        self.configure_style()
        self.show_login()

    # =====================================================
    # STYLE TKINTER
    # =====================================================

    def configure_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Treeview",
            background=WHITE,
            foreground=TEXT,
            rowheight=36,
            fieldbackground=WHITE,
            borderwidth=0,
            font=(FONT, 10),
        )

        style.configure(
            "Treeview.Heading",
            background=TEAL,
            foreground=WHITE,
            font=(FONT, 10, "bold"),
            padding=(10, 12),
        )

        style.map(
            "Treeview",
            background=[("selected", "#A9DAD6")],
            foreground=[("selected", DARK)],
        )
        style.map(
            "Treeview.Heading",
            background=[("active", LIGHT)],
        )

        style.configure("TCombobox", padding=9, font=(FONT, 10))
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            padding=(16, 9),
            font=(FONT, 9, "bold"),
            background="#E7F0F0",
            foreground=DARK,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", WHITE)],
            foreground=[("selected", TEAL)],
        )

        style.configure(
            "TProgressbar",
            troughcolor="#DDEBEB",
            background=TEAL,
            thickness=12,
        )

    # =====================================================
    # BACKGROUND GRAFIS & ILUSTRASI LOGIN / REGISTER
    # =====================================================

    def draw_auth_background(self, canvas):
        canvas.delete("all")
        w = max(canvas.winfo_width(), 1000)
        h = max(canvas.winfo_height(), 650)

        draw_gradient(
            canvas, 0, 0, w, h,
            ["#E2F2F1", "#F6FBFB", "#CFE8E6"], True, "bg",
        )

        canvas.create_oval(
            int(w * 0.78), -int(h * 0.22), int(w * 1.18), int(h * 0.28),
            fill="#D3E8E8", outline="",
        )
        canvas.create_oval(
            int(w * 0.50), int(h * 0.74), int(w * 0.92), int(h * 1.22),
            fill="#D8ECEC", outline="",
        )
        canvas.create_oval(
            int(w * 0.88), int(h * 0.56), int(w * 1.06), int(h * 0.82),
            fill="#C7E0E0", outline="",
        )

        panel_w = int(w * 0.44)
        # Panel kiri bergradasi dengan tepi miring.
        for y in range(0, h, 2):
            edge = panel_w - panel_w * 0.16 * (y / max(h, 1))
            canvas.create_rectangle(
                0, y, int(edge), y + 2,
                fill=gradient_color(["#003232", "#00716F", "#003C3C"], y / max(h, 1)),
                outline="",
            )
        canvas.create_polygon(
            int(panel_w * 0.78), 0, int(panel_w * 1.08), 0,
            int(panel_w * 0.90), h, int(panel_w * 0.72), h,
            fill="#0B8F8A", outline="",
        )
        canvas.create_oval(
            -60, -60, 170, 170, fill="#005959", outline="",
        )
        canvas.create_oval(
            int(panel_w * 0.55), int(h * 0.78), int(panel_w * 0.85), int(h * 1.08),
            fill=LIGHT, outline="",
        )

        cx = int(panel_w * 0.44)
        card_top = int(h * 0.14)
        card_w = min(340, int(panel_w * 0.74))
        card_h = 165

        canvas.create_rectangle(
            cx - card_w // 2, card_top,
            cx + card_w // 2, card_top + card_h,
            fill="#005555", outline="#2F8E8E", width=2,
        )

        hx = cx - card_w // 2 + 65
        hy = card_top + 88
        canvas.create_polygon(
            hx - 36, hy, hx, hy - 34, hx + 36, hy,
            fill="#66C2C2", outline="",
        )
        canvas.create_rectangle(
            hx - 24, hy, hx + 24, hy + 34,
            fill="#E8F6F6", outline="",
        )
        canvas.create_rectangle(
            hx - 7, hy + 10, hx + 7, hy + 34,
            fill=DARK, outline="",
        )
        canvas.create_oval(hx - 10, hy - 54, hx, hy - 44, fill="#FF7B7B", outline="")
        canvas.create_oval(hx, hy - 54, hx + 10, hy - 44, fill="#FF7B7B", outline="")
        canvas.create_polygon(hx - 10, hy - 47, hx + 10, hy - 47, hx, hy - 36, fill="#FF7B7B", outline="")

        gx = cx + 22
        gy = card_top + 122
        bar_specs = [
            (22, 62, "#80D8D8"),
            (22, 44, "#4DB6AC"),
            (22, 76, "#FFD166"),
            (22, 32, "#80D8D8"),
        ]
        for bw, bh, bcol in bar_specs:
            canvas.create_rectangle(
                gx, gy - bh, gx + bw, gy, fill=bcol, outline="",
            )
            gx += 30

        canvas.create_text(
            cx, card_top + card_h - 14,
            text=spaced_text("KELAYAKAN BANTUAN"),
            fill="#CBEAEA",
            font=(FONT, 8, "bold"),
        )

        title_y = card_top + card_h + 44
        canvas.create_text(
            cx, title_y,
            text=spaced_text("SPK BANSOS"),
            fill=WHITE,
            font=(FONT, 22, "bold"),
        )
        canvas.create_text(
            cx, title_y + 46,
            text="Sistem Pendukung Keputusan\nMetode Simple Additive Weighting (SAW)",
            fill="#D8F0F0",
            font=(FONT, 12),
            justify="center",
        )

        canvas.create_line(
            cx - 115, title_y + 88, cx + 115, title_y + 88,
            fill="#48A9A6", width=2,
        )

        canvas.create_text(
            cx, title_y + 136,
            text=(
                "✓   Deteksi Kategori Otomatis Saat Input\n\n"
                "✓   10 Kriteria Penilaian Terukur & Transparan\n\n"
                "✓   Perhitungan Ranking, Riwayat & Ekspor CSV"
            ),
            fill="#C3E3E3",
            font=(FONT, 11),
            justify="left",
        )

    # =====================================================
    # KOMPONEN UI
    # =====================================================

    def clear_window(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def make_button(self, parent, text, command, color=TEAL, width=None,
                    font_size=10, light=False):
        return GradientButton(
            parent, text, command, color=color, font_size=font_size,
            width=width, light=light,
        )

    def make_entry(
        self, parent, label, variable=None, show=None, width=35, padx=0,
        label_size=10, input_size=11, top_pad=10
    ):
        tk.Label(
            parent,
            text=label,
            bg=WHITE,
            fg=TEXT,
            font=(FONT, label_size, "bold"),
        ).pack(anchor="w", pady=(top_pad, 6), padx=padx)

        entry = tk.Entry(
            parent,
            textvariable=variable,
            show=show,
            width=width,
            font=(FONT, input_size),
            relief="flat",
            bd=0,
            bg="#FAFDFD",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=TEAL,
        )

        entry.pack(fill="x", ipady=8, padx=padx)

        return entry

    def make_title(self, parent, title, subtitle=""):
        banner = HeroBanner(parent, title, subtitle, height=100)
        banner.pack(fill="x", padx=28, pady=(22, 16))
        return banner

    def make_card(self, parent, title, value, subtitle, accent=TEAL):
        return GradientCard(parent, title, value, subtitle, accent=accent)

    def make_panel(self, parent, colors=None):
        """Panel putih dengan garis aksen bergradasi di bagian atas."""
        panel = tk.Frame(
            parent, bg=WHITE,
            highlightbackground=BORDER, highlightthickness=1,
        )
        GradientCanvas(
            panel, colors or [DARK, LIGHT, "#3DC2B0"], height=4
        ).pack(fill="x")
        return panel

    def zebra(self, table, kat_index=None):
        """Warna baris selang-seling + warna teks berdasarkan kategori."""
        table.tag_configure("even", background=WHITE)
        table.tag_configure("odd", background="#F1F8F8")
        table.tag_configure("kat_utama", foreground=RED)
        table.tag_configure("kat_sedang", foreground=AMBER)
        table.tag_configure("kat_rendah", foreground=GREEN)

        for index, iid in enumerate(table.get_children()):
            old_tags = table.item(iid, "tags")
            if isinstance(old_tags, str):
                old_tags = (old_tags,) if old_tags else ()
            if "top1" in old_tags:
                continue

            tags = ["odd" if index % 2 else "even"]
            if kat_index is not None:
                values = table.item(iid, "values")
                label = str(values[kat_index]) if len(values) > kat_index else ""
                if label.endswith("Utama"):
                    tags.append("kat_utama")
                elif label.endswith("Sedang"):
                    tags.append("kat_sedang")
                elif label.endswith("Rendah"):
                    tags.append("kat_rendah")
            table.item(iid, tags=tuple(tags))

    def show_loading(self, message, callback, duration=700):
        """Overlay loading dengan skeleton shimmer sederhana menggunakan after()."""
        overlay = tk.Frame(self.root, bg="#EAF2F2")
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)

        center = tk.Frame(
            overlay, bg=WHITE,
            highlightbackground=BORDER, highlightthickness=1
        )
        center.place(relx=0.5, rely=0.5, anchor="center", width=430, height=270)

        tk.Label(
            center, text="SPK BANSOS", bg=WHITE, fg=TEAL,
            font=(FONT, 20, "bold")
        ).pack(pady=(25, 5))
        tk.Label(
            center, text=message, bg=WHITE, fg=GRAY,
            font=(FONT, 10)
        ).pack(pady=(0, 18))

        skeleton_area = tk.Frame(center, bg=WHITE)
        skeleton_area.pack(fill="x", padx=35)
        bars = []
        for width in (300, 245, 275):
            bar = tk.Frame(skeleton_area, bg="#E5EEEE", height=13, width=width)
            bar.pack(anchor="w", pady=7)
            bar.pack_propagate(False)
            bars.append(bar)

        progress = ttk.Progressbar(
            center, mode="determinate", maximum=100, length=330
        )
        progress.pack(pady=(18, 5))
        percent = tk.Label(
            center, text="0%", bg=WHITE, fg=TEAL,
            font=(FONT, 9, "bold")
        )
        percent.pack()

        step_delay = max(20, duration // 10)
        state = {"value": 0, "phase": 0}

        def animate():
            state["value"] = min(100, state["value"] + 10)
            state["phase"] = (state["phase"] + 1) % 2
            shade = "#D5E9E9" if state["phase"] else "#EAF2F2"
            for bar in bars:
                bar.configure(bg=shade)
            progress["value"] = state["value"]
            percent.configure(text=f"{state['value']}%")
            if state["value"] < 100:
                overlay.after(step_delay, animate)
            else:
                overlay.destroy()
                callback()

        animate()

    # =====================================================
    # LOGIN (TULISAN BERJARAK + LEBIH BESAR + ILUSTRASI)
    # =====================================================

    def show_login(self):
        self.clear_window()

        bg_canvas = tk.Canvas(self.root, highlightthickness=0, bd=0)
        bg_canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        bg_canvas.bind(
            "<Configure>", lambda event: self.draw_auth_background(bg_canvas)
        )

        card = tk.Frame(
            bg_canvas,
            bg=WHITE,
            highlightbackground="#BBD6D6",
            highlightthickness=2,
        )

        card.place(relx=0.70, rely=0.5, anchor="center", width=500, height=570)
        GradientCanvas(card, [DARK, LIGHT, "#3DC2B0"], height=6).pack(fill="x")

        tk.Label(
            card, text="🔐", bg=WHITE, fg=TEAL, font=(FONT, 34)
        ).pack(pady=(20, 4))

        tk.Label(
            card,
            text="Login Operator",
            bg=WHITE,
            fg=DARK,
            font=(FONT, 21, "bold"),
        ).pack(pady=(4, 8))

        tk.Label(
            card,
            text="Masuk untuk mengelola data dan perhitungan SAW",
            bg=WHITE,
            fg=GRAY,
            font=(FONT, 11),
        ).pack(pady=(0, 16))

        form = tk.Frame(card, bg=WHITE)
        form.pack(fill="x", padx=42)

        self.login_username = tk.StringVar()
        self.login_password = tk.StringVar()

        self.make_entry(
            form,
            "USERNAME",
            self.login_username,
            label_size=10,
            input_size=12,
            top_pad=9,
        )
        password_entry = self.make_entry(
            form,
            "PASSWORD",
            self.login_password,
            show="*",
            label_size=10,
            input_size=12,
            top_pad=12,
        )

        password_entry.bind("<Return>", lambda event: self.process_login())

        self.make_button(
            card,
            "MASUK",
            self.process_login,
            font_size=11,
        ).pack(fill="x", padx=44, pady=(22, 12))

        tk.Button(
            card,
            text="Belum punya akun?  Daftar sekarang",
            command=self.show_register,
            bg=WHITE,
            fg=TEAL,
            activebackground=WHITE,
            activeforeground=LIGHT,
            font=(FONT, 11, "bold"),
            relief="flat",
            cursor="hand2",
        ).pack(pady=6)

        tk.Label(
            card,
            text="SPK BANSOS  •  METODE SAW",
            bg=WHITE,
            fg=GRAY,
            font=(FONT, 9, "bold"),
        ).pack(side="bottom", pady=16)

    def process_login(self):
        username = self.login_username.get().strip()
        password = self.login_password.get()

        if not username or not password:
            messagebox.showwarning(
                "Peringatan", "Username dan password wajib diisi."
            )
            return

        self.show_loading(
            "Sedang memeriksa akun...",
            lambda: self.finish_login(username, password),
        )

    def finish_login(self, username, password):
        account = authenticate(username, password)

        if not account:
            messagebox.showerror(
                "Login gagal",
                "Username atau password salah.\n\n"
                "Jika akun dibuat dengan versi aplikasi lama, "
                "daftar ulang dengan username baru.",
            )
            return

        self.current_user = account
        self.navigate_initial("Dashboard")

    # =====================================================
    # REGISTER
    # =====================================================

    def show_register(self):
        self.clear_window()

        bg_canvas = tk.Canvas(self.root, highlightthickness=0, bd=0)
        bg_canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        bg_canvas.bind(
            "<Configure>", lambda event: self.draw_auth_background(bg_canvas)
        )

        card = tk.Frame(
            bg_canvas,
            bg=WHITE,
            highlightbackground="#BBD6D6",
            highlightthickness=2,
        )

        card.place(relx=0.70, rely=0.5, anchor="center", width=520, height=650)
        GradientCanvas(card, [DARK, LIGHT, "#3DC2B0"], height=6).pack(fill="x")

        tk.Label(
            card,
            text="Buat Akun Operator",
            bg=WHITE,
            fg=DARK,
            font=(FONT, 20, "bold"),
        ).pack(pady=(14, 3))

        tk.Label(
            card,
            text="Lengkapi data berikut untuk membuat akun baru",
            bg=WHITE,
            fg=GRAY,
            font=(FONT, 10),
        ).pack(pady=(0, 7))

        form = tk.Frame(card, bg=WHITE)
        form.pack(fill="x", padx=42)

        self.reg_username = tk.StringVar()
        self.reg_name = tk.StringVar()
        self.reg_email = tk.StringVar()
        self.reg_password = tk.StringVar()
        self.reg_confirm = tk.StringVar()

        self.make_entry(form, "Username", self.reg_username, label_size=10, input_size=11, top_pad=5)
        self.make_entry(form, "Nama lengkap", self.reg_name, label_size=10, input_size=11, top_pad=5)
        self.make_entry(form, "Email", self.reg_email, label_size=10, input_size=11, top_pad=5)
        self.make_entry(form, "Password", self.reg_password, show="*", label_size=10, input_size=11, top_pad=5)
        self.make_entry(form, "Konfirmasi password", self.reg_confirm, show="*", label_size=10, input_size=11, top_pad=5)

        self.make_button(
            card, "BUAT AKUN", self.process_register, font_size=11
        ).pack(fill="x", padx=42, pady=(16, 7))

        tk.Button(
            card,
            text="Kembali ke Login",
            command=self.show_login,
            bg=WHITE,
            fg=TEAL,
            font=(FONT, 10, "bold"),
            relief="flat",
            cursor="hand2",
        ).pack(pady=4)

    def process_register(self):
        username = self.reg_username.get().strip()
        full_name = self.reg_name.get().strip()
        email = self.reg_email.get().strip()
        password = self.reg_password.get()
        confirm = self.reg_confirm.get()

        if not username or not full_name or not password:
            messagebox.showwarning(
                "Peringatan", "Username, nama, dan password wajib diisi."
            )
            return

        if len(username) < 4:
            messagebox.showwarning("Peringatan", "Username minimal 4 karakter.")
            return

        if len(password) < 8:
            messagebox.showwarning("Peringatan", "Password minimal 8 karakter.")
            return

        if password != confirm:
            messagebox.showerror("Peringatan", "Konfirmasi password tidak sama.")
            return

        self.show_loading(
            "Sedang membuat akun...",
            lambda: self.finish_register(username, full_name, email, password),
        )

    def finish_register(self, username, full_name, email, password):
        success, message = create_account(username, full_name, email, password)

        if success:
            messagebox.showinfo("Registrasi berhasil", message)
            self.show_login()
        else:
            messagebox.showerror("Registrasi gagal", message)

    # =====================================================
    # LAYOUT APLIKASI
    # =====================================================

    def show_layout(self):
        self.clear_window()

        self.sidebar_hover = None
        self.sidebar_metrics = {}

        self.sidebar = tk.Canvas(
            self.root, width=252, bg=DARK, highlightthickness=0, bd=0
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.bind("<Configure>", lambda event: self.draw_sidebar())
        self.sidebar.bind("<Motion>", self.on_sidebar_motion)
        self.sidebar.bind("<Leave>", self.on_sidebar_leave)
        self.sidebar.bind("<Button-1>", self.on_sidebar_click)

        self.content_host = tk.Frame(self.root, bg=BG)
        self.content_host.pack(side="right", fill="both", expand=True)
        self.build_content_area()

    # -----------------------------------------------------
    # AREA KONTEN (dapat digulir otomatis jika layar pendek)
    # -----------------------------------------------------

    def build_content_area(self):
        host = self.content_host

        self.page_canvas = tk.Canvas(
            host, bg=BG, highlightthickness=0, bd=0
        )
        self.page_scroll = ttk.Scrollbar(
            host, orient="vertical", command=self.page_canvas.yview
        )
        self.page_canvas.configure(yscrollcommand=self.page_scroll.set)
        self.page_canvas.wheel_target = self.page_canvas
        self.page_canvas.pack(side="left", fill="both", expand=True)

        self.content = tk.Frame(self.page_canvas, bg=BG)
        self.page_window = self.page_canvas.create_window(
            (0, 0), window=self.content, anchor="nw"
        )
        self.page_scroll_visible = False

        self.content.bind("<Configure>", self.sync_page)
        self.page_canvas.bind("<Configure>", self.sync_page)

    def sync_page(self, event=None):
        try:
            canvas = self.page_canvas
            canvas_w = canvas.winfo_width()
            canvas_h = canvas.winfo_height()
            if canvas_w < 2 or canvas_h < 2:
                return

            required_h = self.content.winfo_reqheight()
            total_h = max(required_h, canvas_h)

            canvas.itemconfigure(
                self.page_window, width=canvas_w, height=total_h
            )
            canvas.configure(scrollregion=(0, 0, canvas_w, total_h))

            need_scroll = required_h > canvas_h + 2
            if need_scroll and not self.page_scroll_visible:
                self.page_scroll.pack(
                    side="right", fill="y", before=canvas
                )
                self.page_scroll_visible = True
            elif not need_scroll and self.page_scroll_visible:
                self.page_scroll.pack_forget()
                self.page_scroll_visible = False
        except tk.TclError:
            pass

    def on_mousewheel(self, event):
        """Gulir ke area terdekat; tabel (Treeview) menggulir dirinya sendiri."""
        try:
            widget = self.root.winfo_containing(event.x_root, event.y_root)
        except (KeyError, tk.TclError):
            widget = None

        step = int(-1 * (event.delta / 120)) or (-1 if event.delta > 0 else 1)

        while widget is not None:
            if isinstance(widget, (ttk.Treeview, tk.Text, tk.Listbox)):
                return
            target = getattr(widget, "wheel_target", None)
            if target is not None:
                try:
                    target.yview_scroll(step, "units")
                except tk.TclError:
                    pass
                return
            widget = getattr(widget, "master", None)

    # -----------------------------------------------------
    # SIDEBAR BERGRADASI
    # -----------------------------------------------------

    def compute_sidebar_metrics(self, h):
        start_y = 170
        reserved = 158
        item_h = max(36, min(50, (h - start_y - reserved) // len(self.menu_items)))
        return {
            "start_y": start_y,
            "item_h": item_h,
            "logout": (16, h - 60, 236, h - 20),
        }

    def draw_sidebar(self):
        sb = self.sidebar
        w, h = sb.winfo_width(), sb.winfo_height()
        if w < 20 or h < 100:
            return

        sb.delete("all")
        draw_gradient(
            sb, 0, 0, w, h, ["#007573", "#004F4F", "#002D2D"], True, "bg"
        )

        # dekorasi lingkaran halus
        sb.create_oval(
            -90, h - 210, 170, h + 50,
            fill=blend("#004444", "#FFFFFF", 0.05), outline="", tags="bg",
        )
        sb.create_oval(
            w - 90, 150, w + 70, 310,
            fill=blend("#005C5B", "#FFFFFF", 0.04), outline="", tags="bg",
        )

        # kartu brand
        draw_gradient(
            sb, 16, 18, w - 16, 110, ["#14B5AC", "#00807E"], False, "bg", step=3
        )
        sb.create_rectangle(
            16, 18, w - 16, 110, outline="#4CCFC4", width=1, tags="bg"
        )
        hx, hy = 52, 66
        sb.create_polygon(
            hx - 20, hy, hx, hy - 20, hx + 20, hy,
            fill="#E8F6F6", outline="", tags="bg",
        )
        sb.create_rectangle(
            hx - 13, hy, hx + 13, hy + 18, fill="#FFFFFF", outline="", tags="bg"
        )
        sb.create_rectangle(
            hx - 4, hy + 6, hx + 4, hy + 18, fill="#00807E", outline="", tags="bg"
        )
        sb.create_text(
            84, 56, text="SPK BANSOS", anchor="w", fill=WHITE,
            font=(FONT, 15, "bold"), tags="bg",
        )
        sb.create_text(
            84, 79, text="DECISION SUPPORT SYSTEM", anchor="w",
            fill="#D3F2EF", font=(FONT, 7), tags="bg",
        )

        sb.create_text(
            26, 142, text="MENU UTAMA", anchor="w", fill="#8FD3CD",
            font=(FONT, 8, "bold"), tags="bg",
        )

        self.sidebar_metrics = self.compute_sidebar_metrics(h)
        self.draw_sidebar_items()

    def draw_sidebar_items(self):
        sb = self.sidebar
        sb.delete("ui")
        w, h = sb.winfo_width(), sb.winfo_height()
        if w < 20 or not self.sidebar_metrics:
            return

        m = self.sidebar_metrics
        icon_font = (self.icon_font_name, 12)

        for index, (icon, name) in enumerate(self.menu_items):
            y0 = m["start_y"] + index * m["item_h"]
            y1 = y0 + m["item_h"] - 6
            active = (name == self.current_page)
            hovered = (index == self.sidebar_hover)

            if active:
                draw_gradient(
                    sb, 12, y0, w - 12, y1, ["#21C3B8", "#0E8F8C"],
                    False, "ui", step=3,
                )
                sb.create_rectangle(
                    12, y0, 16, y1, fill="#FFFFFF", outline="", tags="ui"
                )
            elif hovered:
                sb.create_rectangle(
                    12, y0, w - 12, y1, fill="#0B6D6B", outline="", tags="ui"
                )

            mid = (y0 + y1) // 2
            sb.create_text(
                38, mid, text=icon, fill=WHITE if active else "#BFE7E3",
                font=icon_font, tags="ui",
            )
            sb.create_text(
                64, mid, text=name, anchor="w",
                fill=WHITE if (active or hovered) else "#D5EEEE",
                font=(FONT, 10, "bold"), tags="ui",
            )

        # blok pengguna
        name = str(self.current_user.get("full_name") or "Pengguna")
        username = str(self.current_user.get("username") or "")
        avatar_y = h - 108
        sb.create_oval(
            22, avatar_y - 19, 60, avatar_y + 19,
            fill="#19B0A8", outline="#7FE3DA", width=2, tags="ui",
        )
        sb.create_text(
            41, avatar_y, text=name[:1].upper(), fill=WHITE,
            font=(FONT, 13, "bold"), tags="ui",
        )
        shown_name = name if len(name) <= 20 else name[:19] + "…"
        sb.create_text(
            70, avatar_y - 8, text=shown_name, anchor="w", fill=WHITE,
            font=(FONT, 10, "bold"), tags="ui",
        )
        sb.create_text(
            70, avatar_y + 10, text="@" + username, anchor="w",
            fill="#9ED6D2", font=(FONT, 8), tags="ui",
        )

        # tombol logout
        lx0, ly0, lx1, ly1 = m["logout"]
        lx1 = w - 16
        hovered_logout = (self.sidebar_hover == "logout")
        draw_gradient(
            sb, lx0, ly0, lx1, ly1,
            ["#D14D4D", "#A63030"] if hovered_logout else ["#B83E3E", "#8D2828"],
            False, "ui", step=3,
        )
        sb.create_text(
            (lx0 + lx1) // 2, (ly0 + ly1) // 2, text="↪  KELUAR",
            fill=WHITE, font=(FONT, 10, "bold"), tags="ui",
        )

    def sidebar_hit(self, x, y):
        m = self.sidebar_metrics
        if not m:
            return None

        lx0, ly0, lx1, ly1 = m["logout"]
        if lx0 <= x <= self.sidebar.winfo_width() - 16 and ly0 <= y <= ly1:
            return "logout"

        for index in range(len(self.menu_items)):
            y0 = m["start_y"] + index * m["item_h"]
            if 12 <= x <= self.sidebar.winfo_width() - 12 and y0 <= y <= y0 + m["item_h"] - 6:
                return index
        return None

    def on_sidebar_motion(self, event):
        hit = self.sidebar_hit(event.x, event.y)
        self.sidebar.configure(cursor="hand2" if hit is not None else "")
        if hit != self.sidebar_hover:
            self.sidebar_hover = hit
            self.draw_sidebar_items()

    def on_sidebar_leave(self, event):
        if self.sidebar_hover is not None:
            self.sidebar_hover = None
            self.sidebar.configure(cursor="")
            self.draw_sidebar_items()

    def on_sidebar_click(self, event):
        hit = self.sidebar_hit(event.x, event.y)
        if hit == "logout":
            self.logout()
        elif hit is not None:
            self.navigate(self.menu_items[hit][1])

    def update_nav_style(self):
        if getattr(self, "sidebar", None) is not None:
            try:
                self.draw_sidebar_items()
            except tk.TclError:
                pass

    def navigate(self, page):
        self.current_page = page
        self.render_page(page)

    def render_page(self, page):
        for widget in self.content.winfo_children():
            widget.destroy()

        self.current_page = page
        self.page_canvas.yview_moveto(0)
        self.update_nav_style()

        pages = {
            "Dashboard": self.show_dashboard,
            "Input Data": self.show_input_page,
            "Perhitungan SAW": self.show_saw_page,
            "Edit Data": self.show_edit_page,
            "Data Tersimpan": self.show_data_page,
            "Riwayat Perhitungan": self.show_history_page,
            "Profil Pengguna": self.show_profile_page,
            "Pengaturan": self.show_settings_page,
        }

        pages[page]()
        self.root.after(30, self.sync_page)

    def navigate_initial(self, page):
        self.show_layout()
        self.render_page(page)

    # =====================================================
    # DASHBOARD PROFESIONAL
    # =====================================================

    def show_dashboard(self):
        body = self.content
        user_id = self.current_user["id"]

        records = get_all_applicants(user_id)
        histories = get_calculation_history(user_id)

        kategori_counts = {
            "Prioritas Utama": 0,
            "Prioritas Sedang": 0,
            "Prioritas Rendah": 0,
        }
        for rec in records:
            kat = resolve_category_label(rec)
            kategori_counts[kat] = kategori_counts.get(kat, 0) + 1

        # ---------- HERO BANNER ----------
        hero = HeroBanner(
            body,
            "Dashboard Ringkasan",
            (
                f"Operator: {self.current_user['full_name']}   •   "
                f"Periode: {format_tanggal()}   •   "
                "Metode: Simple Additive Weighting"
            ),
            height=118,
            colors=["#003B3B", "#006B68", "#1CAE9E"],
            title_size=23,
        )
        hero.pack(fill="x", padx=26, pady=(22, 14))

        hero.right_widgets = [
            self.make_button(
                hero, "+ INPUT DATA",
                lambda: self.navigate("Input Data"), light=True,
            ),
            self.make_button(
                hero, "HITUNG SAW",
                lambda: self.navigate("Perhitungan SAW"), color="#E8912D",
            ),
        ]

        # ---------- KARTU RINGKASAN ----------
        cards = tk.Frame(body, bg=BG)
        cards.pack(fill="x", padx=20, pady=(0, 4))
        cards.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="stat")

        metrics = [
            (
                "TOTAL CALON PENERIMA", len(records),
                "Data calon penerima tersimpan", TEAL,
            ),
            (
                "PRIORITAS UTAMA", kategori_counts["Prioritas Utama"],
                "Kebutuhan & kerentanan tinggi", RED,
            ),
            (
                "RIWAYAT PERHITUNGAN", len(histories),
                "Hasil SAW tersimpan", "#2477B8",
            ),
            ("STATUS SISTEM", "AKTIF", "10 kriteria siap digunakan", GREEN),
        ]

        for index, (title, val, sub, accent) in enumerate(metrics):
            card = self.make_card(cards, title, val, sub, accent=accent)
            card.grid(row=0, column=index, sticky="nsew", padx=6, pady=6)

        # ---------- DISTRIBUSI KATEGORI ----------
        dist_card = self.make_panel(body)
        dist_card.pack(fill="x", padx=26, pady=(8, 10))

        tk.Label(
            dist_card,
            text="Distribusi Kategori Prioritas (indikasi awal)",
            bg=WHITE,
            fg=DARK,
            font=(FONT, 12, "bold"),
        ).pack(anchor="w", padx=18, pady=(12, 8))

        total_rec = len(records)
        dist_grid = tk.Frame(dist_card, bg=WHITE)
        dist_grid.pack(fill="x", padx=18, pady=(0, 14))
        dist_grid.grid_columnconfigure((0, 1, 2), weight=1, uniform="dist")

        dist_items = [
            ("Prioritas Utama", RED, "#FDECEC"),
            ("Prioritas Sedang", AMBER, "#FEF6E6"),
            ("Prioritas Rendah", GREEN, "#E8F6EE"),
        ]

        for idx, (kat_name, kat_color, kat_bg) in enumerate(dist_items):
            cnt = kategori_counts[kat_name]
            pct = (cnt / total_rec * 100) if total_rec > 0 else 0

            box = tk.Frame(
                dist_grid,
                bg="#F7FBFB",
                highlightbackground=BORDER,
                highlightthickness=1,
            )
            box.grid(row=0, column=idx, sticky="nsew", padx=5)

            top_row = tk.Frame(box, bg="#F7FBFB")
            top_row.pack(fill="x", padx=12, pady=(10, 4))

            tk.Label(
                top_row,
                text=kat_name,
                bg=kat_bg,
                fg=kat_color,
                font=(FONT, 9, "bold"),
                padx=8,
                pady=2,
            ).pack(side="left")

            tk.Label(
                top_row,
                text=f"{cnt} ({pct:.0f}%)",
                bg="#F7FBFB",
                fg=TEXT,
                font=(FONT, 10, "bold"),
            ).pack(side="right")

            bar = GradientBar(box, pct, kat_color, height=8, bg="#F7FBFB")
            bar.pack(fill="x", padx=12, pady=(4, 12))

        # ---------- GRAFIK ----------
        chart_row = tk.Frame(body, bg=BG)
        chart_row.pack(fill="x", padx=26, pady=(0, 10))
        chart_row.grid_columnconfigure(0, weight=2, uniform="chart")
        chart_row.grid_columnconfigure(1, weight=3, uniform="chart")

        donut_card = self.make_panel(chart_row)
        donut_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        tk.Label(
            donut_card, text="Komposisi Prioritas",
            bg=WHITE, fg=DARK, font=(FONT, 12, "bold")
        ).pack(anchor="w", padx=16, pady=(12, 3))
        tk.Label(
            donut_card, text="Distribusi calon penerima saat ini",
            bg=WHITE, fg=GRAY, font=(FONT, 9)
        ).pack(anchor="w", padx=16)

        donut_canvas = tk.Canvas(
            donut_card, height=170, bg=WHITE, highlightthickness=0
        )
        donut_canvas.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        bar_card = self.make_panel(chart_row)
        bar_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        tk.Label(
            bar_card, text="Grafik Jumlah Calon Penerima",
            bg=WHITE, fg=DARK, font=(FONT, 12, "bold")
        ).pack(anchor="w", padx=16, pady=(12, 3))
        tk.Label(
            bar_card, text="Perbandingan berdasarkan kategori prioritas",
            bg=WHITE, fg=GRAY, font=(FONT, 9)
        ).pack(anchor="w", padx=16)

        bar_canvas = tk.Canvas(
            bar_card, height=170, bg=WHITE, highlightthickness=0
        )
        bar_canvas.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        graph_items = [
            ("Prioritas Utama", kategori_counts.get("Prioritas Utama", 0), RED),
            ("Prioritas Sedang", kategori_counts.get("Prioritas Sedang", 0), AMBER),
            ("Prioritas Rendah", kategori_counts.get("Prioritas Rendah", 0), GREEN),
        ]

        def draw_donut(_event=None):
            donut_canvas.delete("all")
            width = max(donut_canvas.winfo_width(), 260)
            height = max(donut_canvas.winfo_height(), 150)
            cx, cy, radius = width * 0.30, height / 2, 58
            total = sum(item[1] for item in graph_items)

            if total == 0:
                donut_canvas.create_oval(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    fill="#E8EFEF", outline=""
                )
            else:
                start = 90
                for (_, count, color) in graph_items:
                    if count <= 0:
                        continue
                    extent = 360 * count / total
                    if extent >= 359.9:
                        # Tk tidak menggambar pieslice 360 derajat,
                        # sehingga satu kategori penuh digambar sebagai oval.
                        donut_canvas.create_oval(
                            cx - radius, cy - radius, cx + radius, cy + radius,
                            fill=color, outline=""
                        )
                    else:
                        donut_canvas.create_arc(
                            cx - radius, cy - radius, cx + radius, cy + radius,
                            start=start, extent=extent, style="pieslice",
                            fill=color, outline=WHITE, width=2
                        )
                    start += extent

            donut_canvas.create_oval(
                cx - 36, cy - 36, cx + 36, cy + 36,
                fill=WHITE, outline=WHITE
            )
            donut_canvas.create_text(
                cx, cy - 6, text=str(total), fill=DARK,
                font=(FONT, 19, "bold")
            )
            donut_canvas.create_text(
                cx, cy + 15, text="DATA", fill=GRAY,
                font=(FONT, 7, "bold")
            )

            legend_x = width * 0.58
            for idx, (label, count, color) in enumerate(graph_items):
                y = cy - 38 + idx * 38
                donut_canvas.create_oval(
                    legend_x, y - 5, legend_x + 10, y + 5,
                    fill=color, outline=color
                )
                donut_canvas.create_text(
                    legend_x + 17, y, text=label,
                    anchor="w", fill=TEXT, font=(FONT, 8)
                )
                donut_canvas.create_text(
                    width - 15, y, text=str(count),
                    anchor="e", fill=DARK, font=(FONT, 9, "bold")
                )

        def draw_bars(_event=None):
            bar_canvas.delete("all")
            width = max(bar_canvas.winfo_width(), 430)
            height = max(bar_canvas.winfo_height(), 150)
            left, right = 130, width - 32
            base_y = height - 24
            max_count = max([item[1] for item in graph_items] + [1])
            chart_w = right - left

            for tick in range(4):
                x = left + chart_w * tick / 3
                bar_canvas.create_line(
                    x, 10, x, base_y, fill="#E3ECEC", dash=(2, 3)
                )
                bar_canvas.create_text(
                    x, base_y + 12, text=str(round(max_count * tick / 3)),
                    fill=GRAY, font=(FONT, 7)
                )

            gap = (base_y - 10) / 3
            for idx, (label, count, color) in enumerate(graph_items):
                y = 10 + gap * idx + (gap - 22) / 2
                bar_canvas.create_text(
                    left - 10, y + 11, text=label,
                    anchor="e", fill=TEXT, font=(FONT, 8, "bold")
                )
                bar_canvas.create_rectangle(
                    left, y, right, y + 22, fill="#EDF3F3", outline=""
                )
                bar_width = chart_w * count / max_count if max_count else 0
                if count:
                    draw_gradient(
                        bar_canvas, left, y, left + bar_width, y + 22,
                        [darken(color, 0.1), lighten(color, 0.3)],
                        vertical=False, tag="gbar", step=2,
                    )
                bar_canvas.create_text(
                    min(left + bar_width + 8, right - 12), y + 11,
                    text=str(count), anchor="w",
                    fill=DARK, font=(FONT, 9, "bold")
                )

        donut_canvas.bind("<Configure>", draw_donut)
        bar_canvas.bind("<Configure>", draw_bars)

        # ---------- PERHITUNGAN TERAKHIR ----------
        last_card = self.make_panel(body, colors=["#E8912D", "#F4C26B"])
        last_card.pack(fill="x", padx=26, pady=(0, 10))

        last_row = tk.Frame(last_card, bg=WHITE)
        last_row.pack(fill="x", padx=18, pady=12)

        last_text = tk.Frame(last_row, bg=WHITE)
        last_text.pack(side="left", fill="x", expand=True)

        tk.Label(
            last_text, text="Perhitungan SAW Terakhir",
            bg=WHITE, fg=DARK, font=(FONT, 12, "bold"),
        ).pack(anchor="w")

        if histories:
            last = histories[0]
            try:
                last_results = json.loads(last.get("result_json") or "[]")
            except (TypeError, json.JSONDecodeError):
                last_results = []
            top = last_results[0] if last_results else None
            summary_text = f"{format_waktu(last.get('created_at'))}   •   {len(last_results)} alternatif"
            if top:
                summary_text += (
                    f"   •   Peringkat #1: {top.get('nama', '-')} "
                    f"({float(top.get('skor', 0)):.4f})"
                )
            if last.get("note"):
                summary_text += f"   •   {last['note']}"
        else:
            summary_text = (
                "Belum ada riwayat. Riwayat otomatis terisi setelah "
                "Anda menambahkan data calon penerima."
            )

        tk.Label(
            last_text, text=summary_text, bg=WHITE, fg=GRAY,
            font=(FONT, 9), wraplength=700, justify="left",
        ).pack(anchor="w", pady=(3, 0))

        self.make_button(
            last_row, "LIHAT RIWAYAT",
            lambda: self.navigate("Riwayat Perhitungan"),
            color="#E8912D", font_size=9,
        ).pack(side="right")

        # ---------- TABEL DATA TERBARU ----------
        section = self.make_panel(body)
        section.pack(fill="both", expand=True, padx=26, pady=(0, 10))

        sec_head = tk.Frame(section, bg=WHITE)
        sec_head.pack(fill="x", padx=18, pady=(12, 8))

        tk.Label(
            sec_head,
            text="Data Calon Penerima Terbaru",
            bg=WHITE,
            fg=DARK,
            font=(FONT, 13, "bold"),
        ).pack(side="left")

        tk.Button(
            sec_head,
            text="Lihat Semua →",
            command=lambda: self.navigate("Data Tersimpan"),
            bg=WHITE,
            fg=TEAL,
            activebackground=WHITE,
            activeforeground=LIGHT,
            font=(FONT, 9, "bold"),
            relief="flat",
            cursor="hand2",
        ).pack(side="right")

        columns = (
            "id", "nama", "umur", "pendapatan",
            "pekerjaan", "desil", "kategori",
        )

        table = ttk.Treeview(
            section, columns=columns, show="headings", height=8
        )

        headings = {
            "id": "ID",
            "nama": "Nama Lengkap",
            "umur": "Umur",
            "pendapatan": "Pendapatan",
            "pekerjaan": "Pekerjaan",
            "desil": "Desil",
            "kategori": "Kategori",
        }

        for col in columns:
            table.heading(col, text=headings[col])
            table.column(col, width=110, anchor="center")

        table.column("id", width=60, anchor="center")
        table.column("nama", width=210, anchor="w")
        table.column("kategori", width=150, anchor="center")
        table.pack(fill="both", expand=True, padx=15, pady=(0, 14))

        for record in records[:10]:
            table.insert(
                "",
                "end",
                values=(
                    record["id"],
                    record["nama"],
                    record["umur"],
                    format_rupiah(record["pendapatan"]),
                    record["pekerjaan"],
                    record["desil"],
                    resolve_category_label(record),
                ),
            )
        self.zebra(table, kat_index=6)

        if not records:
            tk.Label(
                section,
                text="Belum ada data calon penerima. Klik '+ INPUT DATA' untuk memulai.",
                bg=WHITE,
                fg=GRAY,
                font=(FONT, 10),
            ).pack(pady=(0, 14))

        tk.Label(
            body,
            text="SPK BANTUAN SOSIAL | METODE SIMPLE ADDITIVE WEIGHTING",
            bg=BG,
            fg=GRAY,
            font=(FONT, 8),
        ).pack(pady=(0, 10))

    # =====================================================
    # INPUT DATA + DETEKSI KATEGORI OTOMATIS
    # =====================================================

    def show_input_page(self):
        self.make_title(
            self.content,
            "Input Data Calon Penerima",
            "Masukkan informasi calon penerima; kategori kelayakan terdeteksi otomatis.",
        )

        self.build_applicant_form(self.content, None)

    def build_applicant_form(self, parent, existing, on_save=None):
        existing = existing or {}
        user_weights = load_weights(self.current_user["id"])

        form = self.make_panel(parent)
        form.pack(fill="both", expand=True, padx=28, pady=(0, 20))

        canvas = tk.Canvas(form, bg=WHITE, highlightthickness=0)
        canvas.wheel_target = canvas
        scrollbar = ttk.Scrollbar(form, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=WHITE)

        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        inner.bind(
            "<Configure>",
            lambda event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.bind(
            "<Configure>",
            lambda event: canvas.itemconfigure(window_id, width=event.width),
        )
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        tk.Label(
            inner,
            text="A. IDENTITAS CALON PENERIMA",
            bg=WHITE,
            fg=TEAL,
            font=(FONT, 13, "bold"),
        ).pack(anchor="w", padx=20, pady=(20, 10))

        fields = {}

        columns_frame = tk.Frame(inner, bg=WHITE)
        columns_frame.pack(fill="x")

        left = tk.Frame(columns_frame, bg=WHITE)
        right = tk.Frame(columns_frame, bg=WHITE)

        left.pack(side="left", fill="both", expand=True, padx=20, anchor="n")
        right.pack(side="left", fill="both", expand=True, padx=20, anchor="n")

        def add_text(parent_frame, key, label, default=""):
            tk.Label(
                parent_frame,
                text=label,
                bg=WHITE,
                fg=TEXT,
                font=(FONT, 10, "bold"),
            ).pack(anchor="w", pady=(10, 4))

            var = tk.StringVar(
                value=str(default if default is not None else "")
            )

            entry = tk.Entry(
                parent_frame,
                textvariable=var,
                font=(FONT, 10),
                relief="flat",
                bd=0,
                bg="#FAFDFD",
                highlightthickness=1,
                highlightbackground=BORDER,
                highlightcolor=TEAL,
            )

            entry.pack(fill="x", ipady=7)
            fields[key] = var

        def add_combo(parent_frame, key, label, values, default=None):
            tk.Label(
                parent_frame,
                text=label,
                bg=WHITE,
                fg=TEXT,
                font=(FONT, 10, "bold"),
            ).pack(anchor="w", pady=(10, 4))

            var = tk.StringVar(
                value=default if default in values else values[0]
            )

            combo = ttk.Combobox(
                parent_frame,
                textvariable=var,
                values=values,
                state="readonly",
                font=(FONT, 10),
            )

            combo.pack(fill="x", ipady=5)
            fields[key] = var

        try:
            pendapatan_default = int(float(existing.get("pendapatan") or 0))
        except (TypeError, ValueError):
            pendapatan_default = 0

        add_text(left, "nama", "Nama lengkap *", existing.get("nama", ""))
        add_text(left, "kode_keluarga", "Kode keluarga", existing.get("kode_keluarga") or "")
        add_text(left, "umur", "Umur (tahun)", existing.get("umur", 35))
        add_text(left, "pendapatan", "Pendapatan per bulan (Rp)", pendapatan_default)
        add_combo(left, "pekerjaan", "Pekerjaan", OPTIONS["pekerjaan"], existing.get("pekerjaan"))

        add_combo(right, "perkawinan", "Status perkawinan", OPTIONS["perkawinan"], existing.get("perkawinan"))
        add_combo(
            right,
            "desil",
            "Desil kesejahteraan",
            [str(i) for i in range(1, 11)],
            str(existing.get("desil", 1)),
        )
        add_combo(right, "tempat_tinggal", "Kondisi tempat tinggal", OPTIONS["tempat_tinggal"], existing.get("tempat_tinggal"))
        add_text(right, "tanggungan", "Jumlah tanggungan", existing.get("tanggungan", 0))
        add_combo(right, "pendidikan", "Pendidikan", OPTIONS["pendidikan"], existing.get("pendidikan"))
        add_combo(right, "disabilitas", "Disabilitas", OPTIONS["disabilitas"], existing.get("disabilitas"))
        add_combo(right, "aset", "Kondisi aset", OPTIONS["aset"], existing.get("aset"))

        cat_banner = tk.Frame(
            inner,
            bg="#F8FCFC",
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        cat_banner.pack(fill="x", padx=20, pady=(20, 4))

        cat_left = tk.Frame(cat_banner, bg="#F8FCFC")
        cat_left.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        tk.Label(
            cat_left,
            text="DETEKSI KATEGORI OTOMATIS SAAT INPUT",
            bg="#F8FCFC",
            fg=GRAY,
            font=(FONT, 9, "bold"),
        ).pack(anchor="w")

        cat_badge_var = tk.StringVar(value="Prioritas Sedang")
        cat_badge = tk.Label(
            cat_left,
            textvariable=cat_badge_var,
            bg="#FEF6E6",
            fg=AMBER,
            font=(FONT, 12, "bold"),
            padx=10,
            pady=4,
        )
        cat_badge.pack(anchor="w", pady=(6, 4))

        cat_reason_var = tk.StringVar(value="")
        tk.Label(
            cat_left,
            textvariable=cat_reason_var,
            bg="#F8FCFC",
            fg=TEXT,
            font=(FONT, 9),
        ).pack(anchor="w")

        def parse_form_preview():
            def safe_int(val, fallback):
                try:
                    return int(str(val).strip())
                except (ValueError, TypeError):
                    return fallback

            def safe_float(val, fallback):
                try:
                    cleaned = str(val).strip().replace(".", "").replace(",", "")
                    return float(cleaned)
                except (ValueError, TypeError):
                    return fallback

            return {
                "umur": safe_int(fields["umur"].get(), 35),
                "pendapatan": safe_float(fields["pendapatan"].get(), 0.0),
                "pekerjaan": fields["pekerjaan"].get(),
                "perkawinan": fields["perkawinan"].get(),
                "desil": safe_int(fields["desil"].get(), 1),
                "tempat_tinggal": fields["tempat_tinggal"].get(),
                "tanggungan": safe_int(fields["tanggungan"].get(), 0),
                "pendidikan": fields["pendidikan"].get(),
                "disabilitas": fields["disabilitas"].get(),
                "aset": fields["aset"].get(),
            }

        def refresh_category_preview(*args):
            info = classify_applicant_category(parse_form_preview(), user_weights)
            cat_badge_var.set(f"{info['label']}  (Skor: {info['skor_rata']:.2f}/5.00)")
            cat_badge.configure(bg=info["badge_bg"], fg=info["color"])
            cat_reason_var.set(info["reason"])
            return info["label"]

        for var in fields.values():
            var.trace_add("write", refresh_category_preview)

        refresh_category_preview()

        tk.Label(
            inner,
            text="B. CATATAN PETUGAS",
            bg=WHITE,
            fg=TEAL,
            font=(FONT, 13, "bold"),
        ).pack(anchor="w", padx=20, pady=(20, 8))

        note = tk.Text(inner, height=4, font=(FONT, 10), relief="solid", bd=1)
        note.pack(fill="x", padx=20, pady=(0, 20))
        note.insert("1.0", existing.get("catatan") or "")

        def save():
            try:
                data = {key: var.get().strip() for key, var in fields.items()}

                if not data["nama"]:
                    messagebox.showwarning("Peringatan", "Nama wajib diisi.")
                    return

                try:
                    data["umur"] = int(data["umur"])
                    data["pendapatan"] = float(
                        data["pendapatan"].replace(".", "").replace(",", "")
                    )
                    data["desil"] = int(data["desil"])
                    data["tanggungan"] = int(data["tanggungan"])
                except ValueError:
                    raise ValueError(
                        "Umur, pendapatan, dan tanggungan harus berupa angka."
                    )

                if not 0 <= data["umur"] <= 120:
                    raise ValueError("Umur harus antara 0 sampai 120.")

                if data["pendapatan"] < 0:
                    raise ValueError("Pendapatan tidak boleh negatif.")

                if not 1 <= data["desil"] <= 10:
                    raise ValueError("Desil harus antara 1 sampai 10.")

                if data["tanggungan"] < 0:
                    raise ValueError("Tanggungan tidak boleh negatif.")

                kategori_info = classify_applicant_category(data, user_weights)
                data["kategori"] = kategori_info["label"]
                data["catatan"] = note.get("1.0", "end").strip()

                self.show_loading(
                    "Menyimpan data & kategori...",
                    lambda: self.finish_save(data, existing, on_save),
                )

            except ValueError as error:
                messagebox.showerror("Data tidak valid", str(error))

        self.make_button(inner, "💾 SIMPAN DATA", save).pack(
            fill="x", padx=20, pady=(5, 25)
        )

    def finish_save(self, data, existing, on_save):
        try:
            kategori = data.get("kategori") or classify_applicant_category(data)["label"]
            if existing:
                update_applicant_db(
                    self.current_user["id"], existing["id"], data
                )
                message = f"Data berhasil diperbarui.\nKategori terdeteksi: {kategori}"
                note = f"Data diperbarui: {data['nama']}"
            else:
                insert_applicant(self.current_user["id"], data)
                message = f"Data berhasil disimpan.\nKategori terdeteksi: {kategori}"
                note = f"Data baru ditambahkan: {data['nama']}"

            # Catat otomatis hasil SAW terbaru agar muncul di menu Riwayat.
            if record_saw_snapshot(self.current_user["id"], note):
                message += "\nRiwayat perhitungan SAW dicatat otomatis."

            messagebox.showinfo("Berhasil", message)

            if on_save:
                on_save()
            else:
                self.navigate("Data Tersimpan")

        except Exception as error:
            messagebox.showerror("Kesalahan", str(error))

    # =====================================================
    # EDIT DATA
    # =====================================================

    def show_edit_page(self):
        self.make_title(self.content, "Edit Data", "Pilih data yang ingin diperbarui.")

        records = get_all_applicants(self.current_user["id"])

        if not records:
            tk.Label(
                self.content,
                text="Belum ada data untuk diedit.",
                bg=BG,
                fg=GRAY,
                font=(FONT, 12),
            ).pack(pady=40)
            return

        options = {
            f"#{r['id']} - {r['nama']} [{resolve_category_label(r)}]": r["id"]
            for r in records
        }

        selected = tk.StringVar(value=list(options.keys())[0])

        top = tk.Frame(self.content, bg=WHITE)
        top.pack(fill="x", padx=30, pady=(0, 15))

        ttk.Combobox(
            top,
            textvariable=selected,
            values=list(options.keys()),
            state="readonly",
            font=(FONT, 10),
        ).pack(side="left", fill="x", expand=True, padx=15, pady=15)

        def open_edit():
            record_id = options[selected.get()]
            record = get_one_applicant(self.current_user["id"], record_id)

            for widget in self.content.winfo_children()[1:]:
                widget.destroy()

            self.build_applicant_form(self.content, record)

        self.make_button(top, "PILIH DATA", open_edit).pack(
            side="right", padx=15, pady=10
        )

    # =====================================================
    # DATA TERSIMPAN
    # =====================================================

    def show_data_page(self):
        self.make_title(
            self.content,
            "Data Tersimpan",
            "Cari, lihat kategori, ekspor, dan hapus data calon penerima.",
        )

        records = get_all_applicants(self.current_user["id"])

        search_frame = tk.Frame(self.content, bg=BG)
        search_frame.pack(fill="x", padx=30, pady=10)

        tk.Label(
            search_frame,
            text="Cari nama / kode keluarga / kategori:",
            bg=BG,
            fg=TEXT,
            font=(FONT, 10, "bold"),
        ).pack(side="left")

        search_var = tk.StringVar()

        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            font=(FONT, 10),
            relief="solid",
            bd=1,
        )

        search_entry.pack(side="left", fill="x", expand=True, padx=10, ipady=7)

        table_frame = self.make_panel(self.content)
        table_frame.pack(fill="both", expand=True, padx=28, pady=10)

        columns = (
            "id", "nama", "umur", "pendapatan",
            "pekerjaan", "desil", "tanggungan", "kategori",
        )

        table = ttk.Treeview(table_frame, columns=columns, show="headings")

        headings = {
            "id": "ID",
            "nama": "Nama",
            "umur": "Umur",
            "pendapatan": "Pendapatan",
            "pekerjaan": "Pekerjaan",
            "desil": "Desil",
            "tanggungan": "Tanggungan",
            "kategori": "Kategori",
        }

        for col in columns:
            table.heading(col, text=headings[col])
            table.column(col, width=115, anchor="center")

        table.column("nama", width=185, anchor="w")
        table.column("kategori", width=145, anchor="center")

        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=table.yview
        )

        table.configure(yscrollcommand=scrollbar.set)

        table.pack(side="left", fill="both", expand=True, padx=10, pady=10)
        scrollbar.pack(side="right", fill="y")

        def populate(keyword=""):
            for item in table.get_children():
                table.delete(item)

            for record in records:
                kat = resolve_category_label(record)
                text = (
                    f"{record['nama']} {record.get('kode_keluarga') or ''} {kat}"
                ).lower()

                if keyword.lower() not in text:
                    continue

                table.insert(
                    "",
                    "end",
                    iid=str(record["id"]),
                    values=(
                        record["id"],
                        record["nama"],
                        record["umur"],
                        format_rupiah(record["pendapatan"]),
                        record["pekerjaan"],
                        record["desil"],
                        record["tanggungan"],
                        kat,
                    ),
                )

            self.zebra(table, kat_index=7)

        populate()

        search_var.trace_add(
            "write", lambda *args: populate(search_var.get())
        )

        button_frame = tk.Frame(self.content, bg=BG)
        button_frame.pack(fill="x", padx=30, pady=12)

        def selected_record():
            selected = table.selection()

            if not selected:
                messagebox.showwarning("Peringatan", "Pilih data terlebih dahulu.")
                return None

            return get_one_applicant(self.current_user["id"], int(selected[0]))

        def detail():
            record = selected_record()

            if not record:
                return

            kat = resolve_category_label(record)
            text = "\n".join([
                f"Nama: {record['nama']}",
                f"Kode keluarga: {record['kode_keluarga']}",
                f"Kategori: {kat}",
                f"Umur: {record['umur']}",
                f"Pendapatan: {format_rupiah(record['pendapatan'])}",
                f"Pekerjaan: {record['pekerjaan']}",
                f"Status perkawinan: {record['perkawinan']}",
                f"Desil: {record['desil']}",
                f"Tempat tinggal: {record['tempat_tinggal']}",
                f"Tanggungan: {record['tanggungan']}",
                f"Pendidikan: {record['pendidikan']}",
                f"Disabilitas: {record['disabilitas']}",
                f"Aset: {record['aset']}",
                f"Catatan: {record['catatan']}",
            ])

            messagebox.showinfo("Detail Data", text)

        def edit():
            record = selected_record()

            if not record:
                return

            for widget in self.content.winfo_children():
                widget.destroy()

            self.make_title(
                self.content,
                "Edit Data",
                f"Mengubah data #{record['id']} - {record['nama']}",
            )

            self.build_applicant_form(
                self.content,
                record,
                on_save=lambda: self.navigate("Data Tersimpan"),
            )

        def delete():
            record = selected_record()

            if not record:
                return

            confirm = messagebox.askyesno(
                "Konfirmasi", f"Yakin ingin menghapus data {record['nama']}?"
            )

            if confirm:
                delete_applicant_db(self.current_user["id"], record["id"])
                record_saw_snapshot(
                    self.current_user["id"], f"Data dihapus: {record['nama']}"
                )
                messagebox.showinfo("Berhasil", "Data berhasil dihapus.")
                self.render_page("Data Tersimpan")

        def export_csv():
            import csv
            from tkinter import filedialog

            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV Files", "*.csv")],
                initialfile="data_bansos.csv",
            )

            if not filename:
                return

            with open(filename, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)

                writer.writerow([
                    "ID", "Nama", "Kode Keluarga", "Kategori", "Umur",
                    "Pendapatan", "Pekerjaan", "Status Perkawinan", "Desil",
                    "Tempat Tinggal", "Tanggungan", "Pendidikan",
                    "Disabilitas", "Aset", "Catatan",
                ])

                for record in records:
                    writer.writerow([
                        record["id"],
                        record["nama"],
                        record["kode_keluarga"],
                        resolve_category_label(record),
                        record["umur"],
                        record["pendapatan"],
                        record["pekerjaan"],
                        record["perkawinan"],
                        record["desil"],
                        record["tempat_tinggal"],
                        record["tanggungan"],
                        record["pendidikan"],
                        record["disabilitas"],
                        record["aset"],
                        record["catatan"],
                    ])

            messagebox.showinfo("Berhasil", "Data berhasil diekspor.")

        self.make_button(button_frame, "DETAIL", detail).pack(side="left", padx=5)
        self.make_button(button_frame, "EDIT DATA", edit).pack(side="left", padx=5)
        self.make_button(button_frame, "HAPUS DATA", delete, color=RED).pack(
            side="left", padx=5
        )
        self.make_button(button_frame, "EKSPOR CSV", export_csv).pack(
            side="right", padx=5
        )

        tk.Label(
            self.content,
            text=f"Total data: {len(records)}",
            bg=BG,
            fg=GRAY,
            font=(FONT, 9),
        ).pack(anchor="e", padx=35, pady=5)

    # =====================================================
    # PERHITUNGAN SAW
    # =====================================================

    def show_saw_page(self):
        self.make_title(
            self.content,
            "Perhitungan Metode SAW",
            "Hitung nilai preferensi, periksa matriks normalisasi, dan simpan hasil ranking.",
        )

        self.last_saw_results = None
        records = get_all_applicants(self.current_user["id"])

        if not records:
            empty_box = self.make_panel(self.content)
            empty_box.pack(fill="x", padx=28, pady=10)

            tk.Label(
                empty_box,
                text="Belum ada data calon penerima untuk dihitung.",
                bg=WHITE,
                fg=TEXT,
                font=(FONT, 12, "bold"),
            ).pack(pady=(24, 8))

            self.make_button(
                empty_box, "+ INPUT DATA SEKARANG", lambda: self.navigate("Input Data")
            ).pack(pady=(0, 24))
            return

        kategori_map = {r["id"]: resolve_category_label(r) for r in records}

        # ---------- KARTU RINGKASAN (diisi ulang setiap perhitungan) ----------
        detail_frame = tk.Frame(self.content, bg=BG)
        detail_frame.pack(fill="x", padx=22, pady=(0, 4))
        detail_frame.grid_columnconfigure((0, 1, 2), weight=1, uniform="saw")

        # ---------- TOMBOL AKSI (di atas agar selalu terlihat) ----------
        button_frame = tk.Frame(self.content, bg=BG)
        button_frame.pack(fill="x", padx=28, pady=(8, 8))

        # ---------- TAB HASIL ----------
        notebook = ttk.Notebook(self.content)
        notebook.pack(fill="both", expand=True, padx=28, pady=(0, 6))

        rank_tab = tk.Frame(notebook, bg=WHITE)
        norm_tab = tk.Frame(notebook, bg=WHITE)
        notebook.add(rank_tab, text="Peringkat & Preferensi SAW")
        notebook.add(norm_tab, text="Matriks Normalisasi (R)")

        columns = ("peringkat", "id", "nama", "kategori", "skor")
        table = ttk.Treeview(rank_tab, columns=columns, show="headings", height=8)

        for col, label in [
            ("peringkat", "Peringkat"),
            ("id", "ID"),
            ("nama", "Nama Calon Penerima"),
            ("kategori", "Kategori"),
            ("skor", "Nilai Preferensi"),
        ]:
            table.heading(col, text=label)
            table.column(col, width=140, anchor="center")

        table.column("peringkat", width=95, anchor="center")
        table.column("id", width=70, anchor="center")
        table.column("nama", width=250, anchor="w")
        table.column("kategori", width=155, anchor="center")
        table.column("skor", width=150, anchor="center")

        table.tag_configure("top1", background="#D9F0EE", foreground=DARK)

        r_scroll = ttk.Scrollbar(rank_tab, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=r_scroll.set)
        table.pack(side="left", fill="both", expand=True, padx=(10, 0), pady=10)
        r_scroll.pack(side="right", fill="y", padx=(0, 8), pady=10)

        norm_cols = ("nama",) + tuple(DEFAULT_WEIGHTS.keys())
        norm_table = ttk.Treeview(norm_tab, columns=norm_cols, show="headings", height=8)
        norm_table.heading("nama", text="Alternatif")
        norm_table.column("nama", width=170, anchor="w")
        for key in DEFAULT_WEIGHTS:
            norm_table.heading(key, text=CRITERIA_LABELS[key][:10])
            norm_table.column(key, width=82, anchor="center")

        n_scroll_y = ttk.Scrollbar(norm_tab, orient="vertical", command=norm_table.yview)
        n_scroll_x = ttk.Scrollbar(norm_tab, orient="horizontal", command=norm_table.xview)
        norm_table.configure(yscrollcommand=n_scroll_y.set, xscrollcommand=n_scroll_x.set)
        n_scroll_x.pack(side="bottom", fill="x", padx=10, pady=(0, 8))
        n_scroll_y.pack(side="right", fill="y", pady=(10, 0))
        norm_table.pack(side="top", fill="both", expand=True, padx=(10, 0), pady=(10, 0))

        def render_saw_results():
            self.last_saw_results = []
            try:
                current_weights = load_weights(self.current_user["id"])
                results, matrix, normalized = calculate_saw(records, current_weights)

                for item in table.get_children():
                    table.delete(item)

                for idx, result in enumerate(results):
                    kat = kategori_map.get(result["id"], "-")
                    result["kategori"] = kat
                    table.insert(
                        "",
                        "end",
                        tags=("top1",) if idx == 0 else (),
                        values=(
                            f"#{result['peringkat']}",
                            result["id"],
                            result["nama"],
                            kat,
                            f"{result['skor']:.6f}",
                        ),
                    )
                self.zebra(table, kat_index=3)

                for item in norm_table.get_children():
                    norm_table.delete(item)

                for nrow in normalized:
                    norm_table.insert(
                        "",
                        "end",
                        values=(
                            nrow["nama"],
                            *[f"{nrow[k]:.2f}" for k in DEFAULT_WEIGHTS],
                        ),
                    )
                self.zebra(norm_table)

                for widget in detail_frame.winfo_children():
                    widget.destroy()

                if results:
                    best = results[0]

                    self.make_card(
                        detail_frame,
                        "PERINGKAT #1 (SKOR TERTINGGI)",
                        f"{best['skor']:.6f}",
                        f"{best['nama']} • {best['kategori']}",
                        accent=TEAL,
                    ).grid(row=0, column=0, sticky="nsew", padx=6, pady=4)

                    self.make_card(
                        detail_frame,
                        "TOTAL ALTERNATIF DIHITUNG",
                        len(results),
                        "Diurutkan dari nilai preferensi tertinggi",
                        accent="#2477B8",
                    ).grid(row=0, column=1, sticky="nsew", padx=6, pady=4)

                    self.make_card(
                        detail_frame,
                        "KRITERIA & TOTAL BOBOT",
                        f"{len(DEFAULT_WEIGHTS)} • {sum(current_weights.values()):.2f}",
                        "Bobot dinormalisasi otomatis saat dihitung",
                        accent=GREEN,
                    ).grid(row=0, column=2, sticky="nsew", padx=6, pady=4)

                self.last_saw_results = results
                self.last_saw_matrix = matrix
                self.last_saw_normalized = normalized
                self.last_saw_weights = current_weights
                self.last_saw_records = records

            except Exception as error:
                messagebox.showerror("Kesalahan SAW", str(error))

        def save_history():
            if not self.last_saw_results:
                messagebox.showwarning(
                    "Peringatan", "Lakukan perhitungan terlebih dahulu."
                )
                return

            save_calculation_db(
                self.current_user["id"], self.last_saw_results,
                "Disimpan manual dari halaman Perhitungan SAW",
            )
            messagebox.showinfo(
                "Berhasil",
                "Riwayat perhitungan berhasil disimpan. Buka menu Riwayat Perhitungan untuk melihat detail ranking."
            )

        def calculate_and_save():
            render_saw_results()
            if self.last_saw_results:
                save_history()

        def export_results():
            import csv
            from tkinter import filedialog

            if not self.last_saw_results:
                messagebox.showwarning(
                    "Peringatan", "Lakukan perhitungan terlebih dahulu."
                )
                return

            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV Files", "*.csv")],
                initialfile="hasil_saw.csv",
            )

            if not filename:
                return

            with open(filename, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(["Peringkat", "ID", "Nama", "Kategori", "Skor SAW"])

                for result in self.last_saw_results:
                    writer.writerow([
                        result["peringkat"],
                        result["id"],
                        result["nama"],
                        result.get("kategori", "-"),
                        result["skor"],
                    ])

            messagebox.showinfo("Berhasil", "Hasil SAW berhasil diekspor.")

        self.make_button(
            button_frame, "▶ HITUNG ULANG", render_saw_results, color=DARK
        ).pack(side="left", padx=(0, 8))
        self.make_button(
            button_frame, "💾 HITUNG & SIMPAN RIWAYAT", calculate_and_save
        ).pack(side="left", padx=(0, 8))
        self.make_button(
            button_frame, "⬇ EKSPOR HASIL", export_results, color="#2477B8"
        ).pack(side="left")

        tk.Label(
            self.content,
            text=(
                "Catatan: seluruh skor kriteria dipetakan ke skala 1–5 (skor tinggi = prioritas "
                "kebutuhan lebih tinggi), sehingga normalisasi memakai R = xij / max(xj). "
                "Hasil SAW adalah alat bantu verifikasi, bukan keputusan otomatis penerimaan bantuan."
            ),
            bg=BG,
            fg=GRAY,
            font=(FONT, 9),
            wraplength=900,
            justify="left",
        ).pack(anchor="w", padx=32, pady=(2, 12))

        render_saw_results()


    # =====================================================
    # RIWAYAT PERHITUNGAN SAW
    # =====================================================

    def show_history_page(self):
        user_id = self.current_user["id"]

        # Data lama yang belum pernah dihitung otomatis dibuatkan riwayat awal
        # satu kali, sehingga menu ini tidak kosong walau data sudah ada.
        if (
            read_setting(user_id, "history_bootstrapped") != "1"
            and not get_calculation_history(user_id)
            and get_all_applicants(user_id)
        ):
            record_saw_snapshot(
                user_id, "Riwayat awal otomatis dari data tersimpan",
                skip_if_same=False,
            )
            save_setting(user_id, "history_bootstrapped", "1")

        self.make_title(
            self.content,
            "Riwayat Perhitungan SAW",
            "Setiap data ditambah, diubah, atau dihapus, hasil ranking SAW dicatat otomatis di sini.",
        )

        histories = get_calculation_history(user_id)

        total_alternatives = 0
        for item in histories:
            try:
                total_alternatives += len(json.loads(item.get("result_json") or "[]"))
            except (TypeError, json.JSONDecodeError):
                pass

        summary = tk.Frame(self.content, bg=BG)
        summary.pack(fill="x", padx=22, pady=(0, 8))
        summary.grid_columnconfigure((0, 1, 2), weight=1, uniform="hist")

        self.make_card(
            summary, "TOTAL RIWAYAT", len(histories),
            "Jumlah perhitungan yang tersimpan", accent=TEAL
        ).grid(row=0, column=0, sticky="nsew", padx=6, pady=4)
        self.make_card(
            summary, "ALTERNATIF TEREKAM", total_alternatives,
            "Total baris ranking dari seluruh riwayat", accent=GREEN
        ).grid(row=0, column=1, sticky="nsew", padx=6, pady=4)
        self.make_card(
            summary, "PERHITUNGAN TERAKHIR",
            format_waktu(histories[0].get("created_at")) if histories else "-",
            "Waktu riwayat terbaru tersimpan", accent="#2477B8"
        ).grid(row=0, column=2, sticky="nsew", padx=6, pady=4)

        if not histories:
            empty = self.make_panel(self.content)
            empty.pack(fill="both", expand=True, padx=28, pady=(6, 18))
            tk.Label(
                empty, text="◷", bg=WHITE, fg=TEAL,
                font=(FONT, 42, "bold")
            ).pack(pady=(40, 8))
            tk.Label(
                empty, text="Belum Ada Riwayat Perhitungan",
                bg=WHITE, fg=DARK, font=(FONT, 16, "bold")
            ).pack(pady=(0, 6))
            tk.Label(
                empty,
                text=(
                    "Riwayat akan terisi otomatis setelah Anda menambahkan data calon penerima.\n"
                    "Anda juga bisa menekan Hitung & Simpan Riwayat di menu Perhitungan SAW."
                ),
                bg=WHITE, fg=GRAY, font=(FONT, 10),
                justify="center"
            ).pack(pady=(0, 18))
            self.make_button(
                empty, "+ INPUT DATA",
                lambda: self.navigate("Input Data")
            ).pack(pady=(0, 40))
            return

        # Baris tombol dipasang di bawah lebih dulu agar tidak pernah terpotong.
        action_row = tk.Frame(self.content, bg=BG)
        action_row.pack(side="bottom", fill="x", padx=28, pady=(0, 16))

        workspace = tk.Frame(self.content, bg=BG)
        workspace.pack(fill="both", expand=True, padx=28, pady=(4, 12))
        workspace.grid_columnconfigure(0, weight=6, uniform="hw")
        workspace.grid_columnconfigure(1, weight=5, uniform="hw")
        workspace.grid_rowconfigure(0, weight=1)

        left = self.make_panel(workspace)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        right = self.make_panel(workspace)
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        tk.Label(
            left, text="Daftar Riwayat",
            bg=WHITE, fg=DARK, font=(FONT, 12, "bold")
        ).pack(anchor="w", padx=14, pady=(12, 8))

        left_body = tk.Frame(left, bg=WHITE)
        left_body.pack(fill="both", expand=True, padx=10, pady=(0, 12))

        history_columns = ("id", "tanggal", "jumlah", "teratas", "skor", "note")
        table = ttk.Treeview(
            left_body, columns=history_columns, show="headings", height=10
        )
        specs = {
            "id": ("ID", 45),
            "tanggal": ("Waktu", 125),
            "jumlah": ("Jml", 45),
            "teratas": ("Peringkat #1", 120),
            "skor": ("Skor", 80),
            "note": ("Keterangan", 200),
        }
        for key, (label, width) in specs.items():
            table.heading(key, text=label)
            table.column(key, width=width, anchor="center")
        table.column("teratas", anchor="w")
        table.column("note", anchor="w")

        left_scroll = ttk.Scrollbar(left_body, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=left_scroll.set)
        left_scroll.pack(side="right", fill="y")
        table.pack(side="left", fill="both", expand=True)

        tk.Label(
            right, text="Detail Ranking",
            bg=WHITE, fg=DARK, font=(FONT, 12, "bold")
        ).pack(anchor="w", padx=14, pady=(12, 4))
        detail_hint = tk.Label(
            right, text="Pilih riwayat di sebelah kiri untuk melihat hasilnya.",
            bg=WHITE, fg=GRAY, font=(FONT, 9), wraplength=420, justify="left"
        )
        detail_hint.pack(anchor="w", padx=14, pady=(0, 8))

        right_body = tk.Frame(right, bg=WHITE)
        right_body.pack(fill="both", expand=True, padx=10, pady=(0, 12))

        detail_columns = ("rank", "nama", "kategori", "skor")
        detail = ttk.Treeview(
            right_body, columns=detail_columns, show="headings", height=10
        )
        detail_specs = {
            "rank": ("Peringkat", 70),
            "nama": ("Nama Calon", 150),
            "kategori": ("Kategori", 120),
            "skor": ("Nilai Preferensi", 105),
        }
        for key, (label, width) in detail_specs.items():
            detail.heading(key, text=label)
            detail.column(key, width=width, anchor="center")
        detail.column("nama", anchor="w")

        right_scroll = ttk.Scrollbar(right_body, orient="vertical", command=detail.yview)
        detail.configure(yscrollcommand=right_scroll.set)
        right_scroll.pack(side="right", fill="y")
        detail.pack(side="left", fill="both", expand=True)

        history_by_id = {}
        for item in histories:
            try:
                results = json.loads(item.get("result_json") or "[]")
                if not isinstance(results, list):
                    results = []
            except (TypeError, json.JSONDecodeError):
                results = []
            first = results[0] if results else {}
            history_by_id[item["id"]] = (item, results)
            try:
                top_score = f"{float(first.get('skor', 0)):.4f}" if first else "-"
            except (TypeError, ValueError):
                top_score = "-"
            table.insert(
                "", "end", iid=str(item["id"]),
                values=(
                    item["id"],
                    format_waktu(item.get("created_at")),
                    len(results),
                    first.get("nama", "-"),
                    top_score,
                    item.get("note") or "-",
                ),
            )
        self.zebra(table)

        def show_selected(_event=None):
            selected = table.selection()
            if not selected:
                return
            item, results = history_by_id[int(selected[0])]
            for row in detail.get_children():
                detail.delete(row)
            detail_hint.configure(
                text=(
                    f"Riwayat #{item['id']} • {format_waktu(item.get('created_at'))} "
                    f"• {len(results)} alternatif"
                    + (f"\nKeterangan: {item['note']}" if item.get("note") else "")
                )
            )
            for idx, result in enumerate(results, start=1):
                try:
                    skor_text = f"{float(result.get('skor', 0)):.6f}"
                except (TypeError, ValueError):
                    skor_text = "-"
                detail.insert(
                    "", "end",
                    values=(
                        result.get("peringkat", idx),
                        result.get("nama", "-"),
                        result.get("kategori", "Belum dicatat"),
                        skor_text,
                    ),
                )
            self.zebra(detail, kat_index=2)
            if not results:
                detail_hint.configure(
                    text="Riwayat ini tersimpan tanpa data ranking yang dapat dibaca."
                )

        table.bind("<<TreeviewSelect>>", show_selected)
        first_item = table.get_children()
        if first_item:
            table.selection_set(first_item[0])
            table.focus(first_item[0])
            show_selected()

        def export_selected():
            selected = table.selection()
            if not selected:
                messagebox.showwarning("Pilih riwayat", "Pilih satu riwayat terlebih dahulu.")
                return
            import csv
            from tkinter import filedialog
            _, results = history_by_id[int(selected[0])]
            if not results:
                messagebox.showinfo("Ekspor", "Riwayat ini tidak memiliki detail ranking.")
                return
            filename = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV", "*.csv")],
                initialfile="detail_riwayat_saw.csv",
            )
            if not filename:
                return
            with open(filename, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                writer.writerow(["Peringkat", "ID", "Nama", "Kategori", "Nilai Preferensi"])
                for idx, result in enumerate(results, start=1):
                    writer.writerow([
                        result.get("peringkat", idx), result.get("id"),
                        result.get("nama"), result.get("kategori", "-"),
                        result.get("skor", 0),
                    ])
            messagebox.showinfo("Ekspor berhasil", "Detail riwayat berhasil diekspor.")

        def delete_selected():
            selected = table.selection()
            if not selected:
                messagebox.showwarning("Pilih riwayat", "Pilih satu riwayat terlebih dahulu.")
                return
            if not messagebox.askyesno(
                "Konfirmasi", f"Hapus riwayat #{selected[0]}? Tindakan ini tidak dapat dibatalkan."
            ):
                return
            delete_calculation_db(user_id, int(selected[0]))
            self.render_page("Riwayat Perhitungan")

        def refresh_snapshot():
            saved = record_saw_snapshot(
                user_id, "Dihitung ulang manual dari halaman Riwayat",
                skip_if_same=False,
            )
            if saved:
                self.render_page("Riwayat Perhitungan")
            else:
                messagebox.showwarning(
                    "Gagal", "Tidak ada data yang dapat dihitung atau bobot tidak valid."
                )

        self.make_button(
            action_row, "EKSPOR RIWAYAT TERPILIH", export_selected, color="#2477B8"
        ).pack(side="left", padx=(0, 8))
        self.make_button(
            action_row, "↻ CATAT HASIL TERBARU", refresh_snapshot
        ).pack(side="left", padx=(0, 8))
        self.make_button(
            action_row, "HAPUS RIWAYAT", delete_selected, color=RED
        ).pack(side="right")

    # =====================================================
    # PROFIL PENGGUNA (DIPERBANYAK FITURNYA)
    # =====================================================

    def show_profile_page(self):
        self.make_title(
            self.content,
            "Profil Pengguna",
            "Kelola identitas operator, keamanan akun, statistik aktivitas, dan sesi.",
        )

        notebook = ttk.Notebook(self.content)
        notebook.pack(fill="both", expand=True, padx=30, pady=(0, 15))

        profile_tab = tk.Frame(notebook, bg=WHITE)
        security_tab = tk.Frame(notebook, bg=WHITE)
        stats_tab = tk.Frame(notebook, bg=WHITE)
        about_tab = tk.Frame(notebook, bg=WHITE)

        notebook.add(profile_tab, text="Informasi Profil")
        notebook.add(security_tab, text="Keamanan Akun")
        notebook.add(stats_tab, text="Statistik & Aktivitas")
        notebook.add(about_tab, text="Tentang & Sesi")

        user = self.current_user

        # --- TAB 1: INFORMASI PROFIL ---
        prof_canvas = tk.Canvas(profile_tab, bg=WHITE, highlightthickness=0)
        prof_canvas.wheel_target = prof_canvas
        prof_scroll = ttk.Scrollbar(profile_tab, orient="vertical", command=prof_canvas.yview)
        prof_inner = tk.Frame(prof_canvas, bg=WHITE)
        p_win = prof_canvas.create_window((0, 0), window=prof_inner, anchor="nw")
        prof_inner.bind("<Configure>", lambda e: prof_canvas.configure(scrollregion=prof_canvas.bbox("all")))
        prof_canvas.bind("<Configure>", lambda e: prof_canvas.itemconfigure(p_win, width=e.width))
        prof_canvas.configure(yscrollcommand=prof_scroll.set)
        prof_canvas.pack(side="left", fill="both", expand=True)
        prof_scroll.pack(side="right", fill="y")

        name_var = tk.StringVar(value=user.get("full_name") or "")
        email_var = tk.StringVar(value=user.get("email") or "")
        role_var = tk.StringVar(value=user.get("role_title") or "Petugas Verifikasi")
        phone_var = tk.StringVar(value=user.get("phone") or "")
        wilayah_var = tk.StringVar(value=user.get("wilayah") or "")

        self.make_entry(prof_inner, "Nama lengkap *", name_var, padx=25)
        self.make_entry(prof_inner, "Email", email_var, padx=25)
        self.make_entry(prof_inner, "Jabatan / Peran", role_var, padx=25)
        self.make_entry(prof_inner, "Nomor telepon / WhatsApp", phone_var, padx=25)
        self.make_entry(prof_inner, "Wilayah / Unit kerja", wilayah_var, padx=25)

        def save_profile():
            if not name_var.get().strip():
                messagebox.showwarning("Peringatan", "Nama lengkap wajib diisi.")
                return

            conn = connect_db()
            conn.execute("""
                UPDATE users
                SET full_name = ?, email = ?, role_title = ?, phone = ?, wilayah = ?
                WHERE id = ?
            """, (
                name_var.get().strip(),
                email_var.get().strip(),
                role_var.get().strip(),
                phone_var.get().strip(),
                wilayah_var.get().strip(),
                user["id"],
            ))
            conn.commit()
            conn.close()

            self.current_user["full_name"] = name_var.get().strip()
            self.current_user["email"] = email_var.get().strip()
            self.current_user["role_title"] = role_var.get().strip()
            self.current_user["phone"] = phone_var.get().strip()
            self.current_user["wilayah"] = wilayah_var.get().strip()

            messagebox.showinfo("Berhasil", "Profil berhasil diperbarui.")
            self.navigate_initial("Profil Pengguna")

        self.make_button(prof_inner, "💾 SIMPAN PROFIL", save_profile).pack(
            anchor="w", padx=25, pady=20
        )

        # --- TAB 2: KEAMANAN AKUN ---
        old_var = tk.StringVar()
        new_var = tk.StringVar()
        confirm_var = tk.StringVar()

        self.make_entry(security_tab, "Password saat ini", old_var, show="*", padx=25)
        self.make_entry(security_tab, "Password baru (minimal 8 karakter)", new_var, show="*", padx=25)
        self.make_entry(security_tab, "Konfirmasi password baru", confirm_var, show="*", padx=25)

        strength_var = tk.StringVar(value="Kekuatan password: -")
        strength_lbl = tk.Label(
            security_tab,
            textvariable=strength_var,
            bg=WHITE,
            fg=GRAY,
            font=(FONT, 9, "bold"),
        )
        strength_lbl.pack(anchor="w", padx=25, pady=(8, 0))

        def check_strength(*args):
            pw = new_var.get()
            if not pw:
                strength_var.set("Kekuatan password: -")
                strength_lbl.configure(fg=GRAY)
                return
            score = sum([
                len(pw) >= 8,
                any(c.isupper() for c in pw),
                any(c.isdigit() for c in pw),
                any(not c.isalnum() for c in pw),
            ])
            if score >= 3:
                strength_var.set("Kekuatan password: Kuat")
                strength_lbl.configure(fg=GREEN)
            elif score == 2:
                strength_var.set("Kekuatan password: Sedang")
                strength_lbl.configure(fg=AMBER)
            else:
                strength_var.set("Kekuatan password: Lemah (gunakan huruf besar, angka, atau simbol)")
                strength_lbl.configure(fg=RED)

        new_var.trace_add("write", check_strength)

        def update_password():
            if len(new_var.get()) < 8:
                messagebox.showwarning("Peringatan", "Password minimal 8 karakter.")
                return

            if new_var.get() != confirm_var.get():
                messagebox.showerror("Peringatan", "Konfirmasi password tidak sama.")
                return

            if new_var.get() == old_var.get():
                messagebox.showwarning("Peringatan", "Password baru harus berbeda.")
                return

            success = change_password(user["id"], old_var.get(), new_var.get())

            if success:
                messagebox.showinfo("Berhasil", "Password berhasil diperbarui.")
                old_var.set("")
                new_var.set("")
                confirm_var.set("")
            else:
                messagebox.showerror("Gagal", "Password saat ini salah.")

        self.make_button(security_tab, "🔒 PERBARUI PASSWORD", update_password).pack(
            anchor="w", padx=25, pady=18
        )

        # --- TAB 3: STATISTIK & AKTIVITAS ---
        records = get_all_applicants(user["id"])
        histories = get_calculation_history(user["id"])
        kat_counts = {"Prioritas Utama": 0, "Prioritas Sedang": 0, "Prioritas Rendah": 0}
        for r in records:
            k = resolve_category_label(r)
            kat_counts[k] = kat_counts.get(k, 0) + 1

        stat_cards = tk.Frame(stats_tab, bg=WHITE)
        stat_cards.pack(fill="x", padx=20, pady=20)
        stat_cards.grid_columnconfigure((0, 1, 2), weight=1)

        self.make_card(stat_cards, "DATA DIINPUT", len(records), "Total calon penerima", TEAL).grid(
            row=0, column=0, sticky="nsew", padx=8
        )
        self.make_card(stat_cards, "RIWAYAT SAW", len(histories), "Perhitungan tersimpan", LIGHT).grid(
            row=0, column=1, sticky="nsew", padx=8
        )
        self.make_card(stat_cards, "PRIORITAS UTAMA", kat_counts["Prioritas Utama"], "Perlu perhatian utama", RED).grid(
            row=0, column=2, sticky="nsew", padx=8
        )

        tk.Label(
            stats_tab,
            text=(
                f"Ringkasan Kategori:  Prioritas Utama ({kat_counts['Prioritas Utama']})  •  "
                f"Prioritas Sedang ({kat_counts['Prioritas Sedang']})  •  "
                f"Prioritas Rendah ({kat_counts['Prioritas Rendah']})"
            ),
            bg=WHITE,
            fg=TEXT,
            font=(FONT, 10, "bold"),
        ).pack(anchor="w", padx=28, pady=(4, 16))

        quick_btns = tk.Frame(stats_tab, bg=WHITE)
        quick_btns.pack(anchor="w", padx=25, pady=8)
        self.make_button(quick_btns, "+ INPUT DATA", lambda: self.navigate("Input Data")).pack(
            side="left", padx=(0, 10)
        )
        self.make_button(quick_btns, "LIHAT DATA TERSIMPAN", lambda: self.navigate("Data Tersimpan"), color=DARK).pack(
            side="left", padx=(0, 10)
        )
        self.make_button(quick_btns, "BUKA PERHITUNGAN SAW", lambda: self.navigate("Perhitungan SAW"), color=LIGHT).pack(
            side="left"
        )

        # --- TAB 4: TENTANG & SESI ---
        info = [
            ("Nama aplikasi", APP_NAME),
            ("Username", user.get("username") or "-"),
            ("Nama lengkap", user.get("full_name") or "-"),
            ("Email", user.get("email") or "-"),
            ("Jabatan / Peran", user.get("role_title") or "Petugas Verifikasi"),
            ("Nomor telepon", user.get("phone") or "-"),
            ("Wilayah / Unit kerja", user.get("wilayah") or "-"),
            ("ID pengguna", user.get("id")),
            ("Login terakhir", user.get("last_login") or "-"),
            ("Tanggal pembuatan", user.get("created_at") or "-"),
            ("Metode SPK", "Simple Additive Weighting (SAW)"),
        ]

        for label, value in info:
            tk.Label(
                about_tab,
                text=f"{label}:  {value}",
                bg=WHITE,
                fg=TEXT,
                font=(FONT, 10),
                anchor="w",
            ).pack(fill="x", padx=25, pady=5)

        self.make_button(about_tab, "↪ KELUAR DARI SESI", self.logout, color="#8D3333").pack(
            anchor="w", padx=25, pady=16
        )

    # =====================================================
    # PENGATURAN BOBOT
    # =====================================================

    def show_settings_page(self):
        self.make_title(
            self.content,
            "Pengaturan Sistem",
            "Atur bobot kriteria untuk perhitungan SAW.",
        )

        current = load_weights(self.current_user["id"])

        form = tk.Frame(self.content, bg=WHITE)
        form.pack(fill="both", expand=True, padx=30, pady=10)

        tk.Label(
            form,
            text="BOBOT KRITERIA",
            bg=WHITE,
            fg=TEAL,
            font=(FONT, 14, "bold"),
        ).pack(anchor="w", padx=20, pady=20)

        variables = {}

        grid = tk.Frame(form, bg=WHITE)
        grid.pack(fill="x", padx=20)

        for index, (key, label) in enumerate(CRITERIA_LABELS.items()):
            row = index // 2
            col = (index % 2) * 2

            tk.Label(
                grid,
                text=label,
                bg=WHITE,
                fg=TEXT,
                font=(FONT, 10, "bold"),
            ).grid(row=row, column=col, sticky="w", padx=10, pady=13)

            var = tk.StringVar(value=str(current[key]))

            entry = tk.Entry(
                grid,
                textvariable=var,
                width=12,
                font=(FONT, 10),
                relief="solid",
                bd=1,
            )

            entry.grid(row=row, column=col + 1, sticky="w", padx=10, pady=13, ipady=5)

            variables[key] = var

        total_label = tk.Label(
            form,
            text="Total bobot: 1.00",
            bg=WHITE,
            fg=TEAL,
            font=(FONT, 12, "bold"),
        )

        total_label.pack(anchor="w", padx=30, pady=20)

        def calculate_total():
            try:
                total = sum(float(var.get()) for var in variables.values())
                total_label.config(text=f"Total bobot: {total:.2f}")
            except ValueError:
                total_label.config(text="Total bobot: input tidak valid")

        for var in variables.values():
            var.trace_add("write", lambda *args: calculate_total())

        calculate_total()

        def save():
            try:
                weights = {key: float(var.get()) for key, var in variables.items()}

                if any(value < 0 for value in weights.values()):
                    raise ValueError("Bobot tidak boleh negatif.")

                if sum(weights.values()) <= 0:
                    raise ValueError("Total bobot harus lebih besar dari nol.")

                save_setting(
                    self.current_user["id"], "saw_weights", json.dumps(weights)
                )

                record_saw_snapshot(
                    self.current_user["id"], "Bobot kriteria diperbarui"
                )
                messagebox.showinfo(
                    "Berhasil",
                    "Bobot kriteria berhasil disimpan.\nRiwayat perhitungan dicatat ulang dengan bobot baru.",
                )

            except ValueError as error:
                message = str(error)

                if "could not convert" in message:
                    message = "Bobot harus berupa angka (contoh: 0.10)."

                messagebox.showerror("Kesalahan", message)

        self.make_button(form, "SIMPAN BOBOT", save).pack(
            anchor="w", padx=30, pady=10
        )

        tk.Label(
            form,
            text=(
                "Bobot awal merupakan contoh untuk simulasi akademik. "
                "Sesuaikan dengan pedoman bantuan yang berlaku."
            ),
            bg=WHITE,
            fg=GRAY,
            font=(FONT, 9),
            wraplength=700,
            justify="left",
        ).pack(anchor="w", padx=30, pady=10)

    # =====================================================
    # LOGOUT
    # =====================================================

    def logout(self):
        confirm = messagebox.askyesno(
            "Konfirmasi Logout",
            "Apakah kamu yakin ingin keluar dari aplikasi?",
        )

        if confirm:
            self.current_user = None
            self.current_page = None
            self.show_login()


# =========================================================
# 9. JALANKAN APLIKASI
# =========================================================

if __name__ == "__main__":
    init_database()

    root = tk.Tk()
    app = SPKBansosApp(root)
    root.mainloop()