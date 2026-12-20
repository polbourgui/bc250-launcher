"""Thèmes : intégrés + ~/.config/bc250-launcher/themes/*.json."""
import glob
import json
import os

from ..paths import MENU_CONF


# --------------------------------------------------------------- thèmes
# Comme CSS Loader : des thèmes intégrés + ceux de ~/.config/bc250-launcher/themes/*.json
BUILTIN_THEMES = {
    "Steam Deck": dict(bg="#0e141b", bg2="#1b2838", panel="#23262e", row="#2b2f38",
                       focus="#3d4450", accent="#1a9fff", text="#ffffff", dim="#8b929a",
                       off="#4a4f57", warn="#ffb547"),
    "PS5": dict(bg="#000a28", bg2="#003a8c", panel="#0d1a3a", row="#13244d",
                focus="#24417e", accent="#ffffff", text="#ffffff", dim="#9fb3d9",
                off="#3a4a70", warn="#ffcc66"),
    "Catppuccin Mocha": dict(bg="#11111b", bg2="#1e1e2e", panel="#1e1e2e", row="#313244",
                             focus="#45475a", accent="#cba6f7", text="#cdd6f4", dim="#a6adc8",
                             off="#585b70", warn="#fab387"),
    "Nord": dict(bg="#242933", bg2="#2e3440", panel="#2e3440", row="#3b4252",
                 focus="#4c566a", accent="#88c0d0", text="#eceff4", dim="#a3abbd",
                 off="#4c566a", warn="#ebcb8b"),
}
THEME_KEYS = ("bg", "bg2", "panel", "row", "focus", "accent", "text", "dim", "off", "warn")


def hex_rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def load_themes():
    themes = dict(BUILTIN_THEMES)
    for path in sorted(glob.glob(os.path.join(MENU_CONF, "themes", "*.json"))):
        try:
            with open(path) as f:
                t = json.load(f)
            name = t.get("name") or os.path.splitext(os.path.basename(path))[0]
            base = dict(BUILTIN_THEMES["Steam Deck"])
            base.update({k: v for k, v in t.items() if k in THEME_KEYS})
            if isinstance(t.get("look"), dict):      # un thème peut aussi changer la mise en page (ui/look.py)
                base["look"] = t["look"]
            themes[name] = base
        except (OSError, ValueError):
            pass
    return themes
