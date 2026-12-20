"""Interface commune des sources de jeux (voir docs/PLAN-bc250-launcher.md §4.2).

Une source sait trouver ses jeux (`scan`, appelé hors de la boucle d'affichage), les lancer et les suivre.
Chaque jeu porte `game.source` (l'identifiant de sa source) et `game.uid = "<source>:<id>"`, la clé unique du
temps de jeu et, plus tard, des réglages par jeu, des jaquettes et de gamescope.
"""
import os

from ..paths import HOME, START_TIMEOUT_S


def expand(p):
    return os.path.expanduser(p) if p.startswith("~") else p


def shorten(p):
    return "~" + p[len(HOME):] if p == HOME or p.startswith(HOME + os.sep) else p


class Source:
    id = ""                     # "kyty", "steam"…
    name = ""                   # nom affiché
    platform = ""               # "PS5", "PC"… (étiquettes)
    filter_label = ""           # nom du filtre de la bibliothèque (par défaut : platform)
    default_dirs = ()           # dossiers de jeux par défaut (configurables : conf["dirs"][id])
    start_timeout = START_TIMEOUT_S
    close_steam_first = False   # Steam doit être fermé avant le lancement (mémoire de la BC-250)
    has_meta = False            # load_meta() à lancer dans un fil après scan()
    gamescope_ok = False        # le jeu peut être lancé dans gamescope (la source lance le jeu elle-même)

    def available(self):
        """Rapide, sans E/S lourde : binaire ou dossier présent."""
        return True

    def dirs(self, conf):
        lst = (conf.get("dirs") or {}).get(self.id)
        if not isinstance(lst, list) or not lst:
            lst = list(self.default_dirs)
        return [expand(str(p)) for p in lst]

    def scan(self, conf):
        """Liste des jeux (appelé hors de la boucle d'affichage)."""
        return []

    def load_meta(self, game):
        """Métadonnées lentes (nom, images) ; lancé dans un fil après `scan`."""

    def launch_cmd(self, game, conf=None):
        """Commande à lancer, ou None si impossible (missing_hint() dit pourquoi)."""
        raise NotImplementedError

    def missing_hint(self):
        return ""

    def started(self, game, proc):
        """Appelé juste après le lancement (proc : subprocess.Popen, dans sa propre session de processus)."""

    def gave_up(self, game, elapsed):
        """Pendant le démarrage : vrai si le lancement a sûrement échoué (inutile d'attendre start_timeout)."""
        return False

    def is_running(self, game):
        return False

    def crash_names(self, game, cmd):
        """Noms des processus du jeu dont un plantage (segfault…) est cherché dans le journal du noyau ; vide si le
        jeu passe par un lanceur (Steam, Heroic, Flatpak) qui ne dit pas quel processus est le jeu."""
        args = list(cmd or [])
        if args and os.path.basename(args[0]) == "env":          # env VAR=valeur … programme
            args = [a for a in args[1:] if "=" not in a and not a.startswith("-")]
        name = os.path.basename(args[0]) if args else ""
        return set() if name in ("steam", "heroic", "flatpak", "xdg-open", "") else {name}

    def stop(self, game, force=False):
        """Demande la fermeture du jeu (force = tuer)."""

    def label(self, game):
        """Nom court de la provenance (liste Stockage) : PS5, Steam, Epic Games…"""
        return self.platform

    def badge(self, game):
        """Étiquette sur les tuiles et la page du jeu (PS5, STEAM, EPIC…)."""
        return self.platform

    def fail_hint(self, game):
        """Complément du message « Le jeu n'a pas démarré. »"""
        return ""
