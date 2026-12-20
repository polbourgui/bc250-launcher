#!/usr/bin/env python3
"""kyty-menu : interface manette pour la BC-250 (jeux PS5 via KytyPS5, jeux Steam), style Steam Deck.

Navigation : croix / stick, A = valider, B = retour, Y = jouer, L1/R1 = onglets ou filtres,
Options (Start) = panneau d'accès rapide. Barre latérale : gauche depuis le bord du contenu.
En jeu : PS + Select maintenus 2 s = quitter ; Create (bouton de partage) = capture d'écran.
Réglages : mises à jour (KytyPS5 et dépôts de MastaG), stockage par jeu, veille de l'écran, animations.
Clavier (secours) : flèches, Entrée, Échap, Y, X, Q/E, Tab.
Diagnostic : kyty-menu --save-info PPSA38500 (textes lus dans les sauvegardes).
"""
import glob
import hashlib
import html
import json
import math
import platform
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time

os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402
from pygame._sdl2 import controller as sdlctl  # noqa: E402

HOME = os.path.expanduser("~")
DATA = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share"))
CONF = os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config"))
GAME_DIRS = [os.path.join(HOME, "Jeux/PS5"), os.path.join(HOME, "Games/PS5")]
EMU = os.path.join(DATA, "KytyPS5-Native/package/kyty_emulator")
KYTY_CONF = os.path.join(CONF, "KytyPS5-Native")
KYTY_LOG_DIR = os.path.join(DATA, "KytyPS5-Native/logs")
MENU_CONF = os.path.join(CONF, "kyty-menu")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.join(HOME, ".cache")), "kyty-menu")
RUNTIME = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "kyty-menu")
REQUEST = os.path.join(RUNTIME, "request")     # écrit par kyty-handoff (raccourcis PS5 de Steam)
RUN_CMD = "kytyps5-run"
QUIT_HOLD_S = 2.0
START_TIMEOUT_S = 120
STEAM_START_TIMEOUT_S = 600   # premier lancement : mise à jour de Steam, shaders, Proton

# --------------------------------------------------------------- thèmes
# Comme CSS Loader : des thèmes intégrés + ceux de ~/.config/kyty-menu/themes/*.json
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
            themes[name] = base
        except (OSError, ValueError):
            pass
    return themes


def load_menu_conf():
    try:
        with open(os.path.join(MENU_CONF, "config.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_menu_conf(conf):
    os.makedirs(MENU_CONF, exist_ok=True)
    atomic_write(os.path.join(MENU_CONF, "config.json"), json.dumps(conf, indent=2) + "\n")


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
PATCH_GROUPS = [
    r"^(Unlock FPS|\d+ FPS|60 FPS Unlock)$|" + PRESETS[1:],             # un seul réglage de FPS ou preset
    r"^(\d+p|.*Internal Resolution)$|" + PRESETS[1:],                   # une seule résolution ou preset
    r"^HSgod v1\.21 \| Shadows \|",                                     # un seul niveau d'ombres
    r"\| Draw distance \|",                                              # une seule distance d'affichage
    r"^(No Motion Blur|HSgod v1\.21 \| Motion blur off)$",              # un seul patch de flou
    r"^Weather fix", r"^Dismemberment", r"^Ultrawide", r"^PS5 [Pp]reset", r"replaces ",
]

_backed_up = set()


def atomic_write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if path not in _backed_up and os.path.exists(path):
        bak = path + ".bak-kytymenu"
        if not os.path.exists(bak):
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


class Patch:
    def __init__(self, name, author, note):
        self.name, self.author, self.note = name, author, note
        self.on = False


def load_patches(tid):
    xml = read_text(os.path.join(KYTY_CONF, "patches", tid + ".xml"))
    if xml is None:
        return []
    patches, seen = [], set()
    for tag in re.findall(r"<[^>]*\bName=\"[^\"]*\"[^>]*>", xml):
        def attr(a):
            m = re.search(r"\b" + a + r"=\"([^\"]*)\"", tag)
            return html.unescape(m.group(1)) if m else ""
        name = attr("Name")
        if name and name not in seen:
            seen.add(name)
            patches.append(Patch(name, attr("Author"), attr("Note")))
    enabled = read_text(os.path.join(KYTY_CONF, "patches", tid + ".xml.enabled")) or ""
    on = {line.strip() for line in enabled.splitlines() if line.strip() and not line.startswith("#")}
    for p in patches:
        p.on = p.name in on
    return patches


def save_patches(tid, patches):
    lines = ["# patches of %s.xml that are on, one Name per line" % tid]
    lines += [p.name for p in patches if p.on]
    atomic_write(os.path.join(KYTY_CONF, "patches", tid + ".xml.enabled"), "\n".join(lines) + "\n")


def toggle_patch(patches, idx):
    p = patches[idx]
    p.on = not p.on
    if p.on:
        for g in PATCH_GROUPS:
            if re.search(g, p.name):
                for q in patches:
                    if q is not p and re.search(g, q.name):
                        q.on = False


# --------------------------------------------------------------- jeux
class Game:
    def __init__(self, path):
        self.path = path
        base = os.path.basename(path.rstrip("/"))
        for ext in (".lz4.zar", ".zar"):
            if base.endswith(ext):
                base = base[: -len(ext)]
        self.title = base
        self.title_id = ""
        self.icon_path = None
        self.hero_path = None
        self.kind = "ps5"        # ps5 | steam
        self.appid = ""
        self.sizes = None        # {"jeu", "sauvegardes", "captures"} en octets, calculé en arrière-plan
        self.disk_hint = 0       # Steam : SizeOnDisk du manifeste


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


# --------------------------------------------------------------- jeux Steam
STEAM_ROOTS = [os.path.join(DATA, "Steam"), os.path.join(HOME, ".steam/steam")]
# outils Steam à ne pas afficher (Proton, runtimes, redistribuables)
STEAM_SKIP_NAME = re.compile(r"^(Proton|Steam Linux Runtime|Steamworks Common|SteamVR)", re.I)
STEAM_SKIP_ID = {"228980"}


def steam_root():
    for r in STEAM_ROOTS:
        if os.path.isdir(os.path.join(r, "steamapps")):
            return os.path.realpath(r)
    return None


def vdf_value(txt, key):
    m = re.search(r'"' + key + r'"\s+"([^"]*)"', txt, re.I)
    return m.group(1) if m else ""


def steam_art(root, appid):
    """(vignette portrait, illustration large) depuis le cache de Steam ou tes images perso."""
    capsule = hero = None
    for grid in glob.glob(os.path.join(root, "userdata", "*", "config", "grid")):
        for ext in ("png", "jpg"):
            p = os.path.join(grid, f"{appid}p.{ext}")
            capsule = capsule or (p if os.path.exists(p) else None)
            p = os.path.join(grid, f"{appid}_hero.{ext}")
            hero = hero or (p if os.path.exists(p) else None)
    cache = os.path.join(root, "appcache", "librarycache")
    files = glob.glob(os.path.join(cache, appid, "**", "*.jpg"), recursive=True) + \
        glob.glob(os.path.join(cache, f"{appid}_*.jpg"))
    for f in files:
        b = os.path.basename(f)
        if not capsule and "library_600x900" in b and "blur" not in b:
            capsule = f
        if not hero and "library_hero" in b and "blur" not in b:
            hero = f
    if not capsule:
        for f in files:
            if "header" in os.path.basename(f):
                capsule = f
                break
    return capsule, hero


def find_steam_games():
    root = steam_root()
    if not root:
        return []
    libs = {root}
    txt = read_text(os.path.join(root, "steamapps", "libraryfolders.vdf")) or ""
    libs.update(m for m in re.findall(r'"path"\s+"([^"]+)"', txt) if os.path.isdir(m))
    games, seen = [], set()
    for lib in libs:
        for acf in glob.glob(os.path.join(lib, "steamapps", "appmanifest_*.acf")):
            t = read_text(acf) or ""
            appid, name = vdf_value(t, "appid"), vdf_value(t, "name")
            flags = vdf_value(t, "StateFlags")
            if not appid or appid in seen or appid in STEAM_SKIP_ID or STEAM_SKIP_NAME.search(name):
                continue
            if flags and not (int(flags) & 4):   # 4 = entièrement installé
                continue
            seen.add(appid)
            g = Game(acf)
            g.kind, g.appid, g.title = "steam", appid, name or appid
            try:
                g.disk_hint = int(vdf_value(t, "SizeOnDisk") or 0)
            except ValueError:
                g.disk_hint = 0
            g.icon_path, g.hero_path = steam_art(root, appid)
            games.append(g)
    return games


STEAM_ICONS = ["/usr/share/icons/hicolor/256x256/apps/steam.png",
               "/usr/share/icons/hicolor/128x128/apps/steam.png",
               "/usr/share/pixmaps/steam.png"]


def steam_tile():
    """Tuile « Steam » : ouvre Steam en mode Big Picture."""
    if not shutil.which("steam"):
        return None
    g = Game("steam")
    g.kind, g.title = "steamui", "Steam"
    g.icon_path = next((p for p in STEAM_ICONS if os.path.exists(p)), None)
    return g


def steam_game_pids(appid):
    r = subprocess.run(["pgrep", "-f", f"SteamLaunch AppId={appid}( |$)"],
                       capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def steam_running():
    return subprocess.run(["pgrep", "-x", "steam"], stdout=subprocess.DEVNULL).returncode == 0


def descendants(pid):
    kids = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as f:
                    ppid = int(f.read().rsplit(")", 1)[1].split()[1])
                kids.setdefault(ppid, []).append(int(d))
            except (OSError, ValueError, IndexError):
                pass
    out, todo = [], [pid]
    while todo:
        for c in kids.get(todo.pop(), []):
            out.append(c)
            todo.append(c)
    return out


# --------------------------------------------------------------- système
def emu_running():
    return subprocess.run(["pgrep", "-x", "kyty_emulator"], stdout=subprocess.DEVNULL).returncode == 0


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 9))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "hors ligne"


def run_detached(cmd):
    try:
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False



# --------------------------------------------------------------- temps de jeu
STATS_FILE = os.path.join(DATA, "kyty-menu", "stats.json")
MIN_SESSION_S = 30          # en dessous : lancement raté, pas compté comme session


def game_key(g):
    if g.kind == "steam":
        return f"steam:{g.appid}"
    return g.title_id or os.path.basename(g.path.rstrip("/"))


class Stats:
    """Temps de jeu par jeu, enregistré toutes les 30 s (résiste à un plantage)."""

    def __init__(self):
        try:
            with open(STATS_FILE) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}
        self.open = {}      # clé -> [début, dernier enregistrement]

    def save(self):
        try:
            os.makedirs(os.path.dirname(STATS_FILE), exist_ok=True)
            tmp = STATS_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, STATS_FILE)
        except OSError:
            pass

    def get(self, key):
        d = self.data.get(key, {})
        total = d.get("total", 0)
        if key in self.open:
            total += time.time() - self.open[key][1]
        return {"total": total, "sessions": d.get("sessions", 0),
                "last": d.get("last_end", 0) if key not in self.open else time.time()}

    def start(self, key, title=""):
        if key in self.open:
            return
        now = time.time()
        self.open[key] = [now, now]
        d = self.data.setdefault(key, {"total": 0, "sessions": 0})
        if title:
            d["title"] = title
        d["last_start"] = now
        self.save()

    def flush(self, key):
        now = time.time()
        start, last = self.open[key]
        d = self.data.setdefault(key, {"total": 0, "sessions": 0})
        d["total"] = d.get("total", 0) + (now - last)
        d["last_end"] = now
        self.open[key][1] = now

    def tick(self):
        now = time.time()
        changed = False
        for key, (start, last) in list(self.open.items()):
            if now - last >= 30:
                self.flush(key)
                changed = True
        if changed:
            self.save()

    def stop(self, key):
        if key not in self.open:
            return
        self.flush(key)
        start = self.open.pop(key)[0]
        if time.time() - start >= MIN_SESSION_S:
            self.data[key]["sessions"] = self.data[key].get("sessions", 0) + 1
        self.save()

    def session_time(self, key):
        return time.time() - self.open[key][0] if key in self.open else 0


def fmt_playtime(sec):
    sec = int(sec)
    if sec < 60:
        return "moins d'une minute"
    h, m = sec // 3600, sec % 3600 // 60
    return f"{h} h {m:02d}" if h else f"{m} min"


def fmt_ago(ts):
    if not ts:
        return "jamais"
    d = time.time() - ts
    if d < 120:
        return "à l'instant"
    if d < 3600:
        return f"il y a {int(d // 60)} min"
    if d < 86400:
        return f"il y a {int(d // 3600)} h"
    if d < 2 * 86400:
        return "hier"
    if d < 30 * 86400:
        return f"il y a {int(d // 86400)} jours"
    return time.strftime("le %d/%m/%Y", time.localtime(ts))


def fmt_clock(sec):
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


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


# --------------------------------------------------------------- captures
def pictures_dir():
    try:
        p = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True, timeout=3).stdout.strip()
        if p and os.path.realpath(p) != os.path.realpath(HOME):
            return p
    except (OSError, subprocess.TimeoutExpired):
        pass
    return os.path.join(HOME, "Images")


