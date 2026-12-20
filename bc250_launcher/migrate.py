"""Migration depuis kyty-menu (ancien nom) : copie des réglages, du temps de jeu et du cache.

Faite une fois, au démarrage du launcher (ou avec `bc250-launcher --migrate`) :
- on **copie** (jamais de déplacement) : les anciens dossiers restent intacts, un retour en arrière reste possible ;
- un fichier déjà présent au nouvel emplacement n'est jamais écrasé ;
- journal dans ~/.cache/bc250-launcher/migration.log ;
- marqueur ~/.local/share/bc250-launcher/.migration-kyty-menu une fois tout copié sans erreur
  (en cas d'erreur, on réessaie au démarrage suivant, sans recopier ce qui est déjà là).
"""
import json
import os
import shutil
import time

from .paths import APP_DATA, CACHE, CACHE_HOME, CONF, DATA, MENU_CONF

OLD = "kyty-menu"
MARKER = os.path.join(APP_DATA, ".migration-kyty-menu")
LOG = os.path.join(CACHE, "migration.log")
# fichiers temporaires ou propres à une session, inutiles à copier
SKIP_SUFFIXES = (".tmp", ".lock")


def sources():
    """(ancien, nouveau) : dossiers puis fichiers isolés."""
    return [
        (os.path.join(CONF, OLD), MENU_CONF),                       # config.json, themes/
        (os.path.join(DATA, OLD), APP_DATA),                        # stats.json
        (os.path.join(CACHE_HOME, OLD), CACHE),                     # images des jeux, tailles, update.log
        (os.path.join(CACHE_HOME, "kyty-convert.log"), os.path.join(CACHE, "convert.log")),
    ]


def _copy(src, dst, report):
    if os.path.exists(dst) or os.path.islink(dst):
        report["kept"] += 1
        return
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst, follow_symlinks=False)
        report["copied"] += 1
    except OSError as e:
        report["errors"].append(f"{src} : {e}")


def run(force=False):
    """Migre si besoin. Renvoie un résumé : copied, kept (déjà présents), errors, done (déjà migré avant)."""
    report = {"copied": 0, "kept": 0, "errors": [], "done": False}
    if os.path.exists(MARKER) and not force:
        report["done"] = True
        return report
    found = False
    for old, new in sources():
        if os.path.isfile(old):
            found = True
            _copy(old, new, report)
        elif os.path.isdir(old):
            found = True
            for d, dirs, files in os.walk(old):
                dirs.sort()
                for f in sorted(files):
                    if f.endswith(SKIP_SUFFIXES):
                        continue
                    src = os.path.join(d, f)
                    _copy(src, os.path.join(new, os.path.relpath(src, old)), report)
    try:
        if found:
            os.makedirs(CACHE, exist_ok=True)
            with open(LOG, "a") as f:
                f.write(f"===== {time.strftime('%Y-%m-%d %H:%M:%S')} migration depuis {OLD}\n"
                        f"copiés : {report['copied']}, déjà présents (gardés) : {report['kept']}, "
                        f"erreurs : {len(report['errors'])}\n")
                for e in report["errors"]:
                    f.write("  " + e + "\n")
        if not report["errors"]:
            os.makedirs(APP_DATA, exist_ok=True)
            with open(MARKER, "w") as f:
                json.dump({"date": time.strftime("%Y-%m-%d %H:%M:%S"), "from": OLD,
                           "copied": report["copied"], "kept": report["kept"]}, f)
                f.write("\n")
    except OSError as e:
        report["errors"].append(f"journal / marqueur : {e}")
    return report
