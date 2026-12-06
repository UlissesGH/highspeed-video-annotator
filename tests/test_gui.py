import json
import os
import time

import pytest
from conftest import N_FRAMES

pytestmark = pytest.mark.skipif(
    not os.environ.get("DISPLAY") and os.name != "nt",
    reason="no display (run with xvfb-run)")


@pytest.fixture
def app():
    from hsva.gui import App
    a = App()
    a.update()
    yield a
    try:
        a._on_close()
    except Exception:
        pass


def _pump(a, cond, timeout=60):
    t0 = time.time()
    while not cond() and time.time() - t0 < timeout:
        a.update()
        time.sleep(0.02)
    return cond()


def test_language_and_theme_are_remembered(app, tmp_path):
    from hsva.prefs import prefs_path
    app._set_lang("es")
    app._toggle_theme()
    assert app._btn_run.cget("text") == "PROCESAR TODOS LOS VIDEOS"
    with open(prefs_path(), encoding="utf-8") as f:
        p = json.load(f)
    assert p["lang"] == "es" and p["theme"] == "dark"
    app._set_lang("en")
    assert app._btn_run.cget("text") == "PROCESS ALL VIDEOS"


def test_every_registered_widget_is_translated(app):
    from hsva.i18n import STRINGS
    for lang in ("en", "es"):
        app._set_lang(lang)
        i = 0 if lang == "en" else 1
        for w, key, opt in app._tw:
            assert w.cget(opt) == STRINGS[key][i]


def test_preview_and_run_through_queue(app, video_folder):
    app.var_folder.set(str(video_folder))
    app.var_fps.set("10000")
    app.var_px_mm.set("40")
    app.var_scale_mm.set("1")
    app._cmb.set("drop.mp4")
    app._on_pick_video()
    app.update()
    assert app._prev_frame is not None
    app._step(+1)
    _pump(app, lambda: app._prev_index == 1, 5)
    app._mark_zero()
    assert app._zero_frames == {"drop.mp4": 1}
    app._run()
    assert app._processing
    assert _pump(app, lambda: not app._processing)
    out = video_folder / "output" / "parameters.json"
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["videos"][0]["zero_frame"] == 1
    assert rec["videos"][0]["frames_written"] == N_FRAMES
    assert app._prog["value"] == 100
