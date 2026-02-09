import customtkinter as ctk
import tkinter as tk
import sqlite3
import hashlib
import os
import time
import random
from datetime import datetime

# ─── Configuration ───────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

APP_NAME = "TypeRacer Pro"
WINDOW_SIZE = "1200x800"
DB_FILE = "typeracer.db"

# Color palette
COLORS = {
    "bg_dark": "#0f0f1a",
    "bg_card": "#1a1a2e",
    "bg_input": "#16213e",
    "accent": "#e94560",
    "accent_hover": "#ff6b6b",
    "gold": "#f7c873",
    "green": "#00e676",
    "red": "#ff1744",
    "text": "#e0e0e0",
    "text_dim": "#7f8c8d",
    "white": "#ffffff",
    "correct": "#00e676",
    "incorrect": "#ff1744",
    "cursor_color": "#e94560",
    "error_bg": "#3d0000",
}

# Longer text passages for typing test
PASSAGES = [
    "The quick brown fox jumps over the lazy dog near the riverbank while the sun slowly sets behind the mountains painting the sky in brilliant shades of orange and gold.",
    "Programming is the art of telling another human what one wants the computer to do. Great software is built not just with code but with careful thought and precise communication between minds.",
    "In the heart of every great city lies a story waiting to be told. Streets filled with memories of those who walked before us carry whispers of ambition and dreams that shaped the world we know today.",
    "The ocean stretches endlessly before us a vast expanse of blue and green that holds mysteries we have yet to discover. Beneath the waves creatures of extraordinary beauty glide through the silent depths.",
    "Technology continues to reshape how we live work and connect with one another. From artificial intelligence to quantum computing the tools we create today will define the possibilities of tomorrow.",
    "Reading is a gateway to infinite worlds and perspectives. Each book opens a door to knowledge and imagination allowing us to travel through time and space without ever leaving our chair.",
    "Music has the power to move us in ways that words alone cannot. A single melody can evoke memories of joy and sorrow transport us to distant places and connect us to something greater than ourselves.",
    "The art of cooking is about more than just following recipes. It is about understanding flavors experimenting with ingredients and creating something that brings people together around a shared table.",
    "Space exploration represents humanity's greatest adventure. Every rocket launch carries with it the dreams of generations of scientists engineers and visionaries who looked up at the stars and dared to imagine.",
    "Learning a new language opens doors to understanding different cultures and ways of thinking. Each word learned is a step toward bridging the gaps that divide us and building connections across borders.",
    "The forest was silent except for the occasional rustling of leaves as a gentle breeze swept through the towering trees. Sunlight filtered through the canopy creating patterns of light and shadow on the mossy ground below.",
    "Discipline is the bridge between goals and accomplishment. Without consistent effort and dedication even the most brilliant ideas remain unrealized. Success is not given it is earned through persistence and hard work every single day.",
    "The stars above us have guided travelers for thousands of years serving as maps calendars and sources of wonder. Even in the modern age when we have satellites and GPS there is something deeply moving about looking up at the night sky.",
    "Creativity is intelligence having fun. The greatest innovations in history came not from following the rules but from those brave enough to question them and imagine a world that could be different and better than the one they knew.",
    "Every great journey begins with a single step. Whether you are climbing a mountain learning a skill or building a business the path to success is paved with small consistent actions taken day after day with unwavering determination.",
]


# ═════════════════════════════════════════════════════════════════════════════
#  DATABASE
# ═════════════════════════════════════════════════════════════════════════════

def _db_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), DB_FILE)


def get_db():
    conn = sqlite3.connect(_db_path())
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_database():
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            wpm INTEGER NOT NULL,
            accuracy REAL NOT NULL,
            errors INTEGER NOT NULL,
            time_taken REAL NOT NULL,
            char_count INTEGER NOT NULL,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)
    conn.commit()
    conn.close()


def hash_password(password):
    salt = "typeracer_pro_salt_v1"
    return hashlib.sha256((password + salt).encode()).hexdigest()


def register_user(username, password):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, hash_password(password)),
        )
        conn.commit()
        return True, "Account created successfully!"
    except sqlite3.IntegrityError:
        return False, "Username already exists."
    finally:
        conn.close()


def login_user(username, password):
    conn = get_db()
    cur = conn.execute(
        "SELECT id, username FROM users WHERE username = ? AND password_hash = ?",
        (username, hash_password(password)),
    )
    row = cur.fetchone()
    conn.close()
    if row:
        return True, {"id": row[0], "username": row[1]}
    return False, "Invalid username or password."


