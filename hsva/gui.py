"""Tkinter interface.

Tk widgets are only touched from the main thread. Worker threads (batch
processing, frame-rate detection) send messages through a queue.Queue that
the main thread polls with after().
"""

import locale
import os
import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

import cv2
from PIL import Image, ImageTk

from . import __version__
from .chronos import detect_capture_fps
from .i18n import LANGS, tr
from .imageops import ADJ_RANGES, DEFAULT_ADJ, apply_adjustments, rotate_frame
from .overlay import OverlayRenderer, format_time, frame_time_ms
from .prefs import load_prefs, save_prefs
from .process import Settings, list_videos, process_folder
from .theme import MONO_FONTS, THEMES, UI_FONTS, pick_family

DEFAULT_FPS_CAPTURE = 5481
DEFAULT_FPS_OUT = 30
DEFAULT_PX_PER_MM = 16
DEFAULT_SCALE_MM = 5
PREVIEW_W, PREVIEW_H = 520, 330
POLL_MS = 50
VIDEO_TYPES = [("Video", "*.mp4 *.avi *.mov *.mkv"), ("*", "*.*")]


def _default_lang():
    try:
        loc = locale.getlocale()[0] or ""
    except ValueError:
        loc = ""
    return "es" if loc.lower().startswith("es") else "en"


def _num(s):
    return float(str(s).strip().replace(",", "."))


