# High-Speed Video Annotator

Batch annotation of high-speed camera videos. The program reads every video of a folder, applies tone adjustments and rotation, and writes new videos with a white bar that shows the real time of each frame (t in ms, from the capture frame rate) and a scale bar (mm or µm). The frame chosen as t = 0 can be set for each video. Optionally it also saves the adjusted frames as PNG images.

It works with videos from any high-speed camera: the user gives the capture frame rate. For the Kron Technologies Chronos 1.4 there is an optional automatic detection of the capture frame rate from the video resolution.

Written by Ulisses J. Gutiérrez-Hernández with the assistance of Claude (Anthropic).

Versión en español: [README_es.md](README_es.md). Program page: <https://ulissesgh.github.io/en/programs/highspeed-video-annotator.html>.

![Annotated frame of a synthetic video: a 2 mm drop 0.8 ms before contact, scale bar 1 mm](docs/example_frame.png)

*Annotated frame of a synthetic test video (2 mm drop falling at about 1 m/s, 640 x 360 px, 5899 fps, 60 px/mm). t = 0 is the frame of contact with the surface.*

## What it does

- Processes all `.mp4`, `.avi`, `.mov` and `.mkv` files of a folder, in alphabetical order.
- Adjusts brightness, contrast, gain, gamma and sharpening, and rotates by 90°, 180° or 270°.
- Adds a white bar with `t = … ms` and a scale bar of chosen length. The bar goes above horizontal frames and on the right of vertical frames (or when the content does not fit above).
- Sets t = 0 at the first frame of every video, or at a frame chosen per video in the preview.
- Writes the frame-to-time table of each video (CSV) and a record of all settings (`parameters.json`).
- Runs with a graphical interface (English or Spanish, light or dark theme) or from the command line, for example over SSH on a computer without a display.

## Installation

Python 3.9 or newer (tested with 3.12).

```
git clone https://github.com/UlissesGH/highspeed-video-annotator
cd highspeed-video-annotator
python -m pip install -r requirements.txt
```

On a server without a display, `opencv-python-headless` can replace `opencv-python`. tkinter comes with the python.org installers; on Debian or Ubuntu install `python3-tk`.

