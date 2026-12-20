"""Le menu : état, boucle d'affichage, point d'entrée."""
import os
import platform
import shutil
import signal
import sys
import threading
import time

import pygame
from pygame._sdl2 import controller as sdlctl

from .paths import HOME, KYTY_LOG_DIR, QUIT_HOLD_S, REQUEST, RUNTIME, START_TIMEOUT_S, STEAM_START_TIMEOUT_S
from .ui.theme import THEME_KEYS, hex_rgb, load_themes
from .config import load_menu_conf
from .sources.kyty import find_games, kyty_version, load_meta
from .sources.steam import find_steam_games, steam_running, steam_tile
from .system.net import local_ip
from .system.stats import Stats, game_key
from .modules.save_info import SAVE_ROOT, save_strings
from .modules.captures import list_captures
from .system.storage import measure_sizes
from .system.display import has_wlopm
from .ui.constants import LIB_FILTERS
from . import migrate

from .ui.anim import AnimMixin
from .ui.assets import AssetsMixin
from .input.controller import InputMixin
from .ui.nav import NavMixin
from .system.updates_ui import UpdatesMixin
from .system.power import SystemMixin
from .launch.session import LaunchMixin
from .ui.widgets import WidgetsMixin
from .ui.screens.frame import FrameMixin
from .ui.screens.home import HomeMixin
from .ui.screens.library import LibraryMixin
from .ui.screens.captures import CapturesMixin
from .ui.screens.settings import SettingsMixin
from .ui.screens.game import GameMixin
from .ui.screens.dialogs import DialogsMixin


