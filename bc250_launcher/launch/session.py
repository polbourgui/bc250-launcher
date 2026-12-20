"""Session de jeu : lancement, suivi, relais Steam (handoff), fin de partie."""
import os
import shutil
import signal
import subprocess
import threading
import time

from ..paths import REQUEST, RUN_CMD
from ..model import Game
from ..sources.kyty import emu_running, load_meta
from ..sources.steam import steam_game_pids, steam_running, steam_running_appids
from ..launch.runner import descendants, run_detached
from ..system.stats import game_key


class LaunchMixin:
    def open_steam(self):
        if self.steam_ui and not emu_running():
            self.fix_shortcuts()
            self.launch(self.steam_ui)

    def fix_shortcuts(self):
        tool = shutil.which("bc250-steam-shortcuts")
        if tool and not steam_running():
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
        if g and g.kind == "steam":
            return bool(steam_game_pids(g.appid))
        if g and g.kind == "steamui":
            return steam_running()
        return emu_running()

    def launch(self, game):
        if emu_running():
            self.flash("Un jeu tourne déjà.")
            return
        self.current = game
        self.viewer_open = self.qam_open = False
        if game.kind in ("steam", "steamui"):
            cmd = ["steam", "-gamepadui"]
            if game.kind == "steam":
                cmd.append(f"steam://rungameid/{game.appid}")
            if not run_detached(cmd):
                self.flash("Impossible de lancer Steam.")
                return
            self.set_state("starting")
        elif steam_running():
            run_detached(["steam", "-shutdown"])
            self.set_state("prelaunch")
        else:
            self.start_ps5(game)

    def start_ps5(self, game):
        if not run_detached([RUN_CMD, game.path]):
            self.flash(f"Impossible de lancer {RUN_CMD}.")
            self.set_state("menu")
            return
        self.set_state("starting")

    def set_state(self, st):
        if self.blanked and st != "menu":
            self.unblank()
        prev = self.state
        self.state, self.state_since = st, time.time()
        g = self.current
        if st == "running" and g and g.kind in ("ps5", "steam"):
            self.stats.start(game_key(g), g.title)
        if prev == "running" and st != "running":
            self.end_tracking()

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
                self.stats.start(f"steam:{appid}", known[appid].title)
                self.steam_tracked.add(appid)
        for appid in self.steam_tracked - ids:
            self.stats.stop(f"steam:{appid}")
            self.steam_tracked.discard(appid)

    def quit_game(self):
        g = self.current
        if g and g.kind == "steamui":
            run_detached(["steam", "-shutdown"])
        elif g and g.kind == "steam":
            for pid in steam_game_pids(g.appid):
                for c in reversed(descendants(pid)):
                    try:
                        os.kill(c, signal.SIGTERM)
                    except OSError:
                        pass
        else:
            subprocess.run(["pkill", "-TERM", "-x", "kyty_emulator"])
        self.set_state("quitting")

    def kill_game(self):
        g = self.current
        if g and g.kind == "steamui":
            subprocess.run(["pkill", "-KILL", "-x", "steam"])
        elif g and g.kind == "steam":
            for pid in steam_game_pids(g.appid):
                for c in descendants(pid) + [pid]:
                    try:
                        os.kill(c, signal.SIGKILL)
                    except OSError:
                        pass
        else:
            subprocess.run(["pkill", "-KILL", "-x", "kyty_emulator"])