class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self._prefs = load_prefs()
        lang = self._prefs.get("lang")
        self._lang = lang if lang in LANGS else _default_lang()
        theme = self._prefs.get("theme")
        self._theme = theme if theme in THEMES else "light"
        self._T = THEMES[self._theme]

        fams = set(tkfont.families(self))
        ui, mono = pick_family(UI_FONTS, fams), pick_family(MONO_FONTS, fams)
        self.F = {"ui": (ui, 10), "ui_s": (ui, 9), "ui_b": (ui, 10, "bold"),
                  "sec": (ui, 9, "bold"), "title": (ui, 13, "bold"),
                  "run": (ui, 11, "bold"), "mono": (mono, 9),
                  "mono_s": (mono, 8)}

        self.title(tr("app_title", self._lang))
        self.resizable(False, False)

        self._q = queue.Queue()
        self._reg = []          # (kind, widget) for theming
        self._tw = []           # (widget, key, option) for translation
        self._sliders = {}
        self._processing = False
        self._cancel = threading.Event()
        self._worker = None

        self._prev_path = None
        self._prev_cap = None
        self._prev_frame = None
        self._prev_total = 0
        self._prev_index = 0
        self._pending_seek = None
        self._refresh_job = None
        self._photo = None
        self._zero_frames = {}
        self._zero_mode = tk.StringVar(value="first")
        self._rotation = tk.IntVar(value=0)
        self._status = ("ready", "fg2")
        self._det_state = ("note", None)
        self._prev_error = None

        self._sty = ttk.Style(self)
        self._sty.theme_use("clam")
        self._build()
        self._load_fields()
        self._retranslate()
        self._repaint()

        for v in (self.var_fps, self.var_px_mm, self.var_scale_mm):
            v.trace_add("write", lambda *_: self._schedule_refresh())
        self.var_folder.trace_add("write", lambda *_: self._refresh_video_list())
        self._zero_mode.trace_add(
            "write", lambda *_: (self._update_zero_label(),
                                 self._schedule_refresh()))
        self._rotation.trace_add("write", lambda *_: self._on_rotation())
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(POLL_MS, self._poll)

    # ================================================================ helpers

    def _tr_w(self, widget, key, option="text"):
        """Register a widget whose ``option`` shows the string ``key``."""
        self._tw.append((widget, key, option))
        return widget

    def _reg_w(self, kind, widget):
        self._reg.append((kind, widget))
        return widget

    def _button(self, parent, key, cmd, kind="btn", font="ui_s", **kw):
        b = tk.Button(parent, command=cmd, font=self.F[font], relief="flat",
                      bd=0, highlightthickness=1, cursor="hand2",
                      padx=kw.pop("padx", 8), pady=kw.pop("pady", 2), **kw)
        if key:
            self._tr_w(b, key)
        return self._reg_w(kind, b)

    def _label(self, parent, key=None, kind="label", font="ui_s", **kw):
        lb = tk.Label(parent, font=self.F[font], **kw)
        if key:
            self._tr_w(lb, key)
        return self._reg_w(kind, lb)

    def _frame(self, parent, kind="frame"):
        return self._reg_w(kind, tk.Frame(parent))

    def _entry(self, parent, var, width):
        e = tk.Entry(parent, textvariable=var, width=width, relief="flat",
                     bd=2, highlightthickness=1, font=self.F["mono"])
        return self._reg_w("entry", e)

    def _section(self, parent, row, key):
        self._label(parent, key, kind="section", font="sec").grid(
            row=row, column=0, columnspan=4, sticky="w", padx=10, pady=(8, 2))

    def _sep(self, parent, row):
        self._reg_w("sep", tk.Frame(parent, height=1)).grid(
            row=row, column=0, columnspan=4, sticky="ew", padx=10, pady=5)

    # ================================================================ build

    def _build(self):
        top = self._frame(self)
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))
        self._label(top, "app_title", kind="title", font="title").pack(
            side="left")
        self._label(top, text=f"v{__version__}", kind="note",
                    font="mono_s").pack(side="left", padx=(8, 0), pady=(4, 0))
        self._btn_theme = self._button(top, None, self._toggle_theme)
        self._btn_theme.pack(side="right")
        langf = self._frame(top)
        langf.pack(side="right", padx=(0, 12))
        self._lang_btns = {}
        for code in LANGS:
            b = self._button(langf, None, lambda c=code: self._set_lang(c),
                             kind="seg", text=code.upper(), font="mono",
                             padx=6)
            b.pack(side="left")
            self._lang_btns[code] = b
        self._reg_w("sep", tk.Frame(self, height=1)).grid(
            row=1, column=0, sticky="ew", padx=12, pady=(6, 0))

        main = self._frame(self)
        main.grid(row=2, column=0, padx=8, pady=6)
        left = self._frame(main)
        left.grid(row=0, column=0, sticky="n", padx=(0, 10))
        right = self._frame(main)
        right.grid(row=0, column=1, sticky="n")
        self._build_left(left)
        self._build_right(right)

    def _build_left(self, p):
        self._section(p, 0, "sec_folders")
        self.var_folder = tk.StringVar()
        self.var_output = tk.StringVar()
        self._path_row(p, 1, "lbl_input", self.var_folder, self._browse_in)
        self._path_row(p, 2, "lbl_output", self.var_output, self._browse_out)
        self._sep(p, 3)

        self._section(p, 4, "sec_camera")
        self.var_fps = tk.StringVar(value=str(DEFAULT_FPS_CAPTURE))
        self._label(p, "lbl_fps_capture").grid(row=5, column=0, sticky="w",
                                               padx=10, pady=2)
        self._ent_fps = self._entry(p, self.var_fps, 10)
        self._ent_fps.grid(row=5, column=1, sticky="w", padx=4, pady=2)
        self._btn_det = self._button(p, "btn_detect", self._detect)
        self._btn_det.grid(row=5, column=2, columnspan=2, sticky="w", padx=4)

        self.var_per_video = tk.BooleanVar(value=False)
        self._chk_per = self._reg_w("check", tk.Checkbutton(
            p, variable=self.var_per_video, font=self.F["ui_s"],
            command=self._on_per_video, anchor="w", bd=0,
            highlightthickness=0))
        self._tr_w(self._chk_per, "chk_per_video")
        self._chk_per.grid(row=6, column=0, columnspan=4, sticky="w", padx=8)
        self._lbl_det = self._label(p, kind="note", font="ui_s",
                                    wraplength=390, justify="left")
        self._lbl_det.grid(row=7, column=0, columnspan=4, sticky="w",
                           padx=10, pady=(0, 4))

        self.var_fps_out = tk.StringVar(value=str(DEFAULT_FPS_OUT))
        self.var_px_mm = tk.StringVar(value=str(DEFAULT_PX_PER_MM))
        self.var_scale_mm = tk.StringVar(value=str(DEFAULT_SCALE_MM))
        for r, key, var in ((8, "lbl_fps_out", self.var_fps_out),
                            (9, "lbl_px_mm", self.var_px_mm),
                            (10, "lbl_scale_mm", self.var_scale_mm)):
            self._label(p, key).grid(row=r, column=0, sticky="w", padx=10,
                                     pady=2)
            self._entry(p, var, 10).grid(row=r, column=1, sticky="w",
                                         padx=4, pady=2)
        self._sep(p, 11)

        self._section(p, 12, "sec_adjust")
        for i, key in enumerate(("brightness", "contrast", "gain", "gamma",
                                 "sharpen"), 13):
            self._slider_row(p, i, key)
        self._button(p, "btn_reset", self._reset).grid(
            row=18, column=0, columnspan=4, pady=(4, 0))
        self._sep(p, 19)

        self.var_save = tk.BooleanVar(value=True)
        chk = self._reg_w("check", tk.Checkbutton(
            p, variable=self.var_save, font=self.F["ui_s"], anchor="w", bd=0,
            highlightthickness=0))
        self._tr_w(chk, "chk_save_png")
        chk.grid(row=20, column=0, columnspan=4, sticky="w", padx=8)

        self._btn_run = self._button(p, None, self._run_or_stop,
                                     kind="primary", font="run", pady=7)
        self._btn_run.grid(row=21, column=0, columnspan=4, sticky="ew",
                           padx=10, pady=(10, 4))
        self._prog = ttk.Progressbar(p, length=400, mode="determinate",
                                     style="HSVA.Horizontal.TProgressbar")
        self._prog.grid(row=22, column=0, columnspan=4, sticky="ew",
                        padx=10, pady=3)
        self._lbl_stat = self._label(p, font="ui_s")
        self._lbl_stat.grid(row=23, column=0, columnspan=4, sticky="w",
                            padx=10, pady=(0, 4))

    def _path_row(self, p, row, key, var, cmd):
        self._label(p, key).grid(row=row, column=0, sticky="w", padx=10,
                                 pady=2)
        self._entry(p, var, 30).grid(row=row, column=1, columnspan=2,
                                     sticky="ew", padx=4, pady=2)
        self._button(p, None, cmd, text="…", padx=6).grid(
            row=row, column=3, padx=(0, 10), pady=2)

    def _slider_row(self, p, row, key):
        lo, hi = ADJ_RANGES[key]
        var = tk.DoubleVar(value=DEFAULT_ADJ[key])
        self._sliders[key] = var
        self._label(p, "adj_" + key).grid(row=row, column=0, sticky="w",
                                          padx=10, pady=1)
        scl = self._reg_w("scale", tk.Scale(
            p, from_=lo, to=hi, variable=var, orient="horizontal",
            length=210, resolution=0.01, showvalue=False, bd=0,
            highlightthickness=0, sliderrelief="flat", width=12,
            command=lambda _v, k=key: self._on_slider(k)))
        scl.grid(row=row, column=1, columnspan=2, sticky="ew", padx=4, pady=1)
        val = self._label(p, kind="value", font="mono", width=7,
                          text=self._fmt(DEFAULT_ADJ[key]))
        val.grid(row=row, column=3, sticky="w", padx=4)
        var._lbl = val

    def _build_right(self, p):
        self._section(p, 0, "sec_preview")
        self._canvas = self._reg_w("canvas", tk.Canvas(
            p, width=PREVIEW_W, height=PREVIEW_H, highlightthickness=1,
            bd=0, cursor="hand2"))
        self._canvas.grid(row=1, column=0, padx=10, pady=4)
        self._canvas.bind("<Button-1>", lambda e: self._browse_prev())

        fv = self._frame(p)
        fv.grid(row=2, column=0, sticky="ew", padx=10, pady=(2, 2))
        self._label(fv, "lbl_video").pack(side="left")
        self._cmb = ttk.Combobox(fv, state="readonly", width=40,
                                 font=self.F["ui_s"], style="HSVA.TCombobox")
        self._cmb.pack(side="left", fill="x", expand=True, padx=4)
        self._cmb.bind("<<ComboboxSelected>>", self._on_pick_video)
        self._button(fv, None, self._browse_prev, text="…",
                     padx=6).pack(side="left")

        fn = self._frame(p)
        fn.grid(row=3, column=0, sticky="ew", padx=10, pady=(2, 0))
        self._button(fn, None, lambda: self._step(-1), text="◀",
                     padx=6).pack(side="left")
        self._scl_frame = self._reg_w("scale", tk.Scale(
            fn, from_=0, to=0, orient="horizontal", length=360, resolution=1,
            showvalue=False, bd=0, highlightthickness=0, sliderrelief="flat",
            width=12, command=self._on_frame_scale))
        self._scl_frame.pack(side="left", fill="x", expand=True, padx=4)
        self._button(fn, None, lambda: self._step(+1), text="▶",
                     padx=6).pack(side="left")
        self._lbl_frame = self._label(p, kind="value", font="mono")
        self._lbl_frame.grid(row=4, column=0, pady=(2, 2))

        fr = self._frame(p)
        fr.grid(row=5, column=0, pady=(2, 0))
        self._label(fr, "lbl_rotation").pack(side="left")
        self._lbl_rot = self._label(fr, kind="value", font="mono", width=5,
                                    text="0°")
        self._lbl_rot.pack(side="left", padx=(2, 6))
        self._button(fr, "btn_rot_ccw", lambda: self._rotate(-90)).pack(
            side="left", padx=2)
        self._button(fr, "btn_rot_cw", lambda: self._rotate(+90)).pack(
            side="left", padx=2)

        fz = self._frame(p)
        fz.grid(row=6, column=0, pady=(6, 0))
        self._button(fz, "btn_mark_zero", self._mark_zero).pack(
            side="left", padx=(0, 6))
        self._button(fz, "btn_clear_zero", self._clear_zero).pack(side="left")
        self._lbl_zero = self._label(p, kind="note", font="ui_s")
        self._lbl_zero.grid(row=7, column=0, pady=(2, 2))

        fm = self._frame(p)
        fm.grid(row=8, column=0, pady=(0, 2))
        for key, val in (("rb_zero_first", "first"),
                         ("rb_zero_manual", "manual")):
            rb = self._reg_w("check", tk.Radiobutton(
                fm, variable=self._zero_mode, value=val, font=self.F["ui_s"],
                bd=0, highlightthickness=0))
            self._tr_w(rb, key)
            rb.pack(side="left", padx=(0, 10))

        self._button(p, "btn_refresh", self._refresh_prev).grid(
            row=9, column=0, pady=(4, 6))

        self._section(p, 10, "sec_log")
        lf = self._frame(p, kind="panel")
        lf.grid(row=11, column=0, padx=10, pady=4, sticky="nsew")
        self._log = self._reg_w("log", tk.Text(
            lf, width=66, height=12, font=self.F["mono_s"], relief="flat",
            bd=4, wrap="word", state="disabled", highlightthickness=1))
        sb = ttk.Scrollbar(lf, command=self._log.yview,
                           style="HSVA.Vertical.TScrollbar")
        self._log.configure(yscrollcommand=sb.set)
        self._log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    # ================================================================ prefs

    def _load_fields(self):
        p = self._prefs
        for key, var in (("input_folder", self.var_folder),
                         ("output_folder", self.var_output),
                         ("fps_capture", self.var_fps),
                         ("fps_out", self.var_fps_out),
                         ("px_per_mm", self.var_px_mm),
                         ("scale_mm", self.var_scale_mm)):
            if isinstance(p.get(key), str) and p[key]:
                var.set(p[key])
        self.var_per_video.set(bool(p.get("chronos_per_video", False)))
        self.var_save.set(bool(p.get("save_frames", True)))
        self._on_per_video(save=False)

    def _save_prefs(self):
        self._prefs.update({
            "lang": self._lang, "theme": self._theme,
            "input_folder": self.var_folder.get(),
            "output_folder": self.var_output.get(),
            "fps_capture": self.var_fps.get(),
            "fps_out": self.var_fps_out.get(),
            "px_per_mm": self.var_px_mm.get(),
            "scale_mm": self.var_scale_mm.get(),
            "chronos_per_video": bool(self.var_per_video.get()),
            "save_frames": bool(self.var_save.get()),
        })
        save_prefs(self._prefs)

    def _on_close(self):
        self._cancel.set()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=10)   # let the writer close the file
        self._save_prefs()
        if self._prev_cap is not None:
            self._prev_cap.release()
            self._prev_cap = None
        self.destroy()

    # ================================================================ language

    def _set_lang(self, code):
        if code == self._lang:
            return
        self._lang = code
        self._retranslate()
        self._repaint()
        self._save_prefs()

    def _retranslate(self):
        L = self._lang
        self.title(tr("app_title", L))
        for w, key, opt in self._tw:
            w.configure(**{opt: tr(key, L)})
        self._btn_theme.configure(
            text=tr("theme_dark" if self._theme == "light" else "theme_light",
                    L))
        self._btn_run.configure(
            text=tr("btn_stop" if self._processing else "btn_run", L))
        self._update_status()
        self._update_det_label()
        self._update_zero_label()
        self._draw_placeholder()

    # ================================================================ theme

    def _toggle_theme(self):
        self._theme = "dark" if self._theme == "light" else "light"
        self._T = THEMES[self._theme]
        self._retranslate()
        self._repaint()
        self._save_prefs()

    def _repaint(self):
        T = self._T
        self.configure(bg=T["bg"])
        for kind, w in self._reg:
            try:
                self._paint(kind, w, T)
            except tk.TclError:
                pass
        for code, b in self._lang_btns.items():
            on = code == self._lang
            b.configure(bg=T["accent"] if on else T["bg"],
                        fg=T["on_accent"] if on else T["fg"],
                        activebackground=T["accent"],
                        activeforeground=T["on_accent"],
                        highlightbackground=T["accent"] if on else T["line"])
        s = self._sty
        s.configure("HSVA.TCombobox", fieldbackground=T["entry"],
                    background=T["panel"], foreground=T["fg"],
                    arrowcolor=T["fg"], bordercolor=T["line"],
                    lightcolor=T["entry"], darkcolor=T["entry"],
                    selectbackground=T["entry"], selectforeground=T["fg"])
        s.map("HSVA.TCombobox", fieldbackground=[("readonly", T["entry"])],
              foreground=[("readonly", T["fg"])],
              selectbackground=[("readonly", T["entry"])],
              selectforeground=[("readonly", T["fg"])])
        self.option_add("*TCombobox*Listbox.background", T["entry"])
        self.option_add("*TCombobox*Listbox.foreground", T["fg"])
        self.option_add("*TCombobox*Listbox.selectBackground", T["accent"])
        self.option_add("*TCombobox*Listbox.selectForeground", T["on_accent"])
        s.configure("HSVA.Horizontal.TProgressbar", troughcolor=T["panel"],
                    background=T["accent"], bordercolor=T["line"],
                    lightcolor=T["accent"], darkcolor=T["accent"])
        s.configure("HSVA.Vertical.TScrollbar", troughcolor=T["panel"],
                    background=T["bg"], bordercolor=T["line"],
                    arrowcolor=T["fg"], lightcolor=T["bg"], darkcolor=T["bg"])
        self._update_status()
        self._update_det_label()
        if self._prev_frame is None:
            self._draw_placeholder()

    def _paint(self, kind, w, T):
        F = self.F
        if kind in ("frame",):
            w.configure(bg=T["bg"])
        elif kind == "panel":
            w.configure(bg=T["panel"])
        elif kind == "sep":
            w.configure(bg=T["line"])
        elif kind == "title":
            w.configure(bg=T["bg"], fg=T["fg"])
        elif kind == "section":
            w.configure(bg=T["bg"], fg=T["accent"], font=F["sec"])
        elif kind == "label":
            w.configure(bg=T["bg"], fg=T["fg"])
        elif kind == "note":
            w.configure(bg=T["bg"], fg=T["fg2"])
        elif kind == "value":
            w.configure(bg=T["bg"], fg=T["copper"])
        elif kind == "entry":
            w.configure(bg=T["entry"], fg=T["fg"], insertbackground=T["fg"],
                        highlightbackground=T["line"],
                        highlightcolor=T["accent"],
                        disabledbackground=T["panel"],
                        disabledforeground=T["fg2"],
                        selectbackground=T["accent"],
                        selectforeground=T["on_accent"])
        elif kind in ("btn", "seg"):
            w.configure(bg=T["bg"], fg=T["fg"], activebackground=T["accent"],
                        activeforeground=T["on_accent"],
                        highlightbackground=T["line"],
                        highlightcolor=T["accent"],
                        disabledforeground=T["fg2"])
        elif kind == "primary":
            w.configure(bg=T["accent"], fg=T["on_accent"],
                        activebackground=T["fg"], activeforeground=T["bg"],
                        highlightbackground=T["accent"],
                        highlightcolor=T["accent"])
        elif kind == "scale":
            w.configure(bg=T["accent"], fg=T["fg"], troughcolor=T["panel"],
                        activebackground=T["fg"],
                        highlightbackground=T["bg"])
        elif kind == "check":
            w.configure(bg=T["bg"], fg=T["fg"], selectcolor=T["entry"],
                        activebackground=T["bg"], activeforeground=T["fg"])
        elif kind == "canvas":
            w.configure(bg=T["panel"], highlightbackground=T["line"])
        elif kind == "log":
            w.configure(bg=T["panel"], fg=T["fg"],
                        highlightbackground=T["line"],
                        highlightcolor=T["line"],
                        selectbackground=T["accent"],
                        selectforeground=T["on_accent"])

    # ================================================================ status

    def _set_status(self, key, color):
        self._status = (key, color)
        self._update_status()

    def _update_status(self):
        key, color = self._status
        self._lbl_stat.configure(text=tr("status_" + key, self._lang),
                                 fg=self._T[color], bg=self._T["bg"])

    def _update_det_label(self):
        kind, det = self._det_state
        L = self._lang
        if kind == "note":
            text, col = tr("det_note", L), "fg2"
        elif kind == "busy":
            text, col = tr("det_busy", L), "fg2"
        elif kind == "fail":
            text, col = tr("det_fail", L), "warn"
        else:
            text = tr("det_ok", L, w=det.width, h=det.height,
                      fps=f"{det.fps:.0f}",
                      method=tr("method_" + det.method, L),
                      reader=det.reader)
            col = "ok"
        self._lbl_det.configure(text=text, fg=self._T[col], bg=self._T["bg"])

    # ================================================================ log

    def _write_log(self, msg):
        """Main thread only."""
        self._log.configure(state="normal")
        self._log.insert("end", msg + "\n")
        self._log.see("end")
        self._log.configure(state="disabled")

    # ================================================================ queue

    def _poll(self):
        try:
            while True:
                msg = self._q.get_nowait()
                kind = msg[0]
                if kind == "log":
                    self._write_log(msg[1])
                elif kind == "progress":
                    self._prog["value"] = 100.0 * msg[1]
                elif kind == "detect":
                    self._on_detected(msg[1], msg[2])
                elif kind == "error":
                    self._write_log(tr("log_error", self._lang, err=msg[1]))
                elif kind == "done":
                    self._on_done(msg[1])
        except queue.Empty:
            pass
        try:
            self.after(POLL_MS, self._poll)
        except tk.TclError:
            pass

    # ================================================================ sliders

    @staticmethod
    def _fmt(v):
        v = float(v)
        return f"{v:+.2f}" if abs(v) < 100 else f"{v:+.0f}"

    def _on_slider(self, key):
        var = self._sliders[key]
        var._lbl.configure(text=self._fmt(var.get()))
        self._schedule_refresh()

    def _reset(self):
        for k, d in DEFAULT_ADJ.items():
            self._sliders[k].set(d)
            self._sliders[k]._lbl.configure(text=self._fmt(d))
        self._schedule_refresh()

    def _get_adj(self):
        return {k: float(v.get()) for k, v in self._sliders.items()}

    # ================================================================ folders

    def _browse_in(self):
        d = filedialog.askdirectory(title=tr("dlg_input", self._lang))
        if d:
            self.var_folder.set(d)

    def _browse_out(self):
        d = filedialog.askdirectory(title=tr("dlg_output", self._lang))
        if d:
            self.var_output.set(d)

    def _browse_prev(self):
        f = filedialog.askopenfilename(title=tr("dlg_sample", self._lang),
                                       filetypes=VIDEO_TYPES)
        if f:
            self._prev_path = f
            self._sync_combo()
            self._load_prev_video()

    def _refresh_video_list(self):
        folder = self.var_folder.get().strip()
        vids = []
        if folder and os.path.isdir(folder):
            try:
                vids = list_videos(folder)
            except OSError:
                vids = []
        self._cmb["values"] = vids
        self._sync_combo()

    def _sync_combo(self):
        base = os.path.basename(self._prev_path) if self._prev_path else ""
        self._cmb.set(base if base in self._cmb["values"] else "")

    def _on_pick_video(self, _event=None):
        name, folder = self._cmb.get(), self.var_folder.get().strip()
        if name and folder:
            self._prev_path = os.path.join(folder, name)
            self._load_prev_video()

    # ================================================================ preview

    def _draw_placeholder(self):
        if self._prev_frame is not None:
            return
        c = self._canvas
        c.delete("all")
        c.create_text(PREVIEW_W // 2, PREVIEW_H // 2,
                      text=tr("hint_preview", self._lang),
                      fill=self._T["fg2"], font=self.F["ui_s"])

    def _load_prev_video(self):
        if self._prev_cap is not None:
            self._prev_cap.release()
            self._prev_cap = None
        self._prev_frame = None
        self._prev_total = 0
        self._prev_index = 0
        self._pending_seek = None
        if not self._prev_path:
            return
        cap = cv2.VideoCapture(self._prev_path)
        if not cap.isOpened():
            self._write_log(tr("log_open_fail", self._lang,
                               path=self._prev_path))
            return
        self._prev_cap = cap
        self._prev_total = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        self._scl_frame.configure(to=self._prev_total - 1)
        self._scl_frame.set(0)
        self._seek(0)
        self._update_zero_label()
        self._refresh_prev()
        if self.var_per_video.get():
            self._detect()

    def _seek(self, idx):
        """Read frame idx into the cache. If the header count was too large
        and the frame does not exist, the slider range is reduced."""
        if self._prev_cap is None:
            return
        idx = max(0, min(int(idx), self._prev_total - 1))
        if idx == self._prev_index + 1 and self._prev_frame is not None:
            ok, frame = self._prev_cap.read()      # next frame, no seek
        else:
            self._prev_cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = self._prev_cap.read()
        if ok:
            self._prev_frame, self._prev_index = frame, idx
        elif idx > 0:
            self._prev_total = idx
            self._scl_frame.configure(to=idx - 1)
            self._seek(idx - 1)

    def _on_frame_scale(self, v):
        idx = int(float(v))
        if idx == self._prev_index and self._pending_seek is None:
            return
        self._pending_seek = idx
        self._update_frame_label(idx)
        self._schedule_refresh()

    def _step(self, delta):
        if self._prev_cap is None:
            return
        idx = max(0, min(self._prev_index + delta, self._prev_total - 1))
        self._pending_seek = idx
        self._scl_frame.set(idx)
        self._update_frame_label(idx)
        self._schedule_refresh()

    def _schedule_refresh(self, delay=60):
        if self._prev_frame is None or self._refresh_job is not None:
            return
        self._refresh_job = self.after(delay, self._do_refresh)

    def _do_refresh(self):
        self._refresh_job = None
        if self._pending_seek is not None:
            self._seek(self._pending_seek)
            self._pending_seek = None
        self._refresh_prev()

    def _rotate(self, delta):
        self._rotation.set((self._rotation.get() + delta) % 360)

    def _on_rotation(self):
        self._lbl_rot.configure(text=f"{self._rotation.get()}°")
        self._schedule_refresh()

    def _overlay_params(self):
        """(fps, px_per_mm, scale_mm) from the fields, or None if invalid."""
        try:
            vals = (_num(self.var_fps.get()), _num(self.var_px_mm.get()),
                    _num(self.var_scale_mm.get()))
        except ValueError:
            return None
        return vals if all(v > 0 for v in vals) else None

    def _refresh_prev(self):
        if self._prev_frame is None:
            self._draw_placeholder()
            return
        frame = rotate_frame(self._prev_frame, self._rotation.get())
        frame = apply_adjustments(frame, **self._get_adj())
        params = self._overlay_params()
        self._update_frame_label(self._prev_index)
        if params is not None:
            fps, pxmm, scmm = params
            h, w = frame.shape[:2]
            rel = self._prev_index - self._current_zero()
            rend = OverlayRenderer(w, h, fps, pxmm, scmm,
                                   max_abs_index=max(self._prev_total,
                                                     abs(rel) + 1))
            frame = rend.render(frame, rel)
        h, w = frame.shape[:2]
        sc = min(PREVIEW_W / w, PREVIEW_H / h)
        prev = cv2.resize(frame, (max(1, int(w * sc)), max(1, int(h * sc))),
                          interpolation=cv2.INTER_AREA)
        self._photo = ImageTk.PhotoImage(
            Image.fromarray(cv2.cvtColor(prev, cv2.COLOR_BGR2RGB)))
        c = self._canvas
        c.delete("all")
        c.create_image(PREVIEW_W // 2, PREVIEW_H // 2, image=self._photo)
        if params is None:
            c.create_text(8, PREVIEW_H - 8, anchor="sw",
                          text=tr("prev_bad_params", self._lang),
                          fill=self._T["warn"], font=self.F["ui_s"])

    # ================================================================ zero

    def _current_zero(self):
        if self._zero_mode.get() == "first" or not self._prev_path:
            return 0
        return self._zero_frames.get(os.path.basename(self._prev_path), 0)

    def _mark_zero(self):
        if not self._prev_path or self._prev_frame is None:
            return
        base = os.path.basename(self._prev_path)
        self._zero_frames[base] = self._prev_index
        self._zero_mode.set("manual")
        self._write_log(tr("log_zero_set", self._lang, name=base,
                           i=self._prev_index))
        self._update_zero_label()
        self._refresh_prev()

    def _clear_zero(self):
        if not self._prev_path:
            return
        base = os.path.basename(self._prev_path)
        if self._zero_frames.pop(base, None) is not None:
            self._write_log(tr("log_zero_cleared", self._lang, name=base))
        self._update_zero_label()
        self._refresh_prev()

    def _update_frame_label(self, idx):
        L = self._lang
        last = max(0, self._prev_total - 1)
        p = self._overlay_params()
        if p is None:
            t = "t = ? ms"
        else:
            t = format_time(frame_time_ms(idx, self._current_zero(), p[0]), 3)
        self._lbl_frame.configure(
            text=tr("frame_label", L, i=idx, last=last, t=t))

    def _update_zero_label(self):
        L = self._lang
        if self._zero_mode.get() == "first":
            text = tr("zero_first", L)
        else:
            base = os.path.basename(self._prev_path) if self._prev_path else ""
            if base in self._zero_frames:
                text = tr("zero_manual_set", L, i=self._zero_frames[base])
            else:
                text = tr("zero_manual_unset", L)
        self._lbl_zero.configure(text=text)
        self._update_frame_label(self._prev_index)

    # ================================================================ detection

    def _on_per_video(self, save=True):
        per = self.var_per_video.get()
        self._ent_fps.configure(state="disabled" if per else "normal")
        if save:
            if per and self._prev_path:
                self._detect()
            self._save_prefs()

    def _detect(self):
        path = self._prev_path
        if not path:
            path = filedialog.askopenfilename(
                title=tr("dlg_detect", self._lang), filetypes=VIDEO_TYPES)
            if not path:
                return
            self._prev_path = path
            self._sync_combo()
            self._load_prev_video()
            if self.var_per_video.get():
                return        # _load_prev_video has started the detection
        self._det_state = ("busy", None)
        self._update_det_label()
        q = self._q
        threading.Thread(target=lambda: q.put(
            ("detect", path, detect_capture_fps(path))), daemon=True).start()

    def _on_detected(self, path, det):
        if path != self._prev_path:
            return
        if det.ok:
            self._det_state = ("ok", det)
            per = self.var_per_video.get()
            if per:
                self._ent_fps.configure(state="normal")
            self.var_fps.set(f"{det.fps:.2f}".rstrip("0").rstrip("."))
            if per:
                self._ent_fps.configure(state="disabled")
        else:
            self._det_state = ("fail", None)
        self._update_det_label()

    # ================================================================ run

    def _run_or_stop(self):
        if self._processing:
            self._cancel.set()
            self._btn_run.configure(state="disabled")
            return
        self._run()

    def _run(self):
        L = self._lang
        folder = self.var_folder.get().strip()
        if not folder or not os.path.isdir(folder):
            messagebox.showerror(tr("err_title", L), tr("err_input", L))
            return
        output = self.var_output.get().strip() or os.path.join(folder,
                                                                "output")
        per_video = bool(self.var_per_video.get())
        try:
            settings = Settings(
                fps_capture=None if per_video else _num(self.var_fps.get()),
                fps_out=_num(self.var_fps_out.get()),
                px_per_mm=_num(self.var_px_mm.get()),
                scale_mm=_num(self.var_scale_mm.get()),
                adjustments=self._get_adj(),
                rotation=int(self._rotation.get()),
                save_frames=bool(self.var_save.get()), lang=L)
            settings.check()
        except ValueError:
            messagebox.showerror(tr("err_title", L), tr("err_numbers", L))
            return

        if self._zero_mode.get() == "manual":
            zeros = dict(self._zero_frames)
            self._write_log(tr("log_mode_manual", L))
            missing = [v for v in list_videos(folder) if v not in zeros]
            if missing:
                self._write_log(tr("log_zero_missing", L, n=len(missing),
                                   names=", ".join(missing)))
        else:
            zeros = {}
            self._write_log(tr("log_mode_first", L))

        self._save_prefs()
        self._processing = True
        self._cancel.clear()
        self._prog["value"] = 0
        self._btn_run.configure(text=tr("btn_stop", L))
        self._set_status("processing", "copper")

        q, cancel = self._q, self._cancel

        def worker():
            try:
                res = process_folder(
                    folder, output, settings, zeros=zeros,
                    progress=lambda f: q.put(("progress", f)),
                    log=lambda m: q.put(("log", m)), cancel=cancel)
            except Exception as e:  # noqa: BLE001  (reported to the user)
                q.put(("error", f"{type(e).__name__}: {e}"))
                res = None
            q.put(("done", res))

        self._worker = threading.Thread(target=worker, daemon=True)
        self._worker.start()

    def _on_done(self, results):
        self._processing = False
        self._btn_run.configure(state="normal",
                                text=tr("btn_run", self._lang))
        if results is None:
            self._set_status("error", "warn")
        elif self._cancel.is_set():
            self._set_status("cancelled", "warn")
        elif results and all(r.get("ok") for r in results):
            self._prog["value"] = 100
            self._set_status("done", "ok")
        else:
            self._set_status("done_errors", "warn")


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
