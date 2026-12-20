"""Module optionnel : « dernière quête » lue dans les sauvegardes PS5 (param.bin)."""
import os
import re

from ..paths import DATA


# --------------------------------------------------------------- dernière sauvegarde
SAVE_ROOT = os.path.join(DATA, "KytyPS5-Native", "data", "_SaveData")
_save_cache = {}


def _plausible(s):
    if not (3 <= len(s) <= 160):
        return False
    letters = sum(ch.isalpha() for ch in s)
    if letters < 3 or letters + s.count(" ") < 0.6 * len(s):
        return False
    if re.fullmatch(r"[0-9A-Fa-f_\-]+", s) or s.lower().startswith(("sce_", "ppsa", "cusa")):
        return False
    return True


def save_strings(path):
    """Textes lisibles d'un param.bin de sauvegarde (titre, sous-titre, détail écrits par le jeu)."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        return []
    out = []
    for chunk in re.split(rb"[\x00-\x1f\x7f]+", raw):
        try:
            s = chunk.decode("utf-8").strip()
        except UnicodeDecodeError:
            continue
        if _plausible(s) and s not in out:
            out.append(s)
    return out


def save_info(game):
    """{'date': horodatage, 'quest': texte ou ''} pour la sauvegarde la plus récente d'un jeu PS5."""
    if game.kind != "ps5" or not game.title_id:
        return None
    base = os.path.join(SAVE_ROOT, game.title_id)
    newest, newest_t = None, 0
    for d, _, files in os.walk(base):
        if "param.bin" in files:
            t = max(os.path.getmtime(os.path.join(d, f)) for f in files)
            if t > newest_t:
                newest, newest_t = os.path.join(d, "param.bin"), t
    if not newest:
        return None
    key = (newest, newest_t)
    if key not in _save_cache:
        title = (game.title or "").casefold()
        lines = [s for s in save_strings(newest) if s.casefold() != title]
        _save_cache.clear()
        _save_cache[key] = {"date": newest_t, "quest": lines[0] if lines else "",
                            "extra": lines[1] if len(lines) > 1 else ""}
    return _save_cache[key]
