"""Environnement factice pour tester bc250-launcher sans la BC-250.

Copie tests/fixtures/home dans un HOME temporaire (« @HOME@ » des .json de .config remplacé par ce HOME),
met de faux steam / kytyps5-run / grim / kyty_emulator / heroic
en tête du PATH, utilise le pilote vidéo SDL « dummy » (aucun écran nécessaire) et charge le paquet
bc250_launcher. À importer AVANT pygame : les chemins du menu sont calculés à l'import depuis $HOME.

`km` donne accès à tous les noms du paquet (km.Menu, km.Game, km.fmt_size…). Remplacer un nom
(km.take_capture = …) le remplace dans chaque module qui le définit ou l'importe.

    from harness import load_menu
    km, home = load_menu()
    m = km.Menu(); m.refresh()
"""
import importlib
import os
import pkgutil
import shutil
import subprocess
import sys
import tempfile
import time

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
OUT = os.path.join(TESTS, "out")

# tailles factices des archives de jeu (les fichiers des fixtures sont vides)
FAKE_EMULATORS = ("kodi", "shadps4", "rpcs3", "pcsx2-qt", "duckstation-qt", "PPSSPPSDL", "dolphin-emu", "lichii",
                  "lichii-bc250", "eden")
FAKE_SIZES = {"PPSA28416": 40 * 2**30, "PPSAGTAVI": 152 * 2**30}


class Package:
    """Vue à plat des modules du paquet : lecture dans le premier qui a le nom, écriture dans tous."""

    def __init__(self, modules):
        object.__setattr__(self, "_mods", modules)

    def __getattr__(self, name):
        for m in self._mods:
            if hasattr(m, name):
                return getattr(m, name)
        raise AttributeError(name)

    def __setattr__(self, name, value):
        found = False
        for m in self._mods:
            if hasattr(m, name):
                setattr(m, name, value)
                found = True
        if not found:
            setattr(self._mods[0], name, value)


def import_package():
    sys.path.insert(0, ROOT)
    pkg = importlib.import_module("bc250_launcher")
    mods = [importlib.import_module("bc250_launcher.app")]
    for info in pkgutil.walk_packages(pkg.__path__, "bc250_launcher."):
        if info.name != "bc250_launcher.__main__":
            mods.append(importlib.import_module(info.name))
    return Package(mods)


def load_menu(fake_sizes=True):
    home = tempfile.mkdtemp(prefix="bc250-test-home-")
    shutil.copytree(os.path.join(TESTS, "fixtures", "home"), home, symlinks=True, dirs_exist_ok=True)
    # dates fixes (3 h avant le test) : « il y a 3 h » quel que soit le moment du clone du dépôt
    t = time.time() - 3 * 3600
    for d, _, files in os.walk(home):
        for f in files:
            p = os.path.join(d, f)
            if not os.path.islink(p):
                os.utime(p, (t, t))
    # chemins absolus des fixtures (config Heroic…) : @HOME@ -> HOME temporaire
    for d, _, files in os.walk(os.path.join(home, ".config")):
        for f in files:
            p = os.path.join(d, f)
            if f.endswith(".json") and not os.path.islink(p):
                with open(p, encoding="utf-8") as fh:
                    txt = fh.read()
                if "@HOME@" in txt:
                    with open(p, "w", encoding="utf-8") as fh:
                        fh.write(txt.replace("@HOME@", home))
    bindir = os.path.join(home, ".test-bin")
    shutil.copytree(os.path.join(TESTS, "fixtures", "fakebin"), bindir)
    # faux émulateurs (tests/fixtures/fakebin/fake-emu) ; cemu et ryujinx absents : « émulateur non installé »
    for name in FAKE_EMULATORS:
        shutil.copy(os.path.join(bindir, "fake-emu"), os.path.join(bindir, name))
    sleep = shutil.which("sleep")
    for dst in (os.path.join(bindir, "kyty_emulator"),
                os.path.join(home, ".local/share/KytyPS5-Native/package/kyty_emulator")):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy(sleep, dst)           # un vrai exécutable nommé kyty_emulator, pour pgrep -x
    for f in os.listdir(bindir):
        os.chmod(os.path.join(bindir, f), 0o755)
    os.makedirs(os.path.join(home, "run"), exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    os.environ.update({
        "HOME": home, "XDG_RUNTIME_DIR": os.path.join(home, "run"),
        "PATH": bindir + os.pathsep + os.environ["PATH"],
        "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy", "BC250_LAUNCHER_WINDOWED": "1",
        # langue fixe (le conteneur de test est souvent en C.UTF-8 = anglais) ; BC250_TEST_LANG=en pour l'anglais
        "LANG": os.environ.get("BC250_TEST_LANG", "fr") + ("_FR.UTF-8" if os.environ.get("BC250_TEST_LANG", "fr") == "fr"
                                                           else "_US.UTF-8"),
        "XDG_DATA_DIRS": os.path.join(home, "usr/share"),     # applis et icônes « système » factices
        "BC250_TEST_BIN": bindir, "BC250_TEST_CALLS": os.path.join(home, "calls.log"),
        # Centre BC-250 : sysfs, /proc et modules du noyau relevés sur une vraie BC-250 (tests/fixtures/home/.test-*)
        "BC250_SYSFS": os.path.join(home, ".test-sys"), "BC250_PROCFS": os.path.join(home, ".test-proc"),
        "BC250_MODULES_DIR": os.path.join(home, ".test-modules"),
    })
    os.environ.pop("WAYLAND_DISPLAY", None)      # pas de wlopm en test
    os.environ.pop("LC_ALL", None)
    os.environ.pop("LC_MESSAGES", None)
    km = import_package()
    # pas de vrai Steam ni de vraies captures
    km.steam_running = lambda: subprocess.run(["pgrep", "-f", "fake-steam-client"],
                                              stdout=subprocess.DEVNULL).returncode == 0
    _which = shutil.which
    km.shutil.which = lambda x, *a, **k: os.path.join(bindir, x) if x in ("steam", "grim") else _which(x, *a, **k)
    km.check_updates = lambda: {"error": "désactivé en test"}
    # contenu des archives .zar factices : tests/fixtures/zar/<nom de l'archive>/<membre>
    real_read = km.read_member

    def read_member(path, member):
        name = os.path.basename(path).split(".")[0]
        f = os.path.join(TESTS, "fixtures", "zar", name, member)
        if path.endswith(".zar"):
            try:
                with open(f, "rb") as fh:
                    return fh.read()
            except OSError:
                return b""
        return real_read(path, member)
    km.read_member = read_member
    if fake_sizes:
        real = km.tree_size
        km.tree_size = lambda p: next((v for k, v in FAKE_SIZES.items() if k in p), None) or real(p)
    return km, home


def new_menu(km, wait=2.5):
    """Crée le menu et attend le chargement des métadonnées et des tailles (fils d'arrière-plan)."""
    m = km.Menu()
    m.upd_next = float("inf")
    time.sleep(wait)
    m.refresh()
    time.sleep(wait)
    m.message = ""
    return m


def calls(home):
    try:
        with open(os.path.join(home, "calls.log")) as f:
            return f.read()
    except OSError:
        return ""


def cleanup():
    subprocess.run(["pkill", "-f", "fake-steam-client"], stderr=subprocess.DEVNULL)
