"""Source Steam : bibliothèque, images, processus."""
import glob
import os
import re
import shutil
import subprocess

from ..paths import DATA, HOME
from ..config import read_text
from ..model import Game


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


def steam_running_appids():
    r = subprocess.run(["pgrep", "-af", "SteamLaunch AppId="], capture_output=True, text=True)
    return set(re.findall(r"AppId=(\d+)", r.stdout))
