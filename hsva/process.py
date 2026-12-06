"""Batch processing: read videos, adjust, annotate, write MP4 (and PNG).

Output layout::

    <output>/
        parameters.json                 settings and per-video summary
        videos/<name>_overlay.mp4       annotated video
        videos/<name>_overlay_times.csv frame index and time of each frame
        figures/<name>/frame_00000.png  adjusted frames, without the bar
                                        (only with save_frames)

The time of frame i is t = (i - i0) / fps_capture, with i0 the frame chosen
as t = 0 for that video (0 by default).
"""

import datetime as _dt
import json
import math
import os
from dataclasses import asdict, dataclass, field

import cv2

from . import __version__
from .chronos import detect_capture_fps
from .i18n import tr
from .imageops import DEFAULT_ADJ, apply_adjustments, rotate_frame
from .overlay import OverlayRenderer, validate

VIDEO_EXTS = (".mp4", ".avi", ".mov", ".mkv")
OUTPUT_CODEC = "mp4v"


@dataclass
class Settings:
    fps_capture: float = None      # None: Chronos 1.4 detection per video
    fps_out: float = 30.0
    px_per_mm: float = 16.0
    scale_mm: float = 5.0
    adjustments: dict = field(default_factory=lambda: dict(DEFAULT_ADJ))
    rotation: int = 0
    save_frames: bool = False
    decimals: int = None           # None: automatic from fps_capture
    lang: str = "en"

    def check(self):
        """Raise ValueError if a numeric setting is invalid."""
        if self.fps_capture is not None:
            validate(self.fps_capture, self.px_per_mm, self.scale_mm)
        else:
            validate(1.0, self.px_per_mm, self.scale_mm)
        if not (self.fps_out and math.isfinite(self.fps_out)
                and self.fps_out > 0):
            raise ValueError(f"fps_out must be positive, got {self.fps_out!r}")
        if int(self.rotation) % 90:
            raise ValueError("rotation must be a multiple of 90 degrees")


def list_videos(folder, exts=VIDEO_EXTS):
    exts = tuple(e.lower() for e in exts)
    return sorted(f for f in os.listdir(folder)
                  if f.lower().endswith(exts)
                  and os.path.isfile(os.path.join(folder, f)))


def output_bases(names):
    """Base name for each input; keeps the extension when two inputs share
    the same stem (a.mp4 and a.avi -> a_mp4, a_avi)."""
    stems = [os.path.splitext(n)[0] for n in names]
    out = {}
    for n, s in zip(names, stems):
        if stems.count(s) > 1:
            s = s + "_" + os.path.splitext(n)[1].lstrip(".").lower()
        out[n] = s
    return out


def _noop(*_a, **_k):
    pass


