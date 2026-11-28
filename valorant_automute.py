"""
Valorant Auto-Mute (Valorant theme)
When you leave the game window (Alt+Tab / minimize), the game's audio is either
  - MUTED, or
  - LOWERED to the percentage you choose with the slider.
When you come back to the game, the original volume is restored.
While you are in the game, this tool does not touch the volume at all.

Uses only the Windows audio session API (same as Windows Volume Mixer).
No injection, no game memory access, no game file changes.

Install:  pip install pycaw psutil comtypes
Run:      python valorant_automute.py
"""
import ctypes
import json
import os
import tkinter as tk

from pycaw.pycaw import AudioUtilities

GAME_EXE = "valorant-win64-shipping.exe"
POLL_MS = 250
SETTINGS = os.path.join(os.environ.get("APPDATA", "."), "ValorantAutoMute.json")

BG = "#0F1923"
PANEL = "#1F2326"
RED = "#FF4655"
RED_HOVER = "#FF6B77"
CREAM = "#ECE8E1"
GREY = "#768079"
TEAL = "#17E1B4"
FONT = "Bahnschrift"

user32 = ctypes.windll.user32


# ---------- helpers ----------
def foreground_pid() -> int:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return 0
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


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
class CutButton(tk.Canvas):
    def __init__(self, master, text, command, width=144, height=40):
        super().__init__(master, width=width, height=height, bg=BG,
                         highlightthickness=0, cursor="hand2")
        self.w, self.h, self.command = width, height, command
        self.text, self.filled, self.hover = text, False, False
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
        c, w, h = 10, self.w - 2, self.h - 2
        pts = [1, 1, w - c, 1, w, c, w, h, c, h, 1, h - c]
        if self.filled:
            fill = RED_HOVER if self.hover else RED
            self.create_polygon(pts, fill=fill, outline=fill)
            fg = "#FFFFFF"
        else:
            self.create_polygon(pts, fill=BG, outline=RED if self.hover else GREY, width=2)
            fg = "#FFFFFF" if self.hover else CREAM
        self.create_text(self.w // 2, self.h // 2, text=self.text, fill=fg,
                         font=(FONT, 11, "bold"))


class Slider(tk.Canvas):
    def __init__(self, master, value=30, command=None, width=300, height=34):
        super().__init__(master, width=width, height=height, bg=BG,
                         highlightthickness=0)
        self.w, self.h, self.pad = width, height, 10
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
        cy, span = self.h // 2, self.w - 2 * self.pad
        x = self.pad + span * self.value / 100
        fill = RED if self.enabled else GREY
        knob = CREAM if self.enabled else GREY
        self.create_rectangle(self.pad, cy - 3, self.w - self.pad, cy + 3, fill=PANEL, outline="")
        self.create_rectangle(self.pad, cy - 3, x, cy + 3, fill=fill, outline="")
        self.create_polygon(x - 4, cy - 12, x + 10, cy - 12, x + 4, cy + 12, x - 10, cy + 12,
                            fill=knob, outline="")


