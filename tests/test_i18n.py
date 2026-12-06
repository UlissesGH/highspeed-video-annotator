import os
import re
import string

from hsva.i18n import LANGS, STRINGS, tr

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "hsva")


def _fields(s):
    return sorted({f for _, f, _, _ in string.Formatter().parse(s) if f})


def test_every_key_has_both_languages():
    assert LANGS == ("en", "es")
    for key, pair in STRINGS.items():
        assert len(pair) == 2, key
        assert all(isinstance(s, str) and s.strip() for s in pair), key
        assert _fields(pair[0]) == _fields(pair[1]), key


def test_no_em_dash():
    for key, pair in STRINGS.items():
        assert all("\u2014" not in s for s in pair), key


def _source():
    text = ""
    for fn in os.listdir(PKG):
        if fn.endswith(".py"):
            with open(os.path.join(PKG, fn), encoding="utf-8") as f:
                text += f.read()
    return text


def test_all_keys_used_in_code_exist():
    src = _source()
    used = set(re.findall(r'tr\(\s*"([a-z0-9_]+)"(?!\s*\+)', src))
    used |= set(re.findall(r'(?:self\._tr_w|_label|_button|_section)\([^)]*?"'
                           r'((?:sec|lbl|btn|chk|rb|adj)_[a-z0-9_]+)"', src))
    assert used, "no keys found"
    missing = sorted(k for k in used if k not in STRINGS)
    assert not missing, missing
    # keys built at run time
    for prefix, names in (("status_", ("ready", "processing", "done",
                                       "done_errors", "cancelled", "error")),
                          ("method_", ("table", "model")),
                          ("adj_", ("brightness", "contrast", "gain", "gamma",
                                    "sharpen"))):
        for n in names:
            assert prefix + n in STRINGS


def test_no_unused_keys():
    src = _source()
    dynamic = ("status_", "method_", "adj_")
    unused = [k for k in STRINGS
              if f'"{k}"' not in src and not k.startswith(dynamic)]
    assert not unused, unused


def test_tr_formats_and_falls_back():
    assert tr("log_found", "es", n=3) == "3 video(s) encontrados."
    assert tr("log_found", "en", n=3) == "3 video(s) found."
    assert tr("no_such_key", "es") == "no_such_key"
    assert tr("btn_run", "fr") == STRINGS["btn_run"][0]
