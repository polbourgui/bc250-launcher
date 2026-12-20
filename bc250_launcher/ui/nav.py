"""Navigation : réaction aux boutons sur chaque écran."""
from ..config import save_menu_conf
from ..launch import gamescope
from ..sources import BY_ID, SOURCES, source_of
from ..sources.apps import local_name
from ..sources.base import shorten
from ..sources.kyty import SETTINGS, get_setting, set_setting
from ..modules.kyty_patches import load_patches, save_patches, toggle_patch
from ..modules.captures import list_captures
from ..modules.artwork import sgdb_key
from ..system.storage import size_total
from ..i18n import lang
from ..ui.constants import A, B, DOWN, L1, LANG_NAMES, LEFT, PAGES, R1, RIGHT, UP, X, Y
from ..ui.glyphs import FAMILY_NAMES
from ..ui.look import active_choice, step_snippet
from ..i18n import N, t


class NavMixin:
    def on_side(self, b):
        if b == UP:
            self.side_i = max(0, self.side_i - 1)
        elif b == DOWN:
            self.side_i = min(len(PAGES) - 1, self.side_i + 1)
        elif b in (RIGHT, A):
            self.focus = "content"
            return
        else:
            return
        self.page = PAGES[self.side_i][0]
        if self.page == "captures":
            self.captures_all = list_captures()
        elif self.page == "bc250":
            self.bc.poke(slow=True)          # page ouverte : capteurs, journal, audio relus tout de suite

    def to_side(self):
        self.focus = "side"
        self.side_i = [p[0] for p in PAGES].index(self.page)

    def on_home(self, b):
        recent = self.recent_games()
        if not recent:
            if b == LEFT:
                self.to_side()
            return
        hero = recent[0]
        if self.home_row == 0:
            if b == LEFT:
                if self.home_btn == 0:
                    self.to_side()
                else:
                    self.home_btn = 0
            elif b == RIGHT:
                self.home_btn = 1
            elif b == DOWN and len(recent) > 1:
                self.home_row, self.home_col = 1, 0
            elif b == A:
                self.launch(hero) if self.home_btn == 0 else self.open_game(hero)
            elif b == Y:
                self.launch(hero)
        else:
            row = recent[1:]
            if b == LEFT:
                if self.home_col == 0:
                    self.to_side()
                else:
                    self.home_col -= 1
            elif b == RIGHT:
                self.home_col = min(len(row) - 1, self.home_col + 1)
            elif b == UP:
                self.home_row = 0
            elif b == A:
                self.open_game(row[self.home_col])
            elif b == Y:
                self.launch(row[self.home_col])

    def grid_cols(self, tile, gap, width):
        return max(1, (width + gap) // (tile + gap))

    def on_library(self, b):
        games = self.library_games()
        cols = self.lib_grid()[3]
        if b in (L1, R1):
            self.lib_filter = (self.lib_filter + (1 if b == R1 else -1)) % len(self.lib_filters())
            self.lib_i = self.lib_scroll = 0
            return
        if not games:
            if b == LEFT:
                self.to_side()
            return
        i = self.lib_i
        if b == LEFT:
            if i % cols == 0:
                return self.to_side()
            i -= 1
        elif b == RIGHT:
            i = min(len(games) - 1, i + 1)
        elif b == UP:
            i = i - cols if i >= cols else i
        elif b == DOWN:
            i = min(len(games) - 1, i + cols)
        elif b == A:
            g = games[i]
            return self.open_steam() if g.kind == "steamui" else self.open_game(g)
        elif b == Y:
            g = games[i]
            return self.open_steam() if g.kind == "steamui" else self.launch(g)
        self.lib_i = i

    def on_captures(self, b):
        caps = self.captures_all
        cols = self.grid_cols(int(360 * self.s), int(24 * self.s), self.content_rect().width)
        if not caps:
            if b == LEFT:
                self.to_side()
            return
        i = self.cap_i
        if b == LEFT:
            if i % cols == 0:
                return self.to_side()
            i -= 1
        elif b == RIGHT:
            i = min(len(caps) - 1, i + 1)
        elif b == UP:
            i = i - cols if i >= cols else i
        elif b == DOWN:
            i = min(len(caps) - 1, i + cols)
        elif b == A:
            return self.open_viewer(caps, i)
        elif b == X:
            self.viewer_list, self.viewer_i = caps, i
            return self.ask("delete")
        self.cap_i = i

    def settings_rows(self):
        sl = self.conf.get("sleep_min", 5)
        return [
            ("toggle", t('OBS (sortie NDI)'), t('Capture et diffusion vers ton PC'), self.obs_on, "obs"),
            ("value", t('Accueil au démarrage'), t('Steam Big Picture ou ce launcher'),
             "Steam" if self.home() == "steam" else t("Launcher"), "home"),
            ("value", t('Thème'), t("Couleurs de l'interface"), self.theme_name, "theme"),
            ("action", t('Personnalisation'), t('Retouches : coins, jaquettes, texte, fond…'),
             t('{} active(s)', self.looks_on()) if self.looks_on() else "", "look"),
            ("value", t('Langue'), t("Auto : langue du système"), self.lang_value(), "lang"),
            ("value", t('Boutons'), t("Glyphes de la manette"), self.buttons_value(), "buttons"),
            ("value", t('Marge TV'), t("Si les bords de l'image sont coupés"),
             t('{} %', self.conf.get("overscan", 0)) if self.conf.get("overscan") else t('Aucune'), "overscan"),
            ("toggle", t('Animations'), t('Défilements, sélection et transitions fluides'), self.anim_on(), "anim"),
            ("value", t("Veille de l'écran"), t('Écran éteint après inactivité dans ce menu (jamais en jeu)'),
             t('{} min', sl) if sl else t('Jamais'), "sleep"),
            ("action", t('Mises à jour'), self.upd_sub(), self.upd_value(), "update"),
            ("action", t('Stockage'), t('Espace occupé par chaque jeu'), self.disk_short, "storage"),
            ("action", t('Actualiser la bibliothèque'), t("Après l'ajout ou la conversion d'un jeu"), "", "refresh"),
            ("action", t('Dossiers des jeux PS5'), t('Modifiables dans config.json'), self.dirs_label("kyty"),
             "dirs"),
            ("action", t('Applis'), t('Tuiles de la bibliothèque (Firefox, Kodi…)'),
             t('{} choisie(s)', len(BY_ID["apps"].chosen_ids(self.conf))), "apps"),
            self.sgdb_row(),
        ] + ([
            ("toggle", t('Raccourcis non-Steam'), t('Applis et jeux ajoutés à Steam, dans la bibliothèque'),
             bool(self.conf.get("steam_shortcuts")), "steam_shortcuts"),
            ("toggle", t('Jeux PS5 depuis Big Picture'), t('Raccourcis PS5 de Steam lancés par ce launcher'),
             self.handoff_on(), "steam_handoff"),
        ] if BY_ID["steam"].available() else []) + self.emulator_rows() + [
            ("action", t('Bureau KDE'), t("Fermer la session et revenir à l'écran de connexion"), "", "desktop"),
            ("action", t('Redémarrer'), "", "", "reboot"),
            ("action", t('Éteindre'), "", "", "poweroff"),
        ]

    def sgdb_row(self):
        if not sgdb_key(self.conf):
            return ("action", t("Jaquettes SteamGridDB"), t("Clé API gratuite à mettre dans ~/.config/steamgriddb_api_key"),
                    t("Pas de clé"), "sgdb")
        sub = (t("Clé refusée par SteamGridDB : vérifie-la") if self.artwork.status == "key"
               else t("Images des jeux qui n'en ont pas"))
        return ("toggle", t("Jaquettes SteamGridDB"), sub, self.conf.get("sgdb") is not False, "sgdb")

    def emulator_rows(self):
        """Choix de l'émulateur, pour chaque plateforme qui a des jeux et plus d'un émulateur installé."""
        present = {g.source for g in self.games}
        rows = []
        for src in SOURCES:
            if src.id.startswith("emu.") and src.id in present and len(src.installed()) > 1:
                emu = src.chosen(self.conf)
                rows.append(("value", t("Émulateur {}", src.platform), t("Utilisé pour les jeux {}", src.platform),
                             emu.name, src.id))
        return rows

    def lang_value(self):
        c = self.conf.get("lang", "auto")
        return LANG_NAMES.get(c) or t("Auto ({})", LANG_NAMES[lang()])

    def buttons_value(self):
        c = self.conf.get("buttons", "auto")
        name = t(FAMILY_NAMES[self.pad_family()])
        return name if c in FAMILY_NAMES else t("Auto ({})", name)

    def dirs_label(self, source_id):
        return ", ".join(shorten(d) for d in BY_ID[source_id].dirs(self.conf))

    def on_settings(self, b):
        rows = self.settings_rows()
        if b == LEFT:
            if rows[self.set_i][0] == "value":
                return self.do_system(rows[self.set_i][4], step=-1)
            return self.to_side()
        if b == UP:
            self.set_i = max(0, self.set_i - 1)
        elif b == DOWN:
            self.set_i = min(len(rows) - 1, self.set_i + 1)
        elif b in (A, RIGHT):
            if b == RIGHT and rows[self.set_i][0] != "value":
                return
            self.do_system(rows[self.set_i][4])

    def on_qam(self, b):
        rows = self.settings_rows()
        if b == B:
            self.qam_open = False
        elif b == UP:
            self.qam_i = max(0, self.qam_i - 1)
        elif b == DOWN:
            self.qam_i = min(len(rows) - 1, self.qam_i + 1)
        elif b in (A, RIGHT, LEFT):
            if b != A and rows[self.qam_i][0] != "value":
                return
            self.do_system(rows[self.qam_i][4], step=-1 if b == LEFT else 1)

    # ------------------------------------------------------------ choix des applis
    def apps_rows(self):
        src = BY_ID["apps"]
        on = set(src.chosen_ids(self.conf))
        items = sorted(src.all.items(), key=lambda kv: (local_name(kv[1][1]) or kv[0]).lower())
        return [("toggle", local_name(e) or i, e.get("Comment") or i, i in on, i) for i, (_, e) in items]

    def open_apps(self):
        src = BY_ID["apps"]
        if not src.all:
            src.scan(self.conf)
        self.qam_open = False
        self.apps_open, self.apps_i = True, 0

    def on_apps(self, b):
        rows = self.apps_rows()
        if b == B:
            self.apps_open = False
            self.refresh()
        elif b == UP:
            self.apps_i = max(0, self.apps_i - 1)
        elif b == DOWN:
            self.apps_i = min(max(0, len(rows) - 1), self.apps_i + 1)
        elif b == A and rows:
            i = rows[self.apps_i][4]
            ids = BY_ID["apps"].chosen_ids(self.conf)
            self.conf["apps"] = [x for x in ids if x != i] if i in ids else ids + [i]
            save_menu_conf(self.conf)

    # ------------------------------------------------------------ personnalisation (retouches façon CSS Loader)
    def looks_on(self):
        return sum(active_choice(sn, self.conf.get("look")) is not None for sn in self.snippets)

    def look_rows(self):
        conf_look = self.conf.get("look")
        rows = [("value", t('Thème'), t("Couleurs de l'interface"), self.theme_name, "theme")]
        for sn in self.snippets:
            c = active_choice(sn, conf_look)
            name, desc = t(sn["name"]), t(sn["description"]) if sn["description"] else ""
            if sn["choices"]:
                rows.append(("value", name, desc, t(sn["choices"][c]["name"]) if c is not None else t("Par défaut"),
                             "look:" + sn["id"]))
            else:
                rows.append(("toggle", name, desc, c is not None, "look:" + sn["id"]))
        rows.append(("action", t('Tout réinitialiser'), t('Thème Steam Deck, aucune retouche'), "", "look:reset"))
        return rows

    def open_look(self):
        self.qam_open = False
        self.look_open, self.look_i = True, 0

    def set_look(self, action, step=1):
        """Change le thème, une retouche (look:<id>) ou remet tout à zéro (look:reset), puis redessine."""
        if action == "theme":
            return self.do_system("theme", step=step)
        sid = action.split(":", 1)[1]
        if sid == "reset":
            self.conf["look"] = {}
            self.conf["theme"] = self.theme_name = "Steam Deck"
        else:
            sn = next(x for x in self.snippets if x["id"] == sid)
            conf_look = self.conf.setdefault("look", {})
            v = step_snippet(sn, conf_look, step)
            if v is None:
                conf_look.pop(sid, None)
            else:
                conf_look[sid] = v
        save_menu_conf(self.conf)
        self.apply_theme()

    def on_look(self, b):
        rows = self.look_rows()
        self.look_i = min(self.look_i, len(rows) - 1)
        kind, action = rows[self.look_i][0], rows[self.look_i][4]
        if b == B:
            self.look_open = False
        elif b == UP:
            self.look_i = max(0, self.look_i - 1)
        elif b == DOWN:
            self.look_i = min(len(rows) - 1, self.look_i + 1)
        elif b in (LEFT, RIGHT) and kind == "value":
            self.set_look(action, -1 if b == LEFT else 1)
        elif b == A:
            self.set_look(action)

    # ------------------------------------------------------------ stockage
    def storage_games(self):
        games = [g for g in self.games if g.kind not in ("steamui", "app")]
        return sorted(games, key=lambda g: (g.sizes is None, -size_total(g), g.title.lower()))

    def on_storage(self, b):
        games = self.storage_games()
        if b == B:
            self.storage_open = False
        elif b == UP:
            self.sto_i = max(0, self.sto_i - 1)
        elif b == DOWN:
            self.sto_i = min(max(0, len(games) - 1), self.sto_i + 1)
        elif b == A and games:
            self.open_game(games[self.sto_i])
        elif b == Y and games:
            self.launch(games[self.sto_i])

    def view_key(self):
        return (self.state == "menu", self.page, self.game_open, id(self.game) if self.game_open else 0,
                self.gtab if self.game_open else 0, self.viewer_open, self.storage_open, self.apps_open, self.look_open,
                bool(self.confirm),
                self.lib_filter if self.page == "library" else 0)

    # ------------------------------------------------------------ page jeu
    def game_tabs(self):
        tabs = [N("Aperçu"), N("Captures")]
        if self.game and self.game.kind == "ps5":
            tabs += [N("Émulateur"), N("Patchs")]
        src = source_of(self.game) if self.game else None
        if src and src.gamescope_ok:
            tabs.append(N("Gamescope"))
        if self.game and self.game.kind not in ("steamui", "app"):
            tabs.append(N("Images"))
        if self.game and self.game.kind != "steamui":
            tabs.append(N("Journal"))
        return tabs

    def art_rows(self):
        """Lignes de l'onglet Images : jeu SteamGridDB trouvé, jaquette, fond, retour aux images d'origine."""
        g = self.game
        if not sgdb_key(self.conf):
            return []
        info = self.artwork.info(g)
        origin = {"local": t("image locale"), "source": t("image d'origine"), "sgdb": "SteamGridDB", "": t("aucune")}

        def count(kind):
            i, n = info[kind]
            src = origin[info["from"].get(kind, "")]
            return t("{} / {}  ·  {}", i + 1, n, src) if n else src
        busy = t("Recherche…") if self.artwork.busy else ""
        return [
            ("art", dict(key="game", label=t("Jeu SteamGridDB"), help=t("Si la correspondance est fausse"),
                         value=busy or info["game"] or (t("Introuvable") if info["none"] else t("Pas encore cherché")),
                         lit=bool(info["game"]))),
            ("art", dict(key="grid", label=t("Jaquette"), help=t("Tuile de la bibliothèque"), value=count("grid"),
                         lit=info["from"].get("grid") == "sgdb")),
            ("art", dict(key="hero", label=t("Image de fond"), help=t("Page du jeu et accueil"), value=count("hero"),
                         lit=info["from"].get("hero") == "sgdb")),
            ("art", dict(key="reset", label=t("Revenir aux images d'origine"),
                         help=t("Oublie les images SteamGridDB de ce jeu"), value="", lit=False)),
        ]

    def open_game(self, game):
        if game.kind == "steamui":
            return self.open_steam()
        self.game = game
        self.game_open = True
        self.gtab, self.gfocus, self.gsel, self.gscroll = 0, "play", 0, 0
        self.patches = load_patches(game.title_id) if game.kind == "ps5" and game.title_id else []
        self.game_caps = list_captures(game)

    def game_rows(self):
        tab = self.game_tabs()[self.gtab]
        g = self.game
        if tab == "Émulateur" and g.title_id:
            return [("setting", st) for st in SETTINGS]
        if tab == "Patchs":
            return [("patch", i) for i in range(len(self.patches))]
        if tab == "Captures":
            return [("cap", i) for i in range(len(self.game_caps))]
        if tab == "Images":
            return self.art_rows()
        if tab == "Journal":
            return [("log", e) for e in self.journal.entries(g.uid)]
        if tab == "Gamescope" and gamescope.available():
            return [("gs", o) for o in gamescope.OPTIONS] + [("gs_all", None)]
        return []

    def on_game(self, b):
        tabs = self.game_tabs()
        if b == B:
            self.game_open = False
            return
        if b in (L1, R1):
            self.gtab = (self.gtab + (1 if b == R1 else -1)) % len(tabs)
            self.gsel, self.gscroll = 0, 0
            self.gfocus = "play"
            return
        if b == Y:
            return self.launch(self.game)
        rows = self.game_rows()
        tab = tabs[self.gtab]
        if self.gfocus == "play":
            if b == A:
                self.launch(self.game)
            elif b == DOWN and rows:
                self.gfocus, self.gsel = "rows", 0
            return
        cols = self.grid_cols(int(330 * self.s), int(22 * self.s), self.content_rect(full=True).width) \
            if tab == "Captures" else 1
        if b == UP:
            if self.gsel < cols:
                self.gfocus = "play"
            else:
                self.gsel -= cols
        elif b == DOWN:
            self.gsel = min(len(rows) - 1, self.gsel + cols)
        elif tab == "Captures":
            if b == LEFT:
                self.gsel = max(0, self.gsel - 1)
            elif b == RIGHT:
                self.gsel = min(len(rows) - 1, self.gsel + 1)
            elif b == A:
                self.open_viewer(self.game_caps, self.gsel)
            elif b == X:
                self.viewer_list, self.viewer_i = self.game_caps, self.gsel
                self.ask("delete")
        elif b in (A, LEFT, RIGHT):
            kind, data = rows[self.gsel]
            if kind == "setting":
                self.cycle_setting(data, -1 if b == LEFT else 1)
            elif kind == "patch" and b == A:
                toggle_patch(self.patches, data)
                save_patches(self.game.title_id, self.patches)
            elif kind == "gs":
                values = [v for v, _ in data["choices"]]
                cur = gamescope.effective(self.conf, self.game)[data["key"]]
                i = values.index(cur) if cur in values else 0
                gamescope.set_option(self.conf, self.game, data["key"],
                                     values[(i + (-1 if b == LEFT else 1)) % len(values)])
                save_menu_conf(self.conf)
            elif kind == "art":
                step = -1 if b == LEFT else 1
                if data["key"] == "game":
                    self.artwork.request(self.conf, "game", self.game, step)
                elif data["key"] in ("grid", "hero"):
                    self.artwork.request(self.conf, "pick", self.game, (data["key"], step))
                elif b == A:
                    self.artwork.reset(self.game)
                    self.flash(t("Images d'origine rétablies."), 3)
            elif kind == "gs_all" and b == A:
                gamescope.apply_to_source(self.conf, self.game)
                save_menu_conf(self.conf)
                self.flash(t("Réglages gamescope appliqués à tous les jeux {}.", source_of(self.game).platform), 4)

    def cycle_setting(self, st, step):
        tid = self.game.title_id
        cur = get_setting(tid, st)
        values = [v for v, _ in st["choices"]]
        if cur not in values:
            values.append(cur)
        new = values[(values.index(cur) + step) % len(values)]
        try:
            set_setting(tid, st, new)
        except OSError as e:
            self.flash(t('Écriture impossible : {}', e))

    def setting_label(self, st, value):
        return next((t(label) for v, label in st["choices"] if v == value), value)

    # ------------------------------------------------------------ visionneuse / confirmation
    def open_viewer(self, lst, i):
        self.viewer_list, self.viewer_i = lst, i
        self.viewer_open = True

    def on_viewer(self, b):
        if b == B:
            self.viewer_open = False
        elif b == LEFT:
            self.viewer_i = max(0, self.viewer_i - 1)
        elif b == RIGHT:
            self.viewer_i = min(len(self.viewer_list) - 1, self.viewer_i + 1)
        elif b == X:
            self.ask("delete")

    def ask(self, action):
        self.confirm = action

    def on_confirm(self, b):
        if b == A:
            action, self.confirm = self.confirm, None
            if action == "delete":
                self.delete_capture()
            else:
                self.do_system(action, confirmed=True)
        elif b == B:
            self.confirm = None