CAPTURES = os.path.join(pictures_dir(), "Captures Kyty")
SHUTTER_SOUNDS = ["/usr/share/sounds/freedesktop/stereo/camera-shutter.oga",
                  "/usr/share/sounds/ocean/stereo/camera-shutter.oga"]


def safe_name(s):
    return re.sub(r"[^\w .,'()&-]+", "_", s).strip(" ._") or "Jeu"


def capture_folder(game):
    return os.path.join(CAPTURES, safe_name(game.title if game else "Divers"))


def take_capture(game):
    if not shutil.which("grim"):
        return None
    folder = capture_folder(game)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("%Y-%m-%d %H-%M-%S") + ".png")
    if not run_detached(["grim", path]):
        return None
    snd = next((p for p in SHUTTER_SOUNDS if os.path.exists(p)), None)
    if snd and shutil.which("pw-play"):
        run_detached(["pw-play", snd])
    return path


def list_captures(game=None):
    root = capture_folder(game) if game else CAPTURES
    files = []
    for d, _, names in os.walk(root):
        for n in names:
            if n.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                p = os.path.join(d, n)
                try:
                    files.append((os.path.getmtime(p), p))
                except OSError:
                    pass
    files.sort(reverse=True)
    return [p for _, p in files]


def steam_running_appids():
    r = subprocess.run(["pgrep", "-af", "SteamLaunch AppId="], capture_output=True, text=True)
    return set(re.findall(r"AppId=(\d+)", r.stdout))


def kyty_version():
    try:
        return subprocess.run(["pacman", "-Q", "kytyps5-native-git"], capture_output=True, text=True,
                              timeout=5).stdout.split()[1]
    except (OSError, IndexError, subprocess.TimeoutExpired):
        return "?"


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
        if g.kind == "steam":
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


def fmt_size(b):
    if b >= 10 * 2**30:
        return f"{b / 2**30:.0f} Go"
    if b >= 2**30:
        return f"{b / 2**30:.1f} Go".replace(".", ",")
    if b >= 2**20:
        return f"{b / 2**20:.0f} Mo"
    return f"{b / 2**10:.0f} Ko" if b else "0"


# --------------------------------------------------------------- mises à jour (KytyPS5 et MastaG)
# KytyPS5 Native vient du dépôt pacman bc250-emulators, le noyau/Mesa/Proton de bc250-cachyos (MastaG).
UPDATE_REPOS = ("bc250-emulators", "bc250-cachyos")
UPDATE_CMD = "/usr/local/bin/kyty-update"       # pacman -Syu, autorisé sans mot de passe par install.sh
UPDATE_LOG = os.path.join(CACHE, "update.log")
UPDATE_EVERY_S = 6 * 3600


def check_updates():
    """{'mastag': [(paquet, ancien, nouveau)], 'others': n, 'reboot': bool} ou {'error': texte}."""
    if not shutil.which("checkupdates"):
        return {"error": "checkupdates absent (paquet pacman-contrib)"}
    db = os.path.join(CACHE, "checkup-db")
    os.makedirs(CACHE, exist_ok=True)
    env = dict(os.environ, CHECKUPDATES_DB=db, LC_ALL="C")
    try:
        r = subprocess.run(["checkupdates"], capture_output=True, text=True, timeout=600, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}
    if r.returncode not in (0, 2):          # 2 = rien à mettre à jour
        return {"error": (r.stderr.strip().splitlines() or ["échec de checkupdates"])[-1]}
    ours = set()
    for repo in UPDATE_REPOS:
        try:
            p = subprocess.run(["pacman", "-Sl", "--dbpath", db, repo], capture_output=True, text=True,
                               timeout=30, env=env)
            ours.update(line.split()[1] for line in p.stdout.splitlines() if len(line.split()) >= 2)
        except (OSError, subprocess.TimeoutExpired):
            pass
    mastag, others, reboot = [], 0, False
    for line in r.stdout.splitlines():
        m = re.match(r"(\S+) (\S+) -> (\S+)", line)
        if not m:
            continue
        if re.match(r"linux(-|$)", m.group(1)) and not m.group(1).startswith("linux-api"):
            reboot = True
        if m.group(1) in ours:
            mastag.append(m.groups())
        else:
            others += 1
    mastag.sort(key=lambda t: (not t[0].startswith("kyty"), t[0]))
    return {"mastag": mastag, "others": others, "reboot": reboot}


def last_log_line(path):
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 4096))
            lines = [x.strip() for x in f.read().decode("utf-8", "replace").splitlines() if x.strip()]
        return lines[-1] if lines else ""
    except OSError:
        return ""


def has_wlopm():
    return bool(shutil.which("wlopm")) and bool(os.environ.get("WAYLAND_DISPLAY"))


# --------------------------------------------------------------- interface
# boutons « virtuels » (manette SDL ou clavier)
LEFT, RIGHT, UP, DOWN = "left", "right", "up", "down"
A, B, X, Y, L1, R1, START = "a", "b", "x", "y", "l1", "r1", "start"

PAGES = [("home", "Accueil", "⌂"), ("library", "Bibliothèque", "▦"),
         ("captures", "Captures", "◉"), ("settings", "Réglages", "⚙")]
LIB_FILTERS = [("all", "Tous"), ("ps5", "PS5"), ("steam", "Steam")]
CONFIRM_LABELS = {"desktop": "Passer au bureau KDE", "reboot": "Redémarrer", "poweroff": "Éteindre",
                  "delete": "Supprimer cette capture", "update": "Installer les mises à jour"}
SLEEP_CHOICES = [0, 2, 5, 10, 15, 30]   # minutes, 0 = jamais
CREATE_MAX_S = 0.8                       # appui court sur Create = capture (long, ou avec PS : rien)
FADE_S = 0.18                            # fondu entre deux écrans


