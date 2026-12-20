"""Source générique « émulateur » : une par plateforme (PS4, PS3, PS2…), décrite dans catalog.py.

- scan : fichiers de jeu (ROM, ISO…) ou dossiers de jeu (PS4 : eboot.bin + sce_sys/param.sfo ; PS3 : PS3_GAME ou
  USRDIR/EBOOT.BIN + PARAM.SFO) dans ~/Games/<Plateforme> et ses sous-dossiers ;
- lancement : premier émulateur installé de la plateforme (ou celui choisi dans les Réglages), natif ou Flatpak ;
- suivi : un processus dont la ligne de commande contient le fichier du jeu (l'émulateur, son enveloppe Flatpak ou
  gamescope) ; arrêt : SIGTERM (ou SIGKILL) à ces processus et à leurs descendants.
Les jeux sont listés même sans émulateur : le lancement dit alors quel paquet installer.
"""
import os
import re
import shutil
import signal

from ...paths import DATA
from ...model import Game
from ...launch.runner import descendants
from ...i18n import t
from ..base import Source, expand
from .catalog import EMULATORS
from .sfo import read_sfo

MAX_DEPTH = 3            # sous-dossiers parcourus sous un dossier de jeux
SWITCH_ID = re.compile(r"\[([0-9a-f]{16})\]", re.IGNORECASE)


def clean_name(filename):
    """« Zelda (Europe) [0100…] (v2).nsp » -> « Zelda » (comme lichii-steam-sync)."""
    name = os.path.splitext(filename)[0]
    name = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", name)
    name = re.split(r"\s\+\s", name)[0].replace("_", " ")
    return re.sub(r"\s+", " ", name).strip() or os.path.splitext(filename)[0]


def flatpak_installed(app_id):
    if not app_id or not shutil.which("flatpak"):
        return False
    return any(os.path.isdir(os.path.join(d, app_id)) for d in
               (os.path.join(DATA, "flatpak/app"), "/var/lib/flatpak/app"))


def emulator_cmd(emu):
    """Commande de base de l'émulateur (binaire natif, sinon Flatpak), ou None s'il n'est pas installé."""
    for b in emu.bins:
        p = shutil.which(b)
        if p:
            return [p]
    if flatpak_installed(emu.flatpak):
        return ["flatpak", "run", emu.flatpak]
    return None


def _m3u_members(path):
    out = set()
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    out.add(os.path.realpath(os.path.join(os.path.dirname(path), line)))
    except OSError:
        pass
    return out


