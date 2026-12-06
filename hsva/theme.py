"""Colours and fonts of the interface (visual identity of ulissesgh.github.io)."""

THEMES = {
    "light": {
        "bg": "#FFFFFF", "panel": "#F4F5F7", "fg": "#000000",
        "fg2": "#5A5F66", "line": "#C8CCD1", "accent": "#002FA7",
        "on_accent": "#FFFFFF", "copper": "#A86421", "copper_line": "#B87333",
        "warn": "#8C2F39", "ok": "#1F5E5B", "entry": "#FFFFFF",
    },
    "dark": {
        "bg": "#1D2027", "panel": "#262A33", "fg": "#E4E6EB",
        "fg2": "#A3A8B3", "line": "#3A3F4B", "accent": "#8AA8FF",
        "on_accent": "#1D2027", "copper": "#D9A441", "copper_line": "#D9A441",
        "warn": "#E08A94", "ok": "#7CC4B5", "entry": "#262A33",
    },
}

UI_FONTS = ("Barlow", "Segoe UI", "Helvetica", "Arial", "DejaVu Sans")
MONO_FONTS = ("IBM Plex Mono", "Consolas", "DejaVu Sans Mono", "Courier New",
              "Courier")


def pick_family(candidates, available):
    """First family of ``candidates`` present in ``available`` (case-insensitive);
    falls back to Tk's own default name, so it never fails."""
    avail = {a.lower() for a in available}
    for c in candidates:
        if c.lower() in avail:
            return c
    return "TkDefaultFont"
