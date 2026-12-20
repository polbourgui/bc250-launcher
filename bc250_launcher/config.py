"""Configuration du menu et écritures de fichiers sûres (atomiques, sauvegarde .bak-bc250-launcher)."""
import json
import os
import shutil

from .paths import MENU_CONF


def load_menu_conf():
    try:
        with open(os.path.join(MENU_CONF, "config.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_menu_conf(conf):
    os.makedirs(MENU_CONF, exist_ok=True)
    atomic_write(os.path.join(MENU_CONF, "config.json"), json.dumps(conf, indent=2) + "\n")

_backed_up = set()


def atomic_write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path not in _backed_up and os.path.exists(path):
        bak = path + ".bak-bc250-launcher"
        # une seule sauvegarde de l'original : celle de l'ancien nom (kyty-menu) compte aussi
        if not os.path.exists(bak) and not os.path.exists(path + ".bak-kytymenu"):
            shutil.copy2(path, bak)
        _backed_up.add(path)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def read_text(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None
