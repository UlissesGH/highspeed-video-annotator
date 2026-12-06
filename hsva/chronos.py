"""Capture frame rate of the Kron Technologies Chronos 1.4.

This module only applies to the Chronos 1.4. Other high-speed cameras store
the playback frame rate in the file, not the capture frame rate, and the user
has to type the capture value.

The Chronos 1.4 records each resolution at a fixed maximum frame rate. The
values in ``CHRONOS14_TABLE`` are the 22 resolutions of the Kron
Technologies help-center page "Table: Resolution, Frame Rate, and Record
Times for Chronos 1.4" (``CHRONOS14_SOURCE``; values checked against the
page on 2026-12-06).

For other resolutions we use an empirical model of the frame period,

    1/fps = alpha * w * h + beta * h + gamma,

with w and h in pixels. We read alpha as the time per pixel, beta as a fixed
time per sensor row and gamma as a fixed time per frame. The three
coefficients come from a linear least-squares fit of 1/fps to the 22 table
points. Against the table the model gives a maximum relative error of 0.83 %
(320 x 96) and a mean absolute relative error of 0.17 %; ``model_errors()``
recomputes these numbers.
"""

import json
import shutil
import subprocess
from dataclasses import dataclass

CHRONOS14_SOURCE = ("https://support.krontech.ca/en/articles/"
                    "8858924-table-resolution-frame-rate-and-record-times-"
                    "for-chronos-1-4")

# (width, height) -> maximum frame rate (frames per second)
CHRONOS14_TABLE = {
    (1280, 1024): 1069, (1280, 720): 1519, (1280, 512): 2134,
    (1280, 360): 3030, (1280, 240): 4532, (1280, 120): 8986,
    (1280, 96): 11184,
    (1024, 768): 1770, (1024, 576): 2357,
    (800, 600): 2871, (800, 480): 3585,
    (640, 480): 4434, (640, 360): 5899, (640, 240): 8810,
    (640, 120): 17391, (640, 96): 21598,
    (336, 240): 15968, (336, 120): 31294, (336, 96): 38726,
    (320, 240): 16682, (320, 120): 32667, (320, 96): 40413,
}

# Least-squares coefficients of 1/fps = ALPHA*w*h + BETA*h + GAMMA (seconds)
ALPHA = 6.967488e-10   # s per pixel
BETA = 2.026169e-08    # s per row
GAMMA = 1.603136e-06   # s per frame


def chronos14_model_fps(w, h):
    """Frame rate predicted by the empirical model for a w x h frame."""
    inv_fps = ALPHA * w * h + BETA * h + GAMMA
    return 1.0 / inv_fps if inv_fps > 0 else 0.0


def chronos14_fps(w, h):
    """Return (fps, method): the table value if (w, h) is listed, otherwise
    the model value. method is "table" or "model"."""
    if (w, h) in CHRONOS14_TABLE:
        return float(CHRONOS14_TABLE[(w, h)]), "table"
    return chronos14_model_fps(w, h), "model"


def model_errors():
    """Relative error of the model at each table point.

    Returns a list of (w, h, fps_table, fps_model, rel_error), with
    rel_error = (fps_model - fps_table) / fps_table.
    """
    rows = []
    for (w, h), f in CHRONOS14_TABLE.items():
        p = chronos14_model_fps(w, h)
        rows.append((w, h, f, p, (p - f) / f))
    return rows


def ffprobe_available():
    return shutil.which("ffprobe") is not None


def read_resolution(path):
    """Return (width, height, reader). reader is "ffprobe", "OpenCV" or ""."""
    exe = shutil.which("ffprobe")
    if exe:
        try:
            r = subprocess.run(
                [exe, "-v", "quiet", "-print_format", "json",
                 "-show_streams", "-select_streams", "v:0", str(path)],
                capture_output=True, text=True, timeout=15, check=False)
            if r.returncode == 0 and r.stdout:
                for s in json.loads(r.stdout).get("streams", []):
                    w, h = int(s.get("width", 0)), int(s.get("height", 0))
                    if w > 0 and h > 0:
                        return w, h, "ffprobe"
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    try:
        import cv2
        cap = cv2.VideoCapture(str(path))
        try:
            if cap.isOpened():
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                if w > 0 and h > 0:
                    return w, h, "OpenCV"
        finally:
            cap.release()
    except Exception:  # noqa: BLE001  (OpenCV raises several types)
        pass
    return 0, 0, ""


@dataclass
class Detection:
    fps: float          # 0.0 when detection failed
    width: int
    height: int
    method: str         # "table", "model" or "" on failure
    reader: str         # "ffprobe", "OpenCV" or ""

    @property
    def ok(self):
        return self.fps > 0


def detect_capture_fps(path):
    """Capture frame rate of a Chronos 1.4 recording from its resolution.

    The frame size is read from the file (ffprobe, else OpenCV). It must be
    the size recorded by the camera: a cropped, scaled or rotated export
    gives a wrong value.
    """
    w, h, reader = read_resolution(path)
    if w <= 0 or h <= 0:
        return Detection(0.0, 0, 0, "", "")
    fps, method = chronos14_fps(w, h)
    return Detection(fps, w, h, method, reader)
