"""Source Steam : bibliothèque, images, processus."""
import glob
import os
import re
import shutil
import signal
import struct
import subprocess

from ..paths import DATA, HOME, STEAM_START_TIMEOUT_S
from ..config import read_text
from ..model import Game
from ..launch.runner import descendants, run_detached
from .base import Source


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
            g = Game(acf, source="steam")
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
    g = Game("steam", source="steam")
    g.kind, g.title = "steamui", "Steam"
    g.icon_path = next((p for p in STEAM_ICONS if os.path.exists(p)), None)
    return g


def steam_game_pids(appid):
    r = subprocess.run(["pgrep", "-f", f"SteamLaunch AppId={appid}( |$)"],
                       capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]


def steam_running():
    return subprocess.run(["pgrep", "-x", "steam"], stdout=subprocess.DEVNULL).returncode == 0


def steam_running_appids():
    r = subprocess.run(["pgrep", "-af", "SteamLaunch AppId="], capture_output=True, text=True)
    return set(re.findall(r"AppId=(\d+)", r.stdout))


# --------------------------------------------------------------- raccourcis non-Steam (shortcuts.vdf)
T_MAP, T_STR, T_INT, T_END = 0, 1, 2, 8
FIXED = {2: 4, 3: 4, 4: 4, 6: 4, 7: 8, 10: 8}
# raccourcis PS5 (déjà dans la bibliothèque par la source Kyty)
PS5_MARKERS = ("kytyps5-run", "kyty-handoff", "bc250-handoff")


def parse_vdf(b, i=0):
    """VDF binaire -> dict (clés en minuscules) ; valeurs : dict, str ou bytes (entiers bruts)."""
    out = {}
    while i < len(b):
        t = b[i]
        i += 1
        if t == T_END:
            return out, i
        j = b.index(b"\x00", i)
        key, i = b[i:j].decode("utf-8", "replace").lower(), j + 1
        if t == T_MAP:
            val, i = parse_vdf(b, i)
        elif t == T_STR:
            j = b.index(b"\x00", i)
            val, i = b[i:j].decode("utf-8", "replace"), j + 1
        elif t in FIXED:
            val, i = b[i:i + FIXED[t]], i + FIXED[t]
        else:
            raise ValueError(f"type VDF inconnu {t}")
        out[key] = val
    return out, i


def shortcut_files(root):
    return glob.glob(os.path.join(root, "userdata", "*", "config", "shortcuts.vdf"))


def find_shortcuts(root):
    """Raccourcis non-Steam visibles (appid 32 bits non signé), hors raccourcis PS5."""
    games, seen = [], set()
    for path in shortcut_files(root):
        try:
            with open(path, "rb") as f:
                data, _ = parse_vdf(f.read())
        except (OSError, ValueError, IndexError):
            continue
        for sc in (data.get("shortcuts") or {}).values():
            if not isinstance(sc, dict):
                continue
            raw = sc.get("appid")
            name = sc.get("appname") or ""
            exe = f"{sc.get('exe', '')} {sc.get('launchoptions', '')}"
            hidden = sc.get("ishidden")
            if not isinstance(raw, bytes) or len(raw) != 4 or not name or any(m in exe for m in PS5_MARKERS):
                continue
            if isinstance(hidden, bytes) and struct.unpack("<I", hidden[:4].ljust(4, b"\x00"))[0]:
                continue
            appid = str(struct.unpack("<I", raw)[0])
            if appid in seen:
                continue
            seen.add(appid)
            g = Game(path, source="steam")
            g.kind, g.appid, g.title, g.shortcut = "steam", appid, name, True
            g.icon_path, g.hero_path = steam_art(root, appid)
            games.append(g)
    return games


def handoff_in_use():
    """Des raccourcis Steam passent déjà par le relais (installation Kyty minimal) ?"""
    root = steam_root()
    for path in shortcut_files(root) if root else []:
        try:
            with open(path, "rb") as f:
                if b"-handoff" in f.read():
                    return True
        except OSError:
            pass
    return False


def rungameid(game):
    """Identifiant pour steam://rungameid : appid, ou (appid << 32) | 0x02000000 pour un raccourci."""
    return str((int(game.appid) << 32) | 0x02000000) if game.shortcut else game.appid


class SteamSource(Source):
    """Bibliothèque Steam (jeux installés, raccourcis non-Steam en option), lancée dans Big Picture."""
    id, name, platform = "steam", "Steam", "PC"
    filter_label = "Steam"
    start_timeout = STEAM_START_TIMEOUT_S

    def available(self):
        return steam_root() is not None

    def scan(self, conf):
        games = find_steam_games()
        if conf.get("steam_shortcuts"):
            root = steam_root()
            have = {g.appid for g in games}
            games += [g for g in find_shortcuts(root) if g.appid not in have]
        games.sort(key=lambda g: g.title.lower())
        return games

    def badge(self, game):
        return "STEAM"

    def label(self, game):
        return "Steam"

    def launch_cmd(self, game, conf=None):
        cmd = ["steam", "-gamepadui"]
        if game.kind == "steam":
            cmd.append(f"steam://rungameid/{rungameid(game)}")
        return cmd

    def is_running(self, game):
        if game.kind == "steamui":
            return steam_running()
        return bool(steam_game_pids(game.appid))

    def stop(self, game, force=False):
        if game.kind == "steamui":
            if force:
                subprocess.run(["pkill", "-KILL", "-x", "steam"])
            else:
                run_detached(["steam", "-shutdown"])
            return
        for pid in steam_game_pids(game.appid):
            procs = descendants(pid) + [pid] if force else list(reversed(descendants(pid)))
            for c in procs:
                try:
                    os.kill(c, signal.SIGKILL if force else signal.SIGTERM)
                except OSError:
                    pass
