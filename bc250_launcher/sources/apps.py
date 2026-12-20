"""Source « applis » : applications de bureau (fichiers .desktop) choisies pour la bibliothèque.

- catalogue : fichiers .desktop des dossiers XDG (~/.local/share/applications, exports Flatpak, XDG_DATA_DIRS),
  sans les entrées cachées (NoDisplay, Hidden), les applis de terminal, Steam (déjà une source) et ce launcher ;
- applis affichées : conf["apps"] (identifiants .desktop, choisis dans Réglages > Applis) ; tant que rien n'est
  choisi, celles des défauts qui sont installées (Firefox, VacuumTube, Kodi, OBS, BC-250 Control Center) ;
- lancement : ligne Exec du .desktop (codes %f, %u… retirés), dans une nouvelle session de processus ;
- suivi : l'appli tourne tant qu'un processus de cette session vit ; arrêt : SIGTERM (ou SIGKILL) à la session.
Plein écran : règles de fenêtre de labwc (labwc/rc.xml).
"""
import os
import shlex
import signal

from ..paths import DATA, HOME
from ..model import Game
from ..i18n import N, lang, t
from .base import Source

FLATPAK_EXPORTS = [os.path.join(DATA, "flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
# défauts (début d'identifiant .desktop, en minuscules) : proposés tant que rien n'est choisi
DEFAULT_APPS = ("firefox", "vacuumtube", "rocks.shy.vacuumtube", "kodi", "tv.kodi.kodi", "com.obsproject.studio",
                "obs", "bc250-control-center", "io.github.movacx.bc250-control-center")
HIDDEN_APPS = ("steam.desktop", "bc250-launcher", "kyty-menu")      # déjà des sources ou ce launcher
ICON_SIZES = ("512x512", "256x256", "192x192", "128x128", "96x96", "64x64", "48x48", "scalable")
APP_START_TIMEOUT_S = 30


def data_dirs():
    """Dossiers « share » dans l'ordre de priorité XDG (l'utilisateur d'abord)."""
    sys_dirs = [d for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if d]
    out = []
    for d in [DATA] + FLATPAK_EXPORTS + sys_dirs:
        if d not in out:
            out.append(d)
    return out


def parse_desktop(path):
    """Clés du groupe [Desktop Entry] (les noms localisés gardent leur suffixe : Name[fr])."""
    out, group = {}, None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("["):
                    group = line.strip("[]")
                    continue
                if group == "Desktop Entry" and "=" in line:
                    k, v = line.split("=", 1)
                    out.setdefault(k.strip(), v.strip())
    except OSError:
        return {}
    return out


def local_name(entry):
    lg = lang()
    return entry.get(f"Name[{lg}]") or entry.get(f"Name[{lg}_FR]" if lg == "fr" else f"Name[{lg}_US]") or \
        entry.get("Name", "")


def _which(cmd):
    if os.path.isabs(cmd):
        return os.access(cmd, os.X_OK)
    return any(os.access(os.path.join(p, cmd), os.X_OK) for p in os.environ.get("PATH", "").split(os.pathsep) if p)


def catalog():
    """{identifiant: (chemin, entrée)} des applis visibles ; un .desktop de l'utilisateur masque celui du système."""
    apps, seen = {}, set()
    for d in data_dirs():
        root = os.path.join(d, "applications")
        if not os.path.isdir(root):
            continue
        for dirpath, _, files in os.walk(root):
            for f in sorted(files):
                if not f.endswith(".desktop"):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, "-")
                if rel in seen:
                    continue
                seen.add(rel)
                p = os.path.join(dirpath, f)
                e = parse_desktop(p)
                if (e.get("Type", "Application") != "Application" or not e.get("Exec")
                        or e.get("NoDisplay", "").lower() == "true" or e.get("Hidden", "").lower() == "true"
                        or e.get("Terminal", "").lower() == "true" or rel.lower().startswith(HIDDEN_APPS)):
                    continue
                if e.get("TryExec") and not _which(e["TryExec"]):
                    continue
                apps[rel] = (p, e)
    return apps


def default_ids(cat):
    return sorted(i for i in cat if i.lower().startswith(DEFAULT_APPS))


def find_icon(name):
    """Fichier d'icône : chemin absolu, sinon thème hicolor (PNG du plus grand au plus petit, puis SVG), pixmaps."""
    if not name:
        return None
    if os.path.isabs(name):
        return name if os.path.isfile(name) else None
    bases = [os.path.join(HOME, ".icons")] + [os.path.join(d, "icons") for d in data_dirs()]
    for ext in (".png", ".svg"):
        for size in ICON_SIZES:
            for b in bases:
                p = os.path.join(b, "hicolor", size, "apps", name + ext)
                if os.path.isfile(p):
                    return p
    for d in data_dirs():
        for ext in (".png", ".svg", ".xpm"):
            p = os.path.join(d, "pixmaps", name + ext)
            if os.path.isfile(p):
                return p
    return None


FIELD_CODES = {"%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%v", "%m"}


def exec_args(entry, path):
    """Ligne Exec -> arguments (spécification Desktop Entry : codes de champ retirés ou remplacés)."""
    try:
        args = shlex.split(entry.get("Exec", ""))
    except ValueError:
        return []
    out = []
    for a in args:
        if a in FIELD_CODES:
            continue
        if a == "%i":
            if entry.get("Icon"):
                out += ["--icon", entry["Icon"]]
            continue
        out.append(_expand(a, {"c": local_name(entry), "k": path}))
    return out


def _expand(arg, values):
    """%% -> %, %c / %k -> valeur, autres codes retirés (lus de gauche à droite : « %%d » reste « %d »)."""
    res, i = [], 0
    while i < len(arg):
        if arg[i] == "%" and i + 1 < len(arg):
            code = arg[i + 1]
            res.append("%" if code == "%" else values.get(code, ""))
            i += 2
        else:
            res.append(arg[i])
            i += 1
    return "".join(res)


def session_pids(sid):
    """Processus vivants (pas zombies) de la session de processus `sid`."""
    pids = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat") as f:
                fields = f.read().rsplit(")", 1)[1].split()
            if fields[0] != "Z" and int(fields[3]) == sid:
                pids.append(int(d))
        except (OSError, ValueError, IndexError):
            continue
    return pids


class AppsSource(Source):
    """Applis de bureau choisies (fichiers .desktop), lancées et suivies par le launcher."""
    id, name, platform = "apps", "Applis", "APP"
    filter_label = N("Applis")
    start_timeout = APP_START_TIMEOUT_S

    def __init__(self):
        self.all = {}           # catalogue du dernier scan (écran de choix des applis)
        self.procs = {}         # uid -> Popen du lancement (session de processus = son pid)

    def chosen_ids(self, conf):
        ids = (conf or {}).get("apps")
        return list(ids) if isinstance(ids, list) else default_ids(self.all)

    def scan(self, conf):
        self.all = catalog()
        games = []
        for i in self.chosen_ids(conf):
            if i not in self.all:
                continue
            games.append(self.make_game(i))
        games.sort(key=lambda g: g.title.lower())
        return games

    def make_game(self, i):
        """Tuile d'une appli du catalogue (identifiant .desktop)."""
        path, e = self.all[i]
        g = Game(path, source="apps")
        g.kind, g.appid, g.title = "app", i, local_name(e) or i
        g.icon_path = find_icon(e.get("Icon"))
        g.art_fit = "contain"
        return g

    def launch_cmd(self, game, conf=None):
        e = parse_desktop(game.path)
        return exec_args(e, game.path) or None

    def missing_hint(self):
        return t("Commande de lancement introuvable dans le fichier .desktop.")

    def started(self, game, proc):
        self.procs[game.uid] = proc

    def _pids(self, game):
        p = self.procs.get(game.uid)
        if p is None:
            return []
        p.poll()                 # récupère le processus de départ s'il a fini (pas de zombie)
        return session_pids(p.pid)

    def is_running(self, game):
        return bool(self._pids(game))

    def gave_up(self, game, elapsed):
        p = self.procs.get(game.uid)
        return elapsed > 3 and (p is None or p.poll() is not None) and not self._pids(game)

    def stop(self, game, force=False):
        for pid in self._pids(game):
            try:
                os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
            except OSError:
                pass

    def badge(self, game):
        return t("APPLI")

    def label(self, game):
        return t("Appli")

    def fail_hint(self, game):
        return t(" L'appli s'est peut-être ouverte dans une autre fenêtre déjà lancée.")
