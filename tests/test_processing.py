import csv
import json

import cv2
import numpy as np
import pytest
from conftest import FPS, N_FRAMES, PX_MM

from hsva import cli, overlay, process
from hsva.imageops import apply_adjustments, tone_lut
from hsva.overlay import OverlayRenderer


def read_all(path):
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    return frames


def run(folder, zeros=None, **kw):
    s = process.Settings(fps_capture=kw.pop("fps", FPS), px_per_mm=PX_MM,
                         scale_mm=kw.pop("scale_mm", 1.0), **kw)
    out = folder / "output"
    res = process.process_folder(str(folder), str(out), s, zeros=zeros)
    return out, res


# ------------------------------------------------------------ frame count

def test_all_frames_written(video_folder):
    out, res = run(video_folder, save_frames=True)
    assert res[0]["ok"] and res[0]["frames_written"] == N_FRAMES
    assert len(read_all(out / "videos" / "drop_overlay.mp4")) == N_FRAMES
    assert len(list((out / "figures" / "drop").glob("*.png"))) == N_FRAMES
    rec = json.loads((out / "parameters.json").read_text(encoding="utf-8"))
    assert rec["videos"][0]["frames_written"] == N_FRAMES


_RealCapture = cv2.VideoCapture


class _LyingCapture:
    """Wraps cv2.VideoCapture; the header frame count is wrong."""
    fake_count = 5

    def __init__(self, *a):
        self._cap = _RealCapture(*a)

    def get(self, prop):
        if prop == cv2.CAP_PROP_FRAME_COUNT:
            return float(self.fake_count)
        return self._cap.get(prop)

    def __getattr__(self, name):
        return getattr(self._cap, name)


@pytest.mark.parametrize("fake", [5, 0, -1, 1000])
def test_unreliable_header_count(video_folder, monkeypatch, fake):
    monkeypatch.setattr(_LyingCapture, "fake_count", fake)
    monkeypatch.setattr(process.cv2, "VideoCapture", _LyingCapture)
    out, res = run(video_folder)
    assert res[0]["frames_written"] == N_FRAMES      # none lost, none invented
    monkeypatch.undo()
    assert len(read_all(out / "videos" / "drop_overlay.mp4")) == N_FRAMES


def test_no_figures_folder_without_save_frames(video_folder):
    out, _ = run(video_folder, save_frames=False)
    assert not (out / "figures").exists()


# ------------------------------------------------------------ even size

@pytest.mark.parametrize("w,h", [(321, 241), (320, 241), (241, 321),
                                 (101, 99)])
def test_renderer_output_is_even(w, h):
    r = OverlayRenderer(w, h, FPS, PX_MM, 1.0)
    out = r.render(np.zeros((h, w, 3), np.uint8), 0)
    assert out.shape == (r.out_h, r.out_w, 3)
    assert r.out_w % 2 == 0 and r.out_h % 2 == 0


def test_odd_input_video_gives_even_output(odd_video):
    out, res = run(odd_video, scale_mm=0.5)
    assert res[0]["input_size"] == [321, 241]
    frames = read_all(out / "videos" / "odd_overlay.mp4")
    assert len(frames) == 12
    h, w = frames[0].shape[:2]
    assert w % 2 == 0 and h % 2 == 0


# ------------------------------------------------------------ time

@pytest.mark.parametrize("i0", [0, 7])
def test_time_of_each_frame(video_folder, i0):
    out, _ = run(video_folder, zeros={"drop.mp4": i0})
    with open(out / "videos" / "drop_overlay_times.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == N_FRAMES
    for k, row in enumerate(rows):
        assert int(row["frame"]) == k
        assert float(row["t_ms"]) == pytest.approx((k - i0) / FPS * 1000.0,
                                                   abs=1e-6)


def test_time_text_in_video(video_folder):
    """The bar in decoded frame k matches the text for t = (k - i0)/fps
    better than the text of neighbouring frames."""
    i0 = 7
    out, _ = run(video_folder, zeros={"drop.mp4": i0})
    frames = read_all(out / "videos" / "drop_overlay.mp4")
    r = OverlayRenderer(320, 240, FPS, PX_MM, 1.0,
                        max_abs_index=int((N_FRAMES - 1 - i0) * 1.25) + 1)
    assert r.position == "top"
    for k in (0, 6, 7, 8, 20):
        bar = frames[k][:r.bar_h, :, 0].astype(float)
        err = {c: np.mean((bar - r.bar_image(c - i0)) ** 2)
               for c in range(max(0, k - 3), min(N_FRAMES, k + 4))}
        assert min(err, key=err.get) == k
    assert r.time_text(-7) == "t = −0.7 ms"
    assert r.time_text(0) == "t = 0.0 ms"


def test_time_decimals_separate_consecutive_frames():
    for fps in (1069, 5481, 10000, 21598, 40413, 1e6):
        d = overlay.time_decimals(fps)
        texts = {overlay.format_time(k * 1000.0 / fps, d) for k in range(50)}
        assert len(texts) == 50, fps
    assert overlay.time_decimals(5481) == 1
    assert overlay.time_decimals(40413) == 2


def test_format_time_minus_sign():
    assert overlay.format_time(-1.25, 2) == "t = −1.25 ms"
    assert overlay.format_time(-0.01, 1) == "t = 0.0 ms"    # no "-0.0"
    assert overlay.format_time(-1.0, 1, unicode_minus=False) == "t = -1.0 ms"


# ------------------------------------------------------------ scale bar

def _tick_centres(profile):
    """Centres of the dark runs of a 1-D profile."""
    dark = profile < 128
    runs, start = [], None
    for i, v in enumerate(list(dark) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start + i - 1) / 2.0)
            start = None
    return runs


