"""
Valorant Auto-Mute (Valorant theme)
When you leave the game window (Alt+Tab / minimize), the game's audio is either
  - MUTED, or
  - LOWERED to the percentage you choose with the slider.
When you come back to the game, the original volume is restored.
While you are in the game, this tool does not touch the volume at all.

Uses only the Windows audio session API (same as Windows Volume Mixer).
No injection, no game memory access, no game file changes.

Install:  pip install -r requirements.txt
Run:      python valorant_automute.py
Build:    build.bat   (Nuitka, see README)
"""
import ctypes
import json
import os
import tkinter as tk
from ctypes import wintypes

from pycaw.pycaw import AudioUtilities

GAME_EXE = "valorant-win64-shipping.exe"
POLL_MS = 250
SETTINGS = os.path.join(os.environ.get("APPDATA", "."), "ValorantAutoMute.json")

BG = "#0F1923"
CARD = "#16222D"
PANEL = "#1F2B36"
LINE = "#2A3743"
RED = "#FF4655"
RED_HOVER = "#FF6B77"
RED_DIM = "#5A2730"
CREAM = "#ECE8E1"
GREY = "#8B978F"
DIM = "#4E5A63"
TEAL = "#17E1B4"
TEAL_DIM = "#145B4E"
AMBER = "#F5C15C"
FONT = "Bahnschrift"
W = 340                      # content width

user32 = ctypes.windll.user32


# ---------- helpers ----------
def foreground_pid() -> int:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return 0
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


_WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def has_visible_window(pids) -> bool:
    """True if any of these processes owns a visible top-level window.
    While the game is starting up or shutting down its audio session exists
    without a window: we must not lower/mute the audio in that moment,
    otherwise Windows remembers the lowered volume for the next launch."""
    found = False

    def cb(hwnd, _):
        nonlocal found
        if user32.IsWindowVisible(hwnd):
            pid = ctypes.c_ulong()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids:
                found = True
                return False
        return True

    user32.EnumWindows(_WNDENUMPROC(cb), 0)
    return found


def game_sessions():
    out = []
    for s in AudioUtilities.GetAllSessions():
        try:
            p = s.Process
            if p and p.name().lower() == GAME_EXE:
                out.append(s)
        except Exception:
            continue
    return out


