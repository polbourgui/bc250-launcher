"""Animations : interpolation en pixels et fondus."""
import math

import pygame


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class AnimMixin:
    # ------------------------------------------------------------ animations
    def anim_on(self):
        return self.conf.get("anim", True)

    def ease(self, key, target, speed=18.0):
        """Rapproche doucement une valeur de sa cible. Repart de la cible si la clé n'a pas servi
        à l'image précédente (écran qui réapparaît) ou si les animations sont coupées."""
        prev = self.anim.get(key)
        if prev is None or prev[1] < self.frame - 1 or not self.anim_on():
            self.anim[key] = (target, self.frame)
            return target
        cur = prev[0] + (target - prev[0]) * (1 - math.exp(-speed * self.dt))
        if abs(target - cur) < 0.6:
            cur = target
        else:
            self.animating = True
        self.anim[key] = (cur, self.frame)
        return cur

    def ease_rect(self, key, rect, speed=20.0):
        return pygame.Rect(round(self.ease(key + ".x", rect.x, speed)), round(self.ease(key + ".y", rect.y, speed)),
                           round(self.ease(key + ".w", rect.w, speed)), round(self.ease(key + ".h", rect.h, speed)))