class Menu(AnimMixin, AssetsMixin, InputMixin, NavMixin, UpdatesMixin, SystemMixin, LaunchMixin, WidgetsMixin, FrameMixin, HomeMixin, LibraryMixin, CapturesMixin, SettingsMixin, GameMixin, DialogsMixin):
    def __init__(self):
        migrate.run()               # une fois : réglages et temps de jeu de kyty-menu (ancien nom)
        pygame.display.init()
        pygame.font.init()
        sdlctl.init()
        pygame.mouse.set_visible(False)
        windowed = bool(os.environ.get("BC250_LAUNCHER_WINDOWED") or os.environ.get("KYTY_MENU_WINDOWED"))
        self.display = pygame.display.set_mode((1280, 720) if windowed else (0, 0),
                                               0 if windowed else pygame.FULLSCREEN)
        pygame.display.set_caption("BC-250 Launcher")
        self.W, self.H = self.display.get_size()
        # dessin sur une image opaque recopiée d'un bloc (Wayland : sinon textes en rectangles pleins)
        self.screen = pygame.Surface((self.W, self.H), 0, 32)
        self.s = s = self.H / 1080
        fam = "notosans,dejavusans,sans"
        self.f_hero = pygame.font.SysFont(fam, int(68 * s), bold=True)
        self.f_h1 = pygame.font.SysFont(fam, int(46 * s), bold=True)
        self.f_h2 = pygame.font.SysFont(fam, int(32 * s), bold=True)
        self.f_row = pygame.font.SysFont(fam, int(28 * s))
        self.f_rowb = pygame.font.SysFont(fam, int(28 * s), bold=True)
        self.f_small = pygame.font.SysFont(fam, int(23 * s))
        self.f_tiny = pygame.font.SysFont(fam, int(19 * s), bold=True)
        self.f_icon = pygame.font.SysFont("dejavusans,notosanssymbols2,notosanssymbols,sans", int(30 * s))
        self.img_cache, self.thumb_cache, self.thumb_queue = {}, {}, []
        self.conf = load_menu_conf()
        self.themes = load_themes()
        self.theme_name = self.conf.get("theme", "Steam Deck")
        if self.theme_name not in self.themes:
            self.theme_name = "Steam Deck"
        self.apply_theme()
        self.stats = Stats()
        self.kyty_ver = kyty_version()
        self.controllers, self.held, self.dir_held, self.stick = {}, set(), {}, {}
        self.combo_since = None
        self.create_at, self.create_combo = 0.0, False
        # stockage, mises à jour, veille
        self.storage_open, self.sto_i = False, 0
        self.upd = {"status": "idle"}
        self.upd_next = time.time() + 45          # première vérification peu après le démarrage
        self.upd_proc = None
        self.upd_seen = set()
        self.kernel = platform.release()
        self.wlopm = has_wlopm()
        self.last_input = time.time()
        self.blanked = False
        self.input_block = 0.0
        # animations
        self.dt, self.frame, self.animating = 1 / 30, 0, False
        self.vkey, self.fade_from, self.fade_t0 = None, None, 0.0
        self.rows_scroll = {}
        self.clock = time.time          # horloge des fondus (remplaçable pour les tests)
        # navigation
        self.page = "home"
        self.focus = "content"          # side | content
        self.side_i = 0
        self.game_open = self.viewer_open = self.qam_open = False
        self.confirm = None             # action à confirmer, ou None
        self.home_row, self.home_btn, self.home_col = 0, 0, 0
        self.lib_filter, self.lib_i, self.lib_scroll = 0, 0, 0
        self.cap_i, self.cap_scroll = 0, 0
        self.set_i = 0
        self.qam_i = 0
        self.game = None                # jeu de la page jeu
        self.game_caps = []
        self.gtab, self.gfocus, self.gsel, self.gscroll = 0, "play", 0, 0
        self.patches = []
        self.viewer_list, self.viewer_i = [], 0
        # état du jeu en cours
        self.state = "menu"             # menu | prelaunch | starting | running | quitting
        self.state_since = time.time()
        self.current = None
        self.steam_tracked = set()
        self.message, self.message_until = "", 0
        self.ip, self.ip_at = local_ip(), time.time()
        self.obs_on = False
        self.disk_free = ""
        self.captures_all = []
        self.anim = {}                  # valeurs interpolées : clé -> (valeur, n° d'image)
        self.disk_short = ""
        self.refresh()

    # ------------------------------------------------------------ thème
    def apply_theme(self):
        t = self.themes[self.theme_name]
        self.c = {k: hex_rgb(t[k]) for k in THEME_KEYS}
        self.bg = pygame.Surface((self.W, self.H), 0, 32)
        top, bot = self.c["bg2"], self.c["bg"]
        for y in range(self.H):
            k = min(1.0, y / (self.H * 0.7))
            pygame.draw.line(self.bg, [int(top[i] + (bot[i] - top[i]) * k) for i in range(3)],
                             (0, y), (self.W, y))
        self.img_cache.clear()

    # ------------------------------------------------------------ données
    def refresh(self):
        ps5 = find_games()
        metas = [threading.Thread(target=load_meta, args=(g,), daemon=True) for g in ps5]
        for t in metas:
            t.start()
        try:
            steam = find_steam_games()
        except OSError:
            steam = []
        steam.sort(key=lambda g: g.title.lower())
        self.steam_ui = steam_tile()
        self.games = ps5 + steam

        def sizes():
            for t in metas:
                t.join()            # l'identifiant du jeu sert à trouver ses sauvegardes
            measure_sizes(ps5 + steam)
        threading.Thread(target=sizes, daemon=True).start()
        self.captures_all = list_captures()
        try:
            du = shutil.disk_usage(HOME)
            self.disk_free = f"{du.free / 2**30:.0f} Go libres sur {du.total / 2**30:.0f} Go"
            self.disk_short = f"{du.free / 2**30:.0f} Go libres"
            self.du = du
        except OSError:
            self.disk_free = self.disk_short = "?"
            self.du = None

    def recent_games(self):
        return sorted(self.games, key=lambda g: (-self.stats.get(game_key(g))["last"], g.title.lower()))

    def library_games(self):
        f = LIB_FILTERS[self.lib_filter][0]
        games = [g for g in self.games if f == "all" or g.kind == f]
        games.sort(key=lambda g: g.title.lower())
        if f in ("all", "steam") and self.steam_ui:
            games.insert(0, self.steam_ui)
        return games

    def any_overlay(self):
        return self.game_open or self.viewer_open or self.qam_open or self.storage_open or bool(self.confirm)

    def game_active(self):
        return self.game_open and not (self.viewer_open or self.qam_open or self.confirm)

    def flash(self, text, seconds=4):
        self.message, self.message_until = text, time.time() + seconds

    def tick(self):
        now = time.time()
        self.check_request()
        self.obs_on = self.obs_running()
        if now - self.ip_at > 30:
            self.ip, self.ip_at = local_ip(), now
        self.stats.tick()
        self.poll_update()
        if self.state == "menu" and now >= self.upd_next and self.upd["status"] not in ("installing", "checking"):
            self.start_check(quiet=True)
        lim = 60 * self.conf.get("sleep_min", 5)
        if self.state == "menu" and lim and not self.blanked and now - self.last_input > lim:
            self.blank()
        if self.state == "prelaunch":
            if not steam_running() or now - self.state_since > 25:
                self.start_ps5(self.current)
        elif self.state == "starting":
            kind = self.current.kind
            timeout = STEAM_START_TIMEOUT_S if kind in ("steam", "steamui") else START_TIMEOUT_S
            if self.game_running():
                self.set_state("running")
            elif kind == "steam" and now - self.state_since > 30 and not steam_running():
                self.set_state("menu")
            elif now - self.state_since > timeout:
                self.set_state("menu")
                self.flash("Le jeu n'a pas démarré." + (
                    "" if kind in ("steam", "steamui") else f" Journal : {KYTY_LOG_DIR}"), 10)
        elif self.state in ("running", "quitting"):
            if self.current.kind == "steamui" and self.state == "running":
                self.track_steam()
            if not self.game_running():
                if self.current.kind == "steam" and self.state == "running" and steam_running() and self.steam_ui:
                    self.stats.stop(game_key(self.current))
                    self.current = self.steam_ui      # jeu Steam fini : on reste dans Big Picture
                    return
                was_ps5 = self.current.kind == "ps5"
                self.set_state("menu")
                self.held.clear()
                self.dir_held.clear()
                self.combo_since = None
                self.captures_all = list_captures()
                if was_ps5 and self.home() == "steam":
                    self.open_steam()
            elif self.state == "running":
                combo = {pygame.CONTROLLER_BUTTON_GUIDE, pygame.CONTROLLER_BUTTON_BACK}
                if combo <= self.held:
                    if self.combo_since is None:
                        self.combo_since = now
                    elif now - self.combo_since >= QUIT_HOLD_S:
                        self.combo_since = None
                        self.quit_game()
                else:
                    self.combo_since = None
            elif self.state == "quitting" and now - self.state_since > 20:
                self.kill_game()

    # ------------------------------------------------------------ boucle
    def run(self):
        os.makedirs(RUNTIME, exist_ok=True)
        with open(os.path.join(RUNTIME, "pid"), "w") as f:
            f.write(str(os.getpid()))
        try:
            os.remove(REQUEST)
        except OSError:
            pass
        if self.home() == "steam":
            self.open_steam()
        clock = pygame.time.Clock()
        for i in range(sdlctl.get_count()):
            if sdlctl.is_controller(i):
                self.add_controller(i)
        last_tick = 0
        last = time.time()
        while True:
            for ev in pygame.event.get():
                if not self.handle(ev):
                    return 0
            if self.state == "menu" and not self.blanked:
                self.repeat_dirs()
                self.load_thumbs()
            now = time.time()
            if now - last_tick > 0.5:
                last_tick = now
                self.tick()
            self.dt, last = min(0.1, max(0.001, now - last)), now
            self.draw()
            if self.blanked or self.state != "menu":
                clock.tick(4)
            else:
                clock.tick(60 if self.animating else 30)


RESTART = 75   # code de sortie non nul : la boucle de labwc/autostart relance le launcher


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))      # arrêt : la boucle d'autostart s'arrête
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(RESTART))  # relance : pkill -HUP -f bc250-launcher
    if len(sys.argv) == 3 and sys.argv[1] == "--save-info":
        # diagnostic : textes trouvés dans les sauvegardes d'un jeu PS5
        base = os.path.join(SAVE_ROOT, sys.argv[2])
        for d, _, files in os.walk(base):
            if "param.bin" in files:
                p = os.path.join(d, "param.bin")
                print(p, time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p))))
                for line in save_strings(p):
                    print("   ", line)
        return 0
    if sys.argv[1:] == ["--migrate"]:
        r = migrate.run(force=True)
        print(f"Migration depuis kyty-menu : {r['copied']} fichier(s) copié(s), "
              f"{r['kept']} déjà présent(s) (gardés), {len(r['errors'])} erreur(s).")
        for e in r["errors"]:
            print("  ", e)
        print("Journal :", migrate.LOG)
        return 1 if r["errors"] else 0
    return Menu().run()
