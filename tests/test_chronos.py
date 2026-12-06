import numpy as np
import pytest
from conftest import needs_ffmpeg, write_raw_video

from hsva import chronos
from hsva.synthetic import drop_frame


def test_table_has_22_points_and_lookup_is_exact():
    assert len(chronos.CHRONOS14_TABLE) == 22
    for (w, h), f in chronos.CHRONOS14_TABLE.items():
        assert chronos.chronos14_fps(w, h) == (float(f), "table")


def test_model_reproduces_table():
    errs = np.array([abs(e) for *_, e in chronos.model_errors()])
    # values stated in the README and in chronos.py
    assert errs.max() < 0.0084            # 0.83 % at 320 x 96
    assert errs.mean() < 0.0018           # 0.17 %
    worst = max(chronos.model_errors(), key=lambda r: abs(r[4]))
    assert worst[:2] == (320, 96)


def test_coefficients_are_the_least_squares_fit():
    T = chronos.CHRONOS14_TABLE
    A = np.array([[w * h, h, 1.0] for (w, h) in T])
    y = np.array([1.0 / f for f in T.values()])
    c, *_ = np.linalg.lstsq(A, y, rcond=None)
    np.testing.assert_allclose(c, [chronos.ALPHA, chronos.BETA,
                                   chronos.GAMMA], rtol=1e-5)


def test_model_for_unlisted_resolution():
    fps, method = chronos.chronos14_fps(1280, 800)
    assert method == "model"
    # between the 1280x720 and 1280x1024 table values
    assert 1069 < fps < 1519
    assert fps == pytest.approx(1.0 / (chronos.ALPHA * 1280 * 800
                                       + chronos.BETA * 800 + chronos.GAMMA))


@needs_ffmpeg
@pytest.mark.parametrize("size,method", [((320, 96), "table"),
                                         ((336, 200), "model")])
def test_detect_from_video_file(tmp_path, size, method):
    w, h = size
    p = tmp_path / "c.mkv"
    write_raw_video(p, [drop_frame(w, h, 40, 10, h - 5) for _ in range(3)])
    det = chronos.detect_capture_fps(p)
    assert det.ok and (det.width, det.height) == size
    assert det.method == method
    assert det.fps == pytest.approx(chronos.chronos14_fps(w, h)[0])


def test_detect_missing_file(tmp_path):
    det = chronos.detect_capture_fps(tmp_path / "none.mp4")
    assert not det.ok and det.fps == 0.0
