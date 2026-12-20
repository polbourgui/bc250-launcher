"""Briques de dessin : textes, rectangles arrondis, tuiles, glyphes, aides."""
import pygame

from .glyphs import SHAPES, label as glyph_label
from ..sources import source_of
from .constants import PLATFORM_COLORS
from ..i18n import t


class WidgetsMixin:
    # ------------------------------------------------------------ primitives de dessin
    def text(self, font, s, color, shadow=False, **pos):
        img = font.render(s, True, color)
        r = img.get_rect(**pos)
        if shadow:
            sh = font.render(s, True, (0, 0, 0))
            sh.set_alpha(150)
            o = max(1, int(3 * self.s))
            self.screen.blit(sh, r.move(o, o))
        self.screen.blit(img, r)
        return r

    def fit(self, font, s, width):
        if font.size(s)[0] <= width:
            return s
        while s and font.size(s + "…")[0] > width:
            s = s[:-1]
        return s + "…"

    def R(self, px):
        """Rayon d'arrondi en pixels : échelle de l'écran × retouche « Coins »."""
        return int(px * self.s * self.look["radius"])

    def rr(self, color, rect, radius=12, width=0, alpha=255):
        radius = self.R(radius)
        if alpha >= 255:
            pygame.draw.rect(self.screen, color, rect, width, border_radius=radius)
            return
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(surf, (*color, alpha), surf.get_rect(), width, border_radius=radius)
        self.screen.blit(surf, rect)

    def label_color(self, bg):
        return (20, 20, 24) if sum(bg) > 450 else (255, 255, 255)

    def toggle(self, on, right, cy):
        s = self.s
        w, h = int(64 * s), int(34 * s)
        r = pygame.Rect(0, 0, w, h)
        r.midright = (right, cy)
        pygame.draw.rect(self.screen, self.c["accent"] if on else self.c["off"], r, border_radius=h // 2)
        knob = h // 2 - int(4 * s)
        knob_col = self.c["bg"] if on and sum(self.c["accent"]) > 600 else (255, 255, 255)   # accent clair (PS5)
        pygame.draw.circle(self.screen, knob_col, (r.right - h // 2 if on else r.left + h // 2, r.centery), knob)

    def play_label(self, rect, color, font=None):
        """« ▶ Jouer » centré dans un bouton : triangle dessiné (pas de glyphe ▶, absent ou en emoji selon les polices)."""
        font = font or self.f_h2
        s = self.s
        label = t("Jouer")
        h = int(font.get_height() * 0.62)
        tri_w, gap = int(h * 0.9), int(14 * s)
        x = rect.centerx - (tri_w + gap + font.size(label)[0]) // 2
        cy = rect.centery
        pygame.draw.polygon(self.screen, color, [(x, cy - h // 2), (x, cy + h // 2), (x + tri_w, cy)])
        self.text(font, label, color, midleft=(x + tri_w + gap, cy))

    def bname(self, btn):
        """Nom d'un bouton en toutes lettres pour les phrases (PS, Create, Guide…)."""
        return glyph_label(self.pad_family(), btn)

    def glyph_size(self, btn):
        s = self.s
        lab = glyph_label(self.pad_family(), btn)
        if lab in SHAPES or len(lab) <= 2:
            return int(32 * s)
        return self.f_tiny.size(lab)[0] + int(16 * s)

    def glyph(self, item, x, cy):
        s = self.s
        btn, txt = item
        lab = glyph_label(self.pad_family(), btn)
        rad = int(16 * s)
        ink = self.c["bg"]
        if lab in SHAPES or len(lab) <= 2:
            c = (x + rad, cy)
            pygame.draw.circle(self.screen, self.c["text"], c, rad)
            k, w = int(7 * s), max(2, int(2.6 * s))
            if btn == "+":                       # croix directionnelle
                a, b = int(9 * s), int(3 * s)
                pygame.draw.rect(self.screen, ink, (c[0] - a, c[1] - b, 2 * a, 2 * b))
                pygame.draw.rect(self.screen, ink, (c[0] - b, c[1] - a, 2 * b, 2 * a))
            elif lab == "cross":
                pygame.draw.line(self.screen, ink, (c[0] - k, c[1] - k), (c[0] + k, c[1] + k), w)
                pygame.draw.line(self.screen, ink, (c[0] - k, c[1] + k), (c[0] + k, c[1] - k), w)
            elif lab == "circle":
                pygame.draw.circle(self.screen, ink, c, k + 1, w)
            elif lab == "square":
                pygame.draw.rect(self.screen, ink, (c[0] - k, c[1] - k, 2 * k, 2 * k), w)
            elif lab == "triangle":
                pygame.draw.polygon(self.screen, ink, [(c[0], c[1] - k - 1), (c[0] - k - 1, c[1] + k - 1),
                                                       (c[0] + k + 1, c[1] + k - 1)], w)
            else:
                self.text(self.f_tiny, lab, ink, center=c)
            x2 = x + 2 * rad
        else:
            r = pygame.Rect(0, 0, self.f_tiny.size(lab)[0] + int(16 * s), 2 * rad)
            r.midleft = (x, cy)
            pygame.draw.rect(self.screen, self.c["text"], r, border_radius=rad)
            self.text(self.f_tiny, lab, ink, center=r.center)
            x2 = r.right
        r = self.text(self.f_small, txt, self.c["text"], midleft=(x2 + int(10 * s), cy))
        return r.right + int(34 * s)

    def hints(self, items):
        s = self.s
        bar = pygame.Rect(0, self.H - int(66 * s), self.W, int(66 * s))
        self.rr(self.c["bg"], bar, 0, alpha=230)
        widths = 0
        for btn, txt in items:
            widths += self.glyph_size(btn) + int(10 * s) + self.f_small.size(txt)[0] + int(34 * s)
        x = self.W - int(40 * s) - widths
        for it in items:
            x = self.glyph(it, x, bar.centery)

    def badge(self, game, x, cy, label=None):
        s = self.s
        src = source_of(game)
        label = label or (src.badge(game) if src else "")
        img = self.f_tiny.render(label, True, self.c["text"])
        r = pygame.Rect(0, 0, img.get_width() + int(20 * s), img.get_height() + int(8 * s))
        r.midleft = (x, cy)
        self.rr(self.c["focus"], r, 8, alpha=220)
        self.screen.blit(img, img.get_rect(center=r.center))
        return r

    def tile(self, g, rect, focused, caption=True, halo=True):
        """Vignette carrée d'un jeu, avec halo de sélection."""
        s = self.s
        if focused and halo:
            self.rr(self.c["accent"], rect.inflate(int(10 * s), int(10 * s)), 16)
        img = self.art(g, rect.w, rect.h, self.R(12))
        if img:
            self.screen.blit(img, rect)
        else:
            self.generated_tile(g, rect)
        if caption:
            col = self.c["text"] if focused else self.c["dim"]
            self.text(self.f_small, self.fit(self.f_small, g.title, rect.w), col,
                      midtop=(rect.centerx, rect.bottom + int(12 * s)))

    # ------------------------------------------------------------ sélection (retouche « Style de sélection »)
    def focus_mark(self, key, rect):
        """Marque derrière la jaquette choisie : fond coloré (halo) ou contour ; rien pour « agrandie »."""
        s = self.s
        style = self.look["focus"]
        if style == "zoom":
            return
        r = self.ease_rect(key, rect)
        if style == "ring":
            self.rr(self.c["accent"], r.inflate(int(20 * s), int(20 * s)), 18, width=max(2, int(4 * s)))
        else:
            self.rr(self.c["accent"], r.inflate(int(10 * s), int(10 * s)), 16)

    def tile_zoom(self, key, g, rect, caption=True):
        """Jaquette choisie en style « agrandie » : grossit doucement, ombre portée, dessinée par-dessus les autres."""
        s = self.s
        ids = self.__dict__.setdefault("zoom_ids", {})
        if ids.get(key) != g.uid:                # autre jaquette : l'agrandissement repart de zéro
            ids[key] = g.uid
            self.anim[key] = (0, self.frame)
        grow = round(self.ease(key, max(4, rect.w * 0.07), 16))
        big = rect.inflate(2 * grow, round(2 * grow * rect.h / max(1, rect.w)))
        self.rr((0, 0, 0), big.move(0, int(10 * s)), 14, alpha=110)
        surf = pygame.Surface(rect.size, pygame.SRCALPHA)
        screen, self.screen = self.screen, surf     # dessin de la tuile hors écran, puis mise à l'échelle
        try:
            self.tile(g, surf.get_rect(), True, caption=False, halo=False)
        finally:
            self.screen = screen
        self.screen.blit(pygame.transform.smoothscale(surf, big.size) if grow else surf, big)
        self.rr(self.c["text"], big.inflate(int(6 * s), int(6 * s)), 14, width=max(2, int(3 * s)))
        if caption:
            self.text(self.f_small, self.fit(self.f_small, g.title, big.w), self.c["text"],
                      midtop=(big.centerx, big.bottom + int(12 * s)))

    def generated_tile(self, g, rect):
        """Tuile d'un jeu sans image : couleur de sa plateforme, titre, nom de la plateforme."""
        s = self.s
        src = source_of(g) if g.kind not in ("steamui",) else None
        badge = src.badge(g) if src else ""
        col = PLATFORM_COLORS.get(badge) or PLATFORM_COLORS.get(src.platform if src else "") or self.c["row"]
        key = ("gen", tuple(col), rect.w, rect.h, self.R(12))
        img = self.img_cache.get(key)
        if img is None:                  # dégradé vertical (clair en haut), coins arrondis, mis en cache
            img = pygame.Surface(rect.size, pygame.SRCALPHA)
            for y in range(rect.h):
                k = 1.15 - 0.55 * y / max(1, rect.h - 1)
                img.fill([max(0, min(255, int(c * k))) for c in col[:3]] + [255], (0, y, rect.w, 1))
            mask = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=self.R(12))
            img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            self.img_cache[key] = img
        self.screen.blit(img, rect)
        label = "Steam" if g.kind == "steamui" else g.title
        for k, line in enumerate(self.wrap(self.f_rowb, label, rect.w - int(24 * s))[:3]):
            self.text(self.f_rowb, line, (245, 245, 245),
                      midtop=(rect.centerx, rect.top + int(30 * s) + k * int(34 * s)))
        if badge and badge != t("APPLI"):
            self.text(self.f_tiny, badge, (220, 220, 225), midbottom=(rect.centerx, rect.bottom - int(14 * s)))

    def wrap(self, font, text, width):
        words, lines, cur = text.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if font.size(t)[0] <= width:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def content_rect(self, full=False):
        s = self.s
        left = int(60 * s) if full else int(360 * s)
        return pygame.Rect(left, int(130 * s), self.W - left - int(60 * s), self.H - int(130 * s) - int(90 * s))

    def section(self, label, x, y):
        self.text(self.f_tiny, label.upper(), self.c["dim"], topleft=(x, y))
