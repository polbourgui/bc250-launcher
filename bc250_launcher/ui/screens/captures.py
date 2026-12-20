"""Écrans Captures et visionneuse."""
import os

import pygame
from ...i18n import t


class CapturesMixin:
    # -- captures
    def draw_capture_grid(self, caps, area, sel, focused, w, gap, scroll_attr):
        s = self.s
        h = w * 9 // 16
        cols = self.grid_cols(w, gap, area.width)
        rowh = h + gap + int(30 * s)
        visible = max(1, area.height // rowh)
        row_i = sel // cols
        scroll = getattr(self, scroll_attr)
        if row_i < scroll:
            scroll = row_i
        elif row_i >= scroll + visible:
            scroll = row_i - visible + 1
        setattr(self, scroll_attr, scroll)
        off = round(self.ease(scroll_attr + ".scroll", scroll * rowh))

        def cell(i):
            r_, c_ = divmod(i, cols)
            return pygame.Rect(area.left + c_ * (w + gap), area.top + r_ * rowh, w, h)
        clip = pygame.Rect(0, area.top - int(6 * s), self.W, area.height + int(12 * s))
        self.screen.set_clip(clip)
        if focused:
            self.rr(self.c["accent"], self.ease_rect(scroll_attr + ".halo", cell(sel)).move(0, -off)
                    .inflate(int(10 * s), int(10 * s)), 14)
        for i, path in enumerate(caps):
            rect = cell(i).move(0, -off)
            if rect.bottom < clip.top - rowh or rect.top > clip.bottom:
                continue
            img = self.thumb(path, w, h)
            if img:
                self.screen.blit(img, rect)
            else:
                self.rr(self.c["row"], rect, 10)
            game_name = os.path.basename(os.path.dirname(path))
            date = os.path.splitext(os.path.basename(path))[0]
            self.text(self.f_tiny, self.fit(self.f_tiny, f"{game_name}  ·  {date}", w), self.c["dim"],
                      topleft=(rect.left, rect.bottom + int(8 * s)))
        self.screen.set_clip(None)

    def draw_captures(self):
        s = self.s
        area = self.content_rect()
        self.text(self.f_h1, t("Captures"), self.c["text"], topleft=(area.left, int(48 * s)))
        self.text(self.f_small, t('{} capture(s)  ·  en jeu : bouton {}', len(self.captures_all), self.bname("BACK")), self.c["dim"],
                  topleft=(area.left + int(260 * s), int(64 * s)))
        if not self.captures_all:
            self.text(self.f_h2, t("Aucune capture pour l'instant"), self.c["text"], center=area.center)
            self.text(self.f_small, t('Pendant une partie PS5, appuie sur {} (le bouton de partage).', self.bname("BACK")),
                      self.c["dim"], center=(area.centerx, area.centery + int(48 * s)))
            return
        self.cap_i = min(self.cap_i, len(self.captures_all) - 1)
        self.draw_capture_grid(self.captures_all, area, self.cap_i, self.focus == "content",
                               int(360 * s), int(24 * s), "cap_scroll")

    # -- visionneuse
    def draw_viewer(self):
        s = self.s
        self.screen.fill((0, 0, 0))
        if not self.viewer_list:
            return
        path = self.viewer_list[self.viewer_i]
        key = ("view", path)
        img = self.img_cache.get(key)
        if img is None:
            raw = self._load(path)
            if raw:
                iw, ih = raw.get_size()
                sc = min(self.W / iw, self.H / ih)
                img = pygame.transform.smoothscale(raw, (int(iw * sc), int(ih * sc)))
                self.img_cache[key] = img
        if img:
            self.screen.blit(img, img.get_rect(center=(self.W // 2, self.H // 2)))
        top = pygame.Rect(0, 0, self.W, int(80 * s))
        self.rr((0, 0, 0), top, 0, alpha=150)
        name = os.path.basename(os.path.dirname(path))
        date = os.path.splitext(os.path.basename(path))[0]
        self.text(self.f_rowb, f"{name}  ·  {date}", (255, 255, 255), midleft=(int(40 * s), top.centery))
        self.text(self.f_row, f"{self.viewer_i + 1} / {len(self.viewer_list)}", (200, 200, 200),
                  midright=(self.W - int(40 * s), top.centery))
        if not (self.qam_open or self.confirm):
            self.hints([("+", t('Précédente / suivante')), ("X", t('Supprimer')), ("B", t('Retour'))])