def save_score(user_id, wpm, accuracy, errors, time_taken, char_count):
    conn = get_db()
    conn.execute(
        "INSERT INTO scores (user_id, wpm, accuracy, errors, time_taken, char_count) VALUES (?,?,?,?,?,?)",
        (user_id, wpm, accuracy, errors, time_taken, char_count),
    )
    conn.commit()
    conn.close()


def get_scores(user_id, limit=50):
    conn = get_db()
    cur = conn.execute(
        "SELECT wpm, accuracy, errors, time_taken, char_count, date "
        "FROM scores WHERE user_id = ? ORDER BY date DESC LIMIT ?",
        (user_id, limit),
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def get_user_stats(user_id):
    conn = get_db()
    cur = conn.execute(
        "SELECT COUNT(*), COALESCE(AVG(wpm),0), COALESCE(MAX(wpm),0), "
        "COALESCE(AVG(accuracy),0) FROM scores WHERE user_id = ?",
        (user_id,),
    )
    s = cur.fetchone()
    conn.close()
    return {
        "total_tests": s[0],
        "avg_wpm": round(s[1], 1),
        "best_wpm": s[2],
        "avg_accuracy": round(s[3], 1),
    }


# ═════════════════════════════════════════════════════════════════════════════
#  HELPER  –  rounded‑rectangle on tk.Canvas
# ═════════════════════════════════════════════════════════════════════════════

def draw_rounded_rect(canvas, x1, y1, x2, y2, radius=10, **kwargs):
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1, x2, y1 + radius,
        x2, y2 - radius,
        x2, y2, x2 - radius, y2,
        x1 + radius, y2,
        x1, y2, x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


# ═════════════════════════════════════════════════════════════════════════════
#  APPLICATION
# ═════════════════════════════════════════════════════════════════════════════

class TypeRacerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry(WINDOW_SIZE)
        self.minsize(1100, 750)
        self.configure(fg_color=COLORS["bg_dark"])

        self.current_user = None
        self.current_frame = None

        # Typing‑test state (initialised once, reused)
        self._test_vars_init()

        init_database()
        self.show_login()

    # ── helpers ───────────────────────────────────────────────────────────

    def _test_vars_init(self):
        self.test_sentence = ""
        self.typed_text = ""
        self.test_start_time = None
        self.test_finished = False
        self.timer_running = False
        self.elapsed_time = 0
        self.cursor_visible_test = True

    def _clear(self):
        if self.current_frame:
            self.current_frame.destroy()

    # =====================================================================
    #  LOGIN PAGE
    # =====================================================================
    def show_login(self):
        self._clear()
        self.current_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"])
        self.current_frame.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            self.current_frame, fg_color=COLORS["bg_card"],
            corner_radius=20, width=460, height=560,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)

        # branding
        ctk.CTkLabel(card, text="\u2328", font=("Segoe UI Symbol", 52)).pack(pady=(40, 4))
        ctk.CTkLabel(
            card, text=APP_NAME, font=("Segoe UI", 34, "bold"),
            text_color=COLORS["accent"],
        ).pack(pady=(0, 2))
        ctk.CTkLabel(
            card, text="Test your typing speed",
            font=("Segoe UI", 14), text_color=COLORS["text_dim"],
        ).pack(pady=(0, 28))

        # fields
        ctk.CTkLabel(
            card, text="Username", font=("Segoe UI", 13),
            text_color=COLORS["text_dim"], anchor="w",
        ).pack(padx=55, anchor="w")
        user_e = ctk.CTkEntry(
            card, width=350, height=46, corner_radius=10,
            fg_color=COLORS["bg_input"], border_color=COLORS["accent"],
            font=("Segoe UI", 14), placeholder_text="Enter username",
        )
        user_e.pack(padx=55, pady=(4, 14))

        ctk.CTkLabel(
            card, text="Password", font=("Segoe UI", 13),
            text_color=COLORS["text_dim"], anchor="w",
        ).pack(padx=55, anchor="w")
        pass_e = ctk.CTkEntry(
            card, width=350, height=46, corner_radius=10,
            fg_color=COLORS["bg_input"], border_color=COLORS["accent"],
            font=("Segoe UI", 14), show="\u25cf", placeholder_text="Enter password",
        )
        pass_e.pack(padx=55, pady=(4, 8))

        err = ctk.CTkLabel(card, text="", font=("Segoe UI", 12), text_color=COLORS["red"])
        err.pack(pady=(0, 4))

        def do_login(_event=None):
            u, p = user_e.get().strip(), pass_e.get().strip()
            if not u or not p:
                err.configure(text="Please fill in all fields.")
                return
            ok, result = login_user(u, p)
            if ok:
                self.current_user = result
                self.show_dashboard()
            else:
                err.configure(text=result)

        ctk.CTkButton(
            card, text="Sign In", width=350, height=46, corner_radius=10,
            font=("Segoe UI", 15, "bold"),
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            command=do_login,
        ).pack(padx=55, pady=(4, 18))

        pass_e.bind("<Return>", do_login)
        user_e.bind("<Return>", lambda _: pass_e.focus())

        link = ctk.CTkFrame(card, fg_color="transparent")
        link.pack()
        ctk.CTkLabel(
            link, text="Don't have an account?",
            font=("Segoe UI", 12), text_color=COLORS["text_dim"],
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            link, text="Create one", font=("Segoe UI", 12, "bold"),
            text_color=COLORS["accent"], fg_color="transparent",
            hover_color=COLORS["bg_input"], width=85,
            command=self.show_register,
        ).pack(side="left")

        user_e.focus()

    # =====================================================================
    #  REGISTER PAGE
    # =====================================================================
    def show_register(self):
        self._clear()
        self.current_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"])
        self.current_frame.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            self.current_frame, fg_color=COLORS["bg_card"],
            corner_radius=20, width=460, height=620,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)

        ctk.CTkLabel(
            card, text="Create Account", font=("Segoe UI", 30, "bold"),
            text_color=COLORS["accent"],
        ).pack(pady=(40, 4))
        ctk.CTkLabel(
            card, text="Join and track your progress",
            font=("Segoe UI", 14), text_color=COLORS["text_dim"],
        ).pack(pady=(0, 28))

        fields = []
        for label_text, placeholder, show_char in [
            ("Username", "Choose a username", ""),
            ("Password", "Create a password", "\u25cf"),
            ("Confirm Password", "Confirm your password", "\u25cf"),
        ]:
            ctk.CTkLabel(
                card, text=label_text, font=("Segoe UI", 13),
                text_color=COLORS["text_dim"], anchor="w",
            ).pack(padx=55, anchor="w")
            entry_kwargs = dict(
                master=card, width=350, height=46, corner_radius=10,
                fg_color=COLORS["bg_input"], border_color=COLORS["accent"],
                font=("Segoe UI", 14), placeholder_text=placeholder,
            )
            if show_char:
                entry_kwargs["show"] = show_char
            e = ctk.CTkEntry(**entry_kwargs)
            e.pack(padx=55, pady=(4, 14))
            fields.append(e)

        user_e, pass_e, conf_e = fields

        err = ctk.CTkLabel(card, text="", font=("Segoe UI", 12), text_color=COLORS["red"])
        err.pack(pady=(0, 2))
        ok_lbl = ctk.CTkLabel(card, text="", font=("Segoe UI", 12), text_color=COLORS["green"])
        ok_lbl.pack(pady=(0, 2))

        def do_register(_event=None):
            u = user_e.get().strip()
            p = pass_e.get().strip()
            c = conf_e.get().strip()
            err.configure(text="")
            ok_lbl.configure(text="")
            if not u or not p or not c:
                err.configure(text="Please fill in all fields.")
                return
            if len(u) < 3:
                err.configure(text="Username must be at least 3 characters.")
                return
            if len(p) < 4:
                err.configure(text="Password must be at least 4 characters.")
                return
            if p != c:
                err.configure(text="Passwords do not match.")
                return
            success, msg = register_user(u, p)
            if success:
                ok_lbl.configure(text=msg + " Redirecting\u2026")
                self.after(1200, self.show_login)
            else:
                err.configure(text=msg)

        ctk.CTkButton(
            card, text="Create Account", width=350, height=46, corner_radius=10,
            font=("Segoe UI", 15, "bold"),
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            command=do_register,
        ).pack(padx=55, pady=(4, 18))

        conf_e.bind("<Return>", do_register)

        link = ctk.CTkFrame(card, fg_color="transparent")
        link.pack()
        ctk.CTkLabel(
            link, text="Already have an account?",
            font=("Segoe UI", 12), text_color=COLORS["text_dim"],
        ).pack(side="left", padx=(0, 4))
        ctk.CTkButton(
            link, text="Sign in", font=("Segoe UI", 12, "bold"),
            text_color=COLORS["accent"], fg_color="transparent",
            hover_color=COLORS["bg_input"], width=60,
            command=self.show_login,
        ).pack(side="left")

        user_e.focus()

    # =====================================================================
    #  DASHBOARD
    # =====================================================================
    def show_dashboard(self):
        self._clear()
        self.current_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"])
        self.current_frame.pack(fill="both", expand=True)

        stats = get_user_stats(self.current_user["id"])

        # top bar
        top = ctk.CTkFrame(self.current_frame, fg_color=COLORS["bg_card"], height=65, corner_radius=0)
        top.pack(fill="x")
        top.pack_propagate(False)
        ctk.CTkLabel(
            top, text=f"\u2328  {APP_NAME}", font=("Segoe UI", 20, "bold"),
            text_color=COLORS["accent"],
        ).pack(side="left", padx=30)
        uf = ctk.CTkFrame(top, fg_color="transparent")
        uf.pack(side="right", padx=30)
        ctk.CTkLabel(
            uf, text=f"\U0001F464  {self.current_user['username']}",
            font=("Segoe UI", 14), text_color=COLORS["text"],
        ).pack(side="left", padx=(0, 14))
        ctk.CTkButton(
            uf, text="Logout", width=80, height=34, corner_radius=8,
            font=("Segoe UI", 12), fg_color="transparent",
            border_width=1, border_color=COLORS["accent"],
            text_color=COLORS["accent"], hover_color=COLORS["bg_input"],
            command=self._logout,
        ).pack(side="left")

        # body
        body = ctk.CTkFrame(self.current_frame, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=60, pady=40)

        ctk.CTkLabel(
            body, text=f"Welcome back, {self.current_user['username']}!",
            font=("Segoe UI", 30, "bold"), text_color=COLORS["white"],
        ).pack(anchor="w", pady=(0, 30))

        # stat cards
        cards = ctk.CTkFrame(body, fg_color="transparent")
        cards.pack(fill="x", pady=(0, 40))

        stat_items = [
            ("Tests Taken", str(stats["total_tests"]), "\U0001F4DD"),
            ("Average WPM", str(stats["avg_wpm"]), "\u26A1"),
            ("Best WPM", str(stats["best_wpm"]), "\U0001F3C6"),
            ("Avg Accuracy", f"{stats['avg_accuracy']}%", "\U0001F3AF"),
        ]
        for i, (label, value, icon) in enumerate(stat_items):
            c = ctk.CTkFrame(cards, fg_color=COLORS["bg_card"], corner_radius=16, height=130)
            c.pack(side="left", expand=True, fill="x", padx=(0 if i == 0 else 12, 0))
            c.pack_propagate(False)
            ctk.CTkLabel(c, text=icon, font=("Segoe UI Emoji", 26)).pack(anchor="w", padx=22, pady=(18, 0))
            ctk.CTkLabel(
                c, text=value, font=("Segoe UI", 30, "bold"), text_color=COLORS["white"],
            ).pack(anchor="w", padx=22)
            ctk.CTkLabel(
                c, text=label, font=("Segoe UI", 12), text_color=COLORS["text_dim"],
            ).pack(anchor="w", padx=22)

        # action buttons
        bf = ctk.CTkFrame(body, fg_color="transparent")
        bf.pack(fill="x", pady=(10, 0))
        ctk.CTkButton(
            bf, text="\u25B6  Start Typing Test", width=300, height=60, corner_radius=14,
            font=("Segoe UI", 18, "bold"),
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            command=self.show_typing_test,
        ).pack(side="left", padx=(0, 20))
        ctk.CTkButton(
            bf, text="\U0001F4CA  View History", width=250, height=60, corner_radius=14,
            font=("Segoe UI", 18, "bold"),
            fg_color=COLORS["bg_card"], hover_color=COLORS["bg_input"],
            border_width=2, border_color=COLORS["accent"], text_color=COLORS["accent"],
            command=self.show_history,
        ).pack(side="left")

    # =====================================================================
    #  TYPING TEST
    # =====================================================================
    def show_typing_test(self):
        self._clear()
        self._test_vars_init()
        self.test_sentence = random.choice(PASSAGES)
        self.current_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"])
        self.current_frame.pack(fill="both", expand=True)

        # top bar
        top = ctk.CTkFrame(self.current_frame, fg_color=COLORS["bg_card"], height=58, corner_radius=0)
        top.pack(fill="x")
        top.pack_propagate(False)
        ctk.CTkButton(
            top, text="\u2190  Back", width=100, height=34, corner_radius=8,
            font=("Segoe UI", 13), fg_color="transparent",
            text_color=COLORS["text"], hover_color=COLORS["bg_input"],
            command=self.show_dashboard,
        ).pack(side="left", padx=20)
        ctk.CTkLabel(
            top, text="Typing Test", font=("Segoe UI", 18, "bold"), text_color=COLORS["white"],
        ).place(relx=0.5, rely=0.5, anchor="center")

        # live stats
        live = ctk.CTkFrame(self.current_frame, fg_color="transparent")
        live.pack(fill="x", padx=80, pady=(30, 8))

        self.lbl_wpm = ctk.CTkLabel(live, text="WPM: 0", font=("Consolas", 24, "bold"), text_color=COLORS["gold"])
        self.lbl_wpm.pack(side="left", padx=(0, 40))
        self.lbl_acc = ctk.CTkLabel(live, text="Accuracy: 100%", font=("Consolas", 24, "bold"), text_color=COLORS["green"])
        self.lbl_acc.pack(side="left", padx=(0, 40))
        self.lbl_time = ctk.CTkLabel(live, text="Time: 0.0s", font=("Consolas", 24, "bold"), text_color=COLORS["text_dim"])
        self.lbl_time.pack(side="left")

        # progress
        self.prog = ctk.CTkProgressBar(
            self.current_frame, width=1040, height=8, corner_radius=4,
            fg_color=COLORS["bg_card"], progress_color=COLORS["accent"],
        )
        self.prog.pack(padx=80, pady=(10, 18))
        self.prog.set(0)

        # canvas for rich text
        self.tcanvas = tk.Canvas(
            self.current_frame, width=1040, height=200,
            bg=COLORS["bg_card"], bd=0, highlightthickness=0,
        )
        self.tcanvas.pack(padx=80, pady=(0, 6))

        # round the canvas corners visually
        self.tcanvas.configure(relief="flat")

        # hidden entry
        self.tinput = tk.Entry(self.current_frame, font=("Consolas", 1), width=1, bg=COLORS["bg_dark"], fg=COLORS["bg_dark"], insertbackground=COLORS["bg_dark"], relief="flat", bd=0)
        self.tinput.place(x=-200, y=-200)
        self.tinput.focus_set()
        self.tinput.bind("<Key>", self._on_test_key)

        # click to focus
        self.current_frame.bind("<Button-1>", lambda _: self.tinput.focus_set())
        self.tcanvas.bind("<Button-1>", lambda _: self.tinput.focus_set())

        self.instr_lbl = ctk.CTkLabel(
            self.current_frame, text="Click anywhere and start typing\u2026",
            font=("Segoe UI", 14), text_color=COLORS["text_dim"],
        )
        self.instr_lbl.pack(pady=(4, 6))

        # buttons
        bf = ctk.CTkFrame(self.current_frame, fg_color="transparent")
        bf.pack(pady=10)
        ctk.CTkButton(
            bf, text="\U0001F504  New Text", width=160, height=44, corner_radius=10,
            font=("Segoe UI", 14, "bold"), fg_color=COLORS["bg_card"],
            hover_color=COLORS["bg_input"], border_width=1,
            border_color=COLORS["accent"], text_color=COLORS["accent"],
            command=self.show_typing_test,
        ).pack(side="left", padx=10)

        self._render_text()
        self._blink_cursor()

    # ── key handling ─────────────────────────────────────────────────────
    def _on_test_key(self, event):
        if self.test_finished:
            return "break"

        ignore = {
            "Shift_L", "Shift_R", "Control_L", "Control_R",
            "Alt_L", "Alt_R", "Caps_Lock", "Tab", "Escape",
            "Up", "Down", "Left", "Right", "Home", "End",
            "Delete", "Insert", "F1", "F2", "F3", "F4",
            "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12",
        }
        if event.keysym in ignore:
            return "break"

        # start timer
        if self.test_start_time is None and event.keysym not in ignore:
            self.test_start_time = time.time()
            self.timer_running = True
            self._tick_timer()
            if self.instr_lbl.winfo_exists():
                self.instr_lbl.configure(text="")

        if event.keysym == "BackSpace":
            if self.typed_text:
                self.typed_text = self.typed_text[:-1]
            self._render_text()
            self._update_live()
            return "break"

        if event.char and len(event.char) == 1 and ord(event.char) >= 32:
            self.typed_text += event.char
            self._render_text()
            self._update_live()
            if len(self.typed_text) >= len(self.test_sentence):
                self._finish_test()
            return "break"

        return "break"

    # ── timer ────────────────────────────────────────────────────────────
    def _tick_timer(self):
        if self.timer_running and self.test_start_time and not self.test_finished:
            self.elapsed_time = time.time() - self.test_start_time
            if hasattr(self, "lbl_time") and self.lbl_time.winfo_exists():
                self.lbl_time.configure(text=f"Time: {self.elapsed_time:.1f}s")
            self.after(100, self._tick_timer)

    # ── live stats ───────────────────────────────────────────────────────
    def _update_live(self):
        typed = self.typed_text
        if not typed:
            self.lbl_wpm.configure(text="WPM: 0")
            self.lbl_acc.configure(text="Accuracy: 100%")
            self.prog.set(0)
            return

        # WPM  (standard: 5 chars = 1 word)
        if self.test_start_time:
            elapsed = time.time() - self.test_start_time
            if elapsed > 0:
                wpm = int((len(typed) / 5 / elapsed) * 60)
                self.lbl_wpm.configure(text=f"WPM: {wpm}")

        # accuracy
        correct = sum(
            1 for i, ch in enumerate(typed)
            if i < len(self.test_sentence) and ch == self.test_sentence[i]
        )
        acc = (correct / len(typed)) * 100
        col = COLORS["green"] if acc >= 90 else (COLORS["gold"] if acc >= 70 else COLORS["red"])
        self.lbl_acc.configure(text=f"Accuracy: {acc:.1f}%", text_color=col)

        # progress
        self.prog.set(min(len(typed) / len(self.test_sentence), 1.0))

    # ── render text on canvas ────────────────────────────────────────────
    def _render_text(self):
        c = self.tcanvas
        c.delete("all")
        typed = self.typed_text
        sentence = self.test_sentence
        font = ("Consolas", 18)

        x, y = 24, 22
        max_x = 1020
        line_h = 34

        # We need to determine the scroll offset so the current cursor line is visible
        # Pre-calculate line breaks
        lines_info = []  # list of (start_idx, end_idx)
        temp_x = x
        line_start = 0
        for i, ch in enumerate(sentence):
            tmp = c.create_text(0, 0, text=ch, font=font, anchor="nw")
            bb = c.bbox(tmp)
            cw = (bb[2] - bb[0]) if bb else 12
            c.delete(tmp)
            if temp_x + cw > max_x and ch == " ":
                lines_info.append((line_start, i))
                line_start = i + 1
                temp_x = x
            else:
                temp_x += cw
        lines_info.append((line_start, len(sentence)))

        # Determine which line the cursor is on
        cursor_pos = len(typed)
        cursor_line = 0
        for li, (s, e) in enumerate(lines_info):
            if cursor_pos <= e:
                cursor_line = li
                break
        else:
            cursor_line = len(lines_info) - 1

        # Scroll: show 5 lines at a time, shift if cursor goes past line 3
        visible_lines = 5
        scroll_start = max(0, cursor_line - 2)

        # Render
        draw_y = y
        for li in range(scroll_start, min(scroll_start + visible_lines, len(lines_info))):
            s_idx, e_idx = lines_info[li]
            draw_x = x
            for i in range(s_idx, e_idx):
                ch = sentence[i]
                # color
                if i < len(typed):
                    if typed[i] == ch:
                        color = COLORS["correct"]
                    else:
                        color = COLORS["incorrect"]
                elif i == len(typed):
                    color = COLORS["white"]
                else:
                    color = COLORS["text_dim"]

                tid = c.create_text(draw_x, draw_y, text=ch, font=font, fill=color, anchor="nw")
                bb = c.bbox(tid)
                cw = (bb[2] - bb[0]) if bb else 12

                # red underline for wrong chars
                if i < len(typed) and typed[i] != ch:
                    c.create_rectangle(
                        bb[0], bb[3] - 2, bb[2], bb[3],
                        fill=COLORS["red"], outline="",
                    )
                    c.tag_raise(tid)

                # cursor
                if i == len(typed) and self.cursor_visible_test:
                    c.create_rectangle(
                        draw_x - 1, draw_y, draw_x + 2, draw_y + line_h - 4,
                        fill=COLORS["cursor_color"], outline="",
                    )
                    c.tag_raise(tid)

                draw_x = bb[2] + 1 if bb else draw_x + cw

            draw_y += line_h

        # If cursor is at end, draw it after last char
        if len(typed) >= len(sentence) and self.cursor_visible_test:
            c.create_rectangle(
                draw_x - 1, draw_y - line_h, draw_x + 2, draw_y - 4,
                fill=COLORS["cursor_color"], outline="",
            )

    def _blink_cursor(self):
        if hasattr(self, "tcanvas") and self.tcanvas.winfo_exists():
            self.cursor_visible_test = not self.cursor_visible_test
            if not self.test_finished:
                self._render_text()
            self.after(530, self._blink_cursor)

    # ── finish test ──────────────────────────────────────────────────────
    def _finish_test(self):
        self.test_finished = True
        self.timer_running = False

        typed = self.typed_text
        sentence = self.test_sentence
        elapsed = time.time() - self.test_start_time if self.test_start_time else 1

        wpm = int((len(typed) / 5 / elapsed) * 60) if elapsed > 0 else 0
        correct = sum(1 for i, ch in enumerate(typed) if i < len(sentence) and ch == sentence[i])
        errors = len(typed) - correct
        accuracy = round((correct / len(typed)) * 100, 1) if typed else 0

        save_score(self.current_user["id"], wpm, accuracy, errors, round(elapsed, 2), len(sentence))
        self.show_results(wpm, accuracy, errors, round(elapsed, 1), len(sentence))

    # =====================================================================
    #  RESULTS PAGE
    # =====================================================================
    def show_results(self, wpm, accuracy, errors, time_taken, char_count):
        self._clear()
        self.current_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"])
        self.current_frame.pack(fill="both", expand=True)

        card = ctk.CTkFrame(
            self.current_frame, fg_color=COLORS["bg_card"],
            corner_radius=20, width=580, height=580,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)

        ctk.CTkLabel(
            card, text="Test Complete!", font=("Segoe UI", 34, "bold"),
            text_color=COLORS["accent"],
        ).pack(pady=(36, 8))

        # rating
        if wpm >= 80:
            rating, rc = "\U0001F525  Blazing Fast!", COLORS["accent"]
        elif wpm >= 60:
            rating, rc = "\u26A1  Impressive!", COLORS["gold"]
        elif wpm >= 40:
            rating, rc = "\U0001F44D  Good Job!", COLORS["green"]
        else:
            rating, rc = "\U0001F4C8  Keep Practicing!", COLORS["text"]

        ctk.CTkLabel(card, text=rating, font=("Segoe UI", 20), text_color=rc).pack(pady=(0, 24))

        # stats rows
        container = ctk.CTkFrame(card, fg_color="transparent")
        container.pack(padx=40, fill="x")

        rows = [
            ("Words Per Minute", str(wpm), COLORS["gold"]),
            ("Accuracy", f"{accuracy}%", COLORS["green"] if accuracy >= 90 else COLORS["red"]),
            ("Errors", str(errors), COLORS["red"] if errors > 0 else COLORS["green"]),
            ("Time", f"{time_taken}s", COLORS["text"]),
            ("Characters", str(char_count), COLORS["text_dim"]),
        ]
        for label, value, color in rows:
            row = ctk.CTkFrame(container, fg_color=COLORS["bg_input"], corner_radius=10, height=48)
            row.pack(fill="x", pady=4)
            row.pack_propagate(False)
            ctk.CTkLabel(row, text=label, font=("Segoe UI", 14), text_color=COLORS["text_dim"]).pack(side="left", padx=20)
            ctk.CTkLabel(row, text=value, font=("Segoe UI", 20, "bold"), text_color=color).pack(side="right", padx=20)

        bf = ctk.CTkFrame(card, fg_color="transparent")
        bf.pack(pady=24)
        ctk.CTkButton(
            bf, text="Try Again", width=170, height=46, corner_radius=10,
            font=("Segoe UI", 15, "bold"),
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            command=self.show_typing_test,
        ).pack(side="left", padx=10)
        ctk.CTkButton(
            bf, text="Dashboard", width=170, height=46, corner_radius=10,
            font=("Segoe UI", 15, "bold"),
            fg_color=COLORS["bg_input"], hover_color=COLORS["bg_dark"],
            border_width=1, border_color=COLORS["accent"], text_color=COLORS["accent"],
            command=self.show_dashboard,
        ).pack(side="left", padx=10)

    # =====================================================================
    #  HISTORY PAGE
    # =====================================================================
    def show_history(self):
        self._clear()
        self.current_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"])
        self.current_frame.pack(fill="both", expand=True)

        # top bar
        top = ctk.CTkFrame(self.current_frame, fg_color=COLORS["bg_card"], height=58, corner_radius=0)
        top.pack(fill="x")
        top.pack_propagate(False)
        ctk.CTkButton(
            top, text="\u2190  Back", width=100, height=34, corner_radius=8,
            font=("Segoe UI", 13), fg_color="transparent",
            text_color=COLORS["text"], hover_color=COLORS["bg_input"],
            command=self.show_dashboard,
        ).pack(side="left", padx=20)
        ctk.CTkLabel(
            top, text="Score History", font=("Segoe UI", 18, "bold"), text_color=COLORS["white"],
        ).place(relx=0.5, rely=0.5, anchor="center")

        content = ctk.CTkFrame(self.current_frame, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=60, pady=28)

        scores = get_scores(self.current_user["id"])

        if not scores:
            ctk.CTkLabel(
                content, text="No tests taken yet!",
                font=("Segoe UI", 22), text_color=COLORS["text_dim"],
            ).pack(expand=True)
            ctk.CTkButton(
                content, text="Take Your First Test", width=220, height=46,
                corner_radius=10, font=("Segoe UI", 14, "bold"),
                fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                command=self.show_typing_test,
            ).pack(pady=18)
            return

        # header
        hdr = ctk.CTkFrame(content, fg_color=COLORS["bg_card"], corner_radius=10, height=44)
        hdr.pack(fill="x", pady=(0, 6))
        hdr.pack_propagate(False)

        col_defs = [("#", 50), ("WPM", 90), ("Accuracy", 110), ("Errors", 80),
                    ("Time", 90), ("Chars", 80), ("Date", 260)]
        for name, w in col_defs:
            ctk.CTkLabel(
                hdr, text=name, font=("Segoe UI", 12, "bold"),
                text_color=COLORS["text_dim"], width=w,
            ).pack(side="left", padx=6)

        # scrollable body
        scroll = ctk.CTkScrollableFrame(
            content, fg_color="transparent",
            scrollbar_button_color=COLORS["accent"],
            scrollbar_button_hover_color=COLORS["accent_hover"],
        )
        scroll.pack(fill="both", expand=True)

        for idx, (wpm, acc, errs, t, chars, date) in enumerate(scores):
            bg = COLORS["bg_card"] if idx % 2 == 0 else COLORS["bg_input"]
            row = ctk.CTkFrame(scroll, fg_color=bg, corner_radius=8, height=40)
            row.pack(fill="x", pady=2)
            row.pack_propagate(False)

            try:
                dt = datetime.strptime(date, "%Y-%m-%d %H:%M:%S")
                ds = dt.strftime("%b %d, %Y  %I:%M %p")
            except Exception:
                ds = str(date)

            wc = COLORS["gold"] if wpm >= 60 else (COLORS["green"] if wpm >= 40 else COLORS["text"])
            ac = COLORS["green"] if acc >= 90 else (COLORS["gold"] if acc >= 70 else COLORS["red"])

            cells = [
                (str(idx + 1), 50, COLORS["text_dim"]),
                (str(wpm), 90, wc),
                (f"{acc}%", 110, ac),
                (str(errs), 80, COLORS["red"] if errs > 0 else COLORS["green"]),
                (f"{t}s", 90, COLORS["text"]),
                (str(chars), 80, COLORS["text"]),
                (ds, 260, COLORS["text_dim"]),
            ]
            for val, w, col in cells:
                ctk.CTkLabel(
                    row, text=val, font=("Segoe UI", 12),
                    text_color=col, width=w,
                ).pack(side="left", padx=6)

    # ── logout ───────────────────────────────────────────────────────────
    def _logout(self):
        self.current_user = None
        self.show_login()


# ═════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    app = TypeRacerApp()
    app.mainloop()