def process_video(video_path, output_dir, settings, zero_frame=0,
                  out_base=None, progress=None, log=None, cancel=None):
    """Annotate one video. Returns a summary dict (``ok`` False on error).

    Frames are read until the decoder stops; the frame count stored in the
    file header is only used for the progress bar and is reported when it
    differs from the number of frames decoded.
    """
    log = log or _noop
    progress = progress or _noop
    L = settings.lang
    name = os.path.basename(video_path)
    base = out_base or os.path.splitext(name)[0]
    summary = {"file": name, "ok": False, "zero_frame": int(zero_frame)}

    fps = settings.fps_capture
    if fps is None:
        det = detect_capture_fps(video_path)
        if not det.ok:
            log(tr("log_detect_fail", L, name=name))
            return summary
        fps = det.fps
        summary["fps_method"] = "chronos14_" + det.method
        log(tr("log_detect_video", L, name=name, w=det.width, h=det.height,
               fps=f"{fps:.0f}", method=tr("method_" + det.method, L)))
    else:
        summary["fps_method"] = "user"
    summary["fps_capture"] = float(fps)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        log(tr("log_open_fail", L, path=video_path))
        return summary
    try:
        header = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if header < 0:
            header = 0
        ok, frame = cap.read()
        if not ok:
            log(tr("log_read_fail", L, path=video_path))
            return summary
        h0, w0 = frame.shape[:2]
        log(tr("log_video_head", L, name=name, n=header, w=w0, h=h0,
               zero=int(zero_frame), rot=int(settings.rotation) % 360))

        first = rotate_frame(frame, settings.rotation)
        fh, fw = first.shape[:2]
        est = max(header, int(zero_frame) + 1, 1)
        max_abs = max(abs(int(zero_frame)), abs(est - 1 - int(zero_frame)))
        try:
            rend = OverlayRenderer(fw, fh, fps, settings.px_per_mm,
                                   settings.scale_mm,
                                   max_abs_index=int(max_abs * 1.25) + 1,
                                   decimals=settings.decimals)
        except ValueError as e:
            log(tr("log_bad_params", L, err=str(e)))
            return summary
        if not rend.fits:
            log(tr("log_bar_too_long", L, px=rend.bar_px))

        vid_dir = os.path.join(output_dir, "videos")
        os.makedirs(vid_dir, exist_ok=True)
        vid_out = os.path.join(vid_dir, f"{base}_overlay.mp4")
        csv_out = os.path.join(vid_dir, f"{base}_overlay_times.csv")
        fig_dir = os.path.join(output_dir, "figures", base)
        if settings.save_frames:
            os.makedirs(fig_dir, exist_ok=True)
        digits = max(5, len(str(est)))

        writer = cv2.VideoWriter(vid_out, cv2.VideoWriter_fourcc(*OUTPUT_CODEC),
                                 float(settings.fps_out),
                                 (rend.out_w, rend.out_h))
        if not writer.isOpened():
            log(tr("log_writer_fail", L, path=vid_out))
            return summary

        idx = 0
        cancelled = False
        try:
            with open(csv_out, "w", encoding="utf-8", newline="") as fcsv:
                fcsv.write("frame,frame_minus_zero,t_ms\n")
                while ok:
                    if cancel is not None and cancel.is_set():
                        cancelled = True
                        break
                    f = rotate_frame(frame, settings.rotation)
                    if f.shape[:2] != (fh, fw):
                        log(tr("log_size_change", L, i=idx))
                        break
                    f = apply_adjustments(f, **settings.adjustments)
                    if settings.save_frames:
                        cv2.imwrite(os.path.join(
                            fig_dir, f"frame_{idx:0{digits}d}.png"), f)
                    rel = idx - int(zero_frame)
                    writer.write(rend.render(f, rel))
                    fcsv.write(f"{idx},{rel},{rend.time_ms(rel):.6f}\n")
                    idx += 1
                    progress(idx, max(header, idx))
                    ok, frame = cap.read()
        finally:
            writer.release()
    finally:
        cap.release()

    summary.update({
        "ok": not cancelled, "cancelled": cancelled,
        "frames_written": idx, "frames_header": header,
        "input_size": [w0, h0], "output_size": [rend.out_w, rend.out_h],
        "overlay_position": rend.position, "scale_bar_px": rend.bar_px,
        "time_decimals": rend.decimals,
        "output_video": os.path.relpath(vid_out, output_dir),
        "times_csv": os.path.relpath(csv_out, output_dir),
    })
    if cancelled:
        log(tr("log_cancelled", L))
        return summary
    if header and header != idx:
        log(tr("log_count_mismatch", L, header=header, n=idx))
    if int(zero_frame) >= idx:
        log(tr("log_zero_beyond", L, zero=int(zero_frame), n=idx))
    log(tr("log_video_ok", L, path=summary["output_video"], n=idx,
           w=rend.out_w, h=rend.out_h))
    if settings.save_frames:
        summary["frames_dir"] = os.path.relpath(fig_dir, output_dir)
        log(tr("log_frames_ok", L, path=summary["frames_dir"], n=idx))
    return summary


def process_folder(folder, output_dir, settings, zeros=None,
                   exts=VIDEO_EXTS, progress=None, log=None, cancel=None):
    """Annotate every video of ``folder``. zeros maps file name -> frame
    index of t = 0. Returns the list of per-video summaries."""
    log = log or _noop
    progress = progress or _noop
    L = settings.lang
    settings.check()
    zeros = zeros or {}
    videos = list_videos(folder, exts)
    if not videos:
        log(tr("log_no_videos", L, exts=" ".join(exts)))
        return []
    n = len(videos)
    log(tr("log_found", L, n=n))
    bases = output_bases(videos)
    results = []
    for vi, name in enumerate(videos):
        if cancel is not None and cancel.is_set():
            break

        def _prog(done, total, vi=vi):
            frac = min(done / total, 1.0) if total else 0.0
            progress((vi + frac) / n)

        res = process_video(os.path.join(folder, name), output_dir, settings,
                            zero_frame=int(zeros.get(name, 0)),
                            out_base=bases[name], progress=_prog, log=log,
                            cancel=cancel)
        results.append(res)
        progress((vi + 1) / n)

    os.makedirs(output_dir, exist_ok=True)
    record = {
        "program": "High-Speed Video Annotator",
        "version": __version__,
        "date": _dt.datetime.now().isoformat(timespec="seconds"),
        "input_folder": os.path.abspath(folder),
        "time_definition": "t_ms = (frame - zero_frame) * 1000 / fps_capture",
        "settings": {k: v for k, v in asdict(settings).items()
                     if k != "lang"},
        "videos": results,
    }
    with open(os.path.join(output_dir, "parameters.json"), "w",
              encoding="utf-8") as fj:
        json.dump(record, fj, indent=2, ensure_ascii=False)
    n_ok = sum(1 for r in results if r.get("ok"))
    log(tr("log_done", L, ok=n_ok, n=n))
    return results