class EmulatorSource(Source):
    """Jeux d'une plateforme émulée (voir catalog.PLATFORMS)."""
    gamescope_ok = True          # l'émulateur est lancé par le launcher : gamescope possible (désactivé par défaut)

    def __init__(self, platform):
        self.plat = platform
        self.id = f"emu.{platform.id}"
        self.name = self.platform = platform.name
        self.default_dirs = tuple(platform.dirs)

    # ------------------------------------------------------------ émulateurs
    def emulators(self):
        return [EMULATORS[k] for k in self.plat.emulators]

    def installed(self):
        return [e for e in self.emulators() if emulator_cmd(e)]

    def chosen(self, conf):
        """Émulateur utilisé : celui des Réglages s'il est installé, sinon le premier installé, sinon None."""
        inst = self.installed()
        want = ((conf or {}).get("emulators") or {}).get(self.plat.id)
        return next((e for e in inst if e.key == want), inst[0] if inst else None)

    # ------------------------------------------------------------ bibliothèque
    def available(self):
        return True              # rapide : scan() ne trouve rien si les dossiers n'existent pas

    def all_dirs(self, conf):
        return self.dirs(conf) + [expand(d) for d in self.plat.extra_dirs]

    def scan(self, conf):
        games, seen = [], set()
        for root in self.all_dirs(conf):
            if os.path.isdir(root):
                for g in self._scan_dir(root):
                    real = os.path.realpath(g.rom)
                    if real not in seen:
                        seen.add(real)
                        games.append(g)
        games.sort(key=lambda g: g.title.lower())
        return games

    def _game(self, path, rom, title, title_id=""):
        g = Game(path, source=self.id)
        g.kind, g.rom, g.title, g.title_id = "emu", rom, title, title_id
        return g

    def _scan_dir(self, root):
        kind = self.plat.kind
        out, skip = [], set()
        for dirpath, dirnames, filenames in os.walk(root, followlinks=True):
            dirnames.sort()
            if os.path.relpath(dirpath, root).count(os.sep) >= MAX_DEPTH - 1:
                dirnames[:] = []
            if kind == "ps4" and "eboot.bin" in filenames:
                out.append(self._ps4(dirpath))
                dirnames[:] = []
                continue
            if kind == "ps3":
                g = self._ps3(dirpath, dirnames)
                if g:
                    out.append(g)
                    dirnames[:] = []
                    continue
            for f in sorted(filenames):
                p = os.path.join(dirpath, f)
                if f.lower().endswith(".m3u"):
                    skip |= _m3u_members(p)
            for f in sorted(filenames):
                p = os.path.join(dirpath, f)
                if f.startswith(".") or not f.lower().endswith(self.plat.exts) or os.path.realpath(p) in skip:
                    continue
                m = SWITCH_ID.search(f)
                out.append(self._game(p, p, clean_name(f), m.group(1).lower() if m else ""))
        return [g for g in out if os.path.realpath(g.rom) not in skip]

    def _ps4(self, d):
        sfo = read_sfo(os.path.join(d, "sce_sys/param.sfo"))
        g = self._game(d, os.path.join(d, "eboot.bin"), sfo.get("TITLE") or os.path.basename(d),
                       sfo.get("TITLE_ID", ""))
        self._art(g, d, "sce_sys/icon0.png", ("sce_sys/pic1.png", "sce_sys/pic0.png"))
        return g

    def _ps3(self, d, dirnames):
        """Jeu sur disque (dossier avec PS3_GAME) ou jeu installé (dev_hdd0/game/<ID> : USRDIR/EBOOT.BIN)."""
        if "PS3_GAME" in dirnames and os.path.isfile(os.path.join(d, "PS3_GAME/USRDIR/EBOOT.BIN")):
            base = os.path.join(d, "PS3_GAME")
        elif os.path.isfile(os.path.join(d, "USRDIR/EBOOT.BIN")) and os.path.isfile(os.path.join(d, "PARAM.SFO")):
            base = d
        else:
            return None
        sfo = read_sfo(os.path.join(base, "PARAM.SFO"))
        if sfo.get("CATEGORY") not in (None, "", "HG", "DG", "AP"):    # GD = mise à jour, pas un jeu
            return None
        g = self._game(d, os.path.join(base, "USRDIR/EBOOT.BIN"), sfo.get("TITLE") or os.path.basename(d),
                       sfo.get("TITLE_ID", ""))
        self._art(g, base, "ICON0.PNG", ("PIC1.PNG", "PIC0.PNG"))
        return g

    @staticmethod
    def _art(g, base, icon, heroes):
        p = os.path.join(base, icon)
        g.icon_path = p if os.path.isfile(p) else None
        g.hero_path = next((os.path.join(base, h) for h in heroes if os.path.isfile(os.path.join(base, h))), None)

    # ------------------------------------------------------------ lancement et suivi
    def launch_cmd(self, game, conf=None):
        emu = self.chosen(conf)
        if emu is None:
            return None
        cmd = emulator_cmd(emu) + [a.replace("{rom}", game.rom) for a in emu.args]
        env = emu.env(emu, game) if emu.env else []
        return (["env"] + env + cmd) if env else cmd

    def game_pids(self, game):
        rom = os.path.realpath(game.rom).encode()
        alt = game.rom.encode()
        me = os.getpid()
        pids = []
        for d in os.listdir("/proc"):
            if not d.isdigit() or int(d) == me:
                continue
            try:
                with open(f"/proc/{d}/cmdline", "rb") as f:
                    args = f.read().split(b"\x00")
            except OSError:
                continue
            if rom in args or alt in args or any(a.endswith(b"=" + rom) for a in args):
                pids.append(int(d))
        return pids

    def is_running(self, game):
        return bool(self.game_pids(game))

    def stop(self, game, force=False):
        for pid in self.game_pids(game):
            for c in [pid] + descendants(pid):
                try:
                    os.kill(c, signal.SIGKILL if force else signal.SIGTERM)
                except OSError:
                    pass

    def missing_hint(self):
        return t("Aucun émulateur {} : installe {}.", self.platform,
                 " ; ".join(e.package for e in self.emulators()))

    def label(self, game):
        return self.platform

    def fail_hint(self, game):
        return t(" Vérifie l'émulateur (BIOS, clés, firmware) en le lançant depuis le Bureau.")
