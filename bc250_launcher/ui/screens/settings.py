"""Écrans Réglages, accès rapide et Stockage."""
import time

import pygame

from ...paths import HOME
from ...ui.fmt import fmt_size, short_ver
from ...modules.captures import CAPTURES
from ...system.storage import size_total
from ...i18n import t
from ...sources import source_of


class SettingsMixin:
    # -- réglages (style liste Decky)
    def draw_rows(self, rows, area, sel, focused, row_h=None, compact=False, key="rows"):
        s = self.s
        row_h = row_h or int(88 * s)
        visible = max(1, area.height // row_h)
        sc = self.rows_scroll.get(key, 0)
        if sel < sc:
            sc = sel
        elif sel >= sc + visible:
            sc = sel - visible + 1
        sc = max(0, min(sc, len(rows) - visible))
        self.rows_scroll[key] = sc
        off = round(self.ease(key + ".scroll", sc * row_h))

        def cell(i):
            return pygame.Rect(area.left, area.top + i * row_h, area.width, row_h - int(8 * s))
        clip = pygame.Rect(area.left - int(4 * s), area.top, area.width + int(8 * s), visible * row_h)
        self.screen.set_clip(clip)
        for i in range(len(rows)):
            r = cell(i).move(0, -off)
            if clip.top - row_h < r.top < clip.bottom:
                self.rr(self.c["row"], r, 10, alpha=200)
        if focused:
            hr = self.ease_rect(key + ".hl", cell(sel)).move(0, -off)
            self.rr(self.c["focus"], hr, 10)
            pygame.draw.rect(self.screen, self.c["accent"],
                             (hr.left, hr.top + int(12 * s), int(5 * s), hr.height - int(24 * s)),
                             border_radius=int(3 * s))
        for i, (kind, label, sub, value, _) in enumerate(rows):
            r = cell(i).move(0, -off)
            if not (clip.top - row_h < r.top < clip.bottom):
                continue
            foc = focused and i == sel
            lx = r.left + int(28 * s)
            vw = 0
            if kind == "value" or (kind == "action" and value):
                vw = self.f_rowb.size(value)[0] + int(90 * s)
            if sub and not compact:
                self.text(self.f_row, label, self.c["text"], topleft=(lx, r.top + int(10 * s)))
                self.text(self.f_small, self.fit(self.f_small, sub, r.width - max(vw, int(120 * s)) - int(40 * s)),
                          self.c["dim"], topleft=(lx, r.top + int(46 * s)))
            else:
                self.text(self.f_row, label, self.c["text"], midleft=(lx, r.centery))
            if kind == "toggle":
                self.toggle(value, r.right - int(24 * s), r.centery)
            elif kind == "value":
                vr = self.text(self.f_rowb, value, self.c["accent"], midright=(r.right - int(60 * s), r.centery))
                if foc:
                    self.text(self.f_row, "‹", self.c["text"], midright=(vr.left - int(12 * s), r.centery))
                    self.text(self.f_row, "›", self.c["text"], midleft=(vr.right + int(12 * s), r.centery))
            elif kind == "action":
                if value:
                    self.text(self.f_rowb, value, self.c["accent"], midright=(r.right - int(60 * s), r.centery))
                self.text(self.f_row, "›", self.c["dim"], midright=(r.right - int(28 * s), r.centery))
        self.screen.set_clip(None)
        if len(rows) > visible:
            track = pygame.Rect(area.right + int(10 * s), area.top, int(4 * s), visible * row_h - int(8 * s))
            pygame.draw.rect(self.screen, self.c["row"], track)
            th = max(int(30 * s), track.height * visible // len(rows))
            top = track.top + (track.height - th) * off // max(1, (len(rows) - visible) * row_h)
            pygame.draw.rect(self.screen, self.c["accent"], (track.left, top, track.width, th))

    def draw_settings(self):
        s = self.s
        area = self.content_rect()
        self.text(self.f_h1, t('Réglages'), self.c["text"], topleft=(area.left, int(48 * s)))
        rows = self.settings_rows()
        list_area = pygame.Rect(area.left, area.top, int(area.width * 0.62), area.height)
        self.draw_rows(rows, list_area, self.set_i, self.focus == "content" and not self.any_overlay(),
                       key="set")
        # panneau d'informations
        info_w = area.right - list_area.right - int(40 * s)
        maxw = info_w - int(56 * s)
        games = [f"{n} {name}" for name, n in self.games_by_source()] or ["0"]
        glines = [""]
        for k, item in enumerate(games):          # liste des jeux par source, sur plusieurs lignes si besoin
            cand = item if not glines[-1] else glines[-1] + ", " + item
            if glines[-1] and self.f_small.size(cand + ",")[0] > maxw:
                glines[-1] += ","
                glines.append(item)
            else:
                glines[-1] = cand
        glines = glines[:4]
        lh = int(26 * s)
        info = pygame.Rect(list_area.right + int(40 * s), area.top, info_w, int(490 * s) + lh * (len(glines) - 1))
        self.rr(self.c["panel"], info, 14, alpha=220)
        x, y = info.left + int(28 * s), info.top + int(26 * s)
        for label, value in ((t('Adresse SSH'), self.ip), (t('Disque'), self.disk_free),
                             ("KytyPS5-Native", short_ver(self.kyty_ver)), (t('Noyau'), self.kernel),
                             (t("Captures"), CAPTURES.replace(HOME, "~")), (t('Jeux'), glines)):
            self.section(label, x, y)
            for k, line in enumerate(value if isinstance(value, list) else [value]):
                self.text(self.f_small, self.fit(self.f_small, line, maxw), self.c["text"],
                          topleft=(x, y + int(26 * s) + k * lh))
            y += int(76 * s)

    # -- panneau d'accès rapide (à droite, façon Decky)
    def draw_qam(self, shown=None):
        """Panneau d'accès rapide, qui glisse depuis la droite (shown = largeur visible)."""
        s = self.s
        w = int(560 * s)
        shown = w if shown is None else shown
        k = shown / w
        self.rr((0, 0, 0), pygame.Rect(0, 0, self.W, self.H), 0, alpha=int(120 * k))
        panel = pygame.Rect(self.W - round(shown), 0, w, self.H)
        self.rr(self.c["panel"], panel, 0, alpha=250)
        self.text(self.f_h2, t('Accès rapide'), self.c["text"], topleft=(panel.left + int(32 * s), int(42 * s)))
        self.text(self.f_h2, time.strftime("%H:%M"), self.c["dim"], topright=(panel.right - int(32 * s), int(42 * s)))
        area = pygame.Rect(panel.left + int(20 * s), int(120 * s), w - int(44 * s), self.H - int(220 * s))
        self.draw_rows(self.settings_rows(), area, self.qam_i, self.qam_open and not self.confirm,
                       row_h=int(80 * s), compact=True, key="qam")
        if self.qam_open and not self.confirm:
            self.hints([("A", t('Choisir')), ("+", t('Changer')), ("B", t('Fermer'))])

    # -- choix des applis (Réglages > Applis)
    def draw_apps(self):
        s = self.s
        area = self.content_rect(full=True)
        self.text(self.f_h1, t('Applis'), self.c["text"], topleft=(area.left, int(48 * s)))
        self.text(self.f_small, t('Choisis les applis affichées dans la bibliothèque'), self.c["dim"],
                  topleft=(area.left, int(110 * s)))
        rows = self.apps_rows()
        self.apps_i = min(self.apps_i, max(0, len(rows) - 1))
        lst = pygame.Rect(area.left, int(160 * s), area.width - int(20 * s), self.H - int(160 * s) - int(90 * s))
        if rows:
            self.draw_rows(rows, lst, self.apps_i, not (self.qam_open or self.confirm), key="apps")
        else:
            self.text(self.f_row, t('Aucune appli trouvée'), self.c["dim"], center=lst.center)
        if not (self.qam_open or self.confirm):
            self.hints([("A", t('Afficher / masquer')), ("B", t('Retour'))])

    # -- personnalisation (Réglages > Personnalisation) : retouches à gauche, aperçu à droite
    def draw_look(self):
        s = self.s
        area = self.content_rect(full=True)
        self.text(self.f_h1, t('Personnalisation'), self.c["text"], topleft=(area.left, int(48 * s)))
        self.text(self.f_small, t('Retouches empilables, comme CSS Loader : les tiennes dans {}',
                                  "~/.config/bc250-launcher/snippets/"), self.c["dim"], topleft=(area.left, int(110 * s)))
        rows = self.look_rows()
        self.look_i = min(self.look_i, len(rows) - 1)
        top = int(160 * s)
        lst = pygame.Rect(area.left, top, int(area.width * 0.58), self.H - top - int(90 * s))
        self.draw_rows(rows, lst, self.look_i, not (self.qam_open or self.confirm), key="look")
        prev = pygame.Rect(lst.right + int(40 * s), top, area.right - lst.right - int(40 * s), lst.height)
        self.draw_look_preview(prev)
        if not (self.qam_open or self.confirm):
            kind = rows[self.look_i][0]
            self.hints(([("+", t('Changer'))] if kind == "value" else [])
                       + [("A", t('Activer') if kind == "toggle" else t('Choisir')), ("B", t('Retour'))])

    def draw_look_preview(self, panel):
        """Aperçu en direct : deux jaquettes avec le style choisi, une ligne de réglage et un bouton."""
        s = self.s
        self.rr(self.c["panel"], panel, 14, alpha=220)
        pad = int(28 * s)
        self.section(t('Aperçu'), panel.left + pad, panel.top + int(22 * s))
        games = [g for g in self.library_games() if g.kind != "steamui"][:2] or self.games[:2]
        tw, th, gap, _, _ = self.lib_grid()
        gap = int(36 * s)
        k = min(1.0, (panel.w - 2 * pad - gap) / max(1, 2 * tw), (panel.h * 0.5) / max(1, th))
        tw, th = int(tw * k), int(th * k)
        x = panel.centerx - (2 * tw + gap) // 2
        y = panel.top + int(76 * s)
        caps = self.look["captions"]
        cells = [pygame.Rect(x + i * (tw + gap), y, tw, th) for i in range(len(games))]
        if cells:
            if self.look["focus"] == "zoom":
                for g, r in zip(games[1:], cells[1:]):
                    self.tile(g, r, False, caption=caps, halo=False)
                self.tile_zoom("look.zoom", games[0], cells[0], caption=caps)
            else:
                self.focus_mark("look.halo", cells[0])
                for i, (g, r) in enumerate(zip(games, cells)):
                    self.tile(g, r, i == 0, caption=caps, halo=False)
        y += th + (self.f_small.get_height() + int(44 * s) if caps else int(36 * s))
        row = pygame.Rect(panel.left + pad, y, panel.w - 2 * pad, int(72 * s))
        self.rr(self.c["focus"], row, 10)
        pygame.draw.rect(self.screen, self.c["accent"],
                         (row.left, row.top + int(12 * s), int(5 * s), row.height - int(24 * s)), border_radius=int(3 * s))
        self.text(self.f_row, self.fit(self.f_row, t('Animations'), row.w - int(130 * s)), self.c["text"],
                  midleft=(row.left + int(24 * s), row.centery))
        self.toggle(True, row.right - int(20 * s), row.centery)
        btn = pygame.Rect(panel.left + pad, row.bottom + int(24 * s), int(220 * s), int(64 * s))
        if btn.bottom < panel.bottom - int(10 * s):
            self.rr(self.c["accent"], btn, 12)
            self.text(self.f_h2, t('▶  Jouer'), self.label_color(self.c["accent"]), center=btn.center)

    # -- stockage (façon Steam Deck : disque, puis jeux du plus gros au plus petit)
    def draw_storage(self):
        s = self.s
        area = self.content_rect(full=True)
        self.text(self.f_h1, t('Stockage'), self.c["text"], topleft=(area.left, int(48 * s)))
        games = self.storage_games()
        self.sto_i = min(self.sto_i, max(0, len(games) - 1))
        # barre du disque : jeux / autres / libre
        bar = pygame.Rect(area.left, int(130 * s), area.width, int(26 * s))
        self.rr(self.c["row"], bar, 13)
        du = getattr(self, "du", None)
        known = sum(size_total(g) for g in games)
        if du and du.total:
            used_w = int(bar.width * du.used / du.total)
            games_w = min(used_w, int(bar.width * known / du.total))
            self.rr(self.c["off"], pygame.Rect(bar.left, bar.top, max(used_w, 1), bar.height), 13)
            if games_w > 4:
                self.rr(self.c["accent"], pygame.Rect(bar.left, bar.top, games_w, bar.height), 13)
            legend = (t('Jeux {}   ·   Autres {}   ·   Libre {} sur {}', fmt_size(known), fmt_size(max(0, du.used - known)), fmt_size(du.free), fmt_size(du.total)))
            self.text(self.f_small, legend, self.c["dim"], topleft=(bar.left, bar.bottom + int(12 * s)))
        top = bar.bottom + int(70 * s)
        lst = pygame.Rect(area.left, top, area.width - int(20 * s), self.H - top - int(90 * s))
        rh = int(96 * s)
        visible = max(1, lst.height // rh)
        sc = self.rows_scroll.get("sto", 0)
        if self.sto_i < sc:
            sc = self.sto_i
        elif self.sto_i >= sc + visible:
            sc = self.sto_i - visible + 1
        self.rows_scroll["sto"] = sc
        off = round(self.ease("sto.scroll", sc * rh))
        biggest = max([size_total(g) for g in games] + [1])

        def cell(i):
            return pygame.Rect(lst.left, lst.top + i * rh, lst.width, rh - int(10 * s))
        clip = pygame.Rect(lst.left - int(4 * s), lst.top, lst.width + int(8 * s), visible * rh)
        self.screen.set_clip(clip)
        for i in range(len(games)):
            r = cell(i).move(0, -off)
            if clip.top - rh < r.top < clip.bottom:
                self.rr(self.c["row"], r, 10, alpha=200)
        if games and not (self.viewer_open or self.qam_open or self.confirm):
            hr = self.ease_rect("sto.hl", cell(self.sto_i)).move(0, -off)
            self.rr(self.c["focus"], hr, 10)
            pygame.draw.rect(self.screen, self.c["accent"],
                             (hr.left, hr.top + int(12 * s), int(5 * s), hr.height - int(24 * s)),
                             border_radius=int(3 * s))
        for i, g in enumerate(games):
            r = cell(i).move(0, -off)
            if not (clip.top - rh < r.top < clip.bottom):
                continue
            ic = int(64 * s)
            img = self.art(g, ic, ic, self.R(8))
            icr = pygame.Rect(r.left + int(18 * s), r.centery - ic // 2, ic, ic)
            if img:
                self.screen.blit(img, icr)
            else:
                self.rr(self.c["off"], icr, 8)
            lx = icr.right + int(22 * s)
            self.text(self.f_row, self.fit(self.f_row, g.title, int(r.width * 0.42)), self.c["text"],
                      topleft=(lx, r.top + int(12 * s)))
            if g.sizes:
                parts = [t('jeu {}', fmt_size(g.sizes['jeu']))]
                if g.sizes.get("sauvegardes"):
                    parts.append(t('sauvegardes {}', fmt_size(g.sizes['sauvegardes'])))
                if g.sizes.get("captures"):
                    parts.append(t('captures {}', fmt_size(g.sizes['captures'])))
                sub = source_of(g).label(g)
                sub += "  ·  " + "  ·  ".join(parts)
                tot = size_total(g)
                bw = int(r.width * 0.28)
                track = pygame.Rect(r.right - int(200 * s) - bw, r.centery - int(5 * s), bw, int(10 * s))
                self.rr(self.c["off"], track, 5)
                self.rr(self.c["accent"], pygame.Rect(track.left, track.top, max(track.height,
                        int(bw * tot / biggest)), track.height), 5)
                self.text(self.f_rowb, fmt_size(tot), self.c["text"], midright=(r.right - int(28 * s), r.centery))
            else:
                sub = t('Calcul de la taille…')
            self.text(self.f_small, sub, self.c["dim"], topleft=(lx, r.top + int(50 * s)))
        self.screen.set_clip(None)
        if not games:
            self.text(self.f_row, t('Aucun jeu'), self.c["dim"], topleft=(lst.left, lst.top))
        if not (self.viewer_open or self.qam_open or self.confirm):
            self.hints([("A", t('Détails')), ("Y", t('Jouer')), ("B", t('Retour'))])
