"""Images des jeux : jaquettes, bannières, vignettes (chargées progressivement)."""
import pygame


class AssetsMixin:
    # ------------------------------------------------------------ images
    def _load(self, path):
        try:
            return pygame.image.load(path).convert()
        except (pygame.error, FileNotFoundError):
            return None

    def cover(self, path, w, h, radius=0, blur=False):
        """Image recadrée pour remplir w×h (cache)."""
        key = ("cover", path, w, h, radius, blur)
        if key in self.img_cache:
            return self.img_cache[key]
        img = self._load(path) if path else None
        if img is None:
            self.img_cache[key] = None
            return None
        iw, ih = img.get_size()
        sc = max(w / iw, h / ih)
        img = pygame.transform.smoothscale(img, (max(1, int(iw * sc) + 1), max(1, int(ih * sc) + 1)))
        x, y = (img.get_width() - w) // 2, (img.get_height() - h) // 3
        img = img.subsurface(pygame.Rect(max(0, x), max(0, y), w, h)).copy()
        if blur:
            small = pygame.transform.smoothscale(img, (max(1, w // 24), max(1, h // 24)))
            img = pygame.transform.smoothscale(small, (w, h))
        if radius:
            img = img.convert_alpha()
            mask = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
            img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        if len(self.img_cache) > 80:
            self.img_cache.clear()
        self.img_cache[key] = img
        return img

    def icon_tile(self, path, w, h, radius=0):
        """Icône d'appli centrée sur un fond uni (pas recadrée : les icônes ont de la transparence)."""
        key = ("icon", path, w, h, radius, self.c["row"])
        if key in self.img_cache:
            return self.img_cache[key]
        try:
            ic = pygame.image.load(path).convert_alpha()
        except (pygame.error, FileNotFoundError):
            self.img_cache[key] = None
            return None
        side = int(min(w, h) * 0.56)
        sc = side / max(ic.get_size())
        ic = pygame.transform.smoothscale(ic, (max(1, int(ic.get_width() * sc)), max(1, int(ic.get_height() * sc))))
        img = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(img, self.c["row"], img.get_rect(), border_radius=radius)
        img.blit(ic, ic.get_rect(center=(w // 2, h // 2)))
        self.img_cache[key] = img
        return img

    def art(self, g, w, h, radius=0, blur=False, wide=False):
        """Illustration d'un jeu : large (hero) si demandé et disponible, sinon vignette."""
        if not g:
            return None
        if getattr(g, "art_fit", "cover") == "contain":
            return None if (wide or blur or not g.icon_path) else self.icon_tile(g.icon_path, w, h, radius)
        path = (g.hero_path or g.icon_path) if wide else (g.icon_path or g.hero_path)
        return self.cover(path, w, h, radius, blur)

    def thumb(self, path, w, h):
        key = (path, w, h)
        if key in self.thumb_cache:
            return self.thumb_cache[key]
        if key not in self.thumb_queue:
            self.thumb_queue.append(key)
        return None

    def load_thumbs(self, budget=2):
        """Quelques miniatures par image, pour ne pas figer l'interface."""
        while self.thumb_queue and budget:
            path, w, h = self.thumb_queue.pop(0)
            img = self.cover(path, w, h, int(10 * self.s))
            self.thumb_cache[(path, w, h)] = img
            self.img_cache.pop(("cover", path, w, h, int(10 * self.s), False), None)
            budget -= 1
            if len(self.thumb_cache) > 200:
                self.thumb_cache.clear()
