"""Environnement factice pour tester kyty-menu sans la BC-250.

Copie tests/fixtures/home dans un HOME temporaire, met de faux steam / kytyps5-run / grim / kyty_emulator
en tête du PATH, utilise le pilote vidéo SDL « dummy » (aucun écran nécessaire) et charge kyty-menu.py
comme module. À importer AVANT pygame : les chemins du menu sont calculés à l'import depuis $HOME.

    from harness import load_menu
    km, home = load_menu()
    m = km.Menu(); m.refresh()
"""
import os
import shutil
import subprocess
import tempfile
import time
from importlib.machinery import SourceFileLoader

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
OUT = os.path.join(TESTS, "out")

# tailles factices des archives de jeu (les fichiers des fixtures sont vides)
FAKE_SIZES = {"PPSA28416": 40 * 2**30, "PPSAGTAVI": 152 * 2**30}


def load_menu(fake_sizes=True):
    home = tempfile.mkdtemp(prefix="kyty-test-home-")
    shutil.copytree(os.path.join(TESTS, "fixtures", "home"), home, dirs_exist_ok=True)
    bindir = os.path.join(home, ".test-bin")
    shutil.copytree(os.path.join(TESTS, "fixtures", "fakebin"), bindir)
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
        "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy", "KYTY_MENU_WINDOWED": "1",
        "KYTY_TEST_BIN": bindir, "KYTY_TEST_CALLS": os.path.join(home, "calls.log"),
    })
    os.environ.pop("WAYLAND_DISPLAY", None)      # pas de wlopm en test
    km = SourceFileLoader("kyty_menu", os.path.join(ROOT, "kyty-menu.py")).load_module()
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
