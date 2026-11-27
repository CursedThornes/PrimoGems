#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
=====================================================================
  PRIMOGEMS
  CPU Scheduling Simulator  -  FCFS | SJF | SRTF | Round Robin
  PT 101 - Platform Technologies  |  Final Project (Topic 2)
=====================================================================
Files:
    scheduler.py  - class CPUScheduler: algorithms, validation, sample data, self-test (no tkinter)
    PrimoGems.py - the PrimoGems Tkinter GUI + video banner (uses CPUScheduler)
    video/BgVideo.mp4 - banner video (optional)

Run:        python PrimoGems.py
Self-test:  python PrimoGems.py --test      (prints expected vs actual for test cases)
Video help: python PrimoGems.py --video-check   (explains why the banner video isn't playing)

Core app needs only the standard library (tkinter ships with Python).
Banner video (optional):  pip install opencv-python pillow
                          then put BgVideo.mp4 in a folder named  video  next to PrimoGems.py
Linux users: sudo apt install python3-tk

Formulas used
    CT  = completion time
    TAT = CT - AT
    WT  = TAT - BT
    RT  = first start time - AT

Tie-breaking
    FCFS / SJF / SRTF : arrival time, then input order.
    Round Robin       : if a new process arrives at the exact moment a quantum
                        expires, the preempted process is re-queued first
                        (matches the instructor's sample output). This can be
                        switched in the GUI.
"""

import math
import os
import random
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import ttk, messagebox

from scheduler import CPUScheduler      # <- the logic lives in scheduler.py

# Optional: video banner (pip install opencv-python pillow). The app still runs without it.
try:
    import cv2
    from PIL import Image, ImageTk
    HAS_VIDEO, VIDEO_IMPORT_ERR = True, ""
except Exception as _e:                     # ImportError, or a numpy/opencv mismatch
    HAS_VIDEO, VIDEO_IMPORT_ERR = False, str(_e)


# ======================================================================
#  BANNER VIDEO: locate + diagnose
# ======================================================================
VIDEO_FILE = "BgVideo.mp4"
VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")


def find_video():
    """Find the banner video. Tolerant of: folder 'Video'/'videos', any letter case, and the
    hidden double extension Windows creates (BgVideo.mp4.mp4). Returns (path|None, dirs_checked)."""
    here = os.path.dirname(os.path.abspath(__file__))
    roots = [here] + ([os.getcwd()] if os.getcwd() != here else [])
    checked = []
    for r in roots:
        dirs = []
        try:
            for name in sorted(os.listdir(r)):
                if name.lower() in ("video", "videos") and os.path.isdir(os.path.join(r, name)):
                    dirs.append(os.path.join(r, name))
        except OSError:
            pass
        dirs.append(r)
        for d in dirs:
            checked.append(d)
            try:
                files = sorted(os.listdir(d))
            except OSError:
                continue
            for f in files:                                  # best match: bgvideo*.ext
                if f.lower().startswith("bgvideo") and f.lower().endswith(VIDEO_EXTS):
                    return os.path.join(d, f), checked
            if d != r:                                       # else: any video in the video folder
                for f in files:
                    if f.lower().endswith(VIDEO_EXTS):
                        return os.path.join(d, f), checked
    return None, checked


def video_check():
    """python PrimoGems.py --video-check  -> explains why the banner is not playing."""
    print("python         :", sys.executable)
    print("opencv + pillow:", "OK" if HAS_VIDEO else "MISSING  (%s)" % VIDEO_IMPORT_ERR)
    if HAS_VIDEO:
        print("opencv version :", cv2.__version__)
    path, checked = find_video()
    print("folders checked:", *checked, sep="\n    ")
    if not path:
        print("video file     : NOT FOUND  -> put BgVideo.mp4 inside a folder named 'video' next to PrimoGems.py")
        return
    print("video file     :", path, "(%.1f MB)" % (os.path.getsize(path) / 1e6))
    if not HAS_VIDEO:
        print("-> install:  %s -m pip install opencv-python pillow" % sys.executable)
        return
    cap = cv2.VideoCapture(path)
    print("opens          :", cap.isOpened())
    if cap.isOpened():
        v = int(cap.get(cv2.CAP_PROP_FOURCC))
        print("size / fps     : %dx%d @ %.1f" % (cap.get(cv2.CAP_PROP_FRAME_WIDTH),
              cap.get(cv2.CAP_PROP_FRAME_HEIGHT), cap.get(cv2.CAP_PROP_FPS)))
        print("frames         :", int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        print("codec          :", "".join(chr((v >> 8 * i) & 255) for i in range(4)))
        ok, _ = cap.read()
        print("first frame    :", "decoded OK" if ok else "FAILED (codec not supported by opencv)")
        if not ok:
            print("-> re-encode to H.264:  ffmpeg -i BgVideo.mp4 -c:v libx264 -pix_fmt yuv420p -an BgVideo_h264.mp4")
    cap.release()


# ======================================================================
#  THEME  -  black + flame orange (matches BgVideo.mp4), serif headings, typewriter body
# ======================================================================
BG_OUT = "#000000"      # outer frame
BG = "#0b0807"          # main panel (warm black)
BG2 = "#171010"         # raised panel
EDGE = "#4a2a1c"        # thin borders
ACC = "#ec7b3a"         # flame orange (main accent)
ACC_HI = "#ffa46b"      # hover
ACC_D = "#c2501f"       # ember (dividers, shadows)
ACC_BG = "#3a1d12"      # selection tint
GOLD = "#ffc83d"
FLAME = "#ff4a1c"
CYAN = "#4fe3e0"        # tiny accent from the cyan streaks in the art
TXT = "#fbeede"         # cream
DIM = "#a08a7c"
WHITE = "#fff1d6"       # warm white
INK = "#150a06"         # dark text on orange

# flame-themed palette so every process stays readable on the black panel
PID_COLORS = ["#ff9a4d", "#ffd23d", "#4fe3e0", "#ff5a3c", "#ffb4a0", "#f7e3b0",
              "#8fd3ff", "#ff7aa8", "#c8f06a", "#e0a0ff"]

BANNER_H = 200

ALGOS = [("FCFS", "fcfs."), ("SJF", "sjf."), ("SRTF", "srtf."), ("RR", "round robin.")]

# Typewriter-ish monospace first (Linux friendly), then safe fallbacks.
# Tip for a stronger typewriter look on Linux:
#   sudo apt install fonts-freefont-ttf fonts-liberation   (FreeMono / Liberation Mono)
#   or install "Courier Prime" / "Special Elite" from Google Fonts.
MONO_CANDIDATES = ["Courier Prime", "Special Elite", "American Typewriter", "Nimbus Mono PS",
                   "Nimbus Mono L", "FreeMono", "Liberation Mono", "Cousine",
                   "Courier 10 Pitch", "DejaVu Sans Mono", "Menlo", "Consolas", "Courier New"]
SERIF_CANDIDATES = ["Playfair Display", "Cormorant Garamond", "Libre Baskerville", "EB Garamond",
                    "Georgia", "Liberation Serif", "Nimbus Roman", "FreeSerif",
                    "DejaVu Serif", "Times New Roman"]


def pick_font(root, candidates, fallback):
    have = set(tkfont.families(root))
    for c in candidates:
        if c in have:
            return c
    return fallback


def rounded_rect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
           x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


# ======================================================================
#  WIDGET HELPERS  (colors, gradients, buttons)
# ======================================================================
def lerp_color(c1, c2, t):
    """Blend two '#rrggbb' colors. t=0 -> c1, t=1 -> c2."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def gradient_at(stops, t):
    """Color at position t (0..1) along a multi-stop gradient."""
    pos = max(0.0, min(1.0, t)) * (len(stops) - 1)
    i = min(int(pos), len(stops) - 2)
    return lerp_color(stops[i], stops[i + 1], pos - i)


def gradient_bar(parent, width, height=3, bg=BG, stops=(FLAME, ACC, GOLD)):
    """Thin flame-gradient line (used under headings)."""
    c = tk.Canvas(parent, width=width, height=height, bg=bg, highlightthickness=0)
    n = max(width // 4, 2)
    for i in range(n):
        c.create_rectangle(i * width / n, 0, (i + 1) * width / n + 1, height,
                           fill=gradient_at(stops, i / (n - 1)), outline="")
    return c


def _bind_wheel_scroll(widget, axis="vertical"):
    def scroll(direction, shift=False):
        horizontal = axis == "horizontal" or (axis == "both" and shift)
        if horizontal:
            widget.xview_scroll(direction, "units")
        else:
            widget.yview_scroll(direction, "units")
        return "break"

    def on_wheel(event):
        units = max(1, abs(event.delta) // 120)
        direction = -units if event.delta > 0 else units
        return scroll(direction, bool(event.state & 0x0001))

    widget.bind("<MouseWheel>", on_wheel)
    widget.bind("<Button-4>", lambda _event: scroll(-1))
    widget.bind("<Button-5>", lambda _event: scroll(1))


class Pill(tk.Canvas):
    """Rounded button.  kind='ghost' = dark with an ember outline that lights up on hover,
    kind='solid' = filled.  set_active(True) turns a ghost pill solid (nav / algorithm tabs)."""

    def __init__(self, master, text, command, font, parent_bg=BG, kind="ghost", accent=ACC,
                 padx=18, height=28):
        w = tkfont.Font(font=font).measure(text) + 2 * padx
        super().__init__(master, width=w, height=height, bg=parent_bg,
                         highlightthickness=0, cursor="hand2")
        self.kind, self.accent, self.command = kind, accent, command
        self.active = self.hover = False
        self.shape = rounded_rect(self, 1, 1, w - 1, height - 1, min(10, height // 2),
                                  fill=BG2, outline=accent)
        self.label = self.create_text(w / 2, height / 2, text=text, font=font)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self.command())
        self._paint()

    def _set_hover(self, on):
        self.hover = on
        self._paint()

    def _paint(self):
        if self.kind == "solid" or self.active:
            fill = lerp_color(self.accent, WHITE, 0.3) if self.hover else self.accent
            self.itemconfig(self.shape, fill=fill, outline=fill)
            self.itemconfig(self.label, fill=INK)
        else:
            self.itemconfig(self.shape, fill=ACC_BG if self.hover else BG2,
                            outline=self.accent if self.hover else lerp_color(self.accent, BG, 0.45))
            self.itemconfig(self.label, fill=lerp_color(self.accent, WHITE, 0.35) if self.hover
                            else self.accent)

    def set_active(self, on):
        self.active = on
        self._paint()


# ======================================================================
#  PrimoGems GUI (calls CPUScheduler from scheduler.py; holds no scheduling logic)
# ======================================================================
class PrimoGems(tk.Tk):
    PAGES = [("begin", "begin."), ("gantt", "gantt."), ("trace", "trace."),
             ("compare", "compare."), ("history", "history."), ("about", "about.")]

    def __init__(self):
        super().__init__()
        self.title("PrimoGems - CPU Scheduling Simulator")
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Image", "PTicon.png")
        if HAS_VIDEO:
            with Image.open(icon_path) as icon:
                resampling = getattr(Image, "Resampling", Image)
                icon.thumbnail((512, 512), resampling.LANCZOS)
                self.app_icon = ImageTk.PhotoImage(icon)
        else:
            self.app_icon = tk.PhotoImage(file=icon_path)
            scale = max(1, (max(self.app_icon.width(), self.app_icon.height()) + 511) // 512)
            if scale > 1:
                self.app_icon = self.app_icon.subsample(scale, scale)
        self.iconphoto(True, self.app_icon)
        self.geometry("1200x880")
        self.minsize(1100, 780)
        self.resizable(False, False)
        self.configure(bg=BG_OUT)
        self.protocol("WM_DELETE_WINDOW", self._close)

        self.MONO = pick_font(self, MONO_CANDIDATES, "Courier")
        self.SERIF = pick_font(self, SERIF_CANDIDATES, "Times")

        self.sched = CPUScheduler()          # <- all logic lives in scheduler.py
        self.procs, self.results, self.anim_job = [], None, None
        self.colors = {}
        self.history = []
        self.algo = tk.StringVar(value="FCFS")
        self.quantum = tk.StringVar(value="3")
        self.rr_pre = tk.BooleanVar(value=True)
        self.status_msg = "system online. load a process set and press execute."
        self._fx_t, self._fx_err = 0, False
        self.embers, self.glow_items = [], []
        self.divider, self.div_band, self.div_x = None, None, 0
        self.about_emote_cap = None
        self.about_emote_job = None
        self.about_emote_photo = None
        self.about_emote_label = None

        self._styles()
        shell = tk.Frame(self, bg=BG, highlightthickness=1, highlightbackground=EDGE)
        shell.pack(fill="both", expand=True, padx=16, pady=14)
        self._nav(shell)
        self._banner(shell)
        self._divider(shell)
        self._footer(shell)          # packed to bottom before the pages so it stays visible
        self.container = tk.Frame(shell, bg=BG)
        self.container.pack(fill="both", expand=True)

        self.pages, self.nav_pills = {}, {}
        self._build_begin()
        self._build_gantt()
        self._build_trace()
        self._build_compare()
        self._build_history()
        self._build_about()
        self._style_nav_active("begin")
        self.pages["begin"].pack(fill="both", expand=True)
        self.current_page = "begin"
        self.select_algo("FCFS", refresh=False)
        self.load_sample()
        self.set_status("system online. load a process set and press execute."
                        if self.vid is not None else "banner video NOT playing - see top of window")
        self.after(80, self._fx_tick)

    # ------------------------------------------------------------ fonts
    def mono(self, size=10, style=""):
        return (self.MONO, size, style) if style else (self.MONO, size)

    def serif(self, size=18, style=""):
        return (self.SERIF, size, style) if style else (self.SERIF, size)

    # ------------------------------------------------------------ styles
    def _styles(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("L.Treeview", background=BG2, fieldbackground=BG2, foreground=TXT,
                    rowheight=27, borderwidth=0, font=self.mono(10))
        s.configure("L.Treeview.Heading", background=BG, foreground=ACC, relief="flat",
                    borderwidth=0, font=self.mono(10, "bold"))
        s.map("L.Treeview", background=[("selected", ACC_BG)], foreground=[("selected", WHITE)])
        s.map("L.Treeview.Heading", background=[("active", BG)])
    # ------------------------------------------------------------ nav
    def _nav(self, shell):
        bar = tk.Frame(shell, bg=BG)
        bar.pack(fill="x", padx=22, pady=(14, 10))
        self.nav_bar = bar
        self._nav_tmp = {}
        for key, label in self.PAGES:
            p = Pill(bar, label, lambda k=key: self.show_page(k), self.mono(10), parent_bg=BG,
                     padx=26, height=26)
            p.pack(side="left", padx=(0, 12))
            self._nav_tmp[key] = p

    def _style_nav_active(self, key):
        for k, p in self._nav_tmp.items():
            p.set_active(k == key)

    def show_page(self, key):
        for k, f in self.pages.items():
            f.pack_forget()
        if key in ("begin", "about"):
            if not self.banner.winfo_manager():
                self.divider.pack(fill="x", padx=22, before=self.container)
                self.banner.pack(fill="x", padx=22, before=self.divider)
        else:
            self.banner.pack_forget()
            self.divider.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.current_page = key
        self._style_nav_active(key)
        self.update_idletasks()
        if key == "about" and self.about_emote_cap is not None:
            if self.about_emote_job is None:
                self._animate_about_emote()
        elif self.about_emote_job is not None:
            self.after_cancel(self.about_emote_job)
            self.about_emote_job = None
        with self._video_lock:
            self._video_target = (
                (max(self.banner.winfo_width(), 0) if key in ("begin", "about") else 0),
                BANNER_H)
        if key == "gantt" and self.results:
            self.show_result(self.algo.get(), animate=False)
        if key == "compare" and self.results:
            self.show_compare()

    # ------------------------------------------------------------ banner (video)
    def _banner(self, shell):
        c = tk.Canvas(shell, height=BANNER_H, bg=INK, highlightthickness=0)
        c.pack(fill="x", padx=22)
        self.banner = c
        self._banner_resize_job = None
        c.bind("<Configure>", self._schedule_banner_redraw)
        self.vid, self.vid_item, self.vid_photo, self.vid_note = None, None, None, ""
        self.vid_delay = 33
        self._video_lock = threading.Lock()
        self._video_stop = threading.Event()
        self._video_thread = None
        self._video_frame = None
        self._video_error = None
        self._video_target = (1200, BANNER_H)
        self._open_video()
        self._tick_job = self.after(150, self._tick) if self.vid is not None else None

    def _open_video(self):
        self.vid_fail = 0
        if not HAS_VIDEO:
            self.vid_note = ("opencv/pillow is not installed for THIS python.  run:  & '%s' -m pip "
                             "install opencv-python pillow   (%s)" % (sys.executable, VIDEO_IMPORT_ERR))
        else:
            path, _ = find_video()
            if path is None:
                self.vid_note = ("BgVideo.mp4 not found.  put it in a folder named 'video' next to "
                                 "PrimoGems.py  (run  python PrimoGems.py --video-check  for details)")
            else:
                cap = cv2.VideoCapture(path)
                ok = cap.isOpened() and cap.read()[0]          # prove a frame really decodes
                if ok:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    self.vid = cap
                    self.vid_delay = max(15, int(1000 / min(cap.get(cv2.CAP_PROP_FPS) or 30.0, 30.0)))
                    self._video_thread = threading.Thread(
                        target=self._decode_video, args=(cap,), daemon=True)
                    self._video_thread.start()
                    print("[PrimoGems] banner video:", path)
                    return
                cap.release()
                self.vid_note = ("found %s but opencv cannot decode it (usually an H.265/HEVC codec).  "
                                 "re-encode:  ffmpeg -i BgVideo.mp4 -c:v libx264 -pix_fmt yuv420p -an "
                                 "BgVideo_h264.mp4" % os.path.basename(path))
        print("[PrimoGems] banner video NOT playing:", self.vid_note)

    def _decode_video(self, cap):
        """Decode and prepare frames off the Tk event loop; publish only the newest frame."""
        try:
            frame_interval = self.vid_delay / 1000.0
            while not self._video_stop.is_set():
                with self._video_lock:
                    w, h = self._video_target
                if w <= 10:
                    self._video_stop.wait(frame_interval)
                    continue
                started = time.monotonic()
                ok, frame = cap.read()
                if not ok:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, frame = cap.read()
                if not ok:
                    raise RuntimeError("frame decode failed")

                fh, fw = frame.shape[:2]
                scale = max(w / fw, h / fh)
                nw, nh = int(fw * scale) + 1, int(fh * scale) + 1
                frame = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_AREA)
                y0, x0 = int((nh - h) * 0.3), (nw - w) // 2
                frame = frame[y0:y0 + h, x0:x0 + w]
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                with self._video_lock:
                    self._video_frame = frame

                remaining = frame_interval - (time.monotonic() - started)
                self._video_stop.wait(max(0, remaining))
        except Exception as ex:
            with self._video_lock:
                self._video_error = ex
        finally:
            cap.release()

    def _tick(self):
        """Refresh visible video frames, pausing playback work while the banner is hidden."""
        t0 = time.monotonic()
        visible = self.banner.winfo_ismapped()
        try:
            if visible:
                self._show_next_frame()
        except Exception as ex:                       # never let the banner crash or stop the app
            print("[PrimoGems] banner video error:", repr(ex))
            self._video_stop.set()
            self.vid, self.vid_item = None, None
            self.vid_note = "banner video stopped: %r" % (ex,)
            self._draw_banner()
        finally:
            if self.vid is not None:
                elapsed = int((time.monotonic() - t0) * 1000)
                delay = max(1, self.vid_delay - elapsed) if visible else 200
                self._tick_job = self.after(delay, self._tick)

    def _show_next_frame(self):
        if self.vid is None:
            return
        if self._banner_resize_job is not None:
            return
        c = self.banner
        w, h = c.winfo_width(), BANNER_H
        if w <= 10:
            return
        if self.vid_item is None:                     # canvas not drawn yet -> create the image item
            self._draw_banner()
        with self._video_lock:
            self._video_target = (w, h)
            frame = self._video_frame
            error = self._video_error
        if error is not None:
            raise RuntimeError("frame decode failed: %s" % error)
        if frame is None:
            return
        img = Image.fromarray(frame)
        if self.vid_photo is None:
            self.vid_photo = ImageTk.PhotoImage(img)
            c.itemconfig(self.vid_item, image=self.vid_photo)
        else:
            self.vid_photo.paste(img)
        if not getattr(self, "_logged_first", False):
            self._logged_first = True
            print("[PrimoGems] first banner frame drawn (%dx%d)" % (w, h))
            self.set_status("banner video playing.")

    def _close(self):
        self._video_stop.set()
        if self.about_emote_job is not None:
            self.after_cancel(self.about_emote_job)
        if self.about_emote_cap is not None:
            self.about_emote_cap.release()
        if self._video_thread is not None:
            self._video_thread.join(timeout=1.0)
        self.destroy()

    def _outlined(self, c, x, y, text, font, fill, anchor="w", outline="#000000", r=2):
        """Text with a black outline so it stays readable on top of the video."""
        for dx in (-r, 0, r):
            for dy in (-r, 0, r):
                if dx or dy:
                    c.create_text(x + dx, y + dy, text=text, font=font, fill=outline, anchor=anchor)
        return c.create_text(x, y, text=text, font=font, fill=fill, anchor=anchor)

    def _schedule_banner_redraw(self, _=None):
        if self._banner_resize_job is not None:
            self.after_cancel(self._banner_resize_job)
        self._banner_resize_job = self.after(100, self._finish_banner_resize)

    def _finish_banner_resize(self):
        self._banner_resize_job = None
        self._draw_banner()

    def _draw_banner(self, _=None):
        if self._banner_resize_job is not None:
            self.after_cancel(self._banner_resize_job)
            self._banner_resize_job = None
        c = self.banner
        c.delete("all")
        w, h = c.winfo_width(), BANNER_H
        if self.vid is not None:
            self.vid_item = c.create_image(0, 0, anchor="nw")     # frames land here (see _tick)
            self.vid_photo = None
        else:
            self._fallback_art(c, w, h)
        # rising embers
        self.embers = []
        for _ in range(26):
            sz = random.choice((2, 2, 3, 4))
            x, y = random.uniform(0, max(w, 10)), random.uniform(0, h)
            item = c.create_oval(x, y, x + sz, y + sz, outline="",
                                 fill=random.choice((ACC, GOLD, FLAME, "#ffd9a0")))
            self.embers.append([item, random.uniform(0.6, 2.0), random.uniform(0, 6.28), sz])
        # title: ember glow (pulses) + black outline + warm white
        big = self.serif(54, "bold")
        self.glow_items = [c.create_text(26 + dx, h - 68 + dy, text="PrimoGems", font=big,
                                         fill=ACC_D, anchor="w") for dx, dy in ((6, 7), (3, 4))]
        self._outlined(c, 26, h - 68, "PrimoGems", big, WHITE, r=2)
        self._outlined(c, 30, h - 22, "cpu scheduling simulator   ·   fcfs / sjf / srtf / round robin",
                       self.mono(10, "bold"), GOLD, r=1)
        self._outlined(c, w - 16, 14, "pt101 // topic 2", self.mono(9, "bold"), GOLD, anchor="ne", r=1)

    def _fallback_art(self, c, w, h):
        """Shown when video/BgVideo.mp4 / opencv is missing: ember noise + flame strokes."""
        c.create_rectangle(0, 0, w, h, fill="#14090a", outline="")
        rnd = random.Random(7)
        for _ in range(int(w * h / 240)):
            x, y, sz = rnd.randint(0, w), rnd.randint(0, h), rnd.choice((1, 1, 2))
            c.create_rectangle(x, y, x + sz, y + sz, outline="",
                               fill=rnd.choice(("#3a1a10", "#5a2512", ACC_D, "#240f0b")))
        c.create_polygon(w - 360, 0, w - 270, 0, w - 140, h, w - 230, h, fill=FLAME, outline="")
        c.create_polygon(w - 250, 0, w - 225, 0, w - 90, h, w - 115, h, fill=GOLD, outline="")
        c.create_polygon(w - 90, 0, w, 0, w, 140, w - 50, 70, fill=ACC, outline="")
        c.create_polygon(0, 140, 110, h, 0, h, fill=CYAN, outline="")
        if self.vid_note:
            c.create_rectangle(0, 0, w, 62, fill="#000000", stipple="gray50", outline="")
            c.create_text(16, 10, anchor="nw", width=max(w - 40, 200), fill=GOLD, font=self.mono(10, "bold"),
                          text="banner video not playing:  " + self.vid_note)

    # ------------------------------------------------------------ flame divider + effects
    def _divider(self, shell):
        d = tk.Canvas(shell, height=5, bg=BG, highlightthickness=0)
        d.pack(fill="x", padx=22)
        d.bind("<Configure>", self._draw_divider)
        self.divider = d

    def _draw_divider(self, _=None):
        d = self.divider
        d.delete("all")
        w = max(d.winfo_width(), 10)
        n = max(w // 6, 2)
        stops = (FLAME, ACC, GOLD, ACC, FLAME)
        for i in range(n):
            d.create_rectangle(i * w / n, 0, (i + 1) * w / n + 1, 5,
                               fill=gradient_at(stops, i / (n - 1)), outline="")
        self.div_band = d.create_rectangle(-120, 0, -30, 5, fill=WHITE, stipple="gray50", outline="")

    def _fx_tick(self):
        """Animate visible banner effects; the About emote has its own frame timer."""
        self._fx_t += 1
        t = self._fx_t
        visible = self.current_page in ("begin", "about")
        try:
            if visible:
                c = self.banner
                w = max(c.winfo_width(), 10)
                for e in self.embers:
                    item, speed, phase, sz = e
                    c.move(item, math.sin(phase + t * 0.08) * 0.9, -speed)
                    if c.coords(item)[1] < -8:
                        nx = random.uniform(0, w)
                        c.coords(item, nx, BANNER_H + 4, nx + sz, BANNER_H + 4 + sz)
                if self.glow_items:
                    col = lerp_color(ACC_D, FLAME, 0.5 + 0.5 * math.sin(t * 0.09))
                    for g in self.glow_items:
                        c.itemconfig(g, fill=col)
                if self.div_band is not None:
                    self.div_x = (self.div_x + 8) % (self.divider.winfo_width() + 260)
                    x = self.div_x - 120
                    self.divider.coords(self.div_band, x, 0, x + 90, 5)
        except Exception as ex:
            if not self._fx_err:
                print("[PrimoGems] effects paused:", repr(ex))
                self._fx_err = True
        finally:
            self.after(50 if visible else 250, self._fx_tick)

    # ------------------------------------------------------------ footer
    def _footer(self, shell):
        f = tk.Canvas(shell, height=28, bg=BG, highlightthickness=0)
        f.pack(side="bottom", fill="x", padx=22, pady=(0, 12))
        f.bind("<Configure>", self._draw_footer)
        self.footer = f

    def _draw_footer(self, _=None):
        f = self.footer
        f.delete("all")
        w = f.winfo_width()
        x0 = int(w * 0.36)
        f.create_text(2, 14, anchor="w", fill=DIM, font=self.mono(8),
                      text="PrimoGems v1.0  ·  pt101 final project  ·  batangas state university")
        f.create_polygon(x0 + 16, 2, w, 2, w, 26, x0, 26, fill=ACC, outline="")
        msg = self.status_msg
        maxc = max(10, int((w - x0 - 50) / 7))
        if len(msg) > maxc:
            msg = msg[:maxc - 1] + "…"
        f.create_text(x0 + 30, 14, anchor="w", fill=INK, font=self.mono(9, "bold"),
                      text="▸  " + msg)

    def set_status(self, msg, _color=None):
        self.status_msg = msg
        if hasattr(self, "footer"):
            self._draw_footer()

    # ------------------------------------------------------------ small ui bits
    def heading(self, parent, text, caption=None):
        box = tk.Frame(parent, bg=BG)
        box.pack(fill="x", pady=(0, 8))
        tk.Label(box, text=text, bg=BG, fg=ACC, font=self.serif(20, "italic"),
                 anchor="w").pack(fill="x")
        gradient_bar(box, 96, 2).pack(anchor="w", pady=(1, 4))
        if caption:
            tk.Label(box, text=caption, bg=BG, fg=DIM, font=self.mono(9),
                     anchor="w").pack(fill="x")
        return box

    def entry(self, parent, var=None, width=8):
        return tk.Entry(parent, textvariable=var, width=width, bg=BG2, fg=TXT,
                        insertbackground=ACC, relief="flat", justify="center",
                        font=self.mono(12), highlightthickness=1,
                        highlightbackground=EDGE, highlightcolor=ACC)

    def tree(self, parent, cols, heads, widths, height=None, anchors=None):
        wrap = tk.Frame(parent, bg=BG2, highlightthickness=1, highlightbackground=EDGE)
        kw = {"height": height} if height else {}
        t = ttk.Treeview(wrap, columns=cols, show="headings", style="L.Treeview", **kw)
        for c in cols:
            t.heading(c, text=heads[c])
            t.column(c, anchor=(anchors or {}).get(c, "center"), width=widths[c])
        _bind_wheel_scroll(t)
        t.pack(side="left", fill="both", expand=True)
        return wrap, t

    def _page(self, key):
        f = tk.Frame(self.container, bg=BG)
        self.pages[key] = f
        return f

    # ============================================================ PAGE: begin.
    def _build_begin(self):
        pg = self._page("begin")
        left = tk.Frame(pg, bg=BG, width=360)
        left.pack(side="left", fill="y", padx=(28, 18), pady=18)
        left.pack_propagate(False)
        tk.Frame(pg, bg=ACC_D, width=1).pack(side="left", fill="y", pady=26)
        right = tk.Frame(pg, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(24, 28), pady=18)

        # --- left: quantum + execute
        self.heading(left, "time quantum.", "the slice each process gets in round robin")
        qrow = tk.Frame(left, bg=BG)
        qrow.pack(fill="x", pady=(0, 6))
        tk.Label(qrow, text="q =", bg=BG, fg=TXT, font=self.mono(12)).pack(side="left")
        self.entry(qrow, self.quantum, 5).pack(side="left", padx=10)
        tk.Checkbutton(left, text="on a tie, re-queue the preempted\nprocess first (matches the guideline)",
                       variable=self.rr_pre, bg=BG, fg=DIM, selectcolor=BG2,
                       activebackground=BG, activeforeground=ACC, justify="left",
                       font=self.mono(9), anchor="w", highlightthickness=0).pack(fill="x", pady=(2, 26))

        self.heading(left, "ready?", "every algorithm runs at once; flip between them on gantt.")
        Pill(left, "run simulation", self.execute, self.mono(12, "bold"),
             kind="solid", accent=ACC, padx=42, height=40).pack(anchor="w", pady=(6, 0))
        tk.Label(left, bg=BG, fg=DIM, font=self.mono(9), justify="left", anchor="w",
                 text="\nstep 1  fill in / load processes\nstep 2  press execute\n"
                      "step 3  read gantt, trace, compare").pack(fill="x")

        # --- right: processes
        self.heading(right, "processes.", "pid · arrival time · burst time")
        erow = tk.Frame(right, bg=BG)
        erow.pack(fill="x")
        self.e_pid, self.e_at, self.e_bt = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for lbl, var in (("pid", self.e_pid), ("arrival", self.e_at), ("burst", self.e_bt)):
            col = tk.Frame(erow, bg=BG)
            col.pack(side="left", padx=(0, 12))
            tk.Label(col, text=lbl, bg=BG, fg=DIM, font=self.mono(9)).pack(anchor="w")
            self.entry(col, var, 8).pack(ipady=3)
        brow = tk.Frame(erow, bg=BG)
        brow.pack(side="left", padx=(8, 0), anchor="s")
        for txt, cmd, kind, acc in (("add.", self.add_proc, "solid", ACC),
                                    ("update.", self.update_proc, "ghost", GOLD),
                                    ("remove.", self.remove_proc, "ghost", FLAME)):
            Pill(brow, txt, cmd, self.mono(10), kind=kind, accent=acc, padx=16,
                 height=28).pack(side="left", padx=(0, 8))

        wrap, self.ptree = self.tree(right, ("pid", "at", "bt"), {"pid": "pid", "at": "arrival", "bt": "burst"},
                                     {"pid": 120, "at": 120, "bt": 120}, height=10)
        wrap.pack(fill="both", expand=True, pady=12)
        self.ptree.bind("<<TreeviewSelect>>", self.on_select_proc)
        b2 = tk.Frame(right, bg=BG)
        b2.pack(fill="x")
        for txt, cmd in (("sample.", self.load_sample), ("random.", self.load_random),
                         ("clear.", self.clear_procs)):
            Pill(b2, txt, cmd, self.mono(10), padx=18, height=28).pack(side="left", padx=(0, 8))

    # ============================================================ PAGE: gantt.
    def _build_gantt(self):
        pg = self._page("gantt")
        body = tk.Frame(pg, bg=BG)
        body.pack(fill="both", expand=True, padx=28, pady=18)
        top = tk.Frame(body, bg=BG)
        top.pack(fill="x")
        self.lbl_algo = tk.Label(top, text="awaiting execution.", bg=BG, fg=ACC, anchor="w",
                                 font=self.serif(22, "italic"))
        self.lbl_algo.pack(side="left")
        prow = tk.Frame(top, bg=BG)
        prow.pack(side="right")
        self.algo_pills = {}
        for key, label in ALGOS:
            p = Pill(prow, label, lambda k=key: self.select_algo(k), self.mono(10), padx=16, height=26)
            p.pack(side="left", padx=(8, 0))
            self.algo_pills[key] = p

        tk.Label(body, text="timeline.", bg=BG, fg=DIM, font=self.mono(9),
                 anchor="w").pack(fill="x", pady=(10, 2))
        gf = tk.Frame(body, bg=BG)
        gf.pack(fill="x")
        self.gc = tk.Canvas(gf, height=118, bg=BG2, highlightthickness=1,
                            highlightbackground=EDGE)
        _bind_wheel_scroll(self.gc, "horizontal")
        self.gc.pack(fill="x")

        tk.Label(body, text="per-process metrics.     tat = ct − at   ·   wt = tat − bt   ·   rt = first start − at",
                 bg=BG, fg=DIM, font=self.mono(9), anchor="w").pack(fill="x", pady=(12, 2))
        cols = ("pid", "at", "bt", "ct", "tat", "wt", "rt")
        wrap, self.rtree = self.tree(body, cols, {c: c for c in cols}, {c: 90 for c in cols})
        wrap.pack(fill="both", expand=True)

        self.chips = tk.Frame(body, bg=BG)
        self.chips.pack(fill="x", pady=(12, 0))
        self.stat_vals = {}
        for key, txt in (("tat", "avg tat"), ("wt", "avg wt"), ("rt", "avg rt"), ("ctx", "ctx switches")):
            card = tk.Frame(self.chips, bg=BG2, highlightthickness=1, highlightbackground=ACC_D)
            card.pack(side="left", padx=(0, 12), ipadx=14, ipady=3)
            tk.Label(card, text=txt, bg=BG2, fg=DIM, font=self.mono(8)).pack(anchor="w", padx=6)
            v = tk.Label(card, text="––", bg=BG2, fg=GOLD, font=self.serif(22, "bold"))
            v.pack(anchor="w", padx=6)
            self.stat_vals[key] = v

    # ============================================================ PAGE: trace.
    def _build_trace(self):
        pg = self._page("trace")
        body = tk.Frame(pg, bg=BG)
        body.pack(fill="both", expand=True, padx=28, pady=18)
        self.heading(body, "round robin trace.")
        self.lbl_rr = tk.Label(body, text="execute a simulation to see every quantum.",
                               bg=BG, fg=DIM, font=self.mono(9), anchor="w")
        self.lbl_rr.pack(fill="x", pady=(0, 8))
        lcols = ("n", "time", "pid", "ran", "rem", "queue")
        heads = {"n": "#", "time": "time slice", "pid": "running", "ran": "ran",
                 "rem": "remaining bt", "queue": "ready queue (after slice)"}
        widths = {"n": 50, "time": 130, "pid": 100, "ran": 70, "rem": 150, "queue": 360}
        wrap, self.ltree = self.tree(body, lcols, heads, widths, anchors={"queue": "w"})
        wrap.pack(fill="both", expand=True)

    # ============================================================ PAGE: compare.
    def _build_compare(self):
        pg = self._page("compare")
        body = tk.Frame(pg, bg=BG)
        body.pack(fill="both", expand=True, padx=28, pady=18)
        self.heading(body, "compare all.", "averages for every algorithm  (* = best in column)")
        ccols = ("algo", "tat", "wt", "rt", "ctx", "end")
        heads = {"algo": "algorithm", "tat": "avg tat", "wt": "avg wt", "rt": "avg rt",
                 "ctx": "ctx switches", "end": "finish time"}
        wrap, self.ctree = self.tree(body, ccols, heads, {c: 120 if c != "algo" else 220 for c in ccols},
                                     height=4)
        wrap.pack(fill="x")
        tk.Label(body, text="timelines.", bg=BG, fg=DIM, font=self.mono(9),
                 anchor="w").pack(fill="x", pady=(10, 2))
        cvf = tk.Frame(body, bg=BG)
        cvf.pack(fill="both", expand=True)
        self.cc = tk.Canvas(cvf, bg=BG2, highlightthickness=1, highlightbackground=EDGE,
                            height=380)
        _bind_wheel_scroll(self.cc, "both")
        self.cc.pack(side="left", fill="both", expand=True)
        text_frame = tk.Frame(body, bg=BG)
        text_frame.pack(fill="x")
        self.txt = tk.Text(text_frame, height=9, bg=BG2, fg=TXT, relief="flat", wrap="word",
                           font=self.mono(10), highlightthickness=1,
                           highlightbackground=EDGE, padx=12, pady=8)
        _bind_wheel_scroll(self.txt)
        self.txt.pack(side="left", fill="both", expand=True)
        self.txt.tag_configure("h", foreground=ACC, font=self.serif(15, "italic"))
        self.txt.tag_configure("b", foreground=WHITE, font=self.mono(10, "bold"))
        self.txt.tag_configure("d", foreground=DIM)
        self.txt.tag_configure("n", foreground=TXT)
        self.txt.configure(state="disabled")

    # ============================================================ PAGE: history.
    def _build_history(self):
        pg = self._page("history")
        body = tk.Frame(pg, bg=BG)
        body.pack(fill="both", expand=True, padx=28, pady=18)
        self.heading(body, "run history.",
                     "completed simulations from this app session; select one to reopen its results")

        cols = ("run", "time", "processes", "quantum", "tie")
        heads = {"run": "run", "time": "completed", "processes": "processes",
                 "quantum": "quantum", "tie": "round robin tie rule"}
        widths = {"run": 80, "time": 220, "processes": 140,
                  "quantum": 120, "tie": 300}
        wrap, self.history_tree = self.tree(body, cols, heads, widths)
        wrap.pack(fill="both", expand=True, pady=(0, 14))
        self.history_tree.bind("<Double-1>", lambda _event: self.open_history_run())

        actions = tk.Frame(body, bg=BG)
        actions.pack(fill="x")
        Pill(actions, "view selected run.", self.open_history_run, self.mono(10),
             kind="solid", padx=20, height=30).pack(side="left", padx=(0, 10))
        Pill(actions, "edit selected.", self.edit_history_run, self.mono(10),
             accent=GOLD, padx=20, height=30).pack(side="left", padx=(0, 10))
        Pill(actions, "delete selected.", self.delete_history_run, self.mono(10),
             accent=FLAME, padx=20, height=30).pack(side="left")

    # ============================================================ PAGE: about.
    def _build_about(self):
        pg = self._page("about")
        left = tk.Frame(pg, bg=BG)
        left.pack(side="left", fill="both", expand=True, padx=(36, 20), pady=26)
        tk.Frame(pg, bg=ACC_D, width=1).pack(side="left", fill="y", pady=30)
        right = tk.Frame(pg, bg=BG, width=470)
        right.pack(side="left", fill="y", padx=(26, 36), pady=26)
        right.pack_propagate(False)

        t = tk.Text(left, bg=BG, fg=TXT, relief="flat", wrap="word", height=14,
                    font=self.mono(11), highlightthickness=0, spacing1=0, spacing2=2, cursor="arrow")
        t.pack(fill="both", expand=True)
        t.tag_configure("chip", background=ACC, foreground=INK, font=self.mono(10, "bold"))
        t.tag_configure("hl", foreground=ACC, font=self.mono(11, "bold"))
        t.tag_configure("small", font=self.mono(9), foreground=TXT, spacing1=2)
        t.tag_configure("section", foreground=ACC, font=self.mono(10, "bold"),
                        spacing1=8, spacing3=2)
        t.insert("end", " PrimoGems ", "chip")
        t.insert("end", ", ——  a cpu scheduling simulator built for ")
        t.insert("end", "pt101", "hl")
        t.insert("end", " platform technologies. it simulates ")
        t.insert("end", "fcfs, sjf, srtf", "hl")
        t.insert("end", " and ")
        t.insert("end", "round robin", "hl")
        t.insert("end", " on any process set you give it. no hard-coded outputs, every number "
                        "is computed live. read the formulas below before the oral defense.\n\n")
        for formula, meaning in (
                ("  tat = ct − at  ", "total time from arrival until completion"),
                ("  wt = tat − bt  ", "time spent waiting for the cpu"),
                ("  rt = first start − at  ", "delay before the first cpu response"),
                ("  ct = finish time  ", "the time a process completes")):
            t.insert("end", formula, "chip")
            t.insert("end", "  " + meaning + "\n", "small")
        t.insert("end", "  at = arrival time; bt = cpu burst duration\n", "small")
        t.insert("end", "algorithm quick guide\n", "section")
        for name, description in (
                ("fcfs", "runs ready processes in arrival order."),
                ("sjf", "chooses the ready process with the shortest burst."),
                ("srtf", "preempts when another process has less time remaining."),
                ("round robin", "rotates ready processes after each time quantum.")):
            t.insert("end", "  " + name + "  ", "hl")
            t.insert("end", description + "\n")
        t.insert("end", "where to explore\n", "section")
        t.insert("end", "  gantt  ", "hl")
        t.insert("end", "shows the execution timeline and idle periods.\n")
        t.insert("end", "  trace  ", "hl")
        t.insert("end", "shows round robin slices and the ready queue.\n")
        t.insert("end", "  compare  ", "hl")
        t.insert("end", "compares all four algorithms on the same process set.\n")
        t.insert("end", "  history  ", "hl")
        t.insert("end", "keeps completed runs for this app session.\n")
        t.insert("end", "group: ", "hl")
        t.insert("end", "\n1. Andrei Balolong")
        t.insert("end", "\n2. Princess Panganiban")
        t.insert("end", "\n3. April Gutierrez")
        t.insert("end", "\n4. Ethan Bonado")

        t.configure(state="disabled")

        row = tk.Frame(right, bg=BG)
        row.pack(anchor="w")
        tk.Label(row, text="established", bg=BG, fg=WHITE, font=self.serif(28)).pack(side="left")
        tk.Label(row, text="  2026.", bg=BG, fg=ACC, font=self.serif(28, "italic")).pack(side="left")
        hero = tk.Frame(right, bg=BG)
        hero.pack(fill="x", pady=(4, 8))
        self.about_emote_label = tk.Label(hero, bg=BG)
        self.about_emote_label.pack(side="left", anchor="n")
        self._open_about_emote()
        rules = tk.Frame(hero, bg=BG)
        rules.pack(side="left", fill="both", expand=True, padx=(14, 0))
        tk.Label(rules, bg=BG, fg=TXT, font=self.mono(9), justify="left", anchor="nw",
                 wraplength=230,
                 text="tie rules: FCFS, SJF and SRTF choose by arrival time, then input order. "
                      "RR requeues the interrupted process first when another arrives as its "
                      "quantum expires. Idle CPU time appears as a dashed block.").pack(fill="x")
        tk.Label(right, text="learn the scheduling algorithms.", bg=BG, fg=ACC,
                 font=self.mono(10, "bold"), anchor="w").pack(anchor="w", pady=(2, 2))
        tk.Label(right, text="external references · opens in your browser", bg=BG, fg=DIM,
                 font=self.mono(8), anchor="w").pack(anchor="w", pady=(0, 2))
        resources = (
            ("fcfs — first come, first served",
             "https://www.geeksforgeeks.org/dsa/first-come-first-serve-cpu-scheduling-non-preemptive/",
             "Runs processes in arrival order."),
            ("sjf — shortest job first",
             "https://www.geeksforgeeks.org/operating-systems/shortest-job-first-or-sjf-cpu-scheduling/",
             "Chooses the shortest available burst."),
            ("srtf — shortest remaining time first",
             "https://www.geeksforgeeks.org/dsa/shortest-remaining-time-first-preemptive-sjf-scheduling-algorithm/",
             "Preemptive SJF; picks the least remaining time."),
            ("round robin scheduling",
             "https://www.geeksforgeeks.org/operating-systems/round-robin-scheduling-in-operating-system/",
             "Shares CPU time using a fixed quantum."),
            ("cpu scheduling overview",
             "https://www.geeksforgeeks.org/operating-systems/cpu-scheduling-in-operating-systems/",
             "Compare common policies and scheduling criteria."),
        )
        resource_grid = tk.Frame(right, bg=BG)
        resource_grid.pack(fill="x")
        resource_grid.grid_columnconfigure(0, weight=1)
        resource_grid.grid_columnconfigure(1, weight=1)
        for index, (label, url, description) in enumerate(resources):
            card = tk.Frame(resource_grid, bg=BG)
            card.grid(row=index // 2, column=index % 2, sticky="nw", padx=(0, 8), pady=4)
            link = tk.Label(card, text="↗  " + label, bg=BG, fg=ACC,
                            activeforeground=WHITE, font=self.mono(9, "underline"),
                            cursor="hand2", anchor="w", justify="left", wraplength=180)
            link.pack(anchor="w", fill="x")
            link.bind("<Button-1>", lambda _event, target=url: self._open_about_link(target))
            tk.Label(card, text=description, bg=BG, fg=DIM, font=self.mono(8),
                     anchor="w", justify="left", wraplength=180).pack(anchor="w", fill="x")

    # ============================================================ actions
    def _open_about_emote(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video", "Emote.webm")
        if not HAS_VIDEO:
            self.about_emote_label.config(text="emote needs opencv + pillow", fg=DIM)
            return
        try:
            cap = cv2.VideoCapture(path)
            if not cap.isOpened():
                cap.release()
                raise OSError("Could not open %s" % path)
            self.about_emote_cap = cap
        except (OSError, cv2.error) as ex:
            print("[PrimoGems] About emote unavailable:", repr(ex))
            self.about_emote_label.config(text="emote video unavailable", fg=DIM)

    def _animate_about_emote(self):
        self.about_emote_job = None
        if self.current_page != "about" or self.about_emote_cap is None:
            return
        try:
            ok, frame = self.about_emote_cap.read()
            if not ok:
                self.about_emote_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = self.about_emote_cap.read()
            if not ok:
                raise RuntimeError("Could not decode Emote.webm")
            frame = cv2.resize(frame, (160, 160), interpolation=cv2.INTER_AREA)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            photo = ImageTk.PhotoImage(Image.fromarray(frame), master=self)
            self.about_emote_label.config(image=photo, text="")
            self.about_emote_photo = photo
            self.about_emote_job = self.after(67, self._animate_about_emote)
        except (RuntimeError, tk.TclError, cv2.error) as ex:
            print("[PrimoGems] About emote playback stopped:", repr(ex))
            self.about_emote_cap.release()
            self.about_emote_cap = None
            self.about_emote_label.config(image="", text="emote video unavailable", fg=DIM)

    def _open_about_link(self, url):
        try:
            if not webbrowser.open(url, new=2):
                raise webbrowser.Error("No browser accepted the request.")
        except (webbrowser.Error, OSError) as ex:
            messagebox.showerror("could not open link",
                                 "Please open this learning resource manually:\n%s\n\n%s" % (url, ex),
                                 parent=self)

    def select_algo(self, key, refresh=True):
        self.algo.set(key)
        for k, p in self.algo_pills.items():
            p.set_active(k == key)
        if refresh and self.results:
            self.show_result(key)

    def refresh_ptree(self):
        self.ptree.delete(*self.ptree.get_children())
        for i, p in enumerate(self.procs):
            self.ptree.insert("", "end", iid=str(i), values=(p["pid"], p["at"], p["bt"]))

    def invalidate(self):
        self.results = None
        self.set_status("input changed. press execute to re-run.")

    def _parse_row(self, exclude=None):
        return self.sched.validate_process(self.e_pid.get(), self.e_at.get(), self.e_bt.get(),
                                           self.procs, exclude)

    def _next_pid(self):
        return self.sched.next_pid(self.procs)

    def add_proc(self):
        if not self.e_pid.get().strip():
            self.e_pid.set(self._next_pid())
        try:
            self.procs.append(self._parse_row())
        except ValueError as ex:
            messagebox.showerror("invalid input", str(ex))
            return
        self.refresh_ptree()
        self.e_pid.set(""); self.e_at.set(""); self.e_bt.set("")
        self.invalidate()

    def on_select_proc(self, _=None):
        sel = self.ptree.selection()
        if sel:
            p = self.procs[int(sel[0])]
            self.e_pid.set(p["pid"]); self.e_at.set(p["at"]); self.e_bt.set(p["bt"])

    def update_proc(self):
        sel = self.ptree.selection()
        if not sel:
            messagebox.showinfo("update", "Select a row in the table first.")
            return
        idx = int(sel[0])
        try:
            self.procs[idx] = self._parse_row(exclude=idx)
        except ValueError as ex:
            messagebox.showerror("invalid input", str(ex))
            return
        self.refresh_ptree()
        self.invalidate()

    def remove_proc(self):
        sel = self.ptree.selection()
        if sel:
            del self.procs[int(sel[0])]
            self.refresh_ptree()
            self.invalidate()

    def clear_procs(self):
        self.procs = []
        self.refresh_ptree()
        self.invalidate()

    def load_sample(self):
        self.procs, q = self.sched.sample_processes()
        self.quantum.set(str(q))
        self.refresh_ptree()
        self.invalidate()

    def load_random(self):
        self.procs, q = self.sched.random_processes()
        self.quantum.set(str(q))
        self.refresh_ptree()
        self.invalidate()

    # ------------------------------------------------------- drawing helper
    def draw_gantt(self, c, segs, x0, y0, unit, h, count=None, start=0,
                   draw_axis=True, last_label=None):
        """Draw the timeline on canvas c. Returns the right-most x used."""
        count = len(segs) if count is None else count
        total = segs[-1][2]
        base_y = y0 + h + 4
        if draw_axis:
            c.create_line(x0, base_y, x0 + total * unit, base_y, fill=DIM)
        last_lbl = last_label[0] if last_label is not None else -999
        for pid, s, e in segs[start:count]:
            xa, xb = x0 + s * unit, x0 + e * unit
            if pid is None:
                c.create_rectangle(xa, y0, xb, y0 + h, outline=DIM, fill=BG, dash=(3, 3))
                if xb - xa > 40:
                    c.create_text((xa + xb) / 2, y0 + h / 2, text="idle", fill=DIM, font=(self.MONO, 9))
            else:
                col = self.colors.get(pid, ACC)
                c.create_rectangle(xa, y0, xb, y0 + h, outline=BG, fill=col)
                c.create_line(xa + 1, y0 + 2, xb - 1, y0 + 2, fill=lerp_color(col, "#ffffff", 0.55))
                if xb - xa >= 20:
                    c.create_text((xa + xb) / 2, y0 + h / 2, text=pid, fill=INK,
                                  font=(self.MONO, 11, "bold"))
            c.create_line(xa, base_y, xa, base_y + 5, fill=ACC)
            if xa - last_lbl >= 26:
                c.create_text(xa, base_y + 16, text=str(s), fill=ACC, font=(self.MONO, 9))
                last_lbl = xa
        if count >= len(segs):
            xe = x0 + total * unit
            c.create_line(xe, base_y, xe, base_y + 5, fill=ACC)
            if xe - last_lbl >= 26:
                c.create_text(xe, base_y + 16, text=str(total), fill=ACC, font=(self.MONO, 9))
        if last_label is not None:
            last_label[0] = last_lbl
        return x0 + total * unit

    # ============================================================ execute
    def execute(self):
        """Validate, calculate, display, and record one completed simulation."""
        if not self.procs:
            messagebox.showwarning("no processes", "Add at least one process first.")
            return
        try:
            q = self.sched.validate_quantum(self.quantum.get())
        except ValueError as ex:
            messagebox.showerror("invalid quantum", str(ex))
            return
        try:
            results = self.sched.run_all(self.procs, q, self.rr_pre.get())
        except (ValueError, TypeError, KeyError, ArithmeticError) as ex:
            print("[PrimoGems] simulation failed:", repr(ex))
            messagebox.showerror("simulation failed", "Could not calculate the results:\n%s" % ex)
            self.set_status("simulation failed. check the process inputs and try again.")
            return

        self.results = results
        self.colors = {p["pid"]: PID_COLORS[i % len(PID_COLORS)] for i, p in enumerate(self.procs)}
        try:
            self.show_rr_trace(self.results["RR"], q)
            self.show_page("gantt")
            self.show_result(self.algo.get(), animate=True)
            self.show_compare()
        except tk.TclError as ex:
            print("[PrimoGems] could not display simulation results:", repr(ex))
            messagebox.showerror(
                "display error",
                "The simulation ran, but its results could not be displayed:\n%s" % ex)
            self.set_status("results could not be displayed. see the error dialog.")
            return

        # Keep a per-session snapshot only after calculation and display both succeed.
        self.history.append({
            "time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "procs": [dict(p) for p in self.procs],
            "quantum": q,
            "rr_pre": self.rr_pre.get(),
            "algorithm": self.algo.get(),
            "results": self.results,
        })
        try:
            self.refresh_history()
        except tk.TclError as ex:
            print("[PrimoGems] could not update run history:", repr(ex))
            messagebox.showerror(
                "history display error",
                "The run completed, but history could not be updated:\n%s" % ex)
            self.set_status("run completed; history display failed.")
            return
        self.set_status("simulation complete. %d processes, q = %d." % (len(self.procs), q))
        messagebox.showinfo(
            "simulation complete",
            "All scheduling results were calculated successfully.\n\n"
            "%d processes · time quantum %d" % (len(self.procs), q))

    def refresh_history(self):
        """Show the newest session run first and keep each row tied to its snapshot."""
        self.history_tree.delete(*self.history_tree.get_children())
        for index in range(len(self.history) - 1, -1, -1):
            run = self.history[index]
            tie = "preempted process first" if run["rr_pre"] else "new arrival first"
            self.history_tree.insert("", "end", iid=str(index), values=(
                index + 1, run["time"], len(run["procs"]), run["quantum"], tie))
        if self.history:
            self.history_tree.selection_set(str(len(self.history) - 1))

    def selected_history_run(self):
        selection = self.history_tree.selection()
        if not selection:
            messagebox.showwarning("run history", "Select a completed run first.")
            return None
        try:
            index = int(selection[0])
            run = self.history[index]
        except (ValueError, IndexError, TypeError) as ex:
            print("[PrimoGems] invalid history selection:", repr(ex))
            messagebox.showerror("run history", "That history entry is no longer available.")
            return None
        return index, run

    def open_history_run(self):
        """Restore the selected run's inputs and precomputed results into the app views."""
        selected = self.selected_history_run()
        if selected is None:
            return
        index, run = selected

        try:
            self.procs = [dict(p) for p in run["procs"]]
            self.quantum.set(str(run["quantum"]))
            self.rr_pre.set(run["rr_pre"])
            self.results = run["results"]
            self.colors = {p["pid"]: PID_COLORS[i % len(PID_COLORS)]
                           for i, p in enumerate(self.procs)}
            self.refresh_ptree()
            self.select_algo(run["algorithm"], refresh=False)
            self.show_rr_trace(self.results["RR"], run["quantum"])
            self.show_page("gantt")
            self.show_compare()
        except tk.TclError as ex:
            print("[PrimoGems] could not restore history run:", repr(ex))
            messagebox.showerror(
                "history display error", "Could not reopen this run:\n%s" % ex)
            self.set_status("history run could not be displayed.")
            return
        self.set_status("viewing run %d from this session." % (index + 1))

    def edit_history_run(self):
        """Load a history snapshot as a new editable input set without changing its record."""
        selected = self.selected_history_run()
        if selected is None:
            return
        index, run = selected
        try:
            self.procs = [dict(p) for p in run["procs"]]
            self.quantum.set(str(run["quantum"]))
            self.rr_pre.set(run["rr_pre"])
            self.select_algo(run["algorithm"], refresh=False)
            self.refresh_ptree()
            self.e_pid.set("")
            self.e_at.set("")
            self.e_bt.set("")
            self.invalidate()
            self.show_page("begin")
        except tk.TclError as ex:
            print("[PrimoGems] could not edit history run:", repr(ex))
            messagebox.showerror("history edit error", "Could not load this run for editing:\n%s" % ex)
            self.set_status("history run could not be loaded for editing.")
            return
        self.set_status("editing a copy of run %d; execute to save it as a new run." % (index + 1))

    def delete_history_run(self):
        """Delete only the selected in-memory run after explicit confirmation."""
        selected = self.selected_history_run()
        if selected is None:
            return
        index, _run = selected
        if not messagebox.askyesno(
                "delete history run",
                "Delete run %d from this session's history?" % (index + 1)):
            return
        del self.history[index]
        try:
            self.refresh_history()
        except tk.TclError as ex:
            print("[PrimoGems] could not refresh run history:", repr(ex))
            messagebox.showerror(
                "history display error", "The run was deleted, but history could not be refreshed:\n%s" % ex)
            self.set_status("history list could not be refreshed.")
            return
        self.set_status("deleted run %d from this session's history." % (index + 1))

    # ------------------------------------------------------- display: gantt
    def show_result(self, key, animate=True):
        res = self.results[key]
        self.lbl_algo.config(text=res["name"].lower() + ".")
        self.rtree.delete(*self.rtree.get_children())
        for r in res["rows"]:
            self.rtree.tag_configure(r["pid"], foreground=self.colors[r["pid"]])
            self.rtree.insert("", "end", tags=(r["pid"],),
                              values=(r["pid"], r["at"], r["bt"], r["ct"], r["tat"], r["wt"], r["rt"]))
        a = res["avg"]
        vals = {"tat": "%.2f" % a["tat"], "wt": "%.2f" % a["wt"], "rt": "%.2f" % a["rt"],
                "ctx": str(res["ctx"])}
        for k, lb in self.stat_vals.items():
            lb.config(text=vals[k])
        self.animate_gantt(res, animate)

    def animate_gantt(self, res, animate=True):
        if self.anim_job:
            self.after_cancel(self.anim_job)
            self.anim_job = None
        segs = res["segs"]
        total = segs[-1][2]
        width = max(self.container.winfo_width() - 100, 700)
        unit = max(22, min(52, (width - 60) / max(total, 1)))
        self.gc.configure(scrollregion=(0, 0, 40 + total * unit, 110))
        self.gc.xview_moveto(0)

        self.gc.delete("all")
        def step(k):
            self.draw_gantt(self.gc, segs, 20, 24, unit, 56, count=k,
                            start=k - 1, draw_axis=(k == 1), last_label=last_label)
            if k < len(segs):
                self.anim_job = self.after(120, lambda: step(k + 1))
            else:
                self.anim_job = None
        if animate:
            last_label = [-999]
            step(1)
        else:
            self.draw_gantt(self.gc, segs, 20, 24, unit, 56)

    # ---------------------------------------------------- display: RR trace
    def show_rr_trace(self, res, q):
        self.lbl_rr.config(text="time quantum = %d   ·   every slice with its remaining burst time" % q)
        self.ltree.delete(*self.ltree.get_children())
        for e in res["log"]:
            self.ltree.tag_configure(e["pid"], foreground=self.colors[e["pid"]])
            done = "   ✔ done" if e["rem"] == 0 else ""
            qtxt = "[ " + "  ".join(e["queue"]) + " ]" if e["queue"] else "[ empty ]"
            self.ltree.insert("", "end", tags=(e["pid"],), values=(
                e["n"], "%d → %d" % (e["start"], e["end"]), e["pid"], e["ran"],
                "%d%s" % (e["rem"], done), qtxt))

    # ----------------------------------------------------- display: compare
    def show_compare(self):
        res = self.results
        best = {k: min(r["avg"][k] for r in res.values()) for k in ("tat", "wt", "rt")}
        best_ctx = min(r["ctx"] for r in res.values())
        self.ctree.delete(*self.ctree.get_children())
        for r in res.values():
            def mark(k):
                v = r["avg"][k]
                return "%.2f%s" % (v, " *" if abs(v - best[k]) < 1e-9 else "")
            self.ctree.insert("", "end", values=(
                r["name"].lower(), mark("tat"), mark("wt"), mark("rt"),
                "%d%s" % (r["ctx"], " *" if r["ctx"] == best_ctx else ""), r["end"]))

        self.cc.delete("all")
        max_total = max(r["segs"][-1][2] for r in res.values())
        width = max(self.cc.winfo_width(), 700)
        unit = max(12, min(40, (width - 80) / max(max_total, 1)))
        y = 8
        for r in res.values():
            self.cc.create_text(20, y + 6, anchor="w", text=r["name"].lower() + ".", fill=ACC,
                                font=self.serif(13, "italic"))
            self.draw_gantt(self.cc, r["segs"], 20, y + 22, unit, 32)
            y += 90
        self.cc.configure(scrollregion=(0, 0, 60 + max_total * unit, y + 12))
        self.cc.xview_moveto(0)
        self.cc.yview_moveto(0)

        t = self.txt
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", "short comparison.\n", "h")
        for label, winners, val in self.sched.compare_summary(res):
            t.insert("end", "  %s:  " % label.lower(), "d")
            t.insert("end", " / ".join(w.lower() for w in winners), "b")
            t.insert("end", "  (%.2f)\n" % val, "d")
        t.insert("end", "\n")
        for n in ("fcfs is simple and fair by arrival order but suffers from the convoy effect.",
                  "sjf minimizes average waiting among non-preemptive methods but can starve long jobs.",
                  "srtf is preemptive sjf: best average waiting, usually the most context switches.",
                  "round robin gives the best response time and fairness, at the cost of higher "
                  "turnaround / waiting (depends on the quantum)."):
            t.insert("end", "  ▸ " + n + "\n", "n")
        t.configure(state="disabled")


# ======================================================================
if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(0 if CPUScheduler.self_test() else 1)
    if "--video-check" in sys.argv:
        video_check()
        sys.exit(0)
    PrimoGems().mainloop()