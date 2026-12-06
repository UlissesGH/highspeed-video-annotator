"""White annotation bar with the time stamp and a scale bar.

The bar goes above the frame when the frame is landscape and the time and
the scale fit side by side; otherwise it goes on the right side, with a
vertical scale bar. The layout is fixed once per video, so every output
frame has the same size, and both output dimensions are even.
"""

import math
import os
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

MINUS = "\u2212"          # minus sign
MICRO = "\u00b5"          # micro sign

# Times New Roman first; Liberation Serif has the same metrics.
FONT_CANDIDATES = [
    "C:/Windows/Fonts/times.ttf",
    "C:/Windows/Fonts/Times New Roman.ttf",
    "/Library/Fonts/Times New Roman.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "/System/Library/Fonts/Times.ttc",
    "/usr/share/fonts/truetype/msttcorefonts/Times_New_Roman.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/liberation-serif/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/dejavu/DejaVuSerif.ttf",
]

TIME_FONT_FRACTION = 0.030   # font size relative to the long side
SCALE_FONT_RATIO = 0.85 ** 3  # scale label: three steps of 15 % smaller


@lru_cache(maxsize=1)
def font_path():
    """Path of the first serif font found, or None."""
    env = os.environ.get("HSVA_OVERLAY_FONT")
    if env and os.path.exists(env):
        return env
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


@lru_cache(maxsize=32)
def get_font(size):
    """Serif font at the given pixel size (cached). Never fails."""
    p = font_path()
    if p:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:          # Pillow < 10.1
        return ImageFont.load_default()


def _has_unicode_glyphs(font):
    return isinstance(font, ImageFont.FreeTypeFont)


def time_decimals(fps):
    """Decimals of the time in ms needed so that consecutive frames show
    different values (at least one)."""
    dt_ms = 1000.0 / fps
    return max(1, int(math.ceil(-math.log10(dt_ms) - 1e-9)))


def frame_time_ms(index, zero_frame, fps):
    """t = (index - zero_frame) / fps, in milliseconds."""
    return (index - zero_frame) * 1000.0 / fps


def format_time(t_ms, decimals=1, unicode_minus=True):
    s = f"{abs(t_ms):.{decimals}f}"
    neg = t_ms < 0 and float(s) != 0.0
    sign = (MINUS if unicode_minus else "-") if neg else ""
    return f"t = {sign}{s} ms"


def format_scale_label(scale_mm, unicode_micro=True):
    """'5 mm', '2.5 mm', '500 µm' (no rounding of the bar length)."""
    if scale_mm >= 1:
        return f"{scale_mm:g} mm"
    mu = MICRO if unicode_micro else "u"
    return f"{scale_mm * 1000:g} {mu}m"


def scale_bar_px(px_per_mm, scale_mm):
    """Length of the scale bar in pixels (distance between tick centres)."""
    return int(round(px_per_mm * scale_mm))


def validate(fps_capture, px_per_mm, scale_mm):
    """Raise ValueError if a parameter cannot produce a valid overlay."""
    for name, v in (("fps_capture", fps_capture), ("px_per_mm", px_per_mm),
                    ("scale_mm", scale_mm)):
        if v is None or not math.isfinite(v) or v <= 0:
            raise ValueError(f"{name} must be a positive number, got {v!r}")


class OverlayRenderer:
    """Fixed layout for one video; render() adds the bar to each frame.

    frame_w, frame_h: size of the (already rotated) input frames.
    max_abs_index: largest |index - zero_frame| expected; it sets the width
    reserved for the time text.
    """

    def __init__(self, frame_w, frame_h, fps_capture, px_per_mm, scale_mm,
                 max_abs_index=10000, decimals=None):
        validate(fps_capture, px_per_mm, scale_mm)
        self.frame_w, self.frame_h = int(frame_w), int(frame_h)
        self.fps = float(fps_capture)
        self.px_per_mm = float(px_per_mm)
        self.scale_mm = float(scale_mm)
        self.decimals = time_decimals(self.fps) if decimals is None \
            else int(decimals)

        long_side = max(self.frame_w, self.frame_h)
        self.font_size = max(30, int(long_side * TIME_FONT_FRACTION))
        self.font = get_font(self.font_size)
        self.scale_font = get_font(
            max(10, int(round(self.font_size * SCALE_FONT_RATIO))))
        self.unicode = _has_unicode_glyphs(self.font)

        probe = ImageDraw.Draw(Image.new("L", (1, 1)))

        def measure(s, f):
            b = probe.textbbox((0, 0), s, font=f)
            return b[2] - b[0], b[3] - b[1]

        # Reference text of maximal width, fixed for the whole video
        max_t = abs(max_abs_index) * 1000.0 / self.fps
        int_digits = max(4, len(str(int(max_t))))
        ref = format_time(-(10 ** int_digits - 1), self.decimals,
                          self.unicode).replace("9", "0")
        ref_w, ref_h = measure(ref, self.font)
        _, digit_h = measure("t = 0123456789 ms", self.font)
        ref_h = max(ref_h, digit_h)

        self.bar_px = scale_bar_px(self.px_per_mm, self.scale_mm)
        self.label = format_scale_label(self.scale_mm, self.unicode)
        label_w, label_h = measure(self.label, self.scale_font)

        pad = max(6, int(ref_h * 0.7))
        lw = max(1, int(long_side / 500))
        lw += (lw + 1) % 2                     # odd width: exact tick centre
        tick = max(3, int(ref_h * 0.40))
        gap = 2 * pad
        self.pad, self.lw, self.tick = pad, lw, tick

        needed_w = pad + ref_w + gap + max(self.bar_px + lw, label_w) + pad
        self.position = ("top" if (self.frame_w >= self.frame_h
                                   and needed_w <= self.frame_w) else "right")

        if self.position == "top":
            group_h = label_h + 4 + 2 * tick
            bar_w, bar_h = self.frame_w, max(ref_h, group_h) + 2 * pad
            self.text_xy = (pad, bar_h / 2.0)
            img = Image.new("L", (bar_w, bar_h), 255)
            d = ImageDraw.Draw(img)
            x2 = bar_w - pad - lw // 2 - 1
            x1 = x2 - self.bar_px
            y_top = (bar_h - group_h) // 2
            cy = y_top + label_h + 4 + tick
            self._hline(d, x1, x2, cy)
            for x in (x1, x2):
                self._vline(d, x, cy - tick, cy + tick)
            d.text(((x1 + x2) / 2.0, cy - tick - 2), self.label, fill=0,
                   font=self.scale_font, anchor="md")
            self.bar_endpoints = ((x1, cy), (x2, cy))
            self.fits = x1 - lw // 2 >= pad + ref_w + pad
        else:
            bar_w = max(ref_w, label_w, 2 * tick + lw) + 2 * pad
            bar_h = self.frame_h
            self.text_xy = (pad, pad + ref_h / 2.0)
            img = Image.new("L", (bar_w, bar_h), 255)
            d = ImageDraw.Draw(img)
            cx = bar_w // 2
            ly = pad + ref_h + gap
            d.text((cx, ly), self.label, fill=0, font=self.scale_font,
                   anchor="mt")
            y1 = ly + label_h + 4 + tick
            y2 = y1 + self.bar_px
            self._vline(d, cx, y1, y2)
            for y in (y1, y2):
                self._hline(d, cx - tick, cx + tick, y)
            self.bar_endpoints = ((cx, y1), (cx, y2))
            self.fits = y2 + lw // 2 < bar_h
        self.bar_w, self.bar_h = bar_w, bar_h
        self._template = img

        if self.position == "top":
            h, w = bar_h + self.frame_h, self.frame_w
        else:
            h, w = self.frame_h, self.frame_w + bar_w
        self.out_h, self.out_w = h + h % 2, w + w % 2

    # Lines drawn as filled rectangles so their width and centre are exact
    def _hline(self, d, x1, x2, y):
        r = self.lw // 2
        d.rectangle([x1 - r, y - r, x2 + r, y + r], fill=0)

    def _vline(self, d, x, y1, y2):
        r = self.lw // 2
        d.rectangle([x - r, y1 - r, x + r, y2 + r], fill=0)

    def time_ms(self, rel_index):
        return rel_index * 1000.0 / self.fps

    def time_text(self, rel_index):
        return format_time(self.time_ms(rel_index), self.decimals,
                           self.unicode)

    def bar_image(self, rel_index):
        """The annotation bar (uint8, gray) for frame index - zero_frame."""
        img = self._template.copy()
        ImageDraw.Draw(img).text(self.text_xy, self.time_text(rel_index),
                                 fill=0, font=self.font, anchor="lm")
        return np.asarray(img)

    def render(self, frame, rel_index):
        """Return the annotated BGR frame (out_h x out_w x 3, uint8)."""
        fh, fw = frame.shape[:2]
        if (fw, fh) != (self.frame_w, self.frame_h):
            raise ValueError(f"frame size {fw}x{fh} differs from the layout "
                             f"{self.frame_w}x{self.frame_h}")
        if frame.ndim == 2:
            frame = np.repeat(frame[:, :, None], 3, axis=2)
        out = np.full((self.out_h, self.out_w, 3), 255, dtype=np.uint8)
        bar = self.bar_image(rel_index)[:, :, None]
        if self.position == "top":
            out[:self.bar_h, :self.bar_w] = bar
            out[self.bar_h:self.bar_h + fh, :fw] = frame
        else:
            out[:fh, :fw] = frame
            out[:self.bar_h, fw:fw + self.bar_w] = bar
        return out


def draw_overlay(frame, rel_index, fps_capture, px_per_mm, scale_mm):
    """One-off version of OverlayRenderer.render (used by the preview)."""
    h, w = frame.shape[:2]
    r = OverlayRenderer(w, h, fps_capture, px_per_mm, scale_mm,
                        max_abs_index=max(10000, abs(rel_index)))
    return r.render(frame, rel_index)