@pytest.mark.parametrize("px_mm,scale_mm,expected", [
    (12.5, 2.0, 25),        # int(px/mm) would give 24
    (16.0, 5.0, 80),
    (33.3, 0.3, 10),
])
def test_scale_bar_length_top(px_mm, scale_mm, expected):
    r = OverlayRenderer(1280, 720, FPS, px_mm, scale_mm)
    assert r.position == "top"
    assert r.bar_px == expected
    (x1, cy), (x2, _) = r.bar_endpoints
    assert x2 - x1 == expected
    x0 = x1 - r.lw                                # right of the time text
    row = r.bar_image(0)[cy - r.tick + 1, x0:]    # crosses only the ticks
    centres = _tick_centres(row)
    assert len(centres) == 2
    assert centres[1] - centres[0] == expected


def test_scale_bar_length_side():
    r = OverlayRenderer(240, 640, FPS, 12.5, 4.0)
    assert r.position == "right"
    (cx, y1), (_, y2) = r.bar_endpoints
    col = r.bar_image(0)[:, cx - r.tick + 1]
    centres = [c for c in _tick_centres(col) if c > y1 - 3]
    assert centres[1] - centres[0] == 50
    assert r.fits


def test_scale_labels_si():
    assert overlay.format_scale_label(5) == "5 mm"
    assert overlay.format_scale_label(2.5) == "2.5 mm"
    assert overlay.format_scale_label(0.5) == "500 µm"
    assert overlay.format_scale_label(0.0125) == "12.5 µm"


# ------------------------------------------------------------ validation

@pytest.mark.parametrize("bad", [0, -10, float("nan"), float("inf"), None])
def test_invalid_fps_rejected(bad):
    with pytest.raises(ValueError):
        OverlayRenderer(320, 240, bad, PX_MM, 1.0)
    with pytest.raises(ValueError):
        process.Settings(fps_capture=bad if bad is not None else -1).check()


def test_bar_too_long_is_reported(video_folder):
    logs = []
    s = process.Settings(fps_capture=FPS, px_per_mm=PX_MM, scale_mm=50.0)
    process.process_folder(str(video_folder), str(video_folder / "o"), s,
                           log=logs.append)
    assert any("scale bar" in m for m in logs)


# ------------------------------------------------------------ caches

def test_lut_and_font_are_cached(video_folder):
    tone_lut.cache_clear()
    overlay.get_font.cache_clear()
    run(video_folder, adjustments={"brightness": 5.0, "contrast": 1.2,
                                   "gain": 1.0, "gamma": 0.8,
                                   "sharpen": 0.5})
    assert tone_lut.cache_info().misses == 1
    assert tone_lut.cache_info().hits >= N_FRAMES - 1
    assert overlay.get_font.cache_info().misses <= 2      # time + label


def test_adjustment_formula():
    img = np.arange(256, dtype=np.uint8).reshape(16, 16)
    out = apply_adjustments(img, brightness=10, contrast=1.5, gain=1.2,
                            gamma=2.0)
    v = np.clip((1.2 * img.astype(float) - 127.5) * 1.5 + 127.5 + 10, 0, 255)
    v = 255 * (v / 255) ** 0.5
    assert np.abs(out.astype(float) - v).max() <= 0.5 + 1e-9
    assert np.array_equal(apply_adjustments(img), img)


def test_rotation_changes_layout(video_folder):
    out, res = run(video_folder, rotation=90)
    assert res[0]["overlay_position"] == "right"
    assert res[0]["output_size"][1] == 320


def test_output_names_do_not_collide():
    b = process.output_bases(["a.mp4", "a.avi", "b.mov"])
    assert b == {"a.mp4": "a_mp4", "a.avi": "a_avi", "b.mov": "b"}


# ------------------------------------------------------------ CLI

def test_cli(video_folder, tmp_path, capsys):
    out = tmp_path / "cli_out"
    rc = cli.main([str(video_folder), "-o", str(out), "--fps-capture",
                   str(FPS), "--px-per-mm", "12.5", "--scale-mm", "0.5",
                   "--zero", "drop.mp4=3", "--rotate", "180", "--lang", "es",
                   "-q"])
    assert rc == 0
    assert "Terminado" in capsys.readouterr().out
    rec = json.loads((out / "parameters.json").read_text(encoding="utf-8"))
    v = rec["videos"][0]
    assert v["zero_frame"] == 3 and v["scale_bar_px"] == 6
    assert v["frames_written"] == N_FRAMES


def test_cli_chronos14(odd_video, tmp_path):
    # 321 x 241 is not in the table: the model gives the frame rate
    rc = cli.main([str(odd_video), "-o", str(tmp_path / "o"), "--chronos14",
                   "-q"])
    assert rc == 0
    rec = json.loads((tmp_path / "o" / "parameters.json").read_text())
    assert rec["videos"][0]["fps_method"] == "chronos14_model"


def test_cli_errors(tmp_path):
    assert cli.main([str(tmp_path / "missing"), "--fps-capture", "1"]) == 2
    assert cli.main([str(tmp_path)]) == 2                  # no fps given
    assert cli.main([str(tmp_path), "--fps-capture", "1",
                     "--zero", "bad"]) == 2
