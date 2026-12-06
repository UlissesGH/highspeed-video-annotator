import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from hsva.synthetic import drop_frame, make_drop_video  # noqa: E402

FPS = 10000.0       # capture frame rate used in the tests
PX_MM = 40.0
N_FRAMES = 25


@pytest.fixture(autouse=True)
def _isolated_prefs(tmp_path, monkeypatch):
    monkeypatch.setenv("HSVA_CONFIG_DIR", str(tmp_path / "config"))


@pytest.fixture
def video_folder(tmp_path):
    d = tmp_path / "videos"
    d.mkdir()
    make_drop_video(d / "drop.mp4", w=320, h=240, n=N_FRAMES,
                    fps_capture=FPS, px_per_mm=PX_MM)
    return d


def write_raw_video(path, frames, fps=30):
    """Write frames (list of BGR arrays, any size) losslessly with ffmpeg."""
    h, w = frames[0].shape[:2]
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
         "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
         "-c:v", "ffv1", str(path)],
        input=np.stack(frames).tobytes(), check=True)


needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None,
                                  reason="ffmpeg not installed")


@pytest.fixture
def odd_video(tmp_path):
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")
    d = tmp_path / "odd"
    d.mkdir()
    frames = [drop_frame(321, 241, 60 + 4 * i, 30, 210) for i in range(12)]
    write_raw_video(d / "odd.mkv", frames)
    return d