def load_settings():
    try:
        with open(SETTINGS, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(data):
    try:
        with open(SETTINGS, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


# ---------- custom widgets ----------
def cut_poly(x0, y0, x1, y1, c):
    """Rectangle with the top-right and bottom-left corners cut off."""
    return [x0, y0, x1 - c, y0, x1, y0 + c, x1, y1, x0 + c, y1, x0, y1 - c]


def _in_convex(px, py, poly):
    n, sign = len(poly), 0
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        c = (x1 - x0) * (py - y0) - (y1 - y0) * (px - x0)
        if c:
            if sign and (c > 0) != (sign > 0):
                return False
            sign = c
    return True


def _near_segment(px, py, a, b, r):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2 <= r * r


def icon_pixels(size, ss=4):
    """The app icon, drawn in code (no image files): a red cut-corner tile with
    a cream speaker and an X, i.e. 'muted'. Anti-aliased by ss x ss
    supersampling. Returns rows of (r, g, b, a)."""
    c = 0.24
    tile = [(0, 0), (1 - c, 0), (1, c), (1, 1), (c, 1), (0, 1 - c)]
    body = [(0.16, 0.39), (0.33, 0.39), (0.33, 0.61), (0.16, 0.61)]
    cone = [(0.31, 0.39), (0.54, 0.20), (0.54, 0.80), (0.31, 0.61)]
    x1 = ((0.64, 0.38), (0.86, 0.62))
    x2 = ((0.64, 0.62), (0.86, 0.38))
    bg = tuple(int(RED[i:i + 2], 16) for i in (1, 3, 5))
    fg = tuple(int(CREAM[i:i + 2], 16) for i in (1, 3, 5))
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            inside = mark = 0
            for sy in range(ss):
                for sx in range(ss):
                    px, py = (x + (sx + 0.5) / ss) / size, (y + (sy + 0.5) / ss) / size
                    if _in_convex(px, py, tile):
                        inside += 1
                        if (_in_convex(px, py, body) or _in_convex(px, py, cone)
                                or _near_segment(px, py, *x1, 0.055)
                                or _near_segment(px, py, *x2, 0.055)):
                            mark += 1
            t = mark / inside if inside else 0
            rgb = tuple(round(b + (f - b) * t) for b, f in zip(bg, fg))
            row.append(rgb + (round(255 * inside / (ss * ss)),))
        rows.append(row)
    return rows


def make_icon(size):
    """The app icon as a Tk image (for the window, taskbar and header)."""
    img = tk.PhotoImage(width=size, height=size)
    pixels = icon_pixels(size)
    img.put(" ".join("{" + " ".join("#%02x%02x%02x" % p[:3] for p in row) + "}"
                     for row in pixels), to=(0, 0))
    for y, row in enumerate(pixels):
        for x, p in enumerate(row):
            if p[3] < 128:
                img.transparency_set(x, y, True)
    return img


def write_ico(path, sizes=(16, 24, 32, 48, 64, 128, 256)):
    """Save the app icon as a multi-size .ico, used by the build to give the
    .exe its icon. Classic 32-bit BMP frames, PNG for 256 px (the standard
    layout). Pure Python: no Pillow needed."""
    import struct
    import zlib

    def frame(size):
        rows = icon_pixels(size, ss=4 if size <= 64 else 2)
        return png(size, rows) if size >= 256 else bmp(size, rows)

    def bmp(size, rows):
        header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        xor = b"".join(bytes((p[2], p[1], p[0], p[3])) for row in reversed(rows) for p in row)
        and_row = ((size + 31) // 32) * 4            # 1-bit mask rows, 4-byte aligned
        return header + xor + b"\x00" * and_row * size

    def png(size, rows):
        raw = b"".join(b"\x00" + bytes(v for p in row for v in p) for row in rows)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
        return (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

    images = [frame(s) for s in sizes]
    out = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    for s, data in zip(sizes, images):
        out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(out + b"".join(images))


class Header(tk.Canvas):
    def __init__(self, master, logo=None):
        super().__init__(master, width=W, height=104, bg=BG, highlightthickness=0)
        if logo is not None:
            self.logo = logo
            self.create_image(W, 52, image=logo, anchor="e")
        self.create_text(0, 10, text="// AUDIO CONTROL", anchor="w", fill=RED,
                         font=(FONT, 9, "bold"))
        self.create_text(0, 42, text="VALORANT", anchor="w", fill=CREAM,
                         font=(FONT, 26, "bold"))
        self.create_text(0, 76, text="AUTO-MUTE", anchor="w", fill=RED,
                         font=(FONT, 26, "bold"))
        self.create_rectangle(0, 98, 56, 101, fill=RED, outline="")
        self.create_rectangle(62, 98, 70, 101, fill=RED, outline="")
        # decorative slashes, left of the logo
        for i, col in enumerate((RED, RED_DIM, LINE)):
            x = W - 92 - i * 12
            self.create_polygon(x, 4, x + 6, 4, x - 10, 30, x - 16, 30, fill=col, outline="")


class SectionLabel(tk.Canvas):
    """Small grey caption followed by a thin rule, optional value on the right."""
    def __init__(self, master, text):
        super().__init__(master, width=W, height=22, bg=BG, highlightthickness=0)
        t = self.create_text(0, 11, text=text, anchor="w", fill=GREY,
                             font=(FONT, 9, "bold"))
        self.line_x = self.bbox(t)[2] + 10
        self.right = None
        self.set_right("")

    def set_right(self, text, color=CREAM):
        self.delete("rule", "right")
        end = W
        if text:
            r = self.create_text(W, 11, text=text, anchor="e", fill=color,
                                 font=(FONT, 16, "bold"), tags="right")
            end = self.bbox(r)[0] - 10
        self.create_line(self.line_x, 11, end, 11, fill=LINE, tags="rule")


class StatusCard(tk.Canvas):
    def __init__(self, master):
        super().__init__(master, width=W, height=78, bg=BG, highlightthickness=0)
        self.state = None
        self.phase = 0
        self.pulse()

    def set(self, title, sub, color):
        if self.state == (title, sub, color):
            return
        self.state = (title, sub, color)
        self.delete("all")
        self.create_polygon(cut_poly(0, 0, W - 1, 77, 14), fill=CARD, outline=LINE)
        self.create_rectangle(0, 0, 4, 77 - 14, fill=color, outline="")
        self.create_oval(22, 22, 34, 34, fill="", outline="", tags="halo")
        self.create_oval(24, 24, 32, 32, fill=color, outline="")
        self.create_text(44, 28, text=title, anchor="w", fill=color if color != GREY else CREAM,
                         font=(FONT, 14, "bold"))
        self.create_text(22, 54, text=sub, anchor="w", fill=GREY, font=(FONT, 10))

    def pulse(self):
        if self.state and self.state[2] in (TEAL, RED):
            self.phase = (self.phase + 1) % 20
            r = 4 + abs(10 - self.phase) * 0.6
            dim = TEAL_DIM if self.state[2] == TEAL else RED_DIM
            self.coords("halo", 28 - r, 28 - r, 28 + r, 28 + r)
            self.itemconfig("halo", outline=dim, width=2)
        else:
            self.itemconfig("halo", outline="")
        self.after(70, self.pulse)


class CutButton(tk.Canvas):
    def __init__(self, master, text, sub, command, width=164, height=56):
        super().__init__(master, width=width, height=height, bg=BG,
                         highlightthickness=0, cursor="hand2")
        self.w, self.h, self.command = width, height, command
        self.text, self.sub, self.filled, self.hover = text, sub, False, False
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self.bind("<Button-1>", lambda e: self.command())
        self.draw()

    def _hover(self, v):
        self.hover = v
        self.draw()

    def configure_state(self, filled):
        self.filled = filled
        self.draw()

    def draw(self):
        self.delete("all")
        pts = cut_poly(1, 1, self.w - 2, self.h - 2, 10)
        if self.filled:
            fill = RED_HOVER if self.hover else RED
            self.create_polygon(pts, fill=fill, outline=fill)
            fg, sub = "#FFFFFF", "#FFE3E6"
        else:
            self.create_polygon(pts, fill=CARD, outline=RED if self.hover else LINE, width=2)
            fg, sub = (CREAM, GREY) if self.hover else (GREY, DIM)
        self.create_text(16, 22, text=self.text, anchor="w", fill=fg, font=(FONT, 12, "bold"))
        self.create_text(16, 40, text=self.sub, anchor="w", fill=sub, font=(FONT, 9))


class Slider(tk.Canvas):
    def __init__(self, master, value=30, command=None, width=W, height=50):
        super().__init__(master, width=width, height=height, bg=BG,
                         highlightthickness=0)
        self.w, self.h, self.pad = width, height, 12
        self.value, self.command, self.enabled = int(value), command, True
        self.bind("<Button-1>", self._on)
        self.bind("<B1-Motion>", self._on)
        self.draw()

    def _on(self, e):
        if not self.enabled:
            return
        span = self.w - 2 * self.pad
        v = max(0, min(100, round((e.x - self.pad) / span * 100)))
        if v != self.value:
            self.value = v
            self.draw()
            if self.command:
                self.command(v)

    def set_enabled(self, on):
        self.enabled = on
        self.config(cursor="hand2" if on else "arrow")
        self.draw()

    def draw(self):
        self.delete("all")
        cy, span = 18, self.w - 2 * self.pad
        x = self.pad + span * self.value / 100
        fill = RED if self.enabled else DIM
        knob = CREAM if self.enabled else DIM
        self.create_rectangle(self.pad, cy - 3, self.w - self.pad, cy + 3, fill=PANEL, outline="")
        self.create_rectangle(self.pad, cy - 3, x, cy + 3, fill=fill, outline="")
        for p in range(0, 101, 25):
            tx = self.pad + span * p / 100
            self.create_line(tx, cy + 9, tx, cy + 13, fill=LINE)
            if p % 50 == 0:
                self.create_text(tx, cy + 24, text=f"{p}", fill=DIM, font=(FONT, 8))
        self.create_polygon(x - 4, cy - 12, x + 10, cy - 12, x + 4, cy + 12, x - 10, cy + 12,
                            fill=knob, outline="")


class Toggle(tk.Canvas):
    def __init__(self, master, text, sub, variable, command=None):
        super().__init__(master, width=W, height=60, bg=BG, highlightthickness=0,
                         cursor="hand2")
        self.text, self.sub, self.var, self.command = text, sub, variable, command
        self.bind("<Button-1>", self._click)
        self.draw()

    def _click(self, _):
        self.var.set(not self.var.get())
        self.draw()
        if self.command:
            self.command()

    def draw(self):
        self.delete("all")
        on = self.var.get()
        self.create_polygon(cut_poly(0, 0, W - 1, 59, 12), fill=CARD, outline=LINE)
        self.create_text(18, 22, text=self.text, anchor="w", fill=CREAM, font=(FONT, 11, "bold"))
        self.create_text(18, 40, text=self.sub, anchor="w", fill=GREY, font=(FONT, 9))
        # switch
        x0, y0, sw, sh = W - 72, 19, 52, 22
        self.create_polygon(cut_poly(x0, y0, x0 + sw, y0 + sh, 6),
                            fill=TEAL_DIM if on else PANEL, outline=TEAL if on else LINE)
        kx = x0 + sw - 22 if on else x0 + 4
        self.create_rectangle(kx, y0 + 4, kx + 18, y0 + sh - 4,
                              fill=TEAL if on else DIM, outline="")


def style_title_bar(root):
    """Windows 11 title bar: dark, background-coloured caption, cream title
    text and a thin red window border (older Windows ignores what it lacks)."""
    try:
        root.update_idletasks()
        hwnd = user32.GetParent(root.winfo_id())
        dwm = ctypes.windll.dwmapi

        def setattr_(attr, value):
            v = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))

        def colorref(hex_):
            return int(hex_[1:3], 16) | int(hex_[3:5], 16) << 8 | int(hex_[5:7], 16) << 16

        setattr_(20, 1)                 # DWMWA_USE_IMMERSIVE_DARK_MODE
        setattr_(35, colorref(BG))      # DWMWA_CAPTION_COLOR
        setattr_(36, colorref(CREAM))   # DWMWA_TEXT_COLOR
        setattr_(34, colorref(RED))     # DWMWA_BORDER_COLOR
    except Exception:
        pass


# ---------- app ----------
class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        cfg = load_settings()
        self.bg_volume = int(cfg.get("bg_volume", 20))
        self.mode = cfg.get("mode", "mute")          # "mute" or "lower"
        self.enabled = tk.BooleanVar(value=cfg.get("enabled", True))
        # (volume, muted) of the game before we changed it. Stored on disk so it
        # survives the game closing, this program closing, or a crash; it is
        # given back to the next game session we see, then cleared.
        orig = cfg.get("orig")
        self.orig = (float(orig[0]), bool(orig[1])) if orig else None

        root.title("Valorant Auto-Mute")
        root.configure(bg=BG, padx=20, pady=16)
        root.resizable(False, False)
        # window + taskbar icon (several sizes so Windows picks a sharp one)
        self.icons = [make_icon(n) for n in (64, 32, 16)]
        root.iconphoto(True, *self.icons)
        style_title_bar(root)

        Header(root, logo=self.icons[0]).pack(anchor="w")

        self.status = StatusCard(root)
        self.status.pack(anchor="w", pady=(16, 0))
        self.status.set("WAITING FOR VALORANT", "Start the game, this window can stay open.", GREY)

        SectionLabel(root, "WHEN I LEAVE THE GAME WINDOW").pack(anchor="w", pady=(18, 8))
        seg = tk.Frame(root, bg=BG)
        seg.pack(anchor="w")
        self.btn_mute = CutButton(seg, "MUTE", "Silence the game",
                                  lambda: self.set_mode("mute"))
        self.btn_mute.pack(side="left", padx=(0, 12))
        self.btn_lower = CutButton(seg, "LOWER VOLUME", "Keep it quiet",
                                   lambda: self.set_mode("lower"))
        self.btn_lower.pack(side="left")

        self.vol_label = SectionLabel(root, "BACKGROUND VOLUME")
        self.vol_label.pack(anchor="w", pady=(18, 4))
        self.slider = Slider(root, value=self.bg_volume, command=self.on_volume)
        self.slider.pack(anchor="w")

        Toggle(root, "AUTO-MUTE ENABLED", "Turn off to leave the game audio alone.",
               self.enabled, command=self.persist).pack(anchor="w", pady=(14, 0))

        tk.Label(root, text="WINDOWS VOLUME MIXER API  ·  NO GAME INJECTION", bg=BG, fg=DIM,
                 font=(FONT, 8)).pack(anchor="w", pady=(14, 0))

        self.refresh_mode_ui()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.tick()

    # --- ui ---
    def persist(self):
        save_settings({"bg_volume": self.bg_volume, "mode": self.mode,
                       "enabled": self.enabled.get(),
                       "orig": list(self.orig) if self.orig else None})

    def set_mode(self, mode):
        self.mode = mode
        self.refresh_mode_ui()
        self.persist()

    def refresh_mode_ui(self):
        lower = self.mode == "lower"
        self.btn_mute.configure_state(not lower)
        self.btn_lower.configure_state(lower)
        self.slider.set_enabled(lower)
        self.vol_label.set_right(f"{self.bg_volume}%" if lower else "OFF",
                                 CREAM if lower else DIM)

    def on_volume(self, v):
        self.bg_volume = v
        self.vol_label.set_right(f"{v}%")
        self.persist()

    def set_status(self, text, color, sub=""):
        self.status.set(text, sub, color)

    # --- audio logic ---
    def go_away(self, s):
        vol = s.SimpleAudioVolume
        if self.orig is None:
            # Save before touching anything, and write it to disk right away.
            self.orig = (vol.GetMasterVolume(), bool(vol.GetMute()))
            self.persist()
        orig_vol, orig_mute = self.orig
        if self.mode == "mute":
            if not vol.GetMute():
                vol.SetMute(1, None)
        else:
            if bool(vol.GetMute()) != orig_mute:
                vol.SetMute(1 if orig_mute else 0, None)
            target = self.bg_volume / 100
            if abs(vol.GetMasterVolume() - target) > 0.005:
                vol.SetMasterVolume(target, None)

    def restore_all(self, sessions):
        """Give every game session its original volume back. The saved value is
        cleared only when all of them succeeded."""
        if self.orig is None:
            return
        orig_vol, orig_mute = self.orig
        ok = True
        for s in sessions:
            try:
                vol = s.SimpleAudioVolume
                vol.SetMasterVolume(orig_vol, None)
                vol.SetMute(1 if orig_mute else 0, None)
            except Exception:
                ok = False
        if ok:
            self.orig = None
            self.persist()

    def tick(self):
        try:
            sessions = game_sessions()
            if not sessions:
                # Keep self.orig: it is restored to the next game session.
                self.set_status("WAITING FOR VALORANT", GREY,
                                "Start the game, this window can stay open.")
            else:
                pids = {s.ProcessId for s in sessions}
                in_game = foreground_pid() in pids
                away = (self.enabled.get() and not in_game
                        and has_visible_window(pids))
                if away:
                    for s in sessions:
                        try:
                            self.go_away(s)
                        except Exception:
                            pass
                else:
                    self.restore_all(sessions)
                if not self.enabled.get():
                    self.set_status("AUTO-MUTE OFF", GREY, "Game audio is left alone.")
                elif in_game:
                    self.set_status("IN GAME  ·  LIVE", TEAL, "Full volume while you play.")
                elif not away:
                    self.set_status("STARTING / CLOSING", AMBER, "Original volume kept.")
                elif self.mode == "mute":
                    self.set_status("AWAY  ·  MUTED", RED, "Sound comes back when you return.")
                else:
                    self.set_status(f"AWAY  ·  VOLUME {self.bg_volume}%", RED,
                                    "Full volume comes back when you return.")
        except Exception as e:
            self.set_status("ERROR", RED, str(e)[:48])
        self.root.after(POLL_MS, self.tick)

    def on_close(self):
        try:
            sessions = game_sessions()
            if sessions:
                self.restore_all(sessions)
        except Exception:
            pass
        # If the game was not running, self.orig stays in the settings file and
        # is restored the next time this program sees the game.
        self.root.destroy()


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "--write-icon":    # used by build.bat
        write_ico(sys.argv[2])
        sys.exit(0)
    try:
        # own taskbar identity, so Windows shows our icon instead of Python's
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ValorantAutoMute")
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()
