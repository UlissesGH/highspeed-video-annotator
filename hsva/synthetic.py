"""Synthetic shadowgraph video: a dark drop falling onto a flat surface.

Used by the tests and to make docs/example_frame.png. The drop moves with
constant acceleration g from speed v0, seen in back-lighting (dark disc with
a bright central spot) above a dark substrate.
"""

import cv2
import numpy as np


def drop_frame(w, h, y_center, radius, surface_y, rng=None, noise=3.0):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx = w / 2.0
    r2 = ((xx - cx) ** 2 + (yy - h / 2.0) ** 2) / (0.6 * max(w, h)) ** 2
    img = 225.0 - 25.0 * r2                       # back-light with vignette
    img[yy >= surface_y] = 45.0                   # substrate
    d = np.sqrt((xx - cx) ** 2 + (yy - y_center) ** 2)
    edge = np.clip((radius - d) / 1.5, 0.0, 1.0)  # anti-aliased edge
    img = img * (1 - edge) + 30.0 * edge
    spot = np.exp(-(d / (0.18 * radius)) ** 2)    # transmitted light
    img = img + 150.0 * spot * edge
    if rng is not None and noise > 0:
        img = img + rng.normal(0.0, noise, img.shape)
    g = np.clip(img, 0, 255).astype(np.uint8)
    return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)


def drop_positions(n, fps_capture, px_per_mm, y0, v0=1.0, g=9.81):
    """Centre height (px) of the drop in each frame."""
    t = np.arange(n) / fps_capture
    return y0 + (v0 * t + 0.5 * g * t ** 2) * 1000.0 * px_per_mm


def make_drop_video(path, w=320, h=240, n=40, fps_capture=10000.0,
                    px_per_mm=40.0, diameter_mm=2.0, v0=1.0, fps_file=30.0,
                    seed=0, codec="mp4v"):
    """Write the video and return (frames written, contact frame index).

    The contact frame is the first frame where the drop touches the surface;
    after contact the drop is drawn flattened onto the surface.
    """
    rng = np.random.default_rng(seed)
    radius = 0.5 * diameter_mm * px_per_mm
    surface_y = int(0.85 * h)
    y = drop_positions(n, fps_capture, px_per_mm, y0=radius + 4, v0=v0)
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec),
                             fps_file, (w, h))
    if not writer.isOpened():
        raise OSError(f"cannot write {path}")
    contact = None
    for i in range(n):
        yc = y[i]
        if yc + radius >= surface_y:
            if contact is None:
                contact = i
            yc = surface_y - radius + (yc + radius - surface_y) * 0.2
        writer.write(drop_frame(w, h, yc, radius, surface_y, rng))
    writer.release()
    return n, contact
