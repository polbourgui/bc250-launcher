"""Source PS5 : jeux KytyPS5 Native (.zar / dossiers), métadonnées, réglages par jeu."""
import hashlib
import json
import os
import subprocess

from ..paths import CACHE, EMU, GAME_DIRS, KYTY_CONF
from ..config import atomic_write, read_text
from ..model import Game


# --------------------------------------------------------------- réglages Kyty
# fichier : menu / env (lignes CLÉ=valeur) ou vblank (une valeur). "" = par défaut (ligne retirée).
SETTINGS = [
    dict(file="menu", key="KYTY_UPSCALER", label="Mise à l'échelle",
         help="game = TAA d'origine du jeu",
         choices=[("", "Par défaut"), ("game", "Jeu (TAA)")]),
    dict(file="menu", key="KYTY_FRAMEGEN", label="Génération d'images",
         help="Pour écrans 120 Hz et plus",
         choices=[("", "Par défaut"), ("off", "Désactivée"), ("fsr3", "FSR 3")]),
    dict(file="menu", key="KYTY_FLIP_RATE", label="Limite d'images",
         help="1 = jeu à 30 i/s (doublé par la génération d'images)",
         choices=[("", "Par défaut"), ("0", "Aucune"), ("1", "Moitié")]),
    dict(file="vblank", key=None, label="Fréquence de l'écran",
         help="Doit correspondre à ton écran",
         choices=[("", "Par défaut"), ("60", "60 Hz"), ("120", "120 Hz"), ("144", "144 Hz")]),
    dict(file="env", key="KYTY_THREAD_RT", label="Priorité temps réel",
         help="Moins de saccades ; repasser à Normale si gel",
         choices=[("", "Par défaut"), ("0", "Normale"), ("1", "Temps réel")]),
    dict(file="env", key="KYTYPS5_LOG", label="Journal de l'émulateur",
         help="Désactivé = un peu plus fluide, mais pas de log en cas de crash",
         choices=[("", "Par défaut"), ("1", "Activé"), ("0", "Désactivé")]),
]

# Patchs mutuellement exclusifs (activer l'un coupe les autres du groupe)
PRESETS = r"^(HSgod v1\.21 \| PS5 .*\| \d+ FPS \|.*|EizoVoid .*768x432.*)$"


def get_setting(tid, s):
    path = os.path.join(KYTY_CONF, s["file"], tid)
    txt = read_text(path)
    if txt is None:
        return ""
    if s["key"] is None:
        return txt.strip().splitlines()[0].strip() if txt.strip() else ""
    for line in txt.splitlines():
        if line.strip().startswith(s["key"] + "="):
            return line.split("=", 1)[1].strip()
    return ""


def set_setting(tid, s, value):
    path = os.path.join(KYTY_CONF, s["file"], tid)
    if s["key"] is None:
        if value == "":
            if os.path.exists(path):
                atomic_write(path, "")
                os.remove(path)
        else:
            atomic_write(path, value + "\n")
        return
    lines = (read_text(path) or "").splitlines()
    out, done = [], False
    for line in lines:
        if line.strip().startswith(s["key"] + "="):
            if value != "" and not done:
                out.append(f"{s['key']}={value}")
                done = True
            continue
        out.append(line)
    if value != "" and not done:
        out.append(f"{s['key']}={value}")
    atomic_write(path, "\n".join(out) + ("\n" if out else ""))


def find_games():
    seen, games = set(), []

    def add(p):
        real = os.path.realpath(p)
        if real not in seen:
            seen.add(real)
            games.append(Game(p))

    for root in GAME_DIRS:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=True):
            if os.path.relpath(dirpath, root).count(os.sep) >= 2:
                dirnames[:] = []
            if "eboot.bin" in filenames:
                add(dirpath)
                dirnames[:] = []
                continue
            for f in sorted(filenames):
                if f.endswith(".zar"):
                    add(os.path.join(dirpath, f))
    games.sort(key=lambda g: g.title.lower())
    return games


def read_member(game_path, member):
    if os.path.isdir(game_path):
        try:
            with open(os.path.join(game_path, member), "rb") as f:
                return f.read()
        except OSError:
            return b""
    if not os.access(EMU, os.X_OK):
        return b""
    try:
        r = subprocess.run([EMU, "--zar-cat", game_path, member], capture_output=True, timeout=180)
        return r.stdout if r.returncode == 0 else b""
    except (OSError, subprocess.TimeoutExpired):
        return b""


def load_meta(game):
    try:
        st = os.stat(game.path)
    except OSError:
        return
    key = hashlib.sha1(f"{os.path.realpath(game.path)}:{st.st_mtime_ns}".encode()).hexdigest()[:16]
    os.makedirs(CACHE, exist_ok=True)
    meta_file = os.path.join(CACHE, key + ".json")
    icon_file = os.path.join(CACHE, key + ".png")
    meta = None
    if os.path.exists(meta_file):
        try:
            with open(meta_file) as f:
                meta = json.load(f)
        except (OSError, ValueError):
            meta = None
    if meta is None:
        meta = {}
        raw = read_member(game.path, "sce_sys/param.json")
        try:
            p = json.loads(raw.decode("utf-8", "replace")) if raw else {}
            meta["title_id"] = p.get("titleId", "")
            loc = p.get("localizedParameters", {})
            for k in ("fr-FR", loc.get("defaultLanguage", "en-US"), "en-US"):
                name = loc.get(k, {}).get("titleName")
                if name:
                    meta["title"] = name
                    break
        except ValueError:
            pass
        png = read_member(game.path, "sce_sys/icon0.png")
        if png[:8] == b"\x89PNG\r\n\x1a\n":
            with open(icon_file, "wb") as f:
                f.write(png)
    hero_file = os.path.join(CACHE, key + "_hero.png")
    if not meta.get("hero_tried"):
        png = read_member(game.path, "sce_sys/pic0.png")
        if png[:8] == b"\x89PNG\r\n\x1a\n":
            with open(hero_file, "wb") as f:
                f.write(png)
        meta["hero_tried"] = True
    with open(meta_file, "w") as f:
        json.dump(meta, f)
    if meta.get("title"):
        game.title = meta["title"]
    game.title_id = meta.get("title_id", "")
    if os.path.exists(icon_file):
        game.icon_path = icon_file
    if os.path.exists(hero_file):
        game.hero_path = hero_file


# --------------------------------------------------------------- système
def emu_running():
    return subprocess.run(["pgrep", "-x", "kyty_emulator"], stdout=subprocess.DEVNULL).returncode == 0


def kyty_version():
    try:
        return subprocess.run(["pacman", "-Q", "kytyps5-native-git"], capture_output=True, text=True,
                              timeout=5).stdout.split()[1]
    except (OSError, IndexError, subprocess.TimeoutExpired):
        return "?"
