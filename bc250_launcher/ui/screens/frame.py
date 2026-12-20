"""Image complète : fond, barre latérale, contenu, panneaux, fondus."""
import time

import pygame

from ...ui.constants import FADE_S, PAGES
from ...ui.anim import smooth
from ...i18n import t


class FrameMixin:
    # ------------------------------------------------------------ écrans
    def draw(self):
        now = self.clock()
        if self.blanked:
            if not self.wlopm:            # pas de wlopm : écran noir à défaut d'extinction
                self.display.fill((0, 0, 0))
                pygame.display.flip()
            return
        self.frame += 1
        self.animating = False
        key = self.view_key()
        if key != self.vkey:
            if self.vkey is not None and self.anim_on():
                self.fade_from = self.screen.copy()     # image précédente, pour le fondu
                self.fade_t0 = now
            self.vkey = key
        self.screen.blit(self.bg, (0, 0))
        if self.look["background"] == "game" and self.state == "menu" and not self.game_open:
            self.draw_backdrop()
        if self.state != "menu":
            self.draw_running()
        else:
            if self.game_open:
                self.draw_game()
            elif self.storage_open:
                self.draw_storage()
            elif self.apps_open:
                self.draw_apps()
            elif self.look_open:
                self.draw_look()
            else:
                self.draw_main()
            if self.viewer_open:
                self.draw_viewer()
            shown = self.ease("qam", int(560 * self.s) if self.qam_open else 0, 22)
            if shown > 0:
                self.draw_qam(shown)
            if self.confirm:
                self.draw_confirm()
        if self.fade_from is not None:
            k = (now - self.fade_t0) / FADE_S
            if k >= 1:
                self.fade_from = None
            else:
                self.fade_from.set_alpha(int(255 * (1 - smooth(k))))
                self.screen.blit(self.fade_from, (0, 0))
                self.animating = True
        if self.message and now < self.message_until:
            s = self.s
            img = self.f_small.render(self.message, True, self.c["text"])
            r = img.get_rect(midtop=(self.W // 2, int(36 * s))).inflate(int(44 * s), int(22 * s))
            self.rr(self.c["panel"], r, 14, alpha=240)
            self.rr(self.c["accent"], r, 14, width=max(1, int(2 * s)))
            self.screen.blit(img, img.get_rect(center=r.center))
        if self.ox or self.oy:                # marge TV : bord noir autour de l'image
            self.display.fill((0, 0, 0))
        self.display.blit(self.screen, (self.ox, self.oy))
        pygame.display.flip()

    def draw_backdrop(self):
        """Retouche « Fond : image du jeu » : illustration floutée du dernier jeu joué derrière chaque page."""
        recent = self.recent_games()
        img = self.art(recent[0], self.W, self.H, blur=True, wide=True) if recent else None
        if img:
            self.screen.blit(img, (0, 0))
            self.rr(self.c["bg"], pygame.Rect(0, 0, self.W, self.H), 0, alpha=200)

    def draw_sidebar(self):
        s = self.s
        w = int(310 * s)
        self.rr(self.c["bg"], pygame.Rect(0, 0, w, self.H), 0, alpha=200)
        self.text(self.f_h2, "BC-250", self.c["text"], topleft=(int(40 * s), int(48 * s)))
        y0, step = int(140 * s), int(74 * s)

        def item(i):
            return pygame.Rect(int(18 * s), y0 + i * step, w - int(36 * s), int(64 * s))
        if self.focus == "side" and not self.any_overlay():
            self.rr(self.c["focus"], self.ease_rect("side.hl", item(self.side_i)), 10)
        act = item([p[0] for p in PAGES].index(self.page))
        ay = self.ease("side.act", act.top)
        pygame.draw.rect(self.screen, self.c["accent"],
                         (act.left, round(ay) + int(14 * s), int(5 * s), act.height - int(28 * s)),
                         border_radius=int(3 * s))
        for i, (pid, label, icon) in enumerate(PAGES):
            r = item(i)
            active = pid == self.page
            focused = self.focus == "side" and not self.any_overlay() and i == self.side_i
            col = self.c["text"] if (active or focused) else self.c["dim"]
            self.text(self.f_icon, icon, col, center=(r.left + int(44 * s), r.centery))
            self.text(self.f_rowb if active else self.f_row, t(label), col, midleft=(r.left + int(80 * s), r.centery))
            if pid == "settings" and self.upd["status"] == "available" and self.upd.get("mastag"):
                pygame.draw.circle(self.screen, self.c["accent"], (r.right - int(26 * s), r.centery), int(7 * s))
            if pid == "bc250" and self.bc.data.get("warning"):         # noyau BC-250 absent, paramètres ignorés
                pygame.draw.circle(self.screen, self.c["warn"], (r.right - int(26 * s), r.centery), int(7 * s))
        # bas de la barre : heure, IP, OBS
        lines = []                     # retouche « Barre latérale épurée » : heure et adresse facultatives
        if self.look["sidebar_clock"]:
            lines.append((self.f_h1, time.strftime("%H:%M"), self.c["text"], int(62 * s)))
        if self.look["sidebar_ip"]:
            lines.append((self.f_small, f"SSH  {self.ip}", self.c["dim"], int(46 * s)))
        by = self.H - int(82 * s) - sum(h for *_, h in lines)
        for font, txt, col, h in lines:
            self.text(font, txt, col, topleft=(int(40 * s), by))
            by += h
        if self.obs_on:
            pygame.draw.circle(self.screen, (230, 60, 60), (int(48 * s), by), int(7 * s))
            self.text(self.f_small, "OBS / NDI", self.c["text"], midleft=(int(64 * s), by))

    def draw_main(self):
        {"home": self.draw_home, "library": self.draw_library,
         "captures": self.draw_captures, "settings": self.draw_settings,
         "bc250": self.draw_bc250}[self.page]()
        self.draw_sidebar()
        if not self.any_overlay():
            if self.focus == "side":
                self.hints([("A", t('Ouvrir')), ("OPT", t('Accès rapide'))])
            else:
                self.hints({
                    "home": [("A", t('Choisir')), ("Y", t('Jouer')), ("OPT", t('Accès rapide'))],
                    "library": [("L1R1", t('Filtre')), ("A", t('Détails')), ("Y", t('Jouer')), ("OPT", t('Accès rapide'))],
                    "captures": [("A", t('Voir')), ("X", t('Supprimer')), ("OPT", t('Accès rapide'))],
                    "settings": [("A", t('Changer')), ("OPT", t('Accès rapide'))],
                    "bc250": [("A", t('Choisir')), ("+", t('Changer')), ("OPT", t('Accès rapide'))],
                }[self.page])
