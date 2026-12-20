"""Système : veille de l'écran, OBS, accueil, bureau / redémarrage / extinction."""
import os
import shutil
import subprocess
import time

from ..config import save_menu_conf
from ..launch.runner import run_detached
from ..modules.captures import list_captures
from ..ui.constants import SLEEP_CHOICES, LANG_CHOICES, OVERSCAN_CHOICES
from ..i18n import set_lang, t
from ..ui.glyphs import FAMILIES
from ..sources import BY_ID
from ..modules.artwork import sgdb_key



def cycle(options, cur, step):
    i = options.index(cur) if cur in options else 0
    return options[(i + step) % len(options)]


class SystemMixin:
    # ------------------------------------------------------------ veille de l'écran
    def blank(self):
        self.blanked = True
        if self.wlopm:
            subprocess.run(["wlopm", "--off", "*"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)

    def unblank(self):
        self.blanked = False
        self.last_input = time.time()
        if self.wlopm:
            subprocess.run(["wlopm", "--on", "*"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)

    def delete_capture(self):
        if not self.viewer_list:
            return
        path = self.viewer_list[self.viewer_i]
        try:
            os.remove(path)
        except OSError as e:
            self.flash(t('Suppression impossible : {}', e))
            return
        self.captures_all = list_captures()
        if self.game:
            self.game_caps = list_captures(self.game)
        self.viewer_list = [p for p in self.viewer_list if p != path]
        self.viewer_i = min(self.viewer_i, max(0, len(self.viewer_list) - 1))
        self.cap_i = min(self.cap_i, max(0, len(self.captures_all) - 1))
        if self.game_open:
            self.gsel = min(self.gsel, max(0, len(self.game_caps) - 1))
        if not self.viewer_list:
            self.viewer_open = False
        self.flash(t('Capture supprimée.'), 2)

    # ------------------------------------------------------------ actions système
    def obs_running(self):
        return subprocess.run(["pgrep", "-x", "obs"], stdout=subprocess.DEVNULL).returncode == 0

    def toggle_obs(self):
        if self.obs_running():
            subprocess.run(["pkill", "-x", "obs"])
            self.obs_on = False
            self.flash(t('OBS arrêté.'), 3)
        elif shutil.which("obs") and run_detached(["obs", "--minimize-to-tray"]):
            self.obs_on = True
            self.flash(t('OBS lancé en arrière-plan (sortie NDI).'), 4)
        else:
            self.flash(t('OBS introuvable.'), 4)

    def home(self):
        h = self.conf.get("home", "steam")
        return h if (h == "menu" or self.steam_ui) else "menu"

    def do_system(self, action, confirmed=False, step=1):
        if action == "obs":
            return self.toggle_obs()
        if action == "anim":
            self.conf["anim"] = not self.anim_on()
            save_menu_conf(self.conf)
            return
        if action == "sleep":
            cur = self.conf.get("sleep_min", 5)
            i = SLEEP_CHOICES.index(cur) if cur in SLEEP_CHOICES else 2
            self.conf["sleep_min"] = SLEEP_CHOICES[(i + step) % len(SLEEP_CHOICES)]
            save_menu_conf(self.conf)
            return
        if action == "sgdb":
            if not sgdb_key(self.conf):
                return self.flash(t("Crée une clé sur steamgriddb.com (Préférences > API) et copie-la dans {}.",
                                    "~/.config/steamgriddb_api_key"), 10)
            self.conf["sgdb"] = self.conf.get("sgdb") is False
            save_menu_conf(self.conf)
            if self.conf["sgdb"]:
                self.artwork.queue_games(self.games, self.conf)
            return
        if action == "apps":
            return self.open_apps()
        if action == "look":
            return self.open_look()
        if action == "storage":
            self.qam_open = False
            self.storage_open, self.sto_i = True, 0
            return
        if action == "update":
            return self.update_action(confirmed)
        if action == "home":
            self.conf["home"] = "menu" if self.home() == "steam" else "steam"
            save_menu_conf(self.conf)
            return
        if action == "theme":
            names = list(self.themes)
            self.theme_name = names[(names.index(self.theme_name) + step) % len(names)]
            self.apply_theme()
            self.conf["theme"] = self.theme_name
            save_menu_conf(self.conf)
            return
        if action.startswith("emu."):
            src = BY_ID[action]
            keys = [e.key for e in src.installed()]
            cur = src.chosen(self.conf)
            if keys:
                self.conf.setdefault("emulators", {})[src.plat.id] = cycle(keys, cur.key if cur else "", step)
                save_menu_conf(self.conf)
            return
        if action == "lang":
            cur = self.conf.get("lang", "auto")
            self.conf["lang"] = cycle(LANG_CHOICES, cur, step)
            set_lang(self.conf["lang"])
            save_menu_conf(self.conf)
            return
        if action == "buttons":
            opts = ["auto"] + FAMILIES
            self.conf["buttons"] = cycle(opts, self.conf.get("buttons", "auto"), step)
            save_menu_conf(self.conf)
            return
        if action == "overscan":
            self.conf["overscan"] = cycle(OVERSCAN_CHOICES, self.conf.get("overscan", 0), step)
            save_menu_conf(self.conf)
            self.setup_geometry()
            return
        if action == "steam_shortcuts":
            self.conf["steam_shortcuts"] = not self.conf.get("steam_shortcuts")
            save_menu_conf(self.conf)
            self.refresh()
            return
        if action == "steam_handoff":
            self.conf["steam_handoff"] = not self.handoff_on()
            save_menu_conf(self.conf)
            return
        if action == "dirs":
            self.flash(t('Dossiers : clé « dirs » de ~/.config/bc250-launcher/config.json, puis Actualiser.'), 6)
            return
        if action == "refresh":
            self.refresh()
            self.flash(t('{} jeu(x) trouvé(s).', len(self.games)), 3)
            return
        if not confirmed:
            return self.ask(action)
        if action == "desktop":
            run_detached(["labwc", "--exit"])
        elif action == "reboot":
            run_detached(["systemctl", "reboot"])
        elif action == "poweroff":
            run_detached(["systemctl", "poweroff"])
