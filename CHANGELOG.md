# Changelog

## 1.0.0 (2026-12-06)

First public version, from the single-file program "Video Processor (Chronos)".

- Package `hsva/` with `run_gui.py` (interface) and `annotate_folder.py` / `python -m hsva` (command line).
- Works with any high-speed camera; Chronos 1.4 frame-rate detection is optional, per sample video or per processed video.
- Interface in English and Spanish, light theme by default and optional dark theme; language, theme and last values saved in the user's configuration folder.
- Worker threads talk to the interface through a queue; the interface is only touched from the main thread. Processing can be stopped.
- Scale in px/mm accepted as a decimal number; scale bar length rounded, not truncated, and measured between tick centres.
- Every decoded frame is processed, whatever the frame count in the file header says.
- Gamma (and the other tone adjustments) in one cached lookup table; overlay fonts and layout computed once per video.
- Contrast now scales around mid-grey instead of acting as a second gain.
- Time decimals chosen so that consecutive frames show different times; minus sign U+2212; µm label with the micro sign.
- New outputs: `<name>_overlay_times.csv` and `parameters.json`.
- `.avi`, `.mov` and `.mkv` inputs besides `.mp4`.
