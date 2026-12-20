"""Source PS5 : jeux KytyPS5 Native (.zar / dossiers), métadonnées, réglages par jeu."""
import hashlib
import json
import os
import subprocess

from ..paths import CACHE, EMU, KYTY_CONF, KYTY_LOG_DIR, RUN_CMD
from ..config import atomic_write, read_text
from ..model import Game
from .base import Source, shorten
from ..i18n import N, t

# ~/Games/PS5 : convention des paquets MastaG ; ~/Jeux/PS5 : dossier historique de Kyty minimal
DEFAULT_DIRS = ("~/Games/PS5", "~/Jeux/PS5")


# --------------------------------------------------------------- réglages Kyty
# fichier : menu / env (lignes CLÉ=valeur) ou vblank (une valeur). "" = par défaut (ligne retirée).
SETTINGS = [
    dict(file="menu", key="KYTY_UPSCALER", label=N("Mise à l'échelle"),
         help=N("game = TAA d'origine du jeu"),
         choices=[("", N("Par défaut")), ("game", N("Jeu (TAA)"))]),
    dict(file="menu", key="KYTY_FRAMEGEN", label=N("Génération d'images"),
         help=N("Pour écrans 120 Hz et plus"),
         choices=[("", N("Par défaut")), ("off", N("Désactivée")), ("fsr3", "FSR 3")]),
    dict(file="menu", key="KYTY_FLIP_RATE", label=N("Limite d'images"),
         help=N("1 = jeu à 30 i/s (doublé par la génération d'images)"),
         choices=[("", N("Par défaut")), ("0", N("Aucune")), ("1", N("Moitié"))]),
    dict(file="vblank", key=None, label=N("Fréquence de l'écran"),
         help=N("Doit correspondre à ton écran"),
         choices=[("", N("Par défaut")), ("60", "60 Hz"), ("120", "120 Hz"), ("144", "144 Hz")]),
    dict(file="env", key="KYTY_THREAD_RT", label=N("Priorité temps réel"),
         help=N("Moins de saccades ; repasser à Normale si gel"),
         choices=[("", N("Par défaut")), ("0", N("Normale")), ("1", N("Temps réel"))]),
    dict(file="env", key="KYTYPS5_LOG", label=N("Journal de l'émulateur"),
         help=N("Désactivé = un peu plus fluide, mais pas de log en cas de crash"),
         choices=[("", N("Par défaut")), ("1", N("Activé")), ("0", N("Désactivé"))]),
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


def find_games(dirs):
    seen, games = set(), []

    def add(p):
        real = os.path.realpath(p)
        if real not in seen:
            seen.add(real)
            games.append(Game(p))

    for root in dirs:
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


class KytySource(Source):
    """Jeux PS5 : archives .zar / .lz4.zar et dossiers extraits (eboot.bin), lancés par kytyps5-run."""
    id, name, platform = "kyty", "KytyPS5 Native", "PS5"
    default_dirs = DEFAULT_DIRS
    close_steam_first = True     # 16 Go partagés CPU/GPU : Steam fermé pendant un jeu PS5
    has_meta = True
    gamescope_ok = True          # proposé, mais désactivé par défaut (Kyty sous gamescope : non testé)

    def scan(self, conf):
        return find_games(self.dirs(conf))

    def load_meta(self, game):
        load_meta(game)

    def launch_cmd(self, game, conf=None):
        return [RUN_CMD, game.path]

    def is_running(self, game):
        return emu_running()

    def crash_names(self, game, cmd):
        return {"kyty_emulator"}

    def stop(self, game, force=False):
        subprocess.run(["pkill", "-KILL" if force else "-TERM", "-x", "kyty_emulator"])

    def fail_hint(self, game):
        return t(' Journal : {}', shorten(KYTY_LOG_DIR))


def kyty_version():
    try:
        return subprocess.run(["pacman", "-Q", "kytyps5-native-git"], capture_output=True, text=True,
                              timeout=5).stdout.split()[1]
    except (OSError, IndexError, subprocess.TimeoutExpired):
        return "?"
