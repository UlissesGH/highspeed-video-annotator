"""Command-line interface (no display needed, works over SSH).

    python annotate_folder.py VIDEOS/ --fps-capture 5481 --px-per-mm 16
    python -m hsva VIDEOS/ --chronos14 --px-per-mm 16 --zero shot01.mp4=120
"""

import argparse
import json
import os
import sys

from . import __version__
from .i18n import LANGS, tr
from .imageops import ADJ_RANGES, DEFAULT_ADJ
from .prefs import load_prefs
from .process import VIDEO_EXTS, Settings, process_folder


def build_parser():
    p = argparse.ArgumentParser(
        prog=("python -m hsva" if sys.argv[0].endswith("__main__.py")
              else "annotate_folder.py"),
        description="Annotate every high-speed video of a folder with the "
                    "real time t = (i - i0)/fps_capture and a scale bar.")
    p.add_argument("input", help="folder with the videos")
    p.add_argument("-o", "--output",
                   help="output folder (default: INPUT/output)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--fps-capture", type=float,
                   help="capture frame rate of the camera (frames/s)")
    g.add_argument("--chronos14", action="store_true",
                   help="Kron Technologies Chronos 1.4 only: take the capture "
                        "frame rate of each video from its resolution")
    p.add_argument("--fps-out", type=float, default=30.0,
                   help="frame rate of the output video (default 30)")
    p.add_argument("--px-per-mm", type=float, default=16.0,
                   help="image scale in pixels per millimetre (default 16)")
    p.add_argument("--scale-mm", type=float, default=5.0,
                   help="scale bar length in mm (default 5; 0.5 = 500 µm)")
    for key in ("brightness", "contrast", "gain", "gamma", "sharpen"):
        lo, hi = ADJ_RANGES[key]
        p.add_argument(f"--{key}", type=float, default=DEFAULT_ADJ[key],
                       help=f"{key} (default {DEFAULT_ADJ[key]:g}; "
                            f"interface range {lo:g} to {hi:g})")
    p.add_argument("--rotate", type=int, default=0, choices=(0, 90, 180, 270),
                   help="clockwise rotation in degrees")
    p.add_argument("--zero", action="append", default=[], metavar="NAME=FRAME",
                   help="frame index of t = 0 for one video (repeatable)")
    p.add_argument("--zeros", metavar="FILE.json",
                   help='JSON file {"video.mp4": frame, ...} with t = 0 '
                        "per video")
    p.add_argument("--save-frames", action="store_true",
                   help="also write the adjusted frames as PNG")
    p.add_argument("--decimals", type=int,
                   help="decimals of t in ms (default: enough to separate "
                        "consecutive frames)")
    p.add_argument("--ext", nargs="+", default=list(VIDEO_EXTS),
                   help="video extensions to process (default: %(default)s)")
    p.add_argument("--lang", choices=LANGS,
                   help="language of the messages (default: the one saved "
                        "by the interface, else en)")
    p.add_argument("-q", "--quiet", action="store_true",
                   help="no progress line")
    p.add_argument("--version", action="version",
                   version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    lang = args.lang or load_prefs().get("lang", "en")
    if lang not in LANGS:
        lang = "en"

    if not os.path.isdir(args.input):
        print(tr("cli_bad_input", lang, path=args.input), file=sys.stderr)
        return 2
    if args.fps_capture is None and not args.chronos14:
        print(tr("cli_need_fps", lang), file=sys.stderr)
        return 2

    zeros = {}
    if args.zeros:
        with open(args.zeros, encoding="utf-8") as f:
            zeros.update({str(k): int(v) for k, v in json.load(f).items()})
    for item in args.zero:
        name, sep, val = item.rpartition("=")
        try:
            if not sep or not name:
                raise ValueError
            zeros[name] = int(val)
        except ValueError:
            print(tr("cli_bad_zero", lang, val=item), file=sys.stderr)
            return 2

    exts = tuple(e if e.startswith(".") else "." + e for e in args.ext)
    settings = Settings(
        fps_capture=None if args.chronos14 else args.fps_capture,
        fps_out=args.fps_out, px_per_mm=args.px_per_mm,
        scale_mm=args.scale_mm,
        adjustments={k: getattr(args, k) for k in DEFAULT_ADJ},
        rotation=args.rotate, save_frames=args.save_frames,
        decimals=args.decimals, lang=lang)
    try:
        settings.check()
    except ValueError as e:
        print(tr("log_bad_params", lang, err=str(e)), file=sys.stderr)
        return 2

    output = args.output or os.path.join(args.input, "output")
    tty = sys.stderr.isatty() and not args.quiet

    def progress(frac):
        if tty:
            sys.stderr.write("\r" + tr("cli_progress", lang, pct=100 * frac))
            sys.stderr.flush()

    def log(msg):
        if tty:
            sys.stderr.write("\r" + " " * 10 + "\r")
        print(msg, flush=True)

    results = process_folder(args.input, output, settings, zeros=zeros,
                             exts=exts, progress=progress, log=log)
    if tty:
        sys.stderr.write("\n")
    print(tr("cli_output", lang, path=os.path.abspath(output)))
    return 0 if results and all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
