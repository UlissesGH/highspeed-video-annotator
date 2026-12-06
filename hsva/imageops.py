"""Point adjustments, sharpening and rotation of 8-bit BGR frames."""

from functools import lru_cache

import cv2
import numpy as np

DEFAULT_ADJ = {"brightness": 0.0, "contrast": 1.0, "gain": 1.0,
               "gamma": 1.0, "sharpen": 0.0}

# (key, lower limit, upper limit) of each adjustment, as in the interface
ADJ_RANGES = {"brightness": (-127.0, 127.0), "contrast": (0.1, 4.0),
              "gain": (0.1, 4.0), "gamma": (0.1, 4.0), "sharpen": (0.0, 3.0)}


@lru_cache(maxsize=64)
def tone_lut(brightness=0.0, contrast=1.0, gain=1.0, gamma=1.0):
    """256-entry lookup table for gain, contrast, brightness and gamma.

    v' = (gain*v - 127.5)*contrast + 127.5 + brightness, clipped to [0, 255],
    then v'' = 255*(v'/255)**(1/gamma). The table is cached, so a whole video
    uses a single table instead of one per frame.
    """
    v = np.arange(256, dtype=np.float64)
    v = (gain * v - 127.5) * contrast + 127.5 + brightness
    v = np.clip(v, 0.0, 255.0)
    if gamma != 1.0 and gamma > 0:
        v = 255.0 * (v / 255.0) ** (1.0 / gamma)
    return np.clip(np.rint(v), 0, 255).astype(np.uint8)


def apply_adjustments(frame, brightness=0.0, contrast=1.0, gain=1.0,
                      gamma=1.0, sharpen=0.0):
    """Apply tone adjustments and unsharp masking to a uint8 frame."""
    lut = tone_lut(float(brightness), float(contrast), float(gain),
                   float(gamma))
    img = cv2.LUT(frame, lut)
    if sharpen > 0:
        blurred = cv2.GaussianBlur(img, (5, 5), 0)
        img = cv2.addWeighted(img, 1.0 + sharpen, blurred, -sharpen, 0)
    return img


def rotate_frame(frame, rotation):
    """Rotate clockwise by 0, 90, 180 or 270 degrees (taken modulo 360)."""
    rotation = int(rotation) % 360
    if rotation == 90:
        return cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
    if rotation == 180:
        return cv2.rotate(frame, cv2.ROTATE_180)
    if rotation == 270:
        return cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return frame
