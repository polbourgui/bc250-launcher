"""Mesure de la place occupée par jeu (en arrière-plan, avec cache)."""
import json
import os

from ..paths import CACHE
from ..config import atomic_write
from ..modules.save_info import SAVE_ROOT
from ..modules.captures import capture_folder


# --------------------------------------------------------------- espace disque par jeu
SIZES_FILE = os.path.join(CACHE, "sizes.json")


def tree_size(path):
    """Place réellement occupée sur le disque (fichier ou dossier)."""
    try:
        st = os.stat(path)
    except OSError:
        return 0
    if not os.path.isdir(path):
        return st.st_blocks * 512
    total = 0
    for d, _, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(d, f)).st_blocks * 512
            except OSError:
                pass
    return total


def measure_sizes(games):
    """Remplit game.sizes pour chaque jeu. Les gros dossiers de jeu sont mis en cache (chemin + date)."""
    try:
        with open(SIZES_FILE) as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    changed = False
    for g in games:
        if g.kind == "app":
            continue                 # la taille d'un .desktop ne dit rien de l'appli
        if g.kind == "steam" or g.disk_hint:
            game_b = g.disk_hint
        else:
            try:
                st = os.stat(g.path)
            except OSError:
                continue
            stamp = f"{st.st_mtime_ns}:{st.st_size}"
            c = cache.get(g.path)
            if c and c.get("stamp") == stamp:
                game_b = c["size"]
            else:
                game_b = tree_size(g.path)
                cache[g.path] = {"stamp": stamp, "size": game_b}
                changed = True
        saves = tree_size(os.path.join(SAVE_ROOT, g.title_id)) if g.kind == "ps5" and g.title_id else 0
        g.sizes = {"jeu": game_b, "sauvegardes": saves, "captures": tree_size(capture_folder(g))}
    if changed:
        try:
            atomic_write(SIZES_FILE, json.dumps(cache))
        except OSError:
            pass


def size_total(g):
    return sum(g.sizes.values()) if g.sizes else 0
