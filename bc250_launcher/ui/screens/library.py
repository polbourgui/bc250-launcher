"""Écran Bibliothèque."""
import pygame

from ...i18n import t


class LibraryMixin:
    def lib_grid(self):
        """Grille de la bibliothèque d'après les retouches : (largeur, hauteur, écart, colonnes, hauteur de ligne)."""
        s = self.s
        base = int(230 * s * self.look["tile_size"])
        if self.look["tile_shape"] == "portrait":       # boîte 2:3
            w = int(base * 0.8)
            h = int(w * 1.5)
        else:
            w = h = base
        gap = int(28 * s)
        cols = self.grid_cols(w, gap, self.content_rect().width)
        rowh = h + (self.f_small.get_height() + int(36 * s) if self.look["captions"] else int(32 * s))
        return w, h, gap, cols, rowh

    # -- bibliothèque
    def draw_library(self):
        s = self.s
        area = self.content_rect()
        self.text(self.f_h1, t('Bibliothèque'), self.c["text"], topleft=(area.left, int(48 * s)))
        self.lib_filter_id()
        x0 = area.left + int(330 * s)
        chips, x = [], x0
        for i, (_, label) in enumerate(self.lib_filters()):
            sel = i == self.lib_filter
            img = self.f_rowb.render(t(label), True, self.label_color(self.c["accent"]) if sel else self.c["dim"])
            chips.append((pygame.Rect(x, int(54 * s), img.get_width() + int(40 * s), int(50 * s)), img, sel))
            x = chips[-1][0].right + int(12 * s)
        # trop de filtres pour la largeur : la rangée défile pour garder le filtre choisi visible
        room = area.right - x0
        sel_r = chips[self.lib_filter][0]
        shift = 0
        if x - x0 > room:
            shift = max(0, min(sel_r.centerx - x0 - room // 2, x - int(12 * s) - x0 - room))
        shift = round(self.ease("lib.chips", shift))
        clip = self.screen.get_clip()
        self.screen.set_clip(pygame.Rect(x0, 0, room, int(120 * s)))
        for r, img, sel in chips:
            r = r.move(-shift, 0)
            self.rr(self.c["accent"] if sel else self.c["row"], r, 25, alpha=255 if sel else 180)
            self.screen.blit(img, img.get_rect(center=r.center))
        self.screen.set_clip(clip)
        if x - x0 <= room - int(80 * s):
            self.text(self.f_tiny, self.bname("L1/R1"), self.c["dim"], midleft=(x + int(8 * s), int(79 * s)))
        games = self.library_games()
        if not games:
            self.text(self.f_row, t('Aucun jeu dans cette catégorie'), self.c["dim"], center=area.center)
            return
        tw, th, gap, cols, rowh = self.lib_grid()
        visible = max(1, area.height // rowh)
        self.lib_i = min(self.lib_i, len(games) - 1)
        row_i = self.lib_i // cols
        if row_i < self.lib_scroll:
            self.lib_scroll = row_i
        elif row_i >= self.lib_scroll + visible:
            self.lib_scroll = row_i - visible + 1
        off = round(self.ease("lib.scroll", self.lib_scroll * rowh))

        def cell(i):
            r_, c_ = divmod(i, cols)
            return pygame.Rect(area.left + c_ * (tw + gap), area.top + int(20 * s) + r_ * rowh, tw, th)
        clip = pygame.Rect(0, area.top - int(4 * s), self.W, area.height + int(20 * s))
        self.screen.set_clip(clip)
        foc = self.focus == "content" and not self.any_overlay()
        zoom = foc and self.look["focus"] == "zoom"
        if foc:
            self.focus_mark("lib.halo", cell(self.lib_i).move(0, -off))
        caps = self.look["captions"]
        for i, g in enumerate(games):
            rect = cell(i).move(0, -off)
            if rect.bottom < clip.top - int(60 * s) or rect.top > clip.bottom or (zoom and i == self.lib_i):
                continue
            self.tile(g, rect, foc and i == self.lib_i, caption=caps, halo=False)
        if zoom:
            self.tile_zoom("lib.zoom", games[self.lib_i], cell(self.lib_i).move(0, -off), caption=caps)
        self.screen.set_clip(None)
        if not caps and foc:                      # titres masqués : celui du jeu choisi, en bandeau sur sa jaquette
            r = cell(self.lib_i).move(0, -off)
            title = self.fit(self.f_small, games[self.lib_i].title, r.w - int(20 * s))
            band = pygame.Rect(0, 0, self.f_small.size(title)[0] + int(24 * s), self.f_small.get_height() + int(10 * s))
            band.midbottom = (r.centerx, r.bottom - int(10 * s))
            self.rr(self.c["bg"], band, 10, alpha=215)
            self.text(self.f_small, title, self.c["text"], center=band.center)
