"""Regenerate docs/example_frame.png and docs/screenshot.png.

    xvfb-run -s "-screen 0 1400x900x24" python docs/make_images.py

Both images come from a synthetic video (a 2 mm drop falling at about
1 m/s onto a flat surface, 640 x 360 px, 60 px/mm). The capture frame rate
is the Chronos 1.4 table value for 640 x 360 (5899 fps), so the screenshot
also shows the automatic detection. The example frame is rendered by the
same OverlayRenderer that writes the videos, before MP4 compression.
"""

import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DOCS = os.path.join(ROOT, "docs")

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import ImageGrab  # noqa: E402

from hsva.overlay import OverlayRenderer  # noqa: E402
from hsva.synthetic import drop_frame, drop_positions, make_drop_video  # noqa: E402

W, H, FPS, PXMM, N = 640, 360, 5899.0, 60.0, 40
RADIUS = 60.0
SURFACE = int(0.85 * H)


def example_frame():
    y = drop_positions(N, FPS, PXMM, y0=RADIUS + 4, v0=1.0)
    contact = int(np.argmax(y + RADIUS >= SURFACE))
    k = contact - 5
    frame = drop_frame(W, H, y[k], RADIUS, SURFACE,
                       np.random.default_rng(1))
    r = OverlayRenderer(W, H, FPS, PXMM, 1.0, max_abs_index=N)
    out = r.render(frame, k - contact)
    cv2.imwrite(os.path.join(DOCS, "example_frame.png"), out)
    print("example_frame.png:", r.time_text(k - contact), out.shape)
    return contact


def screenshot(contact):
    tmp = tempfile.mkdtemp(prefix="hsva_docs_")
    os.environ["HSVA_CONFIG_DIR"] = os.path.join(tmp, "config")
    vids = os.path.join(tmp, "session_2026-03-14")
    os.makedirs(vids)
    for name, v0 in (("drop_v1.0.mp4", 1.0), ("drop_v1.4.mp4", 1.4),
                     ("drop_v2.0.mp4", 2.0)):
        make_drop_video(os.path.join(vids, name), w=W, h=H, n=N,
                        fps_capture=FPS, px_per_mm=PXMM, v0=v0)

    from hsva.gui import App
    lang = sys.argv[1] if len(sys.argv) > 1 else "en"
    app = App()
    app._set_lang(lang)
    if os.environ.get("HSVA_DOCS_DARK"):
        app._toggle_theme()

    def pump(cond, timeout=30):
        t0 = time.time()
        while not cond() and time.time() - t0 < timeout:
            app.update()
            time.sleep(0.02)

    app.var_folder.set(vids)
    app.var_output.set(os.path.join(tmp, "output"))
    app.var_px_mm.set("60")
    app.var_scale_mm.set("1")
    app._sliders["contrast"].set(1.15)
    app._on_slider("contrast")
    app._cmb.set("drop_v1.0.mp4")
    app._on_pick_video()
    app._detect()
    pump(lambda: app._det_state[0] in ("ok", "fail"))
    for _ in range(contact):
        app._step(+1)
        pump(lambda: app._pending_seek is None)
    app._mark_zero()
    for _ in range(5):
        app._step(-1)
        pump(lambda: app._pending_seek is None)
    app._run()
    pump(lambda: not app._processing, 120)
    app.update()
    time.sleep(0.3)
    app.update()
    x, y = app.winfo_rootx(), app.winfo_rooty()
    w, h = app.winfo_width(), app.winfo_height()
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h), xdisplay=None)
    name = "screenshot.png" if lang == "en" else f"screenshot_{lang}.png"
    img.save(os.path.join(os.environ.get("HSVA_DOCS_OUT", DOCS), name))
    print(name, img.size)
    app._on_close()


if __name__ == "__main__":
    c = example_frame()
    screenshot(c)
