"""Tkinter user interface for the Eyeball-Controlled Cursor Movement System."""
from __future__ import annotations

import base64
import time
import tkinter as tk
from tkinter import messagebox
from typing import Optional

import cv2

from .config import Settings
from .engine import EyeCursorEngine

# ---------------------------------------------------------------- theme
BG = "#eef1f6"
CARD = "#ffffff"
NAVY = "#1f3864"
ACCENT = "#2563eb"
ACCENT_DARK = "#1d4ed8"
GREEN = "#16a34a"
RED = "#dc2626"
AMBER = "#d97706"
GREY = "#6b7280"
TEXT = "#111827"
LINE = "#e5e7eb"
FONT = "Segoe UI"
PREVIEW_W, PREVIEW_H = 560, 420


class Button(tk.Button):
    """Flat coloured button with hover effect."""

    STYLES = {
        "primary": (ACCENT, "#ffffff", ACCENT_DARK),
        "success": (GREEN, "#ffffff", "#15803d"),
        "danger": (RED, "#ffffff", "#b91c1c"),
        "neutral": ("#e5e7eb", TEXT, "#d1d5db"),
    }

    def __init__(self, master, text, command, kind="primary", **kw):
        super().__init__(master, text=text, command=command, relief="flat", bd=0, cursor="hand2",
                         font=(FONT, 10, "bold"), padx=12, pady=8, **kw)
        self.set_kind(kind)
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))

    def set_kind(self, kind):
        self.kind = kind
        bg, fg, hover = self.STYLES[kind]
        self.configure(bg=bg, fg=fg, activebackground=hover, activeforeground=fg, disabledforeground="#9ca3af")

    def _hover(self, on):
        if str(self["state"]) == "disabled":
            return
        bg, _, hover = self.STYLES[self.kind]
        self.configure(bg=hover if on else bg)


def card(parent, title):
    outer = tk.Frame(parent, bg=CARD, highlightbackground=LINE, highlightthickness=1)
    tk.Label(outer, text=title, bg=CARD, fg=NAVY, font=(FONT, 11, "bold"), anchor="w").pack(fill="x", padx=14, pady=(10, 4))
    tk.Frame(outer, bg=LINE, height=1).pack(fill="x", padx=14)
    inner = tk.Frame(outer, bg=CARD)
    inner.pack(fill="both", expand=True, padx=14, pady=10)
    return outer, inner


