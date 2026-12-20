"""Source Heroic : jeux Epic (legendary), GOG (gogdl), Amazon (nile) et ajoutés à la main, installés via Heroic.

Fichiers lus (vérifiés dans le code d'Heroic, décembre 2026), dans ~/.config/heroic ou, en Flatpak,
~/.var/app/com.heroicgameslauncher.hgl/config/heroic :
- jeux installés : legendaryConfig/legendary/installed.json ({appName: {install_path, title, …}}),
  gog_store/installed.json ({"installed": [{appName, install_path, …}]}),
  nile_config/nile/installed.json ([{id, path, …}]), sideload_apps/library.json ({"games": [{app_name, …}]})
- titres et images : store_cache/{legendary,gog,nile}_library.json (clé "library" ou "games") ;
  images déjà téléchargées par Heroic : images-cache/<sha256 de l'adresse>.
Lancement : heroic --no-gui "heroic://launch?appName=<id>&runner=<legendary|gog|nile|sideload>".
Heroic gère les comptes, les téléchargements, Wine/Proton et la synchro des sauvegardes ; le launcher ne fait que
lancer et suivre le jeu (processus dont le dossier courant ou la ligne de commande est dans le dossier du jeu).
"""
import hashlib
import json
import os
import shutil
import signal

from ..paths import CONF, HOME, STEAM_START_TIMEOUT_S
from ..model import Game
from ..launch.runner import descendants
from .base import Source

FLATPAK_ID = "com.heroicgameslauncher.hgl"
CONFIG_DIRS = [os.path.join(CONF, "heroic"), os.path.join(HOME, ".var/app", FLATPAK_ID, "config/heroic")]
STORES = {   # runner -> (nom affiché, badge)
    "legendary": ("Epic Games", "EPIC"), "gog": ("GOG", "GOG"), "nile": ("Amazon", "AMAZON"),
    "sideload": ("Heroic", "PC"),
}


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def config_dir():
    return next((d for d in CONFIG_DIRS if os.path.isdir(d)), None)


def heroic_cmd():
    """Commande de Heroic : binaire natif, sinon Flatpak."""
    if shutil.which("heroic"):
        return ["heroic"]
    if shutil.which("flatpak") and os.path.isdir(os.path.join(HOME, ".var/app", FLATPAK_ID)):
        return ["flatpak", "run", FLATPAK_ID]
    return None


def _library(root, name):
    data = read_json(os.path.join(root, "store_cache", f"{name}_library.json")) or {}
    games = data.get("library") or data.get("games") or []
    return {g.get("app_name"): g for g in games if isinstance(g, dict) and g.get("app_name")}


def installed(root):
    """[(runner, appName, dossier, titre de secours, octets)] des jeux installés."""
    out = []
    leg = read_json(os.path.join(root, "legendaryConfig/legendary/installed.json")) or {}
    for app, info in (leg.items() if isinstance(leg, dict) else []):
        if isinstance(info, dict) and info.get("install_path") and not info.get("is_dlc"):
            out.append(("legendary", app, info["install_path"], info.get("title", app), info.get("install_size", 0)))
    gog = read_json(os.path.join(root, "gog_store/installed.json")) or {}
    for info in (gog.get("installed") or []) if isinstance(gog, dict) else []:
        if isinstance(info, dict) and info.get("appName") and info.get("install_path") and not info.get("is_dlc"):
            out.append(("gog", info["appName"], info["install_path"], info["appName"], 0))
    nile = read_json(os.path.join(root, "nile_config/nile/installed.json")) or []
    for info in nile if isinstance(nile, list) else []:
        if isinstance(info, dict) and info.get("id") and info.get("path"):
            out.append(("nile", info["id"], info["path"], info["id"], info.get("size", 0)))
    side = read_json(os.path.join(root, "sideload_apps/library.json")) or {}
    for g in (side.get("games") or []) if isinstance(side, dict) else []:
        if isinstance(g, dict) and g.get("app_name") and g.get("is_installed", True):
            inst = g.get("install") or {}
            path = g.get("folder_name") or os.path.dirname(inst.get("executable") or "")
            if path:
                out.append(("sideload", g["app_name"], path, g.get("title", g["app_name"]), 0))
    return out


