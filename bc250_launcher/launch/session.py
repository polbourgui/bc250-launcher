"""Session de jeu : lancement, suivi, relais Steam (handoff), fin de partie."""
import os
import shutil
import subprocess
import sys
import threading
import time

from ..paths import REQUEST
from ..model import Game
from ..sources import source_of
from ..sources.kyty import emu_running, load_meta
from ..sources.steam import handoff_in_use, steam_running, steam_running_appids
from ..launch.runner import run_detached
from . import gamescope
from ..system.stats import game_key
from ..modules.kyty_patches import load_patches
from ..i18n import t

# clavier virtuel : le paquet lancé avec le même Python (installé hors du sys.path : PYTHONPATH)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KEYBOARD_CMD = ["env", f"PYTHONPATH={_ROOT}", sys.executable, "-m", "bc250_launcher", "--keyboard"]


class LaunchMixin:
    def open_steam(self):
        if self.steam_ui and not emu_running():
            self.fix_shortcuts()
            self.launch(self.steam_ui)

    def handoff_on(self):
        """Relais Steam -> launcher pour les raccourcis PS5 (bc250-steam-shortcuts).

        Non réglé : activé seulement si des raccourcis passent déjà par le relais (installation Kyty minimal).
        """
        v = self.conf.get("steam_handoff")
        if v is None:
            v = self.conf["steam_handoff"] = handoff_in_use()
        return bool(v)

    def fix_shortcuts(self):
        tool = shutil.which("bc250-steam-shortcuts")
        if tool and self.handoff_on() and not steam_running():
            try:
                subprocess.run([tool], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def check_request(self):
        """Un raccourci PS5 de Steam (bc250-handoff) demande un jeu : Steam se ferme, puis on le lance."""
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
        src = source_of(g) if g else None
        return src.is_running(g) if src else emu_running()

    def launch(self, game):
        if emu_running():
            self.flash(t('Un jeu tourne déjà.'))
            return
        src = source_of(game)
        if src is None:
            self.flash(t('Source de ce jeu indisponible.'))
            return
        self.current = game
        self.viewer_open = self.qam_open = False
        if src.close_steam_first and steam_running():
            run_detached(["steam", "-shutdown"])
            self.set_state("prelaunch")       # tick() lance le jeu une fois Steam fermé
            return
        self.start_game(game)

    def start_game(self, game):
        src = source_of(game)
        cmd = src.launch_cmd(game, self.conf)
        if cmd is None:
            self.flash(src.missing_hint() or t('Source de ce jeu indisponible.'), 10)
            self.set_state("menu")
            return
        play = {"uid": game.uid, "start": time.time(), "names": sorted(src.crash_names(game, cmd)),
                "user_quit": False}
        if game.kind == "ps5":
            play.update(kyty=True, title_id=game.title_id)
            if game.title_id:
                play["patches"] = [p.name for p in load_patches(game.title_id) if p.on]
        if src.gamescope_ok:
            opts = gamescope.effective(self.conf, game)
            if opts["enabled"]:
                play["gamescope"] = True
                if gamescope.available():
                    cmd = gamescope.wrap(cmd, opts, *self.display.get_size())
                else:
                    self.flash(t("gamescope introuvable (paquet gamescope) : jeu lancé sans."), 6)
        proc = run_detached(cmd)
        if not proc:
            self.flash(t('Impossible de lancer {}.', cmd[0]))
            self.set_state("menu")
            return
        src.started(game, proc)
        self.play = play
        self.set_state("starting")

    def set_state(self, st):
        if self.blanked and st != "menu":
            self.unblank()
        prev = self.state
        self.state, self.state_since = st, time.time()
        g = self.current
        if st == "running" and g and g.kind != "steamui":
            self.stats.start(game_key(g), g.title)
            if self.play:
                self.play["start"] = time.time()
        if prev in ("running", "quitting") and st not in ("running", "quitting"):
            self.end_play()
            self.close_keyboard()
        elif st == "menu":
            self.play = None             # lancement abandonné (Steam n'a pas démarré…)
        if prev == "running" and st != "running":
            self.end_tracking()

    def toggle_keyboard(self):
        """PS + Triangle pendant une appli : ouvre ou ferme le clavier virtuel (processus à part)."""
        if self.osk_proc and self.osk_proc.poll() is None:
            return self.close_keyboard()
        self.osk_proc = run_detached(KEYBOARD_CMD)

    def close_keyboard(self):
        p, self.osk_proc = self.osk_proc, None
        if p and p.poll() is None:
            p.terminate()

    def end_play(self, started=True):
        """Fin de partie : note-la dans le journal de stabilité (analyse dans un fil)."""
        play, self.play = self.play, None
        if play:
            play["started"] = started
            self.journal.finish(play["uid"], play)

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
                self.stats.start(known[appid].uid, known[appid].title)
                self.steam_tracked.add(appid)
        for appid in self.steam_tracked - ids:
            self.stats.stop(f"steam:{appid}")
            self.steam_tracked.discard(appid)

    def quit_game(self):
        g = self.current
        if self.play:
            self.play["user_quit"] = True
        if g and source_of(g):
            source_of(g).stop(g)
        self.set_state("quitting")

    def kill_game(self):
        g = self.current
        if g and source_of(g):
            source_of(g).stop(g, force=True)
