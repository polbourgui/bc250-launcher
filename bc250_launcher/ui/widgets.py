"""Briques de dessin : textes, rectangles arrondis, tuiles, glyphes, aides."""
import pygame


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

    def rr(self, color, rect, radius=12, width=0, alpha=255):
        radius = int(radius * self.s)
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
        pygame.draw.circle(self.screen, (255, 255, 255), (r.right - h // 2 if on else r.left + h // 2, r.centery), knob)

    def glyph(self, label, x, cy):
        s = self.s
        btn, txt = label
        rad = int(16 * s)
        if len(btn) > 2:
            r = pygame.Rect(0, 0, self.f_tiny.size(btn)[0] + int(16 * s), 2 * rad)
            r.midleft = (x, cy)
            pygame.draw.rect(self.screen, self.c["text"], r, border_radius=rad)
            self.text(self.f_tiny, btn, self.c["bg"], center=r.center)
            x2 = r.right
        else:
            pygame.draw.circle(self.screen, self.c["text"], (x + rad, cy), rad)
            self.text(self.f_tiny, btn, self.c["bg"], center=(x + rad, cy))
            x2 = x + 2 * rad
        r = self.text(self.f_small, txt, self.c["text"], midleft=(x2 + int(10 * s), cy))
        return r.right + int(34 * s)

    def hints(self, items):
        s = self.s
        bar = pygame.Rect(0, self.H - int(66 * s), self.W, int(66 * s))
        self.rr(self.c["bg"], bar, 0, alpha=230)
        widths = 0
        for btn, txt in items:
            bw = (self.f_tiny.size(btn)[0] + int(16 * s)) if len(btn) > 2 else int(32 * s)
            widths += bw + int(10 * s) + self.f_small.size(txt)[0] + int(34 * s)
        x = self.W - int(40 * s) - widths
        for it in items:
            x = self.glyph(it, x, bar.centery)

    def badge(self, game, x, cy, label=None):
        s = self.s
        label = label or ("STEAM" if game.kind in ("steam", "steamui") else "PS5")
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
        img = self.art(g, rect.w, rect.h, int(12 * s))
        if img:
            self.screen.blit(img, rect)
        else:
            self.rr(self.c["row"], rect, 12)
            label = "Steam" if g.kind == "steamui" else g.title
            for k, line in enumerate(self.wrap(self.f_rowb, label, rect.w - int(24 * s))[:3]):
                self.text(self.f_rowb, line, self.c["text"],
                          midtop=(rect.centerx, rect.top + int(30 * s) + k * int(34 * s)))
        if caption:
            col = self.c["text"] if focused else self.c["dim"]
            self.text(self.f_small, self.fit(self.f_small, g.title, rect.w), col,
                      midtop=(rect.centerx, rect.bottom + int(12 * s)))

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