def short_ver(v):
    return re.sub(r"\.g[0-9a-f]{7,}", "", v)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class Menu:
    # ------------------------------------------------------------ démarrage
    def __init__(self):
        pygame.display.init()
        pygame.font.init()
        sdlctl.init()
        pygame.mouse.set_visible(False)
        windowed = bool(os.environ.get("KYTY_MENU_WINDOWED"))
        self.display = pygame.display.set_mode((1280, 720) if windowed else (0, 0),
                                               0 if windowed else pygame.FULLSCREEN)
        pygame.display.set_caption("Kyty")
        self.W, self.H = self.display.get_size()
        # dessin sur une image opaque recopiée d'un bloc (Wayland : sinon textes en rectangles pleins)
        self.screen = pygame.Surface((self.W, self.H), 0, 32)
        self.s = s = self.H / 1080
        fam = "notosans,dejavusans,sans"
        self.f_hero = pygame.font.SysFont(fam, int(68 * s), bold=True)
        self.f_h1 = pygame.font.SysFont(fam, int(46 * s), bold=True)
        self.f_h2 = pygame.font.SysFont(fam, int(32 * s), bold=True)
        self.f_row = pygame.font.SysFont(fam, int(28 * s))
        self.f_rowb = pygame.font.SysFont(fam, int(28 * s), bold=True)
        self.f_small = pygame.font.SysFont(fam, int(23 * s))
        self.f_tiny = pygame.font.SysFont(fam, int(19 * s), bold=True)
        self.f_icon = pygame.font.SysFont("dejavusans,notosanssymbols2,notosanssymbols,sans", int(30 * s))
        self.img_cache, self.thumb_cache, self.thumb_queue = {}, {}, []
        self.conf = load_menu_conf()
        self.themes = load_themes()
        self.theme_name = self.conf.get("theme", "Steam Deck")
        if self.theme_name not in self.themes:
            self.theme_name = "Steam Deck"
        self.apply_theme()
        self.stats = Stats()
        self.kyty_ver = kyty_version()
        self.controllers, self.held, self.dir_held, self.stick = {}, set(), {}, {}
        self.combo_since = None
        self.create_at, self.create_combo = 0.0, False
        # stockage, mises à jour, veille
        self.storage_open, self.sto_i = False, 0
        self.upd = {"status": "idle"}
        self.upd_next = time.time() + 45          # première vérification peu après le démarrage
        self.upd_proc = None
        self.upd_seen = set()
        self.kernel = platform.release()
        self.wlopm = has_wlopm()
        self.last_input = time.time()
        self.blanked = False
        self.input_block = 0.0
        # animations
        self.dt, self.frame, self.animating = 1 / 30, 0, False
        self.vkey, self.fade_from, self.fade_t0 = None, None, 0.0
        self.rows_scroll = {}
        self.clock = time.time          # horloge des fondus (remplaçable pour les tests)
        # navigation
        self.page = "home"
        self.focus = "content"          # side | content
        self.side_i = 0
        self.game_open = self.viewer_open = self.qam_open = False
        self.confirm = None             # action à confirmer, ou None
        self.home_row, self.home_btn, self.home_col = 0, 0, 0
        self.lib_filter, self.lib_i, self.lib_scroll = 0, 0, 0
        self.cap_i, self.cap_scroll = 0, 0
        self.set_i = 0
        self.qam_i = 0
        self.game = None                # jeu de la page jeu
        self.game_caps = []
        self.gtab, self.gfocus, self.gsel, self.gscroll = 0, "play", 0, 0
        self.patches = []
        self.viewer_list, self.viewer_i = [], 0
        # état du jeu en cours
        self.state = "menu"             # menu | prelaunch | starting | running | quitting
        self.state_since = time.time()
        self.current = None
        self.steam_tracked = set()
        self.message, self.message_until = "", 0
        self.ip, self.ip_at = local_ip(), time.time()
        self.obs_on = False
        self.disk_free = ""
        self.captures_all = []
        self.anim = {}                  # valeurs interpolées : clé -> (valeur, n° d'image)
        self.disk_short = ""
        self.refresh()

    # ------------------------------------------------------------ thème
    def apply_theme(self):
        t = self.themes[self.theme_name]
        self.c = {k: hex_rgb(t[k]) for k in THEME_KEYS}
        self.bg = pygame.Surface((self.W, self.H), 0, 32)
        top, bot = self.c["bg2"], self.c["bg"]
        for y in range(self.H):
            k = min(1.0, y / (self.H * 0.7))
            pygame.draw.line(self.bg, [int(top[i] + (bot[i] - top[i]) * k) for i in range(3)],
                             (0, y), (self.W, y))
        self.img_cache.clear()

    # ------------------------------------------------------------ données
    def refresh(self):
        ps5 = find_games()
        metas = [threading.Thread(target=load_meta, args=(g,), daemon=True) for g in ps5]
        for t in metas:
            t.start()
        try:
            steam = find_steam_games()
        except OSError:
            steam = []
        steam.sort(key=lambda g: g.title.lower())
        self.steam_ui = steam_tile()
        self.games = ps5 + steam

        def sizes():
            for t in metas:
                t.join()            # l'identifiant du jeu sert à trouver ses sauvegardes
            measure_sizes(ps5 + steam)
        threading.Thread(target=sizes, daemon=True).start()
        self.captures_all = list_captures()
        try:
            du = shutil.disk_usage(HOME)
            self.disk_free = f"{du.free / 2**30:.0f} Go libres sur {du.total / 2**30:.0f} Go"
            self.disk_short = f"{du.free / 2**30:.0f} Go libres"
            self.du = du
        except OSError:
            self.disk_free = self.disk_short = "?"
            self.du = None

    def recent_games(self):
        return sorted(self.games, key=lambda g: (-self.stats.get(game_key(g))["last"], g.title.lower()))

    def library_games(self):
        f = LIB_FILTERS[self.lib_filter][0]
        games = [g for g in self.games if f == "all" or g.kind == f]
        games.sort(key=lambda g: g.title.lower())
        if f in ("all", "steam") and self.steam_ui:
            games.insert(0, self.steam_ui)
        return games

    def any_overlay(self):
        return self.game_open or self.viewer_open or self.qam_open or self.storage_open or bool(self.confirm)

    def game_active(self):
        return self.game_open and not (self.viewer_open or self.qam_open or self.confirm)

    def flash(self, text, seconds=4):
        self.message, self.message_until = text, time.time() + seconds

    # ------------------------------------------------------------ images
    def _load(self, path):
        try:
            return pygame.image.load(path).convert()
        except (pygame.error, FileNotFoundError):
            return None

    def cover(self, path, w, h, radius=0, blur=False):
        """Image recadrée pour remplir w×h (cache)."""
        key = ("cover", path, w, h, radius, blur)
        if key in self.img_cache:
            return self.img_cache[key]
        img = self._load(path) if path else None
        if img is None:
            self.img_cache[key] = None
            return None
        iw, ih = img.get_size()
        sc = max(w / iw, h / ih)
        img = pygame.transform.smoothscale(img, (max(1, int(iw * sc) + 1), max(1, int(ih * sc) + 1)))
        x, y = (img.get_width() - w) // 2, (img.get_height() - h) // 3
        img = img.subsurface(pygame.Rect(max(0, x), max(0, y), w, h)).copy()
        if blur:
            small = pygame.transform.smoothscale(img, (max(1, w // 24), max(1, h // 24)))
            img = pygame.transform.smoothscale(small, (w, h))
        if radius:
            img = img.convert_alpha()
            mask = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
            img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        if len(self.img_cache) > 80:
            self.img_cache.clear()
        self.img_cache[key] = img
        return img

    def art(self, g, w, h, radius=0, blur=False, wide=False):
        """Illustration d'un jeu : large (hero) si demandé et disponible, sinon vignette."""
        if not g:
            return None
        path = (g.hero_path or g.icon_path) if wide else (g.icon_path or g.hero_path)
        return self.cover(path, w, h, radius, blur)

    def thumb(self, path, w, h):
        key = (path, w, h)
        if key in self.thumb_cache:
            return self.thumb_cache[key]
        if key not in self.thumb_queue:
            self.thumb_queue.append(key)
        return None

    def load_thumbs(self, budget=2):
        """Quelques miniatures par image, pour ne pas figer l'interface."""
        while self.thumb_queue and budget:
            path, w, h = self.thumb_queue.pop(0)
            img = self.cover(path, w, h, int(10 * self.s))
            self.thumb_cache[(path, w, h)] = img
            self.img_cache.pop(("cover", path, w, h, int(10 * self.s), False), None)
            budget -= 1
            if len(self.thumb_cache) > 200:
                self.thumb_cache.clear()

    # ------------------------------------------------------------ entrées
    def add_controller(self, index):
        try:
            c = sdlctl.Controller(index)
            self.controllers[c.as_joystick().get_instance_id()] = c
        except pygame.error:
            pass

    PAD = {
        pygame.CONTROLLER_BUTTON_DPAD_LEFT: LEFT, pygame.CONTROLLER_BUTTON_DPAD_RIGHT: RIGHT,
        pygame.CONTROLLER_BUTTON_DPAD_UP: UP, pygame.CONTROLLER_BUTTON_DPAD_DOWN: DOWN,
        pygame.CONTROLLER_BUTTON_A: A, pygame.CONTROLLER_BUTTON_B: B, pygame.CONTROLLER_BUTTON_X: X,
        pygame.CONTROLLER_BUTTON_Y: Y, pygame.CONTROLLER_BUTTON_LEFTSHOULDER: L1,
        pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: R1, pygame.CONTROLLER_BUTTON_START: START,
    }
    KEYS = {
        pygame.K_LEFT: LEFT, pygame.K_RIGHT: RIGHT, pygame.K_UP: UP, pygame.K_DOWN: DOWN,
        pygame.K_RETURN: A, pygame.K_ESCAPE: B, pygame.K_x: X, pygame.K_y: Y,
        pygame.K_q: L1, pygame.K_e: R1, pygame.K_TAB: START,
    }

    def press(self, btn):
        if time.time() < self.input_block:      # entrée qui vient de rallumer l'écran
            return
        if btn in (LEFT, RIGHT, UP, DOWN):
            self.dir_held[btn] = time.time() + 0.4
        self.on_button(btn)

    def release(self, btn):
        self.dir_held.pop(btn, None)

    def note_input(self):
        """Activité : repousse la veille. Si l'écran dormait, le rallume et ignore cette entrée."""
        self.last_input = time.time()
        if self.blanked:
            self.unblank()
            self.input_block = time.time() + 0.5

    def handle(self, ev):
        if ev.type == pygame.QUIT:
            return False
        BACK, GUIDE = pygame.CONTROLLER_BUTTON_BACK, pygame.CONTROLLER_BUTTON_GUIDE
        if ev.type == pygame.CONTROLLERDEVICEADDED:
            self.note_input()
            self.add_controller(ev.device_index)
        elif ev.type == pygame.CONTROLLERDEVICEREMOVED:
            self.controllers.pop(ev.instance_id, None)
        elif ev.type == pygame.CONTROLLERBUTTONDOWN:
            self.note_input()
            self.held.add(ev.button)
            if ev.button == BACK:
                self.create_at, self.create_combo = time.time(), GUIDE in self.held
            elif ev.button == GUIDE and BACK in self.held:
                self.create_combo = True
            if ev.button in self.PAD:
                self.press(self.PAD[ev.button])
        elif ev.type == pygame.CONTROLLERBUTTONUP:
            self.held.discard(ev.button)
            if ev.button == BACK:
                self.on_create()
            if ev.button in self.PAD:
                self.release(self.PAD[ev.button])
        elif ev.type == pygame.CONTROLLERAXISMOTION and ev.axis in (
                pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY):
            v = ev.value / 32767
            if abs(v) > 0.5:
                self.note_input()
            neg, pos = (LEFT, RIGHT) if ev.axis == pygame.CONTROLLER_AXIS_LEFTX else (UP, DOWN)
            cur = self.stick.get(ev.axis)
            new = pos if v > 0.6 else neg if v < -0.6 else (cur if abs(v) > 0.35 else None)
            if new != cur:
                if cur:
                    self.release(cur)
                if new:
                    self.press(new)
                self.stick[ev.axis] = new
        elif ev.type == pygame.KEYDOWN:
            self.note_input()
            if ev.key in self.KEYS:
                self.press(self.KEYS[ev.key])
        elif ev.type == pygame.KEYUP and ev.key in self.KEYS:
            self.release(self.KEYS[ev.key])
        return True

    def on_create(self):
        """Create (bouton de partage) relâché vite et sans PS : capture d'écran du jeu PS5 en cours.
        PS + Create reste le raccourci pour quitter ; dans les jeux Steam, Create appartient au jeu."""
        if self.create_combo or time.time() - self.create_at > CREATE_MAX_S:
            return
        g = self.current
        if self.state == "running" and g and g.kind == "ps5":
            take_capture(g)

    def repeat_dirs(self):
        now = time.time()
        for btn, nxt in list(self.dir_held.items()):
            if now >= nxt:
                self.dir_held[btn] = now + 0.09
                self.on_button(btn)

    # ------------------------------------------------------------ navigation
    def on_button(self, b):
        if self.state != "menu":
            return
        if self.confirm:
            return self.on_confirm(b)
        if b == START:
            self.qam_open = not self.qam_open
            self.qam_i = 0
            return
        if self.qam_open:
            return self.on_qam(b)
        if self.viewer_open:
            return self.on_viewer(b)
        if self.game_open:
            return self.on_game(b)
        if self.storage_open:
            return self.on_storage(b)
        if self.focus == "side":
            return self.on_side(b)
        {"home": self.on_home, "library": self.on_library,
         "captures": self.on_captures, "settings": self.on_settings}[self.page](b)

    def on_side(self, b):
        if b == UP:
            self.side_i = max(0, self.side_i - 1)
        elif b == DOWN:
            self.side_i = min(len(PAGES) - 1, self.side_i + 1)
        elif b in (RIGHT, A):
            self.focus = "content"
            return
        else:
            return
        self.page = PAGES[self.side_i][0]
        if self.page == "captures":
            self.captures_all = list_captures()

    def to_side(self):
        self.focus = "side"
        self.side_i = [p[0] for p in PAGES].index(self.page)

    def on_home(self, b):
        recent = self.recent_games()
        if not recent:
            if b == LEFT:
                self.to_side()
            return
        hero = recent[0]
        if self.home_row == 0:
            if b == LEFT:
                if self.home_btn == 0:
                    self.to_side()
                else:
                    self.home_btn = 0
            elif b == RIGHT:
                self.home_btn = 1
            elif b == DOWN and len(recent) > 1:
                self.home_row, self.home_col = 1, 0
            elif b == A:
                self.launch(hero) if self.home_btn == 0 else self.open_game(hero)
            elif b == Y:
                self.launch(hero)
        else:
            row = recent[1:]
            if b == LEFT:
                if self.home_col == 0:
                    self.to_side()
                else:
                    self.home_col -= 1
            elif b == RIGHT:
                self.home_col = min(len(row) - 1, self.home_col + 1)
            elif b == UP:
                self.home_row = 0
            elif b == A:
                self.open_game(row[self.home_col])
            elif b == Y:
                self.launch(row[self.home_col])

    def grid_cols(self, tile, gap, width):
        return max(1, (width + gap) // (tile + gap))

    def on_library(self, b):
        games = self.library_games()
        s = self.s
        cols = self.grid_cols(int(230 * s), int(28 * s), self.content_rect().width)
        if b in (L1, R1):
            self.lib_filter = (self.lib_filter + (1 if b == R1 else -1)) % len(LIB_FILTERS)
            self.lib_i = self.lib_scroll = 0
            return
        if not games:
            if b == LEFT:
                self.to_side()
            return
        i = self.lib_i
        if b == LEFT:
            if i % cols == 0:
                return self.to_side()
            i -= 1
        elif b == RIGHT:
            i = min(len(games) - 1, i + 1)
        elif b == UP:
            i = i - cols if i >= cols else i
        elif b == DOWN:
            i = min(len(games) - 1, i + cols)
        elif b == A:
            g = games[i]
            return self.open_steam() if g.kind == "steamui" else self.open_game(g)
        elif b == Y:
            g = games[i]
            return self.open_steam() if g.kind == "steamui" else self.launch(g)
        self.lib_i = i

    def on_captures(self, b):
        caps = self.captures_all
        cols = self.grid_cols(int(360 * self.s), int(24 * self.s), self.content_rect().width)
        if not caps:
            if b == LEFT:
                self.to_side()
            return
        i = self.cap_i
        if b == LEFT:
            if i % cols == 0:
                return self.to_side()
            i -= 1
        elif b == RIGHT:
            i = min(len(caps) - 1, i + 1)
        elif b == UP:
            i = i - cols if i >= cols else i
        elif b == DOWN:
            i = min(len(caps) - 1, i + cols)
        elif b == A:
            return self.open_viewer(caps, i)
        elif b == X:
            self.viewer_list, self.viewer_i = caps, i
            return self.ask("delete")
        self.cap_i = i

    def settings_rows(self):
        sl = self.conf.get("sleep_min", 5)
        return [
            ("toggle", "OBS (sortie NDI)", "Capture et diffusion vers ton PC", self.obs_on, "obs"),
            ("value", "Accueil au démarrage", "Steam Big Picture ou ce menu",
             "Steam" if self.home() == "steam" else "Menu Kyty", "home"),
            ("value", "Thème", "Couleurs de l'interface", self.theme_name, "theme"),
            ("toggle", "Animations", "Défilements, sélection et transitions fluides", self.anim_on(), "anim"),
            ("value", "Veille de l'écran", "Écran éteint après inactivité dans ce menu (jamais en jeu)",
             f"{sl} min" if sl else "Jamais", "sleep"),
            ("action", "Mises à jour", self.upd_sub(), self.upd_value(), "update"),
            ("action", "Stockage", "Espace occupé par chaque jeu", self.disk_short, "storage"),
            ("action", "Actualiser la bibliothèque", "Après l'ajout ou la conversion d'un jeu", "", "refresh"),
            ("action", "Bureau KDE", "Fermer la session et revenir à l'écran de connexion", "", "desktop"),
            ("action", "Redémarrer", "", "", "reboot"),
            ("action", "Éteindre", "", "", "poweroff"),
        ]

    def on_settings(self, b):
        rows = self.settings_rows()
        if b == LEFT:
            if rows[self.set_i][0] == "value":
                return self.do_system(rows[self.set_i][4], step=-1)
            return self.to_side()
        if b == UP:
            self.set_i = max(0, self.set_i - 1)
        elif b == DOWN:
            self.set_i = min(len(rows) - 1, self.set_i + 1)
        elif b in (A, RIGHT):
            if b == RIGHT and rows[self.set_i][0] != "value":
                return
            self.do_system(rows[self.set_i][4])

    def on_qam(self, b):
        rows = self.settings_rows()
        if b == B:
            self.qam_open = False
        elif b == UP:
            self.qam_i = max(0, self.qam_i - 1)
        elif b == DOWN:
            self.qam_i = min(len(rows) - 1, self.qam_i + 1)
        elif b in (A, RIGHT, LEFT):
            if b != A and rows[self.qam_i][0] != "value":
                return
            self.do_system(rows[self.qam_i][4], step=-1 if b == LEFT else 1)

    # ------------------------------------------------------------ stockage
    def storage_games(self):
        games = [g for g in self.games if g.kind in ("ps5", "steam")]
        return sorted(games, key=lambda g: (g.sizes is None, -size_total(g), g.title.lower()))

    def on_storage(self, b):
        games = self.storage_games()
        if b == B:
            self.storage_open = False
        elif b == UP:
            self.sto_i = max(0, self.sto_i - 1)
        elif b == DOWN:
            self.sto_i = min(max(0, len(games) - 1), self.sto_i + 1)
        elif b == A and games:
            self.open_game(games[self.sto_i])
        elif b == Y and games:
            self.launch(games[self.sto_i])

    # ------------------------------------------------------------ mises à jour
    def upd_value(self):
        u = self.upd
        if u["status"] == "available":
            return f"{len(u['mastag'])} Kyty / MastaG" if u["mastag"] else f"{u['others']} système"
        return {"idle": "Vérifier", "checking": "Vérification…", "ok": "À jour", "error": "Erreur",
                "installing": "En cours…", "failed": "Échec",
                "done": "Redémarrer" if u.get("reboot") else "Installées"}[u["status"]]

    def upd_sub(self):
        u, st = self.upd, self.upd["status"]
        if st == "available":
            if u["mastag"]:
                n, a, b = u["mastag"][0]
                more = f" (+{len(u['mastag']) - 1})" if len(u["mastag"]) > 1 else ""
                return f"{n} {short_ver(a)} → {short_ver(b)}{more} · {u['others']} autre(s)"
            return f"{u['others']} paquet(s) du système, rien pour Kyty ni MastaG"
        if st == "ok":
            return f"KytyPS5 et paquets de MastaG à jour · vérifié {fmt_ago(u['checked'])}"
        if st == "installing":
            return u.get("line") or "pacman -Syu…"
        if st in ("failed", "error"):
            return u.get("error", "")
        if st == "done":
            return "Nouveau noyau : redémarrage nécessaire" if u.get("reboot") else "Tout est installé"
        return "KytyPS5 Native, noyau et Mesa de MastaG (A pour vérifier)"

    def update_action(self, confirmed=False):
        st = self.upd["status"]
        if st in ("installing", "checking"):
            return self.flash("Opération en cours…", 3)
        if st == "available":
            if emu_running():
                return self.flash("Quitte le jeu avant de mettre à jour.")
            if not confirmed:
                return self.ask("update")
            return self.start_install()
        if st == "done" and self.upd.get("reboot"):
            return self.do_system("reboot")
        self.start_check()

    def start_check(self, quiet=False):
        if self.upd["status"] in ("checking", "installing"):
            return
        self.upd = {"status": "checking"}
        self.upd_next = time.time() + UPDATE_EVERY_S

        def work():
            r = check_updates()
            r["checked"] = time.time()
            if "error" in r:
                r["status"] = "error"
            else:
                r["status"] = "available" if (r["mastag"] or r["others"]) else "ok"
            self.upd = r
            new = {f"{n} {v}" for n, _, v in r.get("mastag", [])} - self.upd_seen
            if new:
                self.upd_seen |= new
                names = sorted({x.split()[0] for x in new})
                self.flash(f"Mise à jour disponible : {', '.join(names[:2])}"
                           + (" …" if len(names) > 2 else "") + "  (Réglages)", 7)
            elif not quiet:
                self.flash({"ok": "KytyPS5 et MastaG : tout est à jour.",
                            "error": "Vérification impossible : " + r.get("error", "")}.get(
                    r["status"], f"{r.get('others', 0)} mise(s) à jour du système disponible(s)."), 5)
        threading.Thread(target=work, daemon=True).start()

    def start_install(self):
        os.makedirs(CACHE, exist_ok=True)
        try:
            log = open(UPDATE_LOG, "a")
            log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M')} =====\n")
            log.flush()
            self.upd_proc = subprocess.Popen(["sudo", "-n", UPDATE_CMD], stdin=subprocess.DEVNULL,
                                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as e:
            return self.flash(f"Mise à jour impossible : {e}")
        self.upd = dict(self.upd, status="installing", line="")

    def poll_update(self):
        if not self.upd_proc:
            return
        if self.upd_proc.poll() is None:
            self.upd["line"] = last_log_line(UPDATE_LOG)
            return
        rc, self.upd_proc = self.upd_proc.returncode, None
        if rc == 0:
            self.upd = dict(self.upd, status="done")
            self.kyty_ver = kyty_version()
            self.flash("Mises à jour installées." + (" Redémarre pour le nouveau noyau."
                                                     if self.upd.get("reboot") else ""), 8)
        else:
            line = last_log_line(UPDATE_LOG)
            if "password" in line or line.startswith("sudo"):
                line = "sudo refuse la commande : relance bash install.sh"
            self.upd = dict(self.upd, status="failed", error=line)
            self.flash("Échec de la mise à jour (journal : ~/.cache/kyty-menu/update.log)", 8)

    # ------------------------------------------------------------ veille de l'écran
    def blank(self):
        self.blanked = True
        if self.wlopm:
            subprocess.run(["wlopm", "--off", "*"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)

    def unblank(self):
        self.blanked = False
        self.last_input = time.time()
        if self.wlopm:
            subprocess.run(["wlopm", "--on", "*"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)

    # ------------------------------------------------------------ animations
    def anim_on(self):
        return self.conf.get("anim", True)

    def ease(self, key, target, speed=18.0):
        """Rapproche doucement une valeur de sa cible. Repart de la cible si la clé n'a pas servi
        à l'image précédente (écran qui réapparaît) ou si les animations sont coupées."""
        prev = self.anim.get(key)
        if prev is None or prev[1] < self.frame - 1 or not self.anim_on():
            self.anim[key] = (target, self.frame)
            return target
        cur = prev[0] + (target - prev[0]) * (1 - math.exp(-speed * self.dt))
        if abs(target - cur) < 0.6:
            cur = target
        else:
            self.animating = True
        self.anim[key] = (cur, self.frame)
        return cur

    def ease_rect(self, key, rect, speed=20.0):
        return pygame.Rect(round(self.ease(key + ".x", rect.x, speed)), round(self.ease(key + ".y", rect.y, speed)),
                           round(self.ease(key + ".w", rect.w, speed)), round(self.ease(key + ".h", rect.h, speed)))

    def view_key(self):
        return (self.state == "menu", self.page, self.game_open, id(self.game) if self.game_open else 0,
                self.gtab if self.game_open else 0, self.viewer_open, self.storage_open, bool(self.confirm),
                self.lib_filter if self.page == "library" else 0)

    # ------------------------------------------------------------ page jeu
    def game_tabs(self):
        if self.game and self.game.kind == "ps5":
            return ["Aperçu", "Captures", "Émulateur", "Patchs"]
        return ["Aperçu", "Captures"]

    def open_game(self, game):
        if game.kind == "steamui":
            return self.open_steam()
        self.game = game
        self.game_open = True
        self.gtab, self.gfocus, self.gsel, self.gscroll = 0, "play", 0, 0
        self.patches = load_patches(game.title_id) if game.kind == "ps5" and game.title_id else []
        self.game_caps = list_captures(game)

    def game_rows(self):
        tab = self.game_tabs()[self.gtab]
        g = self.game
        if tab == "Émulateur" and g.title_id:
            return [("setting", st) for st in SETTINGS]
        if tab == "Patchs":
            return [("patch", i) for i in range(len(self.patches))]
        if tab == "Captures":
            return [("cap", i) for i in range(len(self.game_caps))]
        return []

    def on_game(self, b):
        tabs = self.game_tabs()
        if b == B:
            self.game_open = False
            return
        if b in (L1, R1):
            self.gtab = (self.gtab + (1 if b == R1 else -1)) % len(tabs)
            self.gsel, self.gscroll = 0, 0
            self.gfocus = "play"
            return
        if b == Y:
            return self.launch(self.game)
        rows = self.game_rows()
        tab = tabs[self.gtab]
        if self.gfocus == "play":
            if b == A:
                self.launch(self.game)
            elif b == DOWN and rows:
                self.gfocus, self.gsel = "rows", 0
            return
        cols = self.grid_cols(int(330 * self.s), int(22 * self.s), self.content_rect(full=True).width) \
            if tab == "Captures" else 1
        if b == UP:
            if self.gsel < cols:
                self.gfocus = "play"
            else:
                self.gsel -= cols
        elif b == DOWN:
            self.gsel = min(len(rows) - 1, self.gsel + cols)
        elif tab == "Captures":
            if b == LEFT:
                self.gsel = max(0, self.gsel - 1)
            elif b == RIGHT:
                self.gsel = min(len(rows) - 1, self.gsel + 1)
            elif b == A:
                self.open_viewer(self.game_caps, self.gsel)
            elif b == X:
                self.viewer_list, self.viewer_i = self.game_caps, self.gsel
                self.ask("delete")
        elif b in (A, LEFT, RIGHT):
            kind, data = rows[self.gsel]
            if kind == "setting":
                self.cycle_setting(data, -1 if b == LEFT else 1)
            elif kind == "patch" and b == A:
                toggle_patch(self.patches, data)
                save_patches(self.game.title_id, self.patches)

    def cycle_setting(self, st, step):
        tid = self.game.title_id
        cur = get_setting(tid, st)
        values = [v for v, _ in st["choices"]]
        if cur not in values:
            values.append(cur)
        new = values[(values.index(cur) + step) % len(values)]
        try:
            set_setting(tid, st, new)
        except OSError as e:
            self.flash(f"Écriture impossible : {e}")

    def setting_label(self, st, value):
        return next((label for v, label in st["choices"] if v == value), value)

    # ------------------------------------------------------------ visionneuse / confirmation
    def open_viewer(self, lst, i):
        self.viewer_list, self.viewer_i = lst, i
        self.viewer_open = True

    def on_viewer(self, b):
        if b == B:
            self.viewer_open = False
        elif b == LEFT:
            self.viewer_i = max(0, self.viewer_i - 1)
        elif b == RIGHT:
            self.viewer_i = min(len(self.viewer_list) - 1, self.viewer_i + 1)
        elif b == X:
            self.ask("delete")

    def ask(self, action):
        self.confirm = action

    def on_confirm(self, b):
        if b == A:
            action, self.confirm = self.confirm, None
            if action == "delete":
                self.delete_capture()
            else:
                self.do_system(action, confirmed=True)
        elif b == B:
            self.confirm = None

    def delete_capture(self):
        if not self.viewer_list:
            return
        path = self.viewer_list[self.viewer_i]
        try:
            os.remove(path)
        except OSError as e:
            self.flash(f"Suppression impossible : {e}")
            return
        self.captures_all = list_captures()
        if self.game:
            self.game_caps = list_captures(self.game)
        self.viewer_list = [p for p in self.viewer_list if p != path]
        self.viewer_i = min(self.viewer_i, max(0, len(self.viewer_list) - 1))
        self.cap_i = min(self.cap_i, max(0, len(self.captures_all) - 1))
        if self.game_open:
            self.gsel = min(self.gsel, max(0, len(self.game_caps) - 1))
        if not self.viewer_list:
            self.viewer_open = False
        self.flash("Capture supprimée.", 2)

    # ------------------------------------------------------------ actions système
    def obs_running(self):
        return subprocess.run(["pgrep", "-x", "obs"], stdout=subprocess.DEVNULL).returncode == 0

    def toggle_obs(self):
        if self.obs_running():
            subprocess.run(["pkill", "-x", "obs"])
            self.obs_on = False
            self.flash("OBS arrêté.", 3)
        elif shutil.which("obs") and run_detached(["obs", "--minimize-to-tray"]):
            self.obs_on = True
            self.flash("OBS lancé en arrière-plan (sortie NDI).", 4)
        else:
            self.flash("OBS introuvable.", 4)

    def home(self):
        h = self.conf.get("home", "steam")
        return h if (h == "menu" or self.steam_ui) else "menu"

    def do_system(self, action, confirmed=False, step=1):
        if action == "obs":
            return self.toggle_obs()
        if action == "anim":
            self.conf["anim"] = not self.anim_on()
            save_menu_conf(self.conf)
            return
        if action == "sleep":
            cur = self.conf.get("sleep_min", 5)
            i = SLEEP_CHOICES.index(cur) if cur in SLEEP_CHOICES else 2
            self.conf["sleep_min"] = SLEEP_CHOICES[(i + step) % len(SLEEP_CHOICES)]
            save_menu_conf(self.conf)
            return
        if action == "storage":
            self.qam_open = False
            self.storage_open, self.sto_i = True, 0
            return
        if action == "update":
            return self.update_action(confirmed)
        if action == "home":
            self.conf["home"] = "menu" if self.home() == "steam" else "steam"
            save_menu_conf(self.conf)
            return
        if action == "theme":
            names = list(self.themes)
            self.theme_name = names[(names.index(self.theme_name) + step) % len(names)]
            self.apply_theme()
            self.conf["theme"] = self.theme_name
            save_menu_conf(self.conf)
            return
        if action == "refresh":
            self.refresh()
            self.flash(f"{len(self.games)} jeu(x) trouvé(s).", 3)
            return
        if not confirmed:
            return self.ask(action)
        if action == "desktop":
            run_detached(["labwc", "--exit"])
        elif action == "reboot":
            run_detached(["systemctl", "reboot"])
        elif action == "poweroff":
            run_detached(["systemctl", "poweroff"])

    def open_steam(self):
        if self.steam_ui and not emu_running():
            self.fix_shortcuts()
            self.launch(self.steam_ui)

    def fix_shortcuts(self):
        tool = shutil.which("kyty-steam-shortcuts")
        if tool and not steam_running():
            try:
                subprocess.run([tool], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def check_request(self):
        """Un raccourci PS5 de Steam (kyty-handoff) demande un jeu : Steam se ferme, puis on le lance."""
        try:
            with open(REQUEST) as f:
                path = f.read().strip()
            os.remove(REQUEST)
        except OSError:
            return
        if not path or emu_running() or self.state in ("prelaunch", "starting", "quitting"):
            return
        self.end_tracking()
        real = os.path.realpath(path)
        game = next((g for g in self.games if g.kind == "ps5" and os.path.realpath(g.path) == real), None)
        if game is None:
            game = Game(path)
            threading.Thread(target=load_meta, args=(game,), daemon=True).start()
        self.current = game
        self.viewer_open = self.qam_open = False
        self.confirm = None
        self.set_state("prelaunch")

    # ------------------------------------------------------------ lancement et suivi
    def game_running(self):
        g = self.current
        if g and g.kind == "steam":
            return bool(steam_game_pids(g.appid))
        if g and g.kind == "steamui":
            return steam_running()
        return emu_running()

    def launch(self, game):
        if emu_running():
            self.flash("Un jeu tourne déjà.")
            return
        self.current = game
        self.viewer_open = self.qam_open = False
        if game.kind in ("steam", "steamui"):
            cmd = ["steam", "-gamepadui"]
            if game.kind == "steam":
                cmd.append(f"steam://rungameid/{game.appid}")
            if not run_detached(cmd):
                self.flash("Impossible de lancer Steam.")
                return
            self.set_state("starting")
        elif steam_running():
            run_detached(["steam", "-shutdown"])
            self.set_state("prelaunch")
        else:
            self.start_ps5(game)

    def start_ps5(self, game):
        if not run_detached([RUN_CMD, game.path]):
            self.flash(f"Impossible de lancer {RUN_CMD}.")
            self.set_state("menu")
            return
        self.set_state("starting")

    def set_state(self, st):
        if self.blanked and st != "menu":
            self.unblank()
        prev = self.state
        self.state, self.state_since = st, time.time()
        g = self.current
        if st == "running" and g and g.kind in ("ps5", "steam"):
            self.stats.start(game_key(g), g.title)
        if prev == "running" and st != "running":
            self.end_tracking()

    def end_tracking(self):
        for key in list(self.stats.open):
            self.stats.stop(key)
        self.steam_tracked.clear()

    def track_steam(self):
        """Jeux Steam lancés depuis Big Picture : temps de jeu compté aussi."""
        ids = steam_running_appids()
        known = {g.appid: g for g in self.games if g.kind == "steam"}
        for appid in ids - self.steam_tracked:
            if appid in known:
                self.stats.start(f"steam:{appid}", known[appid].title)
                self.steam_tracked.add(appid)
        for appid in self.steam_tracked - ids:
            self.stats.stop(f"steam:{appid}")
            self.steam_tracked.discard(appid)

    def quit_game(self):
        g = self.current
        if g and g.kind == "steamui":
            run_detached(["steam", "-shutdown"])
        elif g and g.kind == "steam":
            for pid in steam_game_pids(g.appid):
                for c in reversed(descendants(pid)):
                    try:
                        os.kill(c, signal.SIGTERM)
                    except OSError:
                        pass
        else:
            subprocess.run(["pkill", "-TERM", "-x", "kyty_emulator"])
        self.set_state("quitting")

    def kill_game(self):
        g = self.current
        if g and g.kind == "steamui":
            subprocess.run(["pkill", "-KILL", "-x", "steam"])
        elif g and g.kind == "steam":
            for pid in steam_game_pids(g.appid):
                for c in descendants(pid) + [pid]:
                    try:
                        os.kill(c, signal.SIGKILL)
                    except OSError:
                        pass
        else:
            subprocess.run(["pkill", "-KILL", "-x", "kyty_emulator"])

    def tick(self):
        now = time.time()
        self.check_request()
        self.obs_on = self.obs_running()
        if now - self.ip_at > 30:
            self.ip, self.ip_at = local_ip(), now
        self.stats.tick()
        self.poll_update()
        if self.state == "menu" and now >= self.upd_next and self.upd["status"] not in ("installing", "checking"):
            self.start_check(quiet=True)
        lim = 60 * self.conf.get("sleep_min", 5)
        if self.state == "menu" and lim and not self.blanked and now - self.last_input > lim:
            self.blank()
        if self.state == "prelaunch":
            if not steam_running() or now - self.state_since > 25:
                self.start_ps5(self.current)
        elif self.state == "starting":
            kind = self.current.kind
            timeout = STEAM_START_TIMEOUT_S if kind in ("steam", "steamui") else START_TIMEOUT_S
            if self.game_running():
                self.set_state("running")
            elif kind == "steam" and now - self.state_since > 30 and not steam_running():
                self.set_state("menu")
            elif now - self.state_since > timeout:
                self.set_state("menu")
                self.flash("Le jeu n'a pas démarré." + (
                    "" if kind in ("steam", "steamui") else f" Journal : {KYTY_LOG_DIR}"), 10)
        elif self.state in ("running", "quitting"):
            if self.current.kind == "steamui" and self.state == "running":
                self.track_steam()
            if not self.game_running():
                if self.current.kind == "steam" and self.state == "running" and steam_running() and self.steam_ui:
                    self.stats.stop(game_key(self.current))
                    self.current = self.steam_ui      # jeu Steam fini : on reste dans Big Picture
                    return
                was_ps5 = self.current.kind == "ps5"
                self.set_state("menu")
                self.held.clear()
                self.dir_held.clear()
                self.combo_since = None
                self.captures_all = list_captures()
                if was_ps5 and self.home() == "steam":
                    self.open_steam()
            elif self.state == "running":
                combo = {pygame.CONTROLLER_BUTTON_GUIDE, pygame.CONTROLLER_BUTTON_BACK}
                if combo <= self.held:
                    if self.combo_since is None:
                        self.combo_since = now
                    elif now - self.combo_since >= QUIT_HOLD_S:
                        self.combo_since = None
                        self.quit_game()
                else:
                    self.combo_since = None
            elif self.state == "quitting" and now - self.state_since > 20:
                self.kill_game()

    # ------------------------------------------------------------ primitives de dessin
    def text(self, font, s, color, shadow=False, **pos):
        img = font.render(s, True, color)
        r = img.get_rect(**pos)
        if shadow:
            sh = font.render(s, True, (0, 0, 0))
            sh.set_alpha(150)
            o = max(1, int(3 * self.s))
            self.screen.blit(sh, r.move(o, o))
        self.screen.blit(img, r)
        return r

    def fit(self, font, s, width):
        if font.size(s)[0] <= width:
            return s
        while s and font.size(s + "…")[0] > width:
            s = s[:-1]
        return s + "…"

    def rr(self, color, rect, radius=12, width=0, alpha=255):
        radius = int(radius * self.s)
        if alpha >= 255:
            pygame.draw.rect(self.screen, color, rect, width, border_radius=radius)
            return
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(surf, (*color, alpha), surf.get_rect(), width, border_radius=radius)
        self.screen.blit(surf, rect)

    def label_color(self, bg):
        return (20, 20, 24) if sum(bg) > 450 else (255, 255, 255)

    def toggle(self, on, right, cy):
        s = self.s
        w, h = int(64 * s), int(34 * s)
        r = pygame.Rect(0, 0, w, h)
        r.midright = (right, cy)
        pygame.draw.rect(self.screen, self.c["accent"] if on else self.c["off"], r, border_radius=h // 2)
        knob = h // 2 - int(4 * s)
        pygame.draw.circle(self.screen, (255, 255, 255), (r.right - h // 2 if on else r.left + h // 2, r.centery), knob)

    def glyph(self, label, x, cy):
        s = self.s
        btn, txt = label
        rad = int(16 * s)
        if len(btn) > 2:
            r = pygame.Rect(0, 0, self.f_tiny.size(btn)[0] + int(16 * s), 2 * rad)
            r.midleft = (x, cy)
            pygame.draw.rect(self.screen, self.c["text"], r, border_radius=rad)
            self.text(self.f_tiny, btn, self.c["bg"], center=r.center)
            x2 = r.right
        else:
            pygame.draw.circle(self.screen, self.c["text"], (x + rad, cy), rad)
            self.text(self.f_tiny, btn, self.c["bg"], center=(x + rad, cy))
            x2 = x + 2 * rad
        r = self.text(self.f_small, txt, self.c["text"], midleft=(x2 + int(10 * s), cy))
        return r.right + int(34 * s)

    def hints(self, items):
        s = self.s
        bar = pygame.Rect(0, self.H - int(66 * s), self.W, int(66 * s))
        self.rr(self.c["bg"], bar, 0, alpha=230)
        widths = 0
        for btn, txt in items:
            bw = (self.f_tiny.size(btn)[0] + int(16 * s)) if len(btn) > 2 else int(32 * s)
            widths += bw + int(10 * s) + self.f_small.size(txt)[0] + int(34 * s)
        x = self.W - int(40 * s) - widths
        for it in items:
            x = self.glyph(it, x, bar.centery)

    def badge(self, game, x, cy, label=None):
        s = self.s
        label = label or ("STEAM" if game.kind in ("steam", "steamui") else "PS5")
        img = self.f_tiny.render(label, True, self.c["text"])
        r = pygame.Rect(0, 0, img.get_width() + int(20 * s), img.get_height() + int(8 * s))
        r.midleft = (x, cy)
        self.rr(self.c["focus"], r, 8, alpha=220)
        self.screen.blit(img, img.get_rect(center=r.center))
        return r

    def tile(self, g, rect, focused, caption=True, halo=True):
        """Vignette carrée d'un jeu, avec halo de sélection."""
        s = self.s
        if focused and halo:
            self.rr(self.c["accent"], rect.inflate(int(10 * s), int(10 * s)), 16)
        img = self.art(g, rect.w, rect.h, int(12 * s))
        if img:
            self.screen.blit(img, rect)
        else:
            self.rr(self.c["row"], rect, 12)
            label = "Steam" if g.kind == "steamui" else g.title
            for k, line in enumerate(self.wrap(self.f_rowb, label, rect.w - int(24 * s))[:3]):
                self.text(self.f_rowb, line, self.c["text"],
                          midtop=(rect.centerx, rect.top + int(30 * s) + k * int(34 * s)))
        if caption:
            col = self.c["text"] if focused else self.c["dim"]
            self.text(self.f_small, self.fit(self.f_small, g.title, rect.w), col,
                      midtop=(rect.centerx, rect.bottom + int(12 * s)))

    def wrap(self, font, text, width):
        words, lines, cur = text.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if font.size(t)[0] <= width:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def content_rect(self, full=False):
        s = self.s
        left = int(60 * s) if full else int(360 * s)
        return pygame.Rect(left, int(130 * s), self.W - left - int(60 * s), self.H - int(130 * s) - int(90 * s))

    def section(self, label, x, y):
        self.text(self.f_tiny, label.upper(), self.c["dim"], topleft=(x, y))

    # ------------------------------------------------------------ écrans
    def draw(self):
        now = self.clock()
        if self.blanked:
            if not self.wlopm:            # pas de wlopm : écran noir à défaut d'extinction
                self.display.fill((0, 0, 0))
                pygame.display.flip()
            return
        self.frame += 1
        self.animating = False
        key = self.view_key()
        if key != self.vkey:
            if self.vkey is not None and self.anim_on():
                self.fade_from = self.screen.copy()     # image précédente, pour le fondu
                self.fade_t0 = now
            self.vkey = key
        self.screen.blit(self.bg, (0, 0))
        if self.state != "menu":
            self.draw_running()
        else:
            if self.game_open:
                self.draw_game()
            elif self.storage_open:
                self.draw_storage()
            else:
                self.draw_main()
            if self.viewer_open:
                self.draw_viewer()
            shown = self.ease("qam", int(560 * self.s) if self.qam_open else 0, 22)
            if shown > 0:
                self.draw_qam(shown)
            if self.confirm:
                self.draw_confirm()
        if self.fade_from is not None:
            k = (now - self.fade_t0) / FADE_S
            if k >= 1:
                self.fade_from = None
            else:
                self.fade_from.set_alpha(int(255 * (1 - smooth(k))))
                self.screen.blit(self.fade_from, (0, 0))
                self.animating = True
        if self.message and now < self.message_until:
            s = self.s
            img = self.f_small.render(self.message, True, self.c["text"])
            r = img.get_rect(midtop=(self.W // 2, int(36 * s))).inflate(int(44 * s), int(22 * s))
            self.rr(self.c["panel"], r, 14, alpha=240)
            self.rr(self.c["accent"], r, 14, width=max(1, int(2 * s)))
            self.screen.blit(img, img.get_rect(center=r.center))
        self.display.blit(self.screen, (0, 0))
        pygame.display.flip()

    def draw_sidebar(self):
        s = self.s
        w = int(310 * s)
        self.rr(self.c["bg"], pygame.Rect(0, 0, w, self.H), 0, alpha=200)
        self.text(self.f_h2, "Kyty", self.c["text"], topleft=(int(40 * s), int(48 * s)))
        y0, step = int(140 * s), int(74 * s)

        def item(i):
            return pygame.Rect(int(18 * s), y0 + i * step, w - int(36 * s), int(64 * s))
        if self.focus == "side" and not self.any_overlay():
            self.rr(self.c["focus"], self.ease_rect("side.hl", item(self.side_i)), 10)
        act = item([p[0] for p in PAGES].index(self.page))
        ay = self.ease("side.act", act.top)
        pygame.draw.rect(self.screen, self.c["accent"],
                         (act.left, round(ay) + int(14 * s), int(5 * s), act.height - int(28 * s)),
                         border_radius=int(3 * s))
        for i, (pid, label, icon) in enumerate(PAGES):
            r = item(i)
            active = pid == self.page
            focused = self.focus == "side" and not self.any_overlay() and i == self.side_i
            col = self.c["text"] if (active or focused) else self.c["dim"]
            self.text(self.f_icon, icon, col, center=(r.left + int(44 * s), r.centery))
            self.text(self.f_rowb if active else self.f_row, label, col, midleft=(r.left + int(80 * s), r.centery))
            if pid == "settings" and self.upd["status"] == "available" and self.upd.get("mastag"):
                pygame.draw.circle(self.screen, self.c["accent"], (r.right - int(26 * s), r.centery), int(7 * s))
        # bas de la barre : heure, IP, OBS
        by = self.H - int(190 * s)
        self.text(self.f_h1, time.strftime("%H:%M"), self.c["text"], topleft=(int(40 * s), by))
        self.text(self.f_small, f"SSH  {self.ip}", self.c["dim"], topleft=(int(40 * s), by + int(62 * s)))
        if self.obs_on:
            pygame.draw.circle(self.screen, (230, 60, 60), (int(48 * s), by + int(108 * s)), int(7 * s))
            self.text(self.f_small, "OBS / NDI", self.c["text"], midleft=(int(64 * s), by + int(108 * s)))

    def draw_main(self):
        {"home": self.draw_home, "library": self.draw_library,
         "captures": self.draw_captures, "settings": self.draw_settings}[self.page]()
        self.draw_sidebar()
        if not self.any_overlay():
            if self.focus == "side":
                self.hints([("A", "Ouvrir"), ("OPT", "Accès rapide")])
            else:
                self.hints({
                    "home": [("A", "Choisir"), ("Y", "Jouer"), ("OPT", "Accès rapide")],
                    "library": [("L1R1", "Filtre"), ("A", "Détails"), ("Y", "Jouer"), ("OPT", "Accès rapide")],
                    "captures": [("A", "Voir"), ("X", "Supprimer"), ("OPT", "Accès rapide")],
                    "settings": [("A", "Changer"), ("OPT", "Accès rapide")],
                }[self.page])

    # -- accueil
    def draw_home(self):
        s = self.s
        area = self.content_rect()
        recent = self.recent_games()
        if not recent:
            self.text(self.f_h2, "Aucun jeu trouvé", self.c["text"], center=area.center)
            self.text(self.f_small, "Ajoute un jeu dans ~/Jeux/PS5 puis Réglages → Actualiser",
                      self.c["dim"], center=(area.centerx, area.centery + int(50 * s)))
            return
        g = recent[0]
        # fond : illustration floutée du jeu mis en avant
        bgimg = self.art(g, self.W, self.H, blur=True, wide=True)
        if bgimg:
            self.screen.blit(bgimg, (0, 0))
            self.rr(self.c["bg"], pygame.Rect(0, 0, self.W, self.H), 0, alpha=170)
        st = self.stats.get(game_key(g))
        hero = pygame.Rect(area.left, int(70 * s), area.width, int(560 * s))
        img = self.art(g, hero.w, hero.h, int(18 * s), wide=True)
        if img:
            self.screen.blit(img, hero)
        else:
            self.rr(self.c["panel"], hero, 18)
        # voile à gauche pour le texte
        vkey = ("veil", hero.size)
        veil = self.img_cache.get(vkey)
        if veil is None:
            veil = pygame.Surface(hero.size, pygame.SRCALPHA)
            for x in range(0, hero.w, 4):
                a = int(225 * max(0.0, 1 - x / (hero.w * 0.62)))
                pygame.draw.rect(veil, (*self.c["bg"], a), (x, 0, 4, hero.h))
            mask = pygame.Surface(hero.size, pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=int(18 * s))
            veil.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            self.img_cache[vkey] = veil
        self.screen.blit(veil, hero)
        x = hero.left + int(48 * s)
        self.text(self.f_tiny, "REPRENDRE" if st["last"] else "À DÉCOUVRIR", self.c["accent"],
                  topleft=(x, hero.top + int(44 * s)))
        tr = self.text(self.f_hero, self.fit(self.f_hero, g.title, int(hero.w * 0.6)), self.c["text"], True,
                       topleft=(x, hero.top + int(74 * s)))
        self.badge(g, tr.right + int(18 * s), tr.centery)
        y = tr.bottom + int(18 * s)
        line = (f"{fmt_playtime(st['total'])} de jeu  ·  dernière session {fmt_ago(st['last'])}"
                if st["total"] else "Pas encore joué depuis ce menu")
        self.text(self.f_row, line, self.c["text"], True, topleft=(x, y))
        y += int(46 * s)
        info = save_info(g)
        if info:
            self.text(self.f_small, f"SAUVEGARDE · {fmt_ago(info['date']).upper()}", self.c["dim"], True,
                      topleft=(x, y))
            y += int(32 * s)
            if info["quest"]:
                self.text(self.f_rowb, self.fit(self.f_rowb, info["quest"], int(hero.w * 0.55)),
                          self.c["text"], True, topleft=(x, y))
        # boutons
        by = hero.bottom - int(110 * s)
        play = pygame.Rect(x, by, int(260 * s), int(72 * s))
        det = pygame.Rect(play.right + int(18 * s), by, int(220 * s), int(72 * s))
        for k, (r, label) in enumerate(((play, "▶  Jouer"), (det, "Détails"))):
            base = self.c["accent"] if k == 0 else self.c["row"]
            self.rr(base, r, 12, alpha=255 if k == 0 else 220)
            self.text(self.f_h2, label, self.label_color(base) if k == 0 else self.c["text"], center=r.center)
        if self.focus == "content" and self.home_row == 0 and not self.any_overlay():
            ring = self.ease_rect("home.btn", (play, det)[self.home_btn].inflate(int(8 * s), int(8 * s)))
            self.rr(self.c["text"], ring, 15, width=max(2, int(3 * s)))
        # rangée des récents
        row = recent[1:]
        if row:
            ry = hero.bottom + int(36 * s)
            self.section("Récemment joués", area.left, ry)
            size, gap = int(190 * s), int(24 * s)
            start = max(0, self.home_col - (area.width // (size + gap)) + 1) if self.home_row == 1 else 0
            off = round(self.ease("home.row", start * (size + gap)))
            foc_row = self.focus == "content" and self.home_row == 1 and not self.any_overlay()

            def cell(i):
                return pygame.Rect(area.left + i * (size + gap), ry + int(40 * s), size, size)
            self.screen.set_clip(pygame.Rect(area.left - int(10 * s), 0, self.W, self.H))
            if foc_row:
                self.rr(self.c["accent"], self.ease_rect("home.halo", cell(self.home_col)).move(-off, 0)
                        .inflate(int(10 * s), int(10 * s)), 16)
            for i in range(len(row)):
                r = cell(i).move(-off, 0)
                if r.right < area.left - size or r.left > self.W:
                    continue
                self.tile(row[i], r, foc_row and i == self.home_col, caption=False, halo=False)
            self.screen.set_clip(None)
            if self.home_row == 1 and self.focus == "content":
                g2 = row[self.home_col]
                st2 = self.stats.get(game_key(g2))
                extra = f"  ·  {fmt_playtime(st2['total'])}" if st2["total"] else ""
                self.text(self.f_small, g2.title + extra, self.c["text"],
                          topleft=(area.left, ry + int(40 * s) + size + int(14 * s)))

    # -- bibliothèque
    def draw_library(self):
        s = self.s
        area = self.content_rect()
        self.text(self.f_h1, "Bibliothèque", self.c["text"], topleft=(area.left, int(48 * s)))
        x = area.left + int(330 * s)
        for i, (_, label) in enumerate(LIB_FILTERS):
            sel = i == self.lib_filter
            img = self.f_rowb.render(label, True, self.label_color(self.c["accent"]) if sel else self.c["dim"])
            r = pygame.Rect(x, int(54 * s), img.get_width() + int(40 * s), int(50 * s))
            self.rr(self.c["accent"] if sel else self.c["row"], r, 25, alpha=255 if sel else 180)
            self.screen.blit(img, img.get_rect(center=r.center))
            x = r.right + int(12 * s)
        self.text(self.f_tiny, "L1 / R1", self.c["dim"], midleft=(x + int(8 * s), int(79 * s)))
        games = self.library_games()
        if not games:
            self.text(self.f_row, "Aucun jeu dans cette catégorie", self.c["dim"], center=area.center)
            return
        size, gap = int(230 * s), int(28 * s)
        cols = self.grid_cols(size, gap, area.width)
        rowh = size + int(66 * s)
        visible = max(1, area.height // rowh)
        self.lib_i = min(self.lib_i, len(games) - 1)
        row_i = self.lib_i // cols
        if row_i < self.lib_scroll:
            self.lib_scroll = row_i
        elif row_i >= self.lib_scroll + visible:
            self.lib_scroll = row_i - visible + 1
        off = round(self.ease("lib.scroll", self.lib_scroll * rowh))

        def cell(i):
            r_, c_ = divmod(i, cols)
            return pygame.Rect(area.left + c_ * (size + gap), area.top + int(20 * s) + r_ * rowh, size, size)
        clip = pygame.Rect(0, area.top - int(4 * s), self.W, area.height + int(20 * s))
        self.screen.set_clip(clip)
        foc = self.focus == "content" and not self.any_overlay()
        if foc:
            self.rr(self.c["accent"], self.ease_rect("lib.halo", cell(self.lib_i)).move(0, -off)
                    .inflate(int(10 * s), int(10 * s)), 16)
        for i, g in enumerate(games):
            rect = cell(i).move(0, -off)
            if rect.bottom < clip.top - int(60 * s) or rect.top > clip.bottom:
                continue
            self.tile(g, rect, foc and i == self.lib_i, halo=False)
        self.screen.set_clip(None)

    # -- captures
    def draw_capture_grid(self, caps, area, sel, focused, w, gap, scroll_attr):
        s = self.s
        h = w * 9 // 16
        cols = self.grid_cols(w, gap, area.width)
        rowh = h + gap + int(30 * s)
        visible = max(1, area.height // rowh)
        row_i = sel // cols
        scroll = getattr(self, scroll_attr)
        if row_i < scroll:
            scroll = row_i
        elif row_i >= scroll + visible:
            scroll = row_i - visible + 1
        setattr(self, scroll_attr, scroll)
        off = round(self.ease(scroll_attr + ".scroll", scroll * rowh))

        def cell(i):
            r_, c_ = divmod(i, cols)
            return pygame.Rect(area.left + c_ * (w + gap), area.top + r_ * rowh, w, h)
        clip = pygame.Rect(0, area.top - int(6 * s), self.W, area.height + int(12 * s))
        self.screen.set_clip(clip)
        if focused:
            self.rr(self.c["accent"], self.ease_rect(scroll_attr + ".halo", cell(sel)).move(0, -off)
                    .inflate(int(10 * s), int(10 * s)), 14)
        for i, path in enumerate(caps):
            rect = cell(i).move(0, -off)
            if rect.bottom < clip.top - rowh or rect.top > clip.bottom:
                continue
            img = self.thumb(path, w, h)
            if img:
                self.screen.blit(img, rect)
            else:
                self.rr(self.c["row"], rect, 10)
            game_name = os.path.basename(os.path.dirname(path))
            date = os.path.splitext(os.path.basename(path))[0]
            self.text(self.f_tiny, self.fit(self.f_tiny, f"{game_name}  ·  {date}", w), self.c["dim"],
                      topleft=(rect.left, rect.bottom + int(8 * s)))
        self.screen.set_clip(None)

    def draw_captures(self):
        s = self.s
        area = self.content_rect()
        self.text(self.f_h1, "Captures", self.c["text"], topleft=(area.left, int(48 * s)))
        self.text(self.f_small, f"{len(self.captures_all)} capture(s)  ·  en jeu : bouton Create", self.c["dim"],
                  topleft=(area.left + int(260 * s), int(64 * s)))
        if not self.captures_all:
            self.text(self.f_h2, "Aucune capture pour l'instant", self.c["text"], center=area.center)
            self.text(self.f_small, "Pendant une partie PS5, appuie sur Create (le bouton de partage).",
                      self.c["dim"], center=(area.centerx, area.centery + int(48 * s)))
            return
        self.cap_i = min(self.cap_i, len(self.captures_all) - 1)
        self.draw_capture_grid(self.captures_all, area, self.cap_i, self.focus == "content",
                               int(360 * s), int(24 * s), "cap_scroll")

    # -- réglages (style liste Decky)
    def draw_rows(self, rows, area, sel, focused, row_h=None, compact=False, key="rows"):
        s = self.s
        row_h = row_h or int(88 * s)
        visible = max(1, area.height // row_h)
        sc = self.rows_scroll.get(key, 0)
        if sel < sc:
            sc = sel
        elif sel >= sc + visible:
            sc = sel - visible + 1
        sc = max(0, min(sc, len(rows) - visible))
        self.rows_scroll[key] = sc
        off = round(self.ease(key + ".scroll", sc * row_h))

        def cell(i):
            return pygame.Rect(area.left, area.top + i * row_h, area.width, row_h - int(8 * s))
        clip = pygame.Rect(area.left - int(4 * s), area.top, area.width + int(8 * s), visible * row_h)
        self.screen.set_clip(clip)
        for i in range(len(rows)):
            r = cell(i).move(0, -off)
            if clip.top - row_h < r.top < clip.bottom:
                self.rr(self.c["row"], r, 10, alpha=200)
        if focused:
            hr = self.ease_rect(key + ".hl", cell(sel)).move(0, -off)
            self.rr(self.c["focus"], hr, 10)
            pygame.draw.rect(self.screen, self.c["accent"],
                             (hr.left, hr.top + int(12 * s), int(5 * s), hr.height - int(24 * s)),
                             border_radius=int(3 * s))
        for i, (kind, label, sub, value, _) in enumerate(rows):
            r = cell(i).move(0, -off)
            if not (clip.top - row_h < r.top < clip.bottom):
                continue
            foc = focused and i == sel
            lx = r.left + int(28 * s)
            vw = 0
            if kind == "value" or (kind == "action" and value):
                vw = self.f_rowb.size(value)[0] + int(90 * s)
            if sub and not compact:
                self.text(self.f_row, label, self.c["text"], topleft=(lx, r.top + int(10 * s)))
                self.text(self.f_small, self.fit(self.f_small, sub, r.width - max(vw, int(120 * s)) - int(40 * s)),
                          self.c["dim"], topleft=(lx, r.top + int(46 * s)))
            else:
                self.text(self.f_row, label, self.c["text"], midleft=(lx, r.centery))
            if kind == "toggle":
                self.toggle(value, r.right - int(24 * s), r.centery)
            elif kind == "value":
                vr = self.text(self.f_rowb, value, self.c["accent"], midright=(r.right - int(60 * s), r.centery))
                if foc:
                    self.text(self.f_row, "‹", self.c["text"], midright=(vr.left - int(12 * s), r.centery))
                    self.text(self.f_row, "›", self.c["text"], midleft=(vr.right + int(12 * s), r.centery))
            elif kind == "action":
                if value:
                    self.text(self.f_rowb, value, self.c["accent"], midright=(r.right - int(60 * s), r.centery))
                self.text(self.f_row, "›", self.c["dim"], midright=(r.right - int(28 * s), r.centery))
        self.screen.set_clip(None)
        if len(rows) > visible:
            track = pygame.Rect(area.right + int(10 * s), area.top, int(4 * s), visible * row_h - int(8 * s))
            pygame.draw.rect(self.screen, self.c["row"], track)
            th = max(int(30 * s), track.height * visible // len(rows))
            top = track.top + (track.height - th) * off // max(1, (len(rows) - visible) * row_h)
            pygame.draw.rect(self.screen, self.c["accent"], (track.left, top, track.width, th))

    def draw_settings(self):
        s = self.s
        area = self.content_rect()
        self.text(self.f_h1, "Réglages", self.c["text"], topleft=(area.left, int(48 * s)))
        rows = self.settings_rows()
        list_area = pygame.Rect(area.left, area.top, int(area.width * 0.62), area.height)
        self.draw_rows(rows, list_area, self.set_i, self.focus == "content" and not self.any_overlay(),
                       key="set")
        # panneau d'informations
        info = pygame.Rect(list_area.right + int(40 * s), area.top, area.right - list_area.right - int(40 * s),
                           int(490 * s))
        self.rr(self.c["panel"], info, 14, alpha=220)
        x, y = info.left + int(28 * s), info.top + int(26 * s)
        for label, value in (("Adresse SSH", self.ip), ("Disque", self.disk_free),
                             ("KytyPS5-Native", short_ver(self.kyty_ver)), ("Noyau", self.kernel),
                             ("Captures", CAPTURES.replace(HOME, "~")),
                             ("Jeux", f"{sum(g.kind == 'ps5' for g in self.games)} PS5, "
                                      f"{sum(g.kind == 'steam' for g in self.games)} Steam")):
            self.section(label, x, y)
            self.text(self.f_small, self.fit(self.f_small, value, info.width - int(56 * s)), self.c["text"],
                      topleft=(x, y + int(26 * s)))
            y += int(76 * s)

    # -- panneau d'accès rapide (à droite, façon Decky)
    def draw_qam(self, shown=None):
        """Panneau d'accès rapide, qui glisse depuis la droite (shown = largeur visible)."""
        s = self.s
        w = int(560 * s)
        shown = w if shown is None else shown
        k = shown / w
        self.rr((0, 0, 0), pygame.Rect(0, 0, self.W, self.H), 0, alpha=int(120 * k))
        panel = pygame.Rect(self.W - round(shown), 0, w, self.H)
        self.rr(self.c["panel"], panel, 0, alpha=250)
        self.text(self.f_h2, "Accès rapide", self.c["text"], topleft=(panel.left + int(32 * s), int(42 * s)))
        self.text(self.f_h2, time.strftime("%H:%M"), self.c["dim"], topright=(panel.right - int(32 * s), int(42 * s)))
        area = pygame.Rect(panel.left + int(20 * s), int(120 * s), w - int(44 * s), self.H - int(220 * s))
        self.draw_rows(self.settings_rows(), area, self.qam_i, self.qam_open and not self.confirm,
                       row_h=int(80 * s), compact=True, key="qam")
        if self.qam_open and not self.confirm:
            self.hints([("A", "Choisir"), ("+", "Changer"), ("B", "Fermer")])

    def draw_game(self):
        s = self.s
        g = self.game
        tabs = self.game_tabs()
        tab = tabs[self.gtab]
        bgimg = self.art(g, self.W, self.H, blur=True, wide=True)
        if bgimg:
            self.screen.blit(bgimg, (0, 0))
            self.rr(self.c["bg"], pygame.Rect(0, 0, self.W, self.H), 0, alpha=200)
        # bannière (plus basse sur les onglets à liste, pour voir plus de lignes)
        bh = int(430 * s) if tab in ("Aperçu", "Captures") else int(250 * s)
        img = self.art(g, self.W, bh, wide=True)
        if img:
            self.screen.blit(img, (0, 0))
        fkey = ("fade", self.W, bh)
        fade = self.img_cache.get(fkey)
        if fade is None:
            fade = pygame.Surface((self.W, bh), pygame.SRCALPHA)
            for y in range(0, bh, 3):
                a = int(255 * max(0.0, (y / bh - 0.35) / 0.65))
                pygame.draw.rect(fade, (*self.c["bg"], min(255, a)), (0, y, self.W, 3))
            self.img_cache[fkey] = fade
        self.screen.blit(fade, (0, 0))
        m = int(60 * s)
        tr = self.text(self.f_hero, self.fit(self.f_hero, g.title, self.W - 2 * m - int(200 * s)), self.c["text"],
                       True, bottomleft=(m, bh - int(20 * s)))
        self.badge(g, tr.right + int(18 * s), tr.centery + int(6 * s))
        # barre d'action : Jouer + statistiques
        ay = bh + int(18 * s)
        play = pygame.Rect(m, ay, int(280 * s), int(78 * s))
        self.rr(self.c["accent"], play, 12)
        if self.gfocus == "play" and self.game_active():
            self.rr(self.c["text"], play.inflate(int(8 * s), int(8 * s)), 15, width=max(2, int(3 * s)))
        self.text(self.f_h2, "▶  Jouer", self.label_color(self.c["accent"]), center=play.center)
        st = self.stats.get(game_key(g))
        chips = [("TEMPS DE JEU", fmt_playtime(st["total"]) if st["total"] else "—"),
                 ("DERNIÈRE SESSION", fmt_ago(st["last"]) if st["last"] else "—"),
                 ("CAPTURES", str(len(self.game_caps))),
                 ("TAILLE", fmt_size(size_total(g)) if g.sizes else "…")]
        x = play.right + int(48 * s)
        for label, value in chips:
            self.section(label, x, ay + int(6 * s))
            r = self.text(self.f_h2, value, self.c["text"], topleft=(x, ay + int(32 * s)))
            x = max(r.right, x + self.f_tiny.size(label)[0]) + int(56 * s)
        # onglets
        ty = ay + int(108 * s)
        x = m
        for i, name in enumerate(tabs):
            sel = i == self.gtab
            img2 = self.f_rowb.render(name, True, self.c["text"] if sel else self.c["dim"])
            self.screen.blit(img2, (x, ty))
            if sel:
                ul = self.ease_rect("gtab.ul", pygame.Rect(x, ty + img2.get_height() + int(6 * s),
                                                           img2.get_width(), int(4 * s)), 24)
            x += img2.get_width() + int(44 * s)
        pygame.draw.rect(self.screen, self.c["accent"], ul)
        if len(tabs) > 1:
            self.text(self.f_tiny, "L1 / R1", self.c["dim"], topleft=(x, ty + int(8 * s)))
        area = pygame.Rect(m, ty + int(64 * s), self.W - 2 * m, self.H - (ty + int(64 * s)) - int(84 * s))
        focused = self.gfocus == "rows" and self.game_active()
        if tab == "Aperçu":
            self.draw_overview(area)
        elif tab == "Captures":
            if not self.game_caps:
                self.text(self.f_row, "Aucune capture pour ce jeu. En jeu : bouton Create.", self.c["dim"],
                          topleft=(area.left, area.top + int(10 * s)))
            else:
                self.gsel = min(self.gsel, len(self.game_caps) - 1)
                self.draw_capture_grid(self.game_caps, area, self.gsel, focused, int(330 * s), int(22 * s),
                                       "gscroll")
        else:
            self.draw_game_list(area, focused)
        if self.game_active():
            if self.gfocus == "play":
                self.hints([("A", "Jouer"), ("L1R1", "Onglets"), ("B", "Retour")])
            elif tab == "Captures":
                self.hints([("A", "Voir"), ("X", "Supprimer"), ("Y", "Jouer"), ("B", "Retour")])
            elif tab == "Émulateur":
                self.hints([("+", "Changer"), ("Y", "Jouer"), ("B", "Retour")])
            else:
                self.hints([("A", "Activer"), ("Y", "Jouer"), ("B", "Retour")])

    def draw_overview(self, area):
        s = self.s
        g = self.game
        st = self.stats.get(game_key(g))
        cards = []
        info = save_info(g)
        if info:
            body = [info["quest"] or "(le jeu n'a pas donné d'intitulé)"]
            if info["extra"]:
                body.append(info["extra"])
            cards.append(("Dernière sauvegarde", fmt_ago(info["date"]), body))
        avg = st["total"] / st["sessions"] if st["sessions"] else 0
        cards.append(("Temps de jeu", fmt_playtime(st["total"]) if st["total"] else "—",
                      [f"{st['sessions']} session(s)" + (f", {fmt_playtime(avg)} en moyenne" if avg else ""),
                       f"Dernière : {fmt_ago(st['last'])}" if st["last"] else "Compté depuis ce menu"]))
        if g.sizes:
            parts = [f"Jeu : {fmt_size(g.sizes['jeu'])}"]
            if g.sizes.get("sauvegardes"):
                parts.append(f"Sauvegardes : {fmt_size(g.sizes['sauvegardes'])}")
            if g.sizes.get("captures"):
                parts.append(f"Captures : {fmt_size(g.sizes['captures'])}")
            cards.append(("Espace disque", fmt_size(size_total(g)), [" · ".join(parts[:2])] + parts[2:]))
        if g.kind == "steam":
            cards.append(("Steam", f"AppID {g.appid}", ["Lancé via Big Picture"]))
        else:
            active = [p.name for p in self.patches if p.on]
            cards.append(("Kyty", g.title_id or "?",
                          [f"{len(active)} patch(s) actif(s)", g.path.replace(HOME, "~")]))
        n = len(cards)
        gap = int(24 * s)
        cw = (area.width - gap * (n - 1)) // n
        for k, (title, big, lines) in enumerate(cards):
            r = pygame.Rect(area.left + k * (cw + gap), area.top, cw, min(area.height, int(250 * s)))
            self.rr(self.c["panel"], r, 14, alpha=225)
            x, y = r.left + int(26 * s), r.top + int(22 * s)
            self.section(title, x, y)
            self.text(self.f_h2, self.fit(self.f_h2, big, cw - int(52 * s)), self.c["text"], topleft=(x, y + int(30 * s)))
            y += int(84 * s)
            for line in lines[:3]:
                for wl in self.wrap(self.f_small, line, cw - int(52 * s))[:2]:
                    self.text(self.f_small, wl, self.c["dim"], topleft=(x, y))
                    y += int(30 * s)

    def draw_game_list(self, area, focused):
        s = self.s
        g = self.game
        rows = self.game_rows()
        if not rows:
            self.text(self.f_row, "Identifiant du jeu inconnu : réglages indisponibles." if not g.title_id
                      else "Aucun patch pour ce jeu (fichier .xml absent).", self.c["dim"],
                      topleft=(area.left, area.top + int(10 * s)))
            return
        rh = int(84 * s)
        visible = max(1, area.height // rh)
        if self.gsel < self.gscroll:
            self.gscroll = self.gsel
        elif self.gsel >= self.gscroll + visible:
            self.gscroll = self.gsel - visible + 1
        key = f"glist{self.gtab}"
        off = round(self.ease(key + ".scroll", self.gscroll * rh))

        def cell(i):
            return pygame.Rect(area.left, area.top + i * rh, area.width, rh - int(8 * s))
        clip = pygame.Rect(area.left - int(4 * s), area.top, area.width + int(8 * s), visible * rh)
        self.screen.set_clip(clip)
        shown = [i for i in range(len(rows)) if clip.top - rh < cell(i).top - off < clip.bottom]
        for idx in shown:
            self.rr(self.c["row"], cell(idx).move(0, -off), 10, alpha=200)
        if focused:
            hr = self.ease_rect(key + ".hl", cell(self.gsel)).move(0, -off)
            self.rr(self.c["focus"], hr, 10)
            pygame.draw.rect(self.screen, self.c["accent"],
                             (hr.left, hr.top + int(10 * s), int(5 * s), hr.height - int(20 * s)),
                             border_radius=int(3 * s))
        for idx in shown:
            kind, data = rows[idx]
            r = cell(idx).move(0, -off)
            foc = focused and idx == self.gsel
            lx = r.left + int(28 * s)
            if kind == "setting":
                val = get_setting(g.title_id, data)
                self.text(self.f_row, data["label"], self.c["text"], topleft=(lx, r.top + int(8 * s)))
                self.text(self.f_small, data["help"], self.c["dim"], topleft=(lx, r.top + int(42 * s)))
                vr = self.text(self.f_rowb, self.setting_label(data, val), self.c["accent"] if val else self.c["dim"],
                               midright=(r.right - int(70 * s), r.centery))
                if foc:
                    self.text(self.f_row, "‹", self.c["text"], midright=(vr.left - int(14 * s), r.centery))
                    self.text(self.f_row, "›", self.c["text"], midleft=(vr.right + int(14 * s), r.centery))
            else:
                p = self.patches[data]
                self.text(self.f_row, self.fit(self.f_row, p.name, r.width - int(200 * s)), self.c["text"],
                          topleft=(lx, r.top + int(8 * s)))
                sub = p.author or p.note
                if sub:
                    self.text(self.f_small, self.fit(self.f_small, sub, r.width - int(200 * s)), self.c["dim"],
                              topleft=(lx, r.top + int(42 * s)))
                self.toggle(p.on, r.right - int(24 * s), r.centery)
        self.screen.set_clip(None)
        if len(rows) > visible:
            track = pygame.Rect(area.right + int(14 * s), area.top, int(4 * s), visible * rh)
            pygame.draw.rect(self.screen, self.c["row"], track)
            th = max(int(30 * s), track.height * visible // len(rows))
            top = track.top + (track.height - th) * off // max(1, (len(rows) - visible) * rh)
            pygame.draw.rect(self.screen, self.c["accent"], (track.left, top, track.width, th))

    # -- stockage (façon Steam Deck : disque, puis jeux du plus gros au plus petit)
    def draw_storage(self):
        s = self.s
        area = self.content_rect(full=True)
        self.text(self.f_h1, "Stockage", self.c["text"], topleft=(area.left, int(48 * s)))
        games = self.storage_games()
        self.sto_i = min(self.sto_i, max(0, len(games) - 1))
        # barre du disque : jeux / autres / libre
        bar = pygame.Rect(area.left, int(130 * s), area.width, int(26 * s))
        self.rr(self.c["row"], bar, 13)
        du = getattr(self, "du", None)
        known = sum(size_total(g) for g in games)
        if du and du.total:
            used_w = int(bar.width * du.used / du.total)
            games_w = min(used_w, int(bar.width * known / du.total))
            self.rr(self.c["off"], pygame.Rect(bar.left, bar.top, max(used_w, 1), bar.height), 13)
            if games_w > 4:
                self.rr(self.c["accent"], pygame.Rect(bar.left, bar.top, games_w, bar.height), 13)
            legend = (f"Jeux {fmt_size(known)}   ·   Autres {fmt_size(max(0, du.used - known))}   ·   "
                      f"Libre {fmt_size(du.free)} sur {fmt_size(du.total)}")
            self.text(self.f_small, legend, self.c["dim"], topleft=(bar.left, bar.bottom + int(12 * s)))
        top = bar.bottom + int(70 * s)
        lst = pygame.Rect(area.left, top, area.width - int(20 * s), self.H - top - int(90 * s))
        rh = int(96 * s)
        visible = max(1, lst.height // rh)
        sc = self.rows_scroll.get("sto", 0)
        if self.sto_i < sc:
            sc = self.sto_i
        elif self.sto_i >= sc + visible:
            sc = self.sto_i - visible + 1
        self.rows_scroll["sto"] = sc
        off = round(self.ease("sto.scroll", sc * rh))
        biggest = max([size_total(g) for g in games] + [1])

        def cell(i):
            return pygame.Rect(lst.left, lst.top + i * rh, lst.width, rh - int(10 * s))
        clip = pygame.Rect(lst.left - int(4 * s), lst.top, lst.width + int(8 * s), visible * rh)
        self.screen.set_clip(clip)
        for i in range(len(games)):
            r = cell(i).move(0, -off)
            if clip.top - rh < r.top < clip.bottom:
                self.rr(self.c["row"], r, 10, alpha=200)
        if games and not (self.viewer_open or self.qam_open or self.confirm):
            hr = self.ease_rect("sto.hl", cell(self.sto_i)).move(0, -off)
            self.rr(self.c["focus"], hr, 10)
            pygame.draw.rect(self.screen, self.c["accent"],
                             (hr.left, hr.top + int(12 * s), int(5 * s), hr.height - int(24 * s)),
                             border_radius=int(3 * s))
        for i, g in enumerate(games):
            r = cell(i).move(0, -off)
            if not (clip.top - rh < r.top < clip.bottom):
                continue
            ic = int(64 * s)
            img = self.art(g, ic, ic, int(8 * s))
            icr = pygame.Rect(r.left + int(18 * s), r.centery - ic // 2, ic, ic)
            if img:
                self.screen.blit(img, icr)
            else:
                self.rr(self.c["off"], icr, 8)
            lx = icr.right + int(22 * s)
            self.text(self.f_row, self.fit(self.f_row, g.title, int(r.width * 0.42)), self.c["text"],
                      topleft=(lx, r.top + int(12 * s)))
            if g.sizes:
                parts = [f"jeu {fmt_size(g.sizes['jeu'])}"]
                if g.sizes.get("sauvegardes"):
                    parts.append(f"sauvegardes {fmt_size(g.sizes['sauvegardes'])}")
                if g.sizes.get("captures"):
                    parts.append(f"captures {fmt_size(g.sizes['captures'])}")
                sub = ("PS5" if g.kind == "ps5" else "Steam") + "  ·  " + "  ·  ".join(parts)
                tot = size_total(g)
                bw = int(r.width * 0.28)
                track = pygame.Rect(r.right - int(200 * s) - bw, r.centery - int(5 * s), bw, int(10 * s))
                self.rr(self.c["off"], track, 5)
                self.rr(self.c["accent"], pygame.Rect(track.left, track.top, max(track.height,
                        int(bw * tot / biggest)), track.height), 5)
                self.text(self.f_rowb, fmt_size(tot), self.c["text"], midright=(r.right - int(28 * s), r.centery))
            else:
                sub = "Calcul de la taille…"
            self.text(self.f_small, sub, self.c["dim"], topleft=(lx, r.top + int(50 * s)))
        self.screen.set_clip(None)
        if not games:
            self.text(self.f_row, "Aucun jeu", self.c["dim"], topleft=(lst.left, lst.top))
        if not (self.viewer_open or self.qam_open or self.confirm):
            self.hints([("A", "Détails"), ("Y", "Jouer"), ("B", "Retour")])

    # -- visionneuse
    def draw_viewer(self):
        s = self.s
        self.screen.fill((0, 0, 0))
        if not self.viewer_list:
            return
        path = self.viewer_list[self.viewer_i]
        key = ("view", path)
        img = self.img_cache.get(key)
        if img is None:
            raw = self._load(path)
            if raw:
                iw, ih = raw.get_size()
                sc = min(self.W / iw, self.H / ih)
                img = pygame.transform.smoothscale(raw, (int(iw * sc), int(ih * sc)))
                self.img_cache[key] = img
        if img:
            self.screen.blit(img, img.get_rect(center=(self.W // 2, self.H // 2)))
        top = pygame.Rect(0, 0, self.W, int(80 * s))
        self.rr((0, 0, 0), top, 0, alpha=150)
        name = os.path.basename(os.path.dirname(path))
        date = os.path.splitext(os.path.basename(path))[0]
        self.text(self.f_rowb, f"{name}  ·  {date}", (255, 255, 255), midleft=(int(40 * s), top.centery))
        self.text(self.f_row, f"{self.viewer_i + 1} / {len(self.viewer_list)}", (200, 200, 200),
                  midright=(self.W - int(40 * s), top.centery))
        if not (self.qam_open or self.confirm):
            self.hints([("+", "Précédente / suivante"), ("X", "Supprimer"), ("B", "Retour")])

    # -- confirmation
    def draw_confirm(self):
        s = self.s
        self.rr((0, 0, 0), pygame.Rect(0, 0, self.W, self.H), 0, alpha=170)
        lines = []
        if self.confirm == "update":
            u = self.upd
            lines = [f"{n}   {short_ver(a)}  →  {short_ver(b)}" for n, a, b in u.get("mastag", [])[:5]]
            if len(u.get("mastag", [])) > 5:
                lines.append(f"… et {len(u['mastag']) - 5} autre(s) paquet(s) de MastaG")
            if u.get("others"):
                lines.append(f"+ {u['others']} autre(s) paquet(s) du système (mise à jour complète)")
            lines.append("Instantané Snapper d'abord. Ne pas éteindre pendant l'installation.")
        box = pygame.Rect(0, 0, int(980 * s) if lines else int(680 * s), int(270 * s) + len(lines) * int(36 * s))
        box.center = (self.W // 2, self.H // 2)
        self.rr(self.c["panel"], box, 16)
        self.text(self.f_h2, CONFIRM_LABELS.get(self.confirm, self.confirm) + " ?", self.c["text"],
                  center=(box.centerx, box.top + int(80 * s)))
        y = box.top + int(130 * s)
        for i, line in enumerate(lines):
            col = self.c["dim"] if i == len(lines) - 1 else self.c["text"]
            self.text(self.f_small, self.fit(self.f_small, line, box.width - int(80 * s)), col,
                      midtop=(box.centerx, y))
            y += int(36 * s)
        x = box.centerx - int(150 * s)
        x = self.glyph(("A", "Oui"), x, box.bottom - int(70 * s))
        self.glyph(("B", "Non"), x + int(40 * s), box.bottom - int(70 * s))

    def draw_running(self):
        s = self.s
        g = self.current
        bgimg = self.art(g, self.W, self.H, blur=True, wide=True) if g else None
        if bgimg:
            self.screen.blit(bgimg, (0, 0))
            self.rr(self.c["bg"], pygame.Rect(0, 0, self.W, self.H), 0, alpha=150)
        panel = pygame.Rect(0, 0, int(1000 * s), int(380 * s))
        panel.center = (self.W // 2, self.H // 2)
        self.rr(self.c["panel"], panel, 22, alpha=235)
        ic = self.art(g, int(220 * s), int(220 * s), int(16 * s)) if g else None
        icr = pygame.Rect(panel.left + int(60 * s), panel.centery - int(110 * s), int(220 * s), int(220 * s))
        if ic:
            self.screen.blit(ic, icr)
        else:
            self.rr(self.c["row"], icr, 16)
        tx = icr.right + int(48 * s)
        title = "Steam Big Picture" if g and g.kind == "steamui" else (g.title if g else "")
        self.text(self.f_h1, self.fit(self.f_h1, title, panel.right - tx - int(40 * s)), self.c["text"],
                  topleft=(tx, panel.top + int(80 * s)))
        msg = {"prelaunch": "Fermeture de Steam…", "starting": "Lancement…", "running": "En jeu",
               "quitting": "Fermeture…"}[self.state]
        if self.state == "running" and g:
            if g.kind == "steamui":
                tracked = [x.title for x in self.games if x.kind == "steam" and x.appid in self.steam_tracked]
                msg = f"En jeu : {tracked[0]}" if tracked else "Steam ouvert"
            else:
                msg = f"En jeu  ·  {fmt_clock(self.stats.session_time(game_key(g)))}"
        self.text(self.f_h2, msg, self.c["accent"], topleft=(tx, panel.top + int(150 * s)))
        if self.state == "running":
            y = panel.top + int(220 * s)
            if g and g.kind == "ps5":
                lines = ["Maintenir PS + Create 2 s : quitter le jeu", "Create : capture d'écran"]
            elif g and g.kind == "steamui":
                lines = ["Quitte Steam pour revenir (ou PS + Select 2 s)"]
            else:
                lines = ["Maintenir PS + Select 2 s : quitter le jeu"]
            for line in lines:
                self.text(self.f_small, line, self.c["dim"], topleft=(tx, y))
                y += int(36 * s)

    # ------------------------------------------------------------ boucle
    def run(self):
        os.makedirs(RUNTIME, exist_ok=True)
        with open(os.path.join(RUNTIME, "pid"), "w") as f:
            f.write(str(os.getpid()))
        try:
            os.remove(REQUEST)
        except OSError:
            pass
        if self.home() == "steam":
            self.open_steam()
        clock = pygame.time.Clock()
        for i in range(sdlctl.get_count()):
            if sdlctl.is_controller(i):
                self.add_controller(i)
        last_tick = 0
        last = time.time()
        while True:
            for ev in pygame.event.get():
                if not self.handle(ev):
                    return 0
            if self.state == "menu" and not self.blanked:
                self.repeat_dirs()
                self.load_thumbs()
            now = time.time()
            if now - last_tick > 0.5:
                last_tick = now
                self.tick()
            self.dt, last = min(0.1, max(0.001, now - last)), now
            self.draw()
            if self.blanked or self.state != "menu":
                clock.tick(4)
            else:
                clock.tick(60 if self.animating else 30)


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    if len(sys.argv) == 3 and sys.argv[1] == "--save-info":
        # diagnostic : textes trouvés dans les sauvegardes d'un jeu PS5
        base = os.path.join(SAVE_ROOT, sys.argv[2])
        for d, _, files in os.walk(base):
            if "param.bin" in files:
                p = os.path.join(d, "param.bin")
                print(p, time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p))))
                for line in save_strings(p):
                    print("   ", line)
        return 0
    return Menu().run()


if __name__ == "__main__":
    sys.exit(main())
