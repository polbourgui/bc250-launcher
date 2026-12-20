"""Page d'un jeu."""
import time

import pygame

from ...paths import HOME
from ...sources.kyty import get_setting
from ...system.stats import game_key
from ...ui.fmt import (STATUS_LABELS, fmt_ago, fmt_playtime, fmt_session_cause, fmt_session_context,
                       fmt_size)
from ...modules.save_info import save_info
from ...system.storage import size_total
from ...i18n import t
from ...launch import gamescope
from ...sources import source_of


class GameMixin:
    def draw_game(self):
        s = self.s
        g = self.game
        tabs = self.game_tabs()
        tab = tabs[self.gtab]
        bgimg = self.art(g, self.W, self.H, blur=True, wide=True)
        if bgimg:
            self.screen.blit(bgimg, (0, 0))
            self.rr(self.c["bg"], pygame.Rect(0, 0, self.W, self.H), 0, alpha=200)
        # bannière (plus basse sur les onglets à liste, pour voir plus de lignes)
        bh = int(430 * s) if tab in ("Aperçu", "Captures") else int(250 * s)
        img = self.art(g, self.W, bh, wide=True)
        if img:
            self.screen.blit(img, (0, 0))
        fkey = ("fade", self.W, bh)
        fade = self.img_cache.get(fkey)
        if fade is None:
            fade = pygame.Surface((self.W, bh), pygame.SRCALPHA)
            for y in range(0, bh, 3):
                a = int(255 * max(0.0, (y / bh - 0.35) / 0.65))
                pygame.draw.rect(fade, (*self.c["bg"], min(255, a)), (0, y, self.W, 3))
            self.img_cache[fkey] = fade
        self.screen.blit(fade, (0, 0))
        m = int(60 * s)
        tr = self.text(self.f_hero, self.fit(self.f_hero, g.title, self.W - 2 * m - int(200 * s)), self.c["text"],
                       True, bottomleft=(m, bh - int(20 * s)))
        self.badge(g, tr.right + int(18 * s), tr.centery + int(6 * s))
        # barre d'action : Jouer + statistiques
        ay = bh + int(18 * s)
        play = pygame.Rect(m, ay, int(280 * s), int(78 * s))
        self.rr(self.c["accent"], play, 12)
        if self.gfocus == "play" and self.game_active():
            self.rr(self.c["text"], play.inflate(int(8 * s), int(8 * s)), 15, width=max(2, int(3 * s)))
        self.play_label(play, self.label_color(self.c["accent"]))
        st = self.stats.get(game_key(g))
        chips = [(t('TEMPS DE JEU'), fmt_playtime(st["total"]) if st["total"] else "—"),
                 (t('DERNIÈRE SESSION'), fmt_ago(st["last"]) if st["last"] else "—"),
                 (t("CAPTURES"), str(len(self.game_caps))),
                 (t("TAILLE"), fmt_size(size_total(g)) if g.sizes else "…")]
        if g.kind == "app":
            chips = chips[:3]          # une appli n'a pas de taille de jeu
        x = play.right + int(48 * s)
        for label, value in chips:
            self.section(label, x, ay + int(6 * s))
            r = self.text(self.f_h2, value, self.c["text"], topleft=(x, ay + int(32 * s)))
            x = max(r.right, x + self.f_tiny.size(label)[0]) + int(56 * s)
        # onglets
        ty = ay + int(108 * s)
        x = m
        for i, name in enumerate(tabs):
            sel = i == self.gtab
            img2 = self.f_rowb.render(t(name), True, self.c["text"] if sel else self.c["dim"])
            self.screen.blit(img2, (x, ty))
            if sel:
                ul = self.ease_rect("gtab.ul", pygame.Rect(x, ty + img2.get_height() + int(6 * s),
                                                           img2.get_width(), int(4 * s)), 24)
            x += img2.get_width() + int(44 * s)
        pygame.draw.rect(self.screen, self.c["accent"], ul)
        if len(tabs) > 1:
            self.text(self.f_tiny, self.bname("L1/R1"), self.c["dim"], topleft=(x, ty + int(8 * s)))
        area = pygame.Rect(m, ty + int(64 * s), self.W - 2 * m, self.H - (ty + int(64 * s)) - int(84 * s))
        focused = self.gfocus == "rows" and self.game_active()
        if tab == "Aperçu":
            self.draw_overview(area)
        elif tab == "Captures":
            if not self.game_caps:
                self.text(self.f_row, t('Aucune capture pour ce jeu. En jeu : bouton {}.', self.bname("BACK")), self.c["dim"],
                          topleft=(area.left, area.top + int(10 * s)))
            else:
                self.gsel = min(self.gsel, len(self.game_caps) - 1)
                self.draw_capture_grid(self.game_caps, area, self.gsel, focused, int(330 * s), int(22 * s),
                                       "gscroll")
        else:
            self.draw_game_list(area, focused)
        if self.game_active():
            if self.gfocus == "play":
                self.hints([("A", t('Jouer')), ("L1R1", t('Onglets')), ("B", t('Retour'))])
            elif tab == "Captures":
                self.hints([("A", t('Voir')), ("X", t('Supprimer')), ("Y", t('Jouer')), ("B", t('Retour'))])
            elif tab == "Journal":
                self.hints([("Y", t('Jouer')), ("B", t('Retour'))])
            elif tab in ("Émulateur", "Gamescope"):
                self.hints([("+", t('Changer')), ("Y", t('Jouer')), ("B", t('Retour'))])
            else:
                self.hints([("A", t('Activer')), ("Y", t('Jouer')), ("B", t('Retour'))])

    def draw_overview(self, area):
        s = self.s
        g = self.game
        st = self.stats.get(game_key(g))
        cards = []
        info = save_info(g)
        if info:
            body = [info["quest"] or t("(le jeu n'a pas donné d'intitulé)")]
            if info["extra"]:
                body.append(info["extra"])
            cards.append((t('Dernière sauvegarde'), fmt_ago(info["date"]), body))
        avg = st["total"] / st["sessions"] if st["sessions"] else 0
        cards.append((t('Temps de jeu'), fmt_playtime(st["total"]) if st["total"] else "—",
                      [t('{} session(s)', st['sessions']) + (t(', {} en moyenne', fmt_playtime(avg)) if avg else ""),
                       t('Dernière : {}', fmt_ago(st['last'])) if st["last"] else t('Compté depuis ce menu')]
                      + self.last_play_line(g)))
        if g.sizes:
            parts = [t('Jeu : {}', fmt_size(g.sizes['jeu']))]
            if g.sizes.get("sauvegardes"):
                parts.append(t('Sauvegardes : {}', fmt_size(g.sizes['sauvegardes'])))
            if g.sizes.get("captures"):
                parts.append(t('Captures : {}', fmt_size(g.sizes['captures'])))
            cards.append((t('Espace disque'), fmt_size(size_total(g)), [" · ".join(parts[:2])] + parts[2:]))
        if g.kind == "steam":
            cards.append(("Steam", t('Raccourci non-Steam') if g.shortcut else t('AppID {}', g.appid),
                          [t('Lancé via Big Picture')]))
        elif g.source == "heroic":
            cards.append(("Heroic", source_of(g).label(g), [t("Lancé via Heroic"), g.path.replace(HOME, "~")]))
        elif g.kind == "app":
            cards.append((t("Appli"), g.appid, [t("Lancée depuis son fichier .desktop"), g.path.replace(HOME, "~")]))
        elif g.kind == "emu":
            emu = source_of(g).chosen(self.conf)
            lines = [g.path.replace(HOME, "~")]
            gs = gamescope.effective(self.conf, g)
            if gs["enabled"]:
                lines.insert(0, t("gamescope : {}", " · ".join(gamescope.summary(gs))))
            if emu is None:
                lines.insert(0, t("Installe : {}", source_of(g).emulators()[0].package))
            cards.append((t("Émulateur"), emu.name if emu else t("Non installé"), lines))
        else:
            active = [p.name for p in self.patches if p.on]
            lines = [t('{} patch(s) actif(s)', len(active)), g.path.replace(HOME, "~")]
            gs = gamescope.effective(self.conf, g)
            if gs["enabled"]:
                lines.insert(1, t("gamescope : {}", " · ".join(gamescope.summary(gs))))
            cards.append(("Kyty", g.title_id or "?", lines))
        n = len(cards)
        gap = int(24 * s)
        cw = (area.width - gap * (n - 1)) // n
        for k, (title, big, lines) in enumerate(cards):
            r = pygame.Rect(area.left + k * (cw + gap), area.top, cw, min(area.height, int(250 * s)))
            self.rr(self.c["panel"], r, 14, alpha=225)
            x, y = r.left + int(26 * s), r.top + int(22 * s)
            self.section(title, x, y)
            self.text(self.f_h2, self.fit(self.f_h2, big, cw - int(52 * s)), self.c["text"], topleft=(x, y + int(30 * s)))
            y += int(84 * s)
            for line in lines[:3]:
                for wl in self.wrap(self.f_small, line, cw - int(52 * s))[:2]:
                    self.text(self.f_small, wl, self.c["dim"], topleft=(x, y))
                    y += int(30 * s)

    def last_play_line(self, g):
        e = self.journal.last(g.uid)
        if not e:
            return []
        return [t("Dernière partie : {}", t(STATUS_LABELS.get(e.get("status"), STATUS_LABELS["ok"])))]

    def draw_game_list(self, area, focused):
        s = self.s
        g = self.game
        rows = self.game_rows()
        if not rows:
            tab = self.game_tabs()[self.gtab]
            if tab == "Gamescope":
                msg = t("gamescope n'est pas installé (paquet gamescope).")
            elif tab == "Journal":
                msg = t("Aucune partie notée : chaque fin de partie lancée d'ici s'inscrit ici.")
            elif tab == "Images":
                msg = t("Images SteamGridDB : clé API gratuite (steamgriddb.com) dans {}.", "~/.config/steamgriddb_api_key")
            elif not g.title_id:
                msg = t('Identifiant du jeu inconnu : réglages indisponibles.')
            else:
                msg = t('Aucun patch pour ce jeu (fichier .xml absent).')
            self.text(self.f_row, msg, self.c["dim"], topleft=(area.left, area.top + int(10 * s)))
            return
        rh = int(84 * s)
        visible = max(1, area.height // rh)
        if self.gsel < self.gscroll:
            self.gscroll = self.gsel
        elif self.gsel >= self.gscroll + visible:
            self.gscroll = self.gsel - visible + 1
        key = f"glist{self.gtab}"
        off = round(self.ease(key + ".scroll", self.gscroll * rh))

        def cell(i):
            return pygame.Rect(area.left, area.top + i * rh, area.width, rh - int(8 * s))
        clip = pygame.Rect(area.left - int(4 * s), area.top, area.width + int(8 * s), visible * rh)
        self.screen.set_clip(clip)
        shown = [i for i in range(len(rows)) if clip.top - rh < cell(i).top - off < clip.bottom]
        for idx in shown:
            self.rr(self.c["row"], cell(idx).move(0, -off), 10, alpha=200)
        if focused:
            hr = self.ease_rect(key + ".hl", cell(self.gsel)).move(0, -off)
            self.rr(self.c["focus"], hr, 10)
            pygame.draw.rect(self.screen, self.c["accent"],
                             (hr.left, hr.top + int(10 * s), int(5 * s), hr.height - int(20 * s)),
                             border_radius=int(3 * s))
        for idx in shown:
            kind, data = rows[idx]
            r = cell(idx).move(0, -off)
            foc = focused and idx == self.gsel
            lx = r.left + int(28 * s)
            if kind in ("setting", "gs"):
                if kind == "setting":
                    val = get_setting(g.title_id, data)
                    lit = bool(val)
                else:
                    val = gamescope.effective(self.conf, g)[data["key"]]
                    lit = val != gamescope.DEFAULTS[data["key"]]
                self.text(self.f_row, t(data["label"]), self.c["text"], topleft=(lx, r.top + int(8 * s)))
                self.text(self.f_small, t(data["help"]), self.c["dim"], topleft=(lx, r.top + int(42 * s)))
                vr = self.text(self.f_rowb, self.setting_label(data, val), self.c["accent"] if lit else self.c["dim"],
                               midright=(r.right - int(70 * s), r.centery))
                if foc:
                    self.text(self.f_row, "‹", self.c["text"], midright=(vr.left - int(14 * s), r.centery))
                    self.text(self.f_row, "›", self.c["text"], midleft=(vr.right + int(14 * s), r.centery))
            elif kind == "art":
                self.text(self.f_row, data["label"], self.c["text"], topleft=(lx, r.top + int(8 * s)))
                self.text(self.f_small, data["help"], self.c["dim"], topleft=(lx, r.top + int(42 * s)))
                if data["key"] == "reset":
                    self.text(self.f_row, "›", self.c["dim"], midright=(r.right - int(28 * s), r.centery))
                else:
                    vr = self.text(self.f_rowb, self.fit(self.f_rowb, data["value"], int(r.width * 0.45)),
                                   self.c["accent"] if data["lit"] else self.c["dim"],
                                   midright=(r.right - int(70 * s), r.centery))
                    if foc:
                        self.text(self.f_row, "‹", self.c["text"], midright=(vr.left - int(14 * s), r.centery))
                        self.text(self.f_row, "›", self.c["text"], midleft=(vr.right + int(14 * s), r.centery))
            elif kind == "log":
                e = data
                when = time.strftime("%d/%m %H:%M", time.localtime(e.get("start", 0)))
                self.text(self.f_row, f"{when}  ·  {fmt_playtime(e.get('duration', 0))}", self.c["text"],
                          topleft=(lx, r.top + int(8 * s)))
                st = e.get("status", "ok")
                bad = st in ("gpu", "crash")
                vr = self.text(self.f_rowb, t(STATUS_LABELS.get(st, STATUS_LABELS["ok"])),
                               self.c["warn"] if bad else self.c["accent"] if st == "ok" else self.c["dim"],
                               midright=(r.right - int(28 * s), r.centery))
                sub = fmt_session_cause(e)
                if foc and (e.get("detail") or e.get("kyty_log")):
                    sub = e.get("detail") or e.get("kyty_log")
                elif fmt_session_context(e):
                    sub += "  ·  " + fmt_session_context(e)
                self.text(self.f_small, self.fit(self.f_small, sub, vr.left - lx - int(30 * s)), self.c["dim"],
                          topleft=(lx, r.top + int(42 * s)))
            elif kind == "gs_all":
                self.text(self.f_row, t("Appliquer à tous les jeux {}", source_of(g).platform), self.c["text"],
                          topleft=(lx, r.top + int(8 * s)))
                self.text(self.f_small, t("Un jeu réglé à part garde ses propres réglages"), self.c["dim"],
                          topleft=(lx, r.top + int(42 * s)))
                self.text(self.f_row, "›", self.c["dim"], midright=(r.right - int(28 * s), r.centery))
            else:
                p = self.patches[data]
                self.text(self.f_row, self.fit(self.f_row, p.name, r.width - int(200 * s)), self.c["text"],
                          topleft=(lx, r.top + int(8 * s)))
                sub = p.author or p.note
                if sub:
                    self.text(self.f_small, self.fit(self.f_small, sub, r.width - int(200 * s)), self.c["dim"],
                              topleft=(lx, r.top + int(42 * s)))
                self.toggle(p.on, r.right - int(24 * s), r.centery)
        self.screen.set_clip(None)
        if len(rows) > visible:
            track = pygame.Rect(area.right + int(14 * s), area.top, int(4 * s), visible * rh)
            pygame.draw.rect(self.screen, self.c["row"], track)
            th = max(int(30 * s), track.height * visible // len(rows))
            top = track.top + (track.height - th) * off // max(1, (len(rows) - visible) * rh)
            pygame.draw.rect(self.screen, self.c["accent"], (track.left, top, track.width, th))