# ================================================================== calibration window
class CalibrationWindow(tk.Toplevel):
    """Full-screen window that shows the calibration targets one after another."""

    def __init__(self, master, engine: EyeCursorEngine, settings: Settings, on_done):
        super().__init__(master)
        self.engine, self.settings, self.on_done = engine, settings, on_done
        self.configure(bg="black", cursor="none")
        self.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0")
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.canvas = tk.Canvas(self, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        n = max(2, settings.calib_grid)
        ins = settings.calib_inset
        steps = [ins + (1 - 2 * ins) * i / (n - 1) for i in range(n)]
        self.targets = [(fx, fy) for fy in steps for fx in steps]
        self.index = -1
        self.phase = "intro"
        self.phase_start = 0.0
        self.closed = False
        self.bind("<Escape>", lambda e: self._cancel())
        self.bind("<space>", lambda e: self._begin())
        self.bind("<Return>", lambda e: self._begin())
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.focus_force()
        self.after(250, self._intro)

    # ---------------------------------------------------------------- drawing helpers
    def _size(self):
        return max(self.canvas.winfo_width(), 200), max(self.canvas.winfo_height(), 200)

    def _text(self, y_frac, text, size=18, color="white", bold=False):
        w, h = self._size()
        self.canvas.create_text(w / 2, h * y_frac, text=text, fill=color, justify="center",
                                font=(FONT, size, "bold" if bold else "normal"))

    def _intro(self):
        self.canvas.delete("all")
        self._text(0.30, "Eye calibration", 30, "white", True)
        self._text(0.45, "Sit about an arm's length from the screen and keep your head still.\n"
                         "Look at each white dot until it moves to the next position.\n"
                         "Move your EYES, not your head.", 17, "#d1d5db")
        self._text(0.65, "Press SPACE to start     -     ESC to cancel", 16, "#60a5fa", True)
        self._text(0.92, "", 12)

    def _begin(self):
        if self.phase != "intro":
            return
        self.engine.calibration_begin()
        self.index = 0
        self._start_point()
        self.after(30, self._tick)

    def _start_point(self):
        self.phase = "settle"
        self.phase_start = time.perf_counter()

    def _tick(self):
        if self.closed:
            return
        now = time.perf_counter() - self.phase_start
        s = self.settings
        if self.phase == "settle" and now >= s.calib_settle_s:
            fx, fy = self.targets[self.index]
            self.engine.calibration_point_start(fx, fy)
            self.phase, self.phase_start, now = "collect", time.perf_counter(), 0.0
        elif self.phase == "collect" and now >= s.calib_collect_s:
            self.engine.calibration_point_end()
            self.index += 1
            if self.index >= len(self.targets):
                self._finish()
                return
            self._start_point()
            now = 0.0
        self._draw_target(now)
        self.after(30, self._tick)

    def _draw_target(self, t):
        c = self.canvas
        c.delete("all")
        w, h = self._size()
        fx, fy = self.targets[self.index]
        x, y = fx * w, fy * h
        if self.phase == "settle":                      # shrinking ring: "get ready"
            frac = min(1.0, t / self.settings.calib_settle_s)
            r = 46 - 30 * frac
            c.create_oval(x - r, y - r, x + r, y + r, outline="#60a5fa", width=3)
            colour = "white"
        else:                                           # progress arc while recording
            frac = min(1.0, t / self.settings.calib_collect_s)
            c.create_arc(x - 30, y - 30, x + 30, y + 30, start=90, extent=-360 * frac, style="arc",
                         outline="#22c55e", width=5)
            colour = "#22c55e"
        c.create_oval(x - 11, y - 11, x + 11, y + 11, fill=colour, outline="")
        c.create_oval(x - 2, y - 2, x + 2, y + 2, fill="black", outline="")
        st = self.engine.get_status()
        ok = st.eyes > 0 and st.gaze is not None
        c.create_text(w / 2, h * 0.94, fill="#9ca3af", font=(FONT, 13),
                      text=f"Point {self.index + 1} of {len(self.targets)}     "
                           f"{'Eyes detected' if ok else 'EYES NOT DETECTED - look at the camera'}     ESC = cancel")
        if not ok:
            c.create_text(w / 2, h * 0.88, fill="#f87171", font=(FONT, 14, "bold"), text="Face the camera in even light")

    def _finish(self):
        ok, msg = self.engine.calibration_finish()
        self.phase = "done"
        self.canvas.delete("all")
        self._text(0.42, "Calibration complete" if ok else "Calibration failed", 28, "#22c55e" if ok else "#f87171", True)
        self._text(0.55, msg, 15, "#d1d5db")
        self.after(2200 if ok else 3500, lambda: self._close(ok, msg))

    def _cancel(self):
        if self.phase != "done":
            self.engine.calibration_cancel()
            self._close(False, "Calibration cancelled.")

    def _close(self, ok, msg):
        if self.closed:
            return
        self.closed = True
        self.destroy()
        self.on_done(ok, msg)


# ================================================================== main window
class App(tk.Tk):
    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.title("EyeCursor - Eyeball-Controlled Cursor Movement System")
        self.configure(bg=BG)
        self.minsize(1020, 760)
        self.geometry("1060x790")
        self.engine = EyeCursorEngine(settings)
        self._photo: Optional[tk.PhotoImage] = None
        self._build()
        self.bind("<F8>", lambda e: self.toggle_control())
        self.bind("<Escape>", lambda e: self._emergency_off())
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.log("Welcome. 1) Start camera  2) Calibrate  3) Enable cursor control.")
        self.after(50, self.poll)

    # ---------------------------------------------------------------- layout
    def _build(self):
        header = tk.Frame(self, bg=NAVY)
        header.pack(fill="x")
        tk.Label(header, text="EyeCursor", bg=NAVY, fg="white", font=(FONT, 18, "bold")).pack(side="left", padx=(20, 8), pady=12)
        tk.Label(header, text="Eyeball-Controlled Cursor Movement System", bg=NAVY, fg="#cbd5e1",
                 font=(FONT, 11)).pack(side="left", pady=12)
        self.pill = tk.Label(header, text="  CAMERA OFF  ", bg="#475569", fg="white", font=(FONT, 9, "bold"))
        self.pill.pack(side="right", padx=20)

        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=14)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=0)
        body.rowconfigure(0, weight=1)

        # ---- left: preview
        left, linner = card(body, "Live camera preview")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self._blank = tk.PhotoImage(width=PREVIEW_W, height=PREVIEW_H)
        self.preview = tk.Label(linner, bg="black", fg="#9ca3af", font=(FONT, 13), image=self._blank,
                                compound="center", text="Camera is off\n\nPress  Start Camera")
        self.preview.pack()
        legend = tk.Frame(linner, bg=CARD)
        legend.pack(fill="x", pady=(8, 0))
        for colour, label in (("#00c8ff", "face"), ("#00dc00", "eye region"), ("#ff0000", "pupil")):
            tk.Label(legend, text="■", fg=colour, bg=CARD, font=(FONT, 11)).pack(side="left")
            tk.Label(legend, text=label + "   ", fg=GREY, bg=CARD, font=(FONT, 9)).pack(side="left")
        tk.Label(legend, text="Stop: ESC / F8, or mouse into a screen corner",
                 fg=GREY, bg=CARD, font=(FONT, 9)).pack(side="right")

        tk.Label(linner, text="Activity log", bg=CARD, fg=NAVY, font=(FONT, 10, "bold"), anchor="w").pack(fill="x", pady=(10, 2))
        self.logbox = tk.Text(linner, height=5, bg="#f9fafb", fg=TEXT, font=("Consolas", 9), relief="flat",
                              wrap="word", state="disabled")
        self.logbox.pack(fill="both", expand=True)

        # ---- right column
        right = tk.Frame(body, bg=BG, width=360)
        right.grid(row=0, column=1, sticky="ns")
        right.grid_propagate(False)
        right.pack_propagate(False)

        sc, sinner = card(right, "System status")
        sc.pack(fill="x")
        self.values = {}
        for key, label in (("camera", "Camera"), ("face", "Face"), ("eyes", "Eyes"), ("gaze", "Gaze ratio"),
                           ("cursor", "Cursor"), ("click", "Click"), ("calib", "Calibration"), ("fps", "Speed")):
            row = tk.Frame(sinner, bg=CARD)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=CARD, fg=GREY, font=(FONT, 10), width=11, anchor="w").pack(side="left")
            v = tk.Label(row, text="-", bg=CARD, fg=TEXT, font=(FONT, 10, "bold"), anchor="w")
            v.pack(side="left", fill="x", expand=True)
            self.values[key] = v

        cc, cinner = card(right, "Controls")
        cc.pack(fill="x", pady=(12, 0))
        self.btn_camera = Button(cinner, "Start Camera", self.toggle_camera, "primary")
        self.btn_camera.pack(fill="x", pady=(0, 6))
        pair = tk.Frame(cinner, bg=CARD)
        pair.pack(fill="x")
        pair.columnconfigure(0, weight=1, uniform="b")
        pair.columnconfigure(1, weight=1, uniform="b")
        self.btn_calib = Button(pair, "Calibrate", self.calibrate, "neutral")
        self.btn_calib.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.btn_control = Button(pair, "Enable control (F8)", self.toggle_control, "success")
        self.btn_control.grid(row=0, column=1, sticky="ew", padx=(3, 0))

        tc, tinner = card(right, "Settings")
        tc.pack(fill="x", pady=(12, 0))
        self.alpha = tk.DoubleVar(value=self.settings.smoothing_alpha)
        self.alpha_label = self._slider_row(tinner, "Smoothing (a)", self.alpha, 0.05, 1.0, 0.01, self._alpha_changed)
        self.deadzone = tk.IntVar(value=self.settings.deadzone_px)
        self._slider_row(tinner, "Steadiness (px)", self.deadzone, 0, 60, 1, lambda: self.engine.set_deadzone(self.deadzone.get()), fmt="{:.0f}")
        # ---- click options
        tk.Frame(tinner, bg=LINE, height=1).pack(fill="x", pady=(8, 6))
        row = tk.Frame(tinner, bg=CARD)
        row.pack(fill="x")
        tk.Label(row, text="Click mode", bg=CARD, fg=GREY, font=(FONT, 9), width=12, anchor="w").pack(side="left")
        self.click_mode = tk.StringVar(value=self.settings.click_mode if self.settings.click_mode in ("off", "dwell", "blink") else "off")
        for value, label in (("off", "Off"), ("dwell", "Dwell"), ("blink", "Long blink")):
            tk.Radiobutton(row, text=label, value=value, variable=self.click_mode, bg=CARD, activebackground=CARD,
                           font=(FONT, 9), highlightthickness=0, bd=0, command=self._click_mode_changed).pack(side="left", padx=(0, 6))
        self.dwell = tk.DoubleVar(value=self.settings.dwell_time_s)
        self.dwell_label = self._slider_row(tinner, "Dwell time (s)", self.dwell, 0.5, 3.0, 0.1, self._dwell_changed)
        tk.Label(tinner, text="Dwell: keep your gaze still to click.  Long blink: close both eyes ~0.5 s.",
                 bg=CARD, fg=GREY, font=(FONT, 8), wraplength=320, justify="left").pack(anchor="w")
        tk.Frame(tinner, bg=LINE, height=1).pack(fill="x", pady=(6, 4))

        self.mirror = tk.BooleanVar(value=self.settings.mirror)
        self.overlay = tk.BooleanVar(value=self.settings.show_overlay)
        tk.Checkbutton(tinner, text="Mirror image (recalibrate if changed)", variable=self.mirror, bg=CARD,
                       activebackground=CARD, font=(FONT, 9), highlightthickness=0, bd=0, command=self._mirror_changed).pack(anchor="w", pady=(6, 0))
        tk.Checkbutton(tinner, text="Show detection overlay", variable=self.overlay, bg=CARD, activebackground=CARD,
                       font=(FONT, 9), highlightthickness=0, bd=0, command=self._overlay_changed).pack(anchor="w")
        row = tk.Frame(tinner, bg=CARD)
        row.pack(fill="x", pady=(6, 0))
        tk.Label(row, text="Camera / video:", bg=CARD, fg=GREY, font=(FONT, 9)).pack(side="left")
        self.source = tk.StringVar(value=self.settings.camera_source)
        tk.Entry(row, textvariable=self.source, width=16, relief="solid", bd=1).pack(side="left", padx=6)


    # ---------------------------------------------------------------- helpers
    def _slider_row(self, parent, label, var, lo, hi, step, callback, fmt="{:.2f}"):
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x")
        tk.Label(row, text=label, bg=CARD, fg=GREY, font=(FONT, 9), width=12, anchor="w").pack(side="left")
        value = tk.Label(row, text=fmt.format(var.get()), bg=CARD, fg=TEXT, font=(FONT, 9, "bold"), width=5)
        value.pack(side="right")

        def changed(_=None):
            value.configure(text=fmt.format(var.get()))
            callback()
        tk.Scale(row, from_=lo, to=hi, resolution=step, orient="horizontal", variable=var, bg=CARD, highlightthickness=0,
                 troughcolor=LINE, showvalue=False, command=changed, length=180, sliderlength=22,
                 width=14).pack(side="left", fill="x", expand=True)
        return value

    def log(self, text):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", f"[{time.strftime('%H:%M:%S')}] {text}\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")

    def _alpha_changed(self, _=None):
        self.engine.set_alpha(self.alpha.get())

    def _click_mode_changed(self):
        self.engine.set_click_mode(self.click_mode.get())

    def _dwell_changed(self, _=None):
        self.engine.set_dwell_time(self.dwell.get())

    def _mirror_changed(self):
        self.engine.set_mirror(self.mirror.get())

    def _overlay_changed(self):
        self.settings.show_overlay = self.overlay.get()

    # ---------------------------------------------------------------- actions
    def toggle_camera(self):
        if self.engine.running:
            self.engine.stop()
            self.preview.configure(image=self._blank, text="Camera is off\n\nPress  Start Camera")
            self._photo = None
            return
        self.settings.camera_source = self.source.get().strip() or "0"
        ok, msg = self.engine.start()
        if not ok:
            messagebox.showerror("Camera", msg)

    def calibrate(self):
        if not self.engine.running:
            messagebox.showinfo("Calibration", "Start the camera first.")
            return
        st = self.engine.get_status()
        if not st.face:
            if not messagebox.askokcancel("Calibration", "No face is detected right now.\n"
                                                         "Sit in front of the camera, then continue?"):
                return
        self.engine.set_control(False)
        CalibrationWindow(self, self.engine, self.settings, self._calibration_done)

    def _calibration_done(self, ok, msg):
        self.lift()
        self.focus_force()
        if not ok:
            messagebox.showwarning("Calibration", msg)

    def toggle_control(self):
        st = self.engine.get_status()
        if st.control:
            self.engine.set_control(False)
            return
        if not self.engine.running:
            messagebox.showinfo("Cursor control", "Start the camera first.")
            return
        if not self.engine.calibration_valid:
            messagebox.showinfo("Cursor control", "Please calibrate first.")
            return
        clicking = {"off": "", "dwell": "CLICKING IS ON (dwell): the program will click wherever your gaze rests.\n\n",
                    "blink": "CLICKING IS ON (long blink): closing both eyes for about half a second clicks.\n\n"}[self.click_mode.get()]
        if not messagebox.askokcancel(
                "Enable cursor control",
                "The mouse cursor will now follow your eyes.\n\n" + clicking +
                "To stop:\n  - press ESC or F8 (this window must be in focus), or\n"
                "  - move the physical mouse into any screen corner.\n\nContinue?"):
            return
        ok, msg = self.engine.set_control(True)
        if not ok:
            messagebox.showwarning("Cursor control", msg)

    def _emergency_off(self):
        self.engine.set_control(False)

    def on_close(self):
        self.engine.stop()
        self.settings.smoothing_alpha = float(self.alpha.get())
        self.settings.mirror = bool(self.mirror.get())
        self.settings.show_overlay = bool(self.overlay.get())
        self.settings.camera_source = self.source.get().strip() or "0"
        self.settings.deadzone_px = int(self.deadzone.get())
        self.settings.click_mode = self.click_mode.get()
        self.settings.dwell_time_s = float(self.dwell.get())
        self.settings.save()
        self.destroy()

    # ---------------------------------------------------------------- periodic refresh
    def poll(self):
        try:
            self._refresh()
        finally:
            self.after(33, self.poll)

    def _refresh(self):
        st = self.engine.get_status()
        for ts, msg in self.engine.drain_logs():
            self.log(msg)

        # preview
        frame = self.engine.get_frame()
        if frame is not None:
            h, w = frame.shape[:2]
            scale = min(PREVIEW_W / w, PREVIEW_H / h)
            if abs(scale - 1) > 0.01:
                frame = cv2.resize(frame, (int(w * scale), int(h * scale)))
            ok, buf = cv2.imencode(".png", frame, [cv2.IMWRITE_PNG_COMPRESSION, 1])
            if ok:
                self._photo = tk.PhotoImage(data=base64.b64encode(buf.tobytes()))
                self.preview.configure(image=self._photo, text="")

        # header pill
        if not st.running:
            self.pill.configure(text="  CAMERA OFF  ", bg="#475569")
        elif st.control:
            self.pill.configure(text="  CURSOR CONTROL ON  ", bg=GREEN)
        elif st.calibrating:
            self.pill.configure(text="  CALIBRATING  ", bg=AMBER)
        else:
            self.pill.configure(text="  CAMERA ON  ", bg=ACCENT)

        # status values
        v = self.values
        v["camera"].configure(text="Running" if st.running else "Stopped", fg=GREEN if st.running else GREY)
        v["face"].configure(text="Detected" if st.face else ("Not found" if st.running else "-"),
                            fg=GREEN if st.face else (RED if st.running else GREY))
        v["eyes"].configure(text=f"{st.eyes} found" if st.running else "-", fg=GREEN if st.eyes else (AMBER if st.running else GREY))
        v["gaze"].configure(text=f"{st.gaze[0]:.3f} , {st.gaze[1]:.3f}" if st.gaze else "-")
        v["cursor"].configure(text=f"{st.cursor[0]} , {st.cursor[1]}" if st.cursor else ("controlled" if st.control else "not controlled"))
        if st.click_mode == "dwell":
            click_text = f"Dwell {st.dwell_progress * 100:.0f}%   ({st.clicks} clicks)" if st.control else "Dwell (control off)"
        elif st.click_mode == "blink":
            click_text = (f"Eyes closed {st.blink_closed_s:.1f}s" if st.blink_closed_s > 0 else "Long blink") + f"   ({st.clicks} clicks)"
        else:
            click_text = "Off"
        v["click"].configure(text=click_text, fg=GREY if st.click_mode == "off" else ACCENT)
        v["calib"].configure(text=st.calibration_info, fg=GREEN if st.calibrated else AMBER)
        v["fps"].configure(text=f"{st.fps:.0f} frames/s" if st.running else "-")

        # buttons
        self.btn_camera.configure(text="Stop Camera" if st.running else "Start Camera")
        self.btn_camera.set_kind("danger" if st.running else "primary")
        self.btn_calib.configure(state="normal" if st.running and not st.control else "disabled")
        self.btn_control.configure(text="Disable control (F8)" if st.control else "Enable control (F8)",
                                   state="normal" if st.running else "disabled")
        self.btn_control.set_kind("danger" if st.control else "success")


def run(settings: Optional[Settings] = None) -> None:
    app = App(settings or Settings.load())
    app.mainloop()
