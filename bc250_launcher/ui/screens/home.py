"""Écran Accueil."""
import pygame

from ...system.stats import game_key
from ...ui.fmt import fmt_ago, fmt_playtime
from ...modules.save_info import save_info
from ...i18n import t


class HomeMixin:
    # -- accueil
    def draw_home(self):
        s = self.s
        area = self.content_rect()
        recent = self.recent_games()
        if not recent:
            self.text(self.f_h2, t('Aucun jeu trouvé'), self.c["text"], center=area.center)
            self.text(self.f_small, t('Ajoute un jeu dans {} puis Réglages → Actualiser', self.dirs_label("kyty").split(", ")[0]),
                      self.c["dim"], center=(area.centerx, area.centery + int(50 * s)))
            return
        g = recent[0]
        # fond : illustration floutée du jeu mis en avant
        bgimg = self.art(g, self.W, self.H, blur=True, wide=True)
        if bgimg:
            self.screen.blit(bgimg, (0, 0))
            self.rr(self.c["bg"], pygame.Rect(0, 0, self.W, self.H), 0, alpha=170)
        st = self.stats.get(game_key(g))
        hero = pygame.Rect(area.left, int(70 * s), area.width, int(560 * s))
        img = self.art(g, hero.w, hero.h, self.R(18), wide=True)
        if img:
            self.screen.blit(img, hero)
        else:
            self.rr(self.c["panel"], hero, 18)
        # voile à gauche pour le texte
        vkey = ("veil", hero.size)
        veil = self.img_cache.get(vkey)
        if veil is None:
            veil = pygame.Surface(hero.size, pygame.SRCALPHA)
            for x in range(0, hero.w, 4):
                a = int(225 * max(0.0, 1 - x / (hero.w * 0.62)))
                pygame.draw.rect(veil, (*self.c["bg"], a), (x, 0, 4, hero.h))
            mask = pygame.Surface(hero.size, pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=self.R(18))
            veil.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            self.img_cache[vkey] = veil
        self.screen.blit(veil, hero)
        x = hero.left + int(48 * s)
        self.text(self.f_tiny, t('REPRENDRE') if st["last"] else t('À DÉCOUVRIR'), self.c["accent"],
                  topleft=(x, hero.top + int(44 * s)))
        tr = self.text(self.f_hero, self.fit(self.f_hero, g.title, int(hero.w * 0.6)), self.c["text"], True,
                       topleft=(x, hero.top + int(74 * s)))
        self.badge(g, tr.right + int(18 * s), tr.centery)
        y = tr.bottom + int(18 * s)
        line = (t('{} de jeu  ·  dernière session {}', fmt_playtime(st['total']), fmt_ago(st['last']))
                if st["total"] else t('Pas encore joué depuis ce menu'))
        self.text(self.f_row, line, self.c["text"], True, topleft=(x, y))
        y += int(46 * s)
        info = save_info(g)
        if info:
            self.text(self.f_small, t('SAUVEGARDE · {}', fmt_ago(info['date']).upper()), self.c["dim"], True,
                      topleft=(x, y))
            y += int(32 * s)
            if info["quest"]:
                self.text(self.f_rowb, self.fit(self.f_rowb, info["quest"], int(hero.w * 0.55)),
                          self.c["text"], True, topleft=(x, y))
        # boutons
        by = hero.bottom - int(110 * s)
        play = pygame.Rect(x, by, int(260 * s), int(72 * s))
        det = pygame.Rect(play.right + int(18 * s), by, int(220 * s), int(72 * s))
        for k, (r, label) in enumerate(((play, t('▶  Jouer')), (det, t('Détails')))):
            base = self.c["accent"] if k == 0 else self.c["row"]
            self.rr(base, r, 12, alpha=255 if k == 0 else 220)
            self.text(self.f_h2, label, self.label_color(base) if k == 0 else self.c["text"], center=r.center)
        if self.focus == "content" and self.home_row == 0 and not self.any_overlay():
            ring = self.ease_rect("home.btn", (play, det)[self.home_btn].inflate(int(8 * s), int(8 * s)))
            self.rr(self.c["text"], ring, 15, width=max(2, int(3 * s)))
        # rangée des récents
        row = recent[1:]
        if row:
            ry = hero.bottom + int(36 * s)
            self.section(t('Récemment joués'), area.left, ry)
            size, gap = int(190 * s), int(24 * s)
            start = max(0, self.home_col - (area.width // (size + gap)) + 1) if self.home_row == 1 else 0
            off = round(self.ease("home.row", start * (size + gap)))
            foc_row = self.focus == "content" and self.home_row == 1 and not self.any_overlay()

            def cell(i):
                return pygame.Rect(area.left + i * (size + gap), ry + int(40 * s), size, size)
            self.screen.set_clip(pygame.Rect(area.left - int(10 * s), 0, self.W, self.H))
            zoom = foc_row and self.look["focus"] == "zoom"
            if foc_row:
                self.focus_mark("home.halo", cell(self.home_col).move(-off, 0))
            for i in range(len(row)):
                r = cell(i).move(-off, 0)
                if r.right < area.left - size or r.left > self.W or (zoom and i == self.home_col):
                    continue
                self.tile(row[i], r, foc_row and i == self.home_col, caption=False, halo=False)
            if zoom:
                self.tile_zoom("home.zoom", row[self.home_col], cell(self.home_col).move(-off, 0), caption=False)
            self.screen.set_clip(None)
            if self.home_row == 1 and self.focus == "content":
                g2 = row[self.home_col]
                st2 = self.stats.get(game_key(g2))
                extra = f"  ·  {fmt_playtime(st2['total'])}" if st2["total"] else ""
                self.text(self.f_small, g2.title + extra, self.c["text"],
                          topleft=(area.left, ry + int(40 * s) + size + int(14 * s)))