def cached_image(root, url):
    """Image locale : fichier local, ou copie déjà téléchargée par Heroic (pas de réseau ici)."""
    if not url:
        return None
    if url.startswith("file://"):
        url = url[7:]
    if url.startswith("/"):
        return url if os.path.exists(url) else None
    p = os.path.join(root, "images-cache", hashlib.sha256(url.encode()).hexdigest())
    return p if os.path.exists(p) else None


def find_heroic_games():
    root = config_dir()
    if not root:
        return []
    libs = {r: _library(root, r) for r in ("legendary", "gog", "nile")}
    libs["sideload"] = {g.get("app_name"): g for g in
                        ((read_json(os.path.join(root, "sideload_apps/library.json")) or {}).get("games") or [])
                        if isinstance(g, dict)}
    games, seen = [], set()
    for runner, app, path, title, size in installed(root):
        if (runner, app) in seen:
            continue
        seen.add((runner, app))
        meta = libs.get(runner, {}).get(app) or {}
        g = Game(path, source="heroic")
        g.kind, g.appid, g.store = "heroic", app, runner
        g.title = meta.get("title") or title or app
        g.icon_path = cached_image(root, meta.get("art_square")) or cached_image(root, meta.get("art_cover"))
        g.hero_path = cached_image(root, meta.get("art_background")) or cached_image(root, meta.get("art_cover"))
        try:
            g.disk_hint = int(size or 0)
        except (TypeError, ValueError):
            g.disk_hint = 0
        games.append(g)
    games.sort(key=lambda g: g.title.lower())
    return games


def _in_dir(p, root):
    return p == root or p.startswith(root.rstrip("/") + "/")


def game_pids(game):
    """Processus du jeu : dossier courant dans le dossier du jeu, ou chemin du jeu dans la ligne de commande
    (y compris sous Wine : Z:\\home\\…). Heroic lui-même n'est pas compté."""
    root = os.path.realpath(game.path)
    win = ("Z:" + root.replace("/", "\\")).lower()
    me = os.getpid()
    pids = []
    for d in os.listdir("/proc"):
        if not d.isdigit() or int(d) == me:
            continue
        try:
            with open(f"/proc/{d}/cmdline", "rb") as f:
                cmd = f.read().replace(b"\x00", b" ").decode("utf-8", "replace")
            if "heroic" in cmd.split(" ")[0].lower():
                continue
            hit = root in cmd or win in cmd.lower()
            if not hit:
                try:
                    hit = _in_dir(os.readlink(f"/proc/{d}/cwd"), root)
                except OSError:
                    hit = False
            if hit:
                pids.append(int(d))
        except OSError:
            continue
    return pids


class HeroicSource(Source):
    """Jeux Epic / GOG / Amazon installés avec Heroic Games Launcher, lancés par Heroic."""
    id, name, platform = "heroic", "Heroic", "PC"
    filter_label = "Epic / GOG"
    start_timeout = STEAM_START_TIMEOUT_S     # Heroic peut d'abord synchroniser les sauvegardes ou préparer Wine
    gamescope_ok = False          # Heroic lance le jeu lui-même (et a son propre réglage gamescope par jeu)

    def available(self):
        return config_dir() is not None and heroic_cmd() is not None

    def scan(self, conf):
        return find_heroic_games()

    def launch_cmd(self, game, conf=None):
        return heroic_cmd() + ["--no-gui", f"heroic://launch?appName={game.appid}&runner={game.store}"]

    def is_running(self, game):
        return bool(game_pids(game))

    def stop(self, game, force=False):
        pids = game_pids(game)
        for pid in pids:
            for c in ([pid] + descendants(pid)):
                try:
                    os.kill(c, signal.SIGKILL if force else signal.SIGTERM)
                except OSError:
                    pass

    def badge(self, game):
        return STORES.get(getattr(game, "store", ""), ("", "PC"))[1]

    def label(self, game):
        return STORES.get(getattr(game, "store", ""), ("Heroic", ""))[0]