# ---------- app ----------
class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        cfg = load_settings()
        self.bg_volume = int(cfg.get("bg_volume", 20))
        self.mode = cfg.get("mode", "mute")          # "mute" or "lower"
        self.enabled = tk.BooleanVar(value=cfg.get("enabled", True))
        self.saved = {}                               # pid -> (volume, muted) before we changed it

        root.title("VALORANT AUTO-MUTE")
        root.configure(bg=BG)
        root.geometry("340x430")
        root.resizable(False, False)
        pad = dict(padx=20)

        tk.Label(root, text="// AUDIO CONTROL", bg=BG, fg=RED,
                 font=(FONT, 10, "bold")).pack(anchor="w", pady=(18, 0), **pad)
        tk.Label(root, text="VALORANT\nAUTO-MUTE", bg=BG, fg=CREAM, justify="left",
                 font=(FONT, 22, "bold")).pack(anchor="w", **pad)
        tk.Frame(root, bg=RED, height=3, width=60).pack(anchor="w", pady=(6, 12), **pad)

        self.status = tk.StringVar(value="WAITING FOR VALORANT")
        self.status_lbl = tk.Label(root, textvariable=self.status, bg=BG, fg=GREY,
                                   font=(FONT, 11, "bold"))
        self.status_lbl.pack(anchor="w", **pad)

        tk.Label(root, text="WHEN I LEAVE THE GAME WINDOW", bg=BG, fg=GREY,
                 font=(FONT, 9, "bold")).pack(anchor="w", pady=(16, 6), **pad)
        seg = tk.Frame(root, bg=BG)
        seg.pack(anchor="w", **pad)
        self.btn_mute = CutButton(seg, "MUTE", lambda: self.set_mode("mute"))
        self.btn_mute.pack(side="left", padx=(0, 12))
        self.btn_lower = CutButton(seg, "LOWER VOLUME", lambda: self.set_mode("lower"))
        self.btn_lower.pack(side="left")

        row = tk.Frame(root, bg=BG)
        row.pack(fill="x", pady=(16, 0), **pad)
        tk.Label(row, text="BACKGROUND VOLUME", bg=BG, fg=GREY,
                 font=(FONT, 9, "bold")).pack(side="left", anchor="s")
        self.pct = tk.Label(row, text="", bg=BG, fg=CREAM, font=(FONT, 20, "bold"))
        self.pct.pack(side="right")
        self.slider = Slider(root, value=self.bg_volume, command=self.on_volume)
        self.slider.pack(**pad)

        tk.Checkbutton(root, text="ENABLED", variable=self.enabled, command=self.persist,
                       bg=BG, fg=CREAM, selectcolor=BG, activebackground=BG,
                       activeforeground=CREAM, font=(FONT, 9, "bold"), bd=0,
                       highlightthickness=0).pack(anchor="w", pady=(10, 0), **pad)

        self.refresh_mode_ui()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.tick()

    # --- ui ---
    def persist(self):
        save_settings({"bg_volume": self.bg_volume, "mode": self.mode,
                       "enabled": self.enabled.get()})

    def set_mode(self, mode):
        self.mode = mode
        self.refresh_mode_ui()
        self.persist()

    def refresh_mode_ui(self):
        lower = self.mode == "lower"
        self.btn_mute.configure_state(not lower)
        self.btn_lower.configure_state(lower)
        self.slider.set_enabled(lower)
        self.pct.config(text=f"{self.bg_volume}%" if lower else "OFF",
                        fg=CREAM if lower else GREY)

    def on_volume(self, v):
        self.bg_volume = v
        self.pct.config(text=f"{v}%")
        self.persist()

    def set_status(self, text, color):
        self.status.set(text)
        self.status_lbl.config(fg=color)

    # --- audio logic ---
    def go_away(self, s):
        vol = s.SimpleAudioVolume
        pid = s.ProcessId
        if pid not in self.saved:
            self.saved[pid] = (vol.GetMasterVolume(), bool(vol.GetMute()))
        orig_vol, orig_mute = self.saved[pid]
        if self.mode == "mute":
            if not vol.GetMute():
                vol.SetMute(1, None)
        else:
            if bool(vol.GetMute()) != orig_mute:
                vol.SetMute(1 if orig_mute else 0, None)
            target = self.bg_volume / 100
            if abs(vol.GetMasterVolume() - target) > 0.005:
                vol.SetMasterVolume(target, None)

    def restore(self, s):
        pid = s.ProcessId
        if pid in self.saved:
            orig_vol, orig_mute = self.saved.pop(pid)
            vol = s.SimpleAudioVolume
            vol.SetMasterVolume(orig_vol, None)
            vol.SetMute(1 if orig_mute else 0, None)

    def tick(self):
        try:
            sessions = game_sessions()
            if not sessions:
                self.saved.clear()
                self.set_status("WAITING FOR VALORANT", GREY)
            else:
                pids = {s.ProcessId for s in sessions}
                in_game = foreground_pid() in pids
                away = self.enabled.get() and not in_game
                for s in sessions:
                    try:
                        self.go_away(s) if away else self.restore(s)
                    except Exception:
                        pass
                if not self.enabled.get():
                    self.set_status("OFF", GREY)
                elif in_game:
                    self.set_status("IN GAME - LIVE", TEAL)
                elif self.mode == "mute":
                    self.set_status("AWAY - MUTED", RED)
                else:
                    self.set_status(f"AWAY - VOLUME {self.bg_volume}%", RED)
        except Exception as e:
            self.set_status(f"ERROR: {e}", RED)
        self.root.after(POLL_MS, self.tick)

    def on_close(self):
        try:
            for s in game_sessions():
                self.restore(s)
        except Exception:
            pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
