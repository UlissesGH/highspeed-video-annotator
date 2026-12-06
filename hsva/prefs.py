"""User preferences (language, theme, last folders) in a JSON file.

Location: %APPDATA%/highspeed-video-annotator/prefs.json on Windows,
$XDG_CONFIG_HOME or ~/.config/highspeed-video-annotator/prefs.json elsewhere.
The variable HSVA_CONFIG_DIR overrides the folder.
"""

import json
import os
import sys

from . import APP_ID


def config_dir():
    env = os.environ.get("HSVA_CONFIG_DIR")
    if env:
        return env
    if sys.platform.startswith("win"):
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        root = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
            os.path.expanduser("~"), ".config")
    return os.path.join(root, APP_ID)


def prefs_path():
    return os.path.join(config_dir(), "prefs.json")


def load_prefs():
    try:
        with open(prefs_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_prefs(prefs):
    """Write the preferences; errors are ignored (the program keeps working)."""
    try:
        os.makedirs(config_dir(), exist_ok=True)
        tmp = prefs_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(prefs, f, indent=2, ensure_ascii=False)
        os.replace(tmp, prefs_path())
    except OSError:
        pass