`ffprobe` (part of [FFmpeg](https://ffmpeg.org)) is optional. The Chronos 1.4 detection uses it to read the frame size and falls back to OpenCV when it is not installed.

The time stamp uses Times New Roman. When it is missing, the program uses Liberation Serif (same metrics), FreeSerif or DejaVu Serif, in that order, and the default Pillow font as a last resort. The variable `HSVA_OVERLAY_FONT` can point to another `.ttf` file.

## Graphical interface

```
python run_gui.py
```

![Interface](docs/screenshot.png)

1. Choose the folder with the videos and the output folder (default: `<input>/output`).
2. Type the capture frame rate of the camera in frames per second. For a Chronos 1.4, **Detect (Chronos 1.4)** reads it from the resolution of the sample video, or the check box applies the detection to each video when processing.
3. Type the scale in px/mm and the scale bar length in mm (0.5 gives a 500 µm bar).
4. Click the preview to open a sample video, or pick one from the list. Move through the frames with the slider or with ◀ ▶ and adjust the image. The preview shows the bar as it will appear in the output.
5. To set t = 0, go to the frame (for example the impact) and click **Set t = 0 at this frame**. This changes the mode to **Set per video**; videos without a chosen frame use frame 0.
6. Click **PROCESS ALL VIDEOS**. The same button stops the processing.

The language (EN/ES), the theme and the last values are saved in `~/.config/highspeed-video-annotator/prefs.json` (Linux and macOS) or `%APPDATA%\highspeed-video-annotator\prefs.json` (Windows).

## Command line

```
python annotate_folder.py VIDEOS/ --fps-capture 5481 --px-per-mm 16 --scale-mm 5
python -m hsva VIDEOS/ --chronos14 --px-per-mm 42.5 --scale-mm 0.5 \
       --zero shot01.mp4=118 --zero shot02.mp4=97 --rotate 90 --save-frames
```

| Option | Meaning |
|---|---|
| `INPUT` | folder with the videos |
| `-o, --output` | output folder (default `INPUT/output`) |
| `--fps-capture F` | capture frame rate (frames/s) |
| `--chronos14` | Chronos 1.4 only: capture frame rate of each video from its resolution |
| `--fps-out F` | frame rate of the output video (default 30) |
| `--px-per-mm S` | image scale (default 16) |
| `--scale-mm L` | scale bar length in mm (default 5) |
| `--brightness`, `--contrast`, `--gain`, `--gamma`, `--sharpen` | image adjustments (defaults 0, 1, 1, 1, 0) |
| `--rotate {0,90,180,270}` | clockwise rotation |
| `--zero NAME=FRAME` | frame of t = 0 for one video (repeatable) |
| `--zeros FILE.json` | `{"name.mp4": frame, ...}` for many videos |
| `--save-frames` | also write the adjusted frames as PNG |
| `--decimals N` | decimals of t (default: enough to separate consecutive frames) |
| `--ext .mp4 .avi` | extensions to process |
| `--lang {en,es}` | language of the messages |

The exit code is 0 when every video was processed, 1 when one failed and 2 for invalid arguments.

## How the time is computed

The frames are numbered i = 0, 1, 2, … in the order the decoder returns them. With i0 the frame chosen as t = 0 and f the capture frame rate,

```
t = (i − i0) / f
```

shown in milliseconds. The number of decimals is the smallest (at least one) that gives a different value to consecutive frames: one decimal up to 10 000 fps, two up to 100 000 fps. The frame rate stored in the file is the playback rate and is not used for the time. The output videos play at the rate given by `--fps-out` (30 fps by default).

The program does not trust the frame count written in the file header: it reads frames until the decoder stops, so no frame is lost or added. When the header count differs from the number of frames decoded, the log says so.

## Capture frame rate of the Chronos 1.4

The Chronos 1.4 records each resolution at a fixed maximum frame rate. Kron Technologies lists 22 resolutions in its help-center page [Table: Resolution, Frame Rate, and Record Times for Chronos 1.4](https://support.krontech.ca/en/articles/8858924-table-resolution-frame-rate-and-record-times-for-chronos-1-4). When the video size is in that table, we use the listed value. For other sizes we use an empirical model of the frame period:

```
1/f = α·w·h + β·h + γ
α = 6.967488e-10 s   (time per pixel, 1.435 Gpx/s)
β = 2.026169e-08 s   (time per row, 20.3 ns)
γ = 1.603136e-06 s   (time per frame, 1.60 µs)
```

with w and h in pixels. The coefficients are the linear least-squares fit of 1/f to the 22 table points. Against the table, the model gives a maximum relative error of 0.83 % (320 x 96 px), a mean absolute error of 0.17 % and an RMS error of 0.31 %. The largest errors are at 96 and 120 rows with widths of 320 and 336 px.

| Resolution (px) | Table (fps) | Model (fps) | Error (%) |
|---|---|---|---|
| 1280 x 1024 | 1069 | 1069 | −0.01 |
| 1280 x 720 | 1519 | 1519 | 0.00 |
| 1280 x 512 | 2134 | 2134 | 0.00 |
| 1280 x 360 | 3030 | 3031 | +0.02 |
| 1280 x 240 | 4532 | 4535 | +0.07 |
| 1280 x 120 | 8986 | 9005 | +0.21 |
| 1280 x 96 | 11184 | 11215 | +0.28 |
| 1024 x 768 | 1770 | 1770 | −0.02 |
| 1024 x 576 | 2357 | 2357 | +0.01 |
| 800 x 600 | 2871 | 2872 | +0.03 |
| 800 x 480 | 3585 | 3586 | +0.02 |
| 640 x 480 | 4434 | 4437 | +0.07 |
| 640 x 360 | 5899 | 5902 | +0.05 |
| 640 x 240 | 8810 | 8812 | +0.02 |
| 640 x 120 | 17391 | 17378 | −0.08 |
| 640 x 96 | 21598 | 21572 | −0.12 |
| 336 x 240 | 15968 | 15961 | −0.04 |
| 336 x 120 | 31294 | 31126 | −0.54 |
| 336 x 96 | 38726 | 38428 | −0.77 |
| 320 x 240 | 16682 | 16673 | −0.05 |
| 320 x 120 | 32667 | 32478 | −0.58 |
| 320 x 96 | 40413 | 40076 | −0.83 |

The detection assumes that the camera recorded at the maximum frame rate for that resolution, and that the video was saved at the recorded size (not cropped, scaled or rotated). If the frame rate was lowered on the camera, type the real value. For any other camera, type the capture frame rate.

## Scale bar

The bar length in pixels is round(px/mm × length in mm), measured between the centres of the two end ticks. The label uses SI units: `5 mm`, `2.5 mm`, `500 µm`. Rotation by multiples of 90° does not change the scale. If the bar does not fit in the frame, the log gives a warning.

## Output

```
<output>/
  parameters.json                   settings, version and a summary per video
  videos/<name>_overlay.mp4         annotated video (MPEG-4 Part 2, "mp4v")
  videos/<name>_overlay_times.csv   frame, frame − i0, t_ms for each frame
  figures/<name>/frame_00000.png    adjusted frames without the bar (--save-frames)
```

Both dimensions of the output video are even; a white row or column is added when needed. When two inputs share a name (`a.mp4`, `a.avi`), the extension is added to the output name (`a_mp4_overlay.mp4`).

## Limitations

- The output codec is "mp4v" (MPEG-4 Part 2), which OpenCV writes without extra libraries. For H.264, convert afterwards, for example `ffmpeg -i in.mp4 -c:v libx264 -crf 18 -pix_fmt yuv420p out.mp4`.
- Frames are processed as 8-bit BGR, as OpenCV decodes them. Raw 12-bit data from the camera is not read.
- The preview jumps to a frame with `CAP_PROP_POS_FRAMES`. With most MP4 files this is exact; with some codecs it may land on a nearby frame. Before setting t = 0 on such files, step with ◀ ▶ from a known frame. The processing itself reads every frame in order.
- The Chronos 1.4 detection only applies to that camera and assumes the maximum frame rate for each resolution.
- Contrast scales around mid-grey (127.5) after the gain; brightness is added in grey levels (−127 to 127).
- On macOS the native Tk buttons may ignore some colours of the theme.

## Tests

```
python -m pip install pytest
python -m pytest tests
```

The tests make short synthetic videos of a falling drop with OpenCV (and with FFmpeg for odd frame sizes) and check: the number of frames written, even output size, the time of frame k against (k − i0)/f (in the CSV and in the decoded bar), the scale bar length in pixels, the Chronos table and model, and that every text exists in both languages. The interface tests need a display; on Linux use `xvfb-run -a python -m pytest tests`.

`docs/make_images.py` regenerates `docs/example_frame.png` and the screenshots.

## Credits

High-Speed Video Annotator was written by Ulisses J. Gutiérrez-Hernández (Facultad de Ciencias, UNAM) with the assistance of Claude (Anthropic). The Chronos 1.4 frame rates come from Kron Technologies.

To cite the program, see [CITATION.cff](CITATION.cff).

## License

MIT. See [LICENSE](LICENSE).

Website: <https://ulissesgh.github.io>
