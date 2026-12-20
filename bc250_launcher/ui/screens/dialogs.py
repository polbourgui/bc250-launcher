"""Confirmations et écran « en cours de jeu »."""
import pygame

from ...system.stats import game_key
from ...ui.fmt import fmt_clock, short_ver
from ...ui.constants import CONFIRM_LABELS


class DialogsMixin:
    # -- confirmation
    def draw_confirm(self):
        s = self.s
        self.rr((0, 0, 0), pygame.Rect(0, 0, self.W, self.H), 0, alpha=170)
        lines = []
        if self.confirm == "update":
            u = self.upd
            lines = [f"{n}   {short_ver(a)}  →  {short_ver(b)}" for n, a, b in u.get("mastag", [])[:5]]
            if len(u.get("mastag", [])) > 5:
                lines.append(f"… et {len(u['mastag']) - 5} autre(s) paquet(s) de MastaG")
            if u.get("others"):
                lines.append(f"+ {u['others']} autre(s) paquet(s) du système (mise à jour complète)")
            lines.append("Instantané Snapper d'abord. Ne pas éteindre pendant l'installation.")
        box = pygame.Rect(0, 0, int(980 * s) if lines else int(680 * s), int(270 * s) + len(lines) * int(36 * s))
        box.center = (self.W // 2, self.H // 2)
        self.rr(self.c["panel"], box, 16)
        self.text(self.f_h2, CONFIRM_LABELS.get(self.confirm, self.confirm) + " ?", self.c["text"],
                  center=(box.centerx, box.top + int(80 * s)))
        y = box.top + int(130 * s)
        for i, line in enumerate(lines):
            col = self.c["dim"] if i == len(lines) - 1 else self.c["text"]
            self.text(self.f_small, self.fit(self.f_small, line, box.width - int(80 * s)), col,
                      midtop=(box.centerx, y))
            y += int(36 * s)
        x = box.centerx - int(150 * s)
        x = self.glyph(("A", "Oui"), x, box.bottom - int(70 * s))
        self.glyph(("B", "Non"), x + int(40 * s), box.bottom - int(70 * s))

    def draw_running(self):
        s = self.s
        g = self.current
        bgimg = self.art(g, self.W, self.H, blur=True, wide=True) if g else None
        if bgimg:
            self.screen.blit(bgimg, (0, 0))
            self.rr(self.c["bg"], pygame.Rect(0, 0, self.W, self.H), 0, alpha=150)
        panel = pygame.Rect(0, 0, int(1000 * s), int(380 * s))
        panel.center = (self.W // 2, self.H // 2)
        self.rr(self.c["panel"], panel, 22, alpha=235)
        ic = self.art(g, int(220 * s), int(220 * s), int(16 * s)) if g else None
        icr = pygame.Rect(panel.left + int(60 * s), panel.centery - int(110 * s), int(220 * s), int(220 * s))
        if ic:
            self.screen.blit(ic, icr)
        else:
            self.rr(self.c["row"], icr, 16)
        tx = icr.right + int(48 * s)
        title = "Steam Big Picture" if g and g.kind == "steamui" else (g.title if g else "")
        self.text(self.f_h1, self.fit(self.f_h1, title, panel.right - tx - int(40 * s)), self.c["text"],
                  topleft=(tx, panel.top + int(80 * s)))
        msg = {"prelaunch": "Fermeture de Steam…", "starting": "Lancement…", "running": "En jeu",
               "quitting": "Fermeture…"}[self.state]
        if self.state == "running" and g:
            if g.kind == "steamui":
                tracked = [x.title for x in self.games if x.kind == "steam" and x.appid in self.steam_tracked]
                msg = f"En jeu : {tracked[0]}" if tracked else "Steam ouvert"
            else:
                msg = f"En jeu  ·  {fmt_clock(self.stats.session_time(game_key(g)))}"
        self.text(self.f_h2, msg, self.c["accent"], topleft=(tx, panel.top + int(150 * s)))
        if self.state == "running":
            y = panel.top + int(220 * s)
            if g and g.kind == "ps5":
                lines = ["Maintenir PS + Create 2 s : quitter le jeu", "Create : capture d'écran"]
            elif g and g.kind == "steamui":
                lines = ["Quitte Steam pour revenir (ou PS + Select 2 s)"]
            else:
                lines = ["Maintenir PS + Select 2 s : quitter le jeu"]
            for line in lines:
                self.text(self.f_small, line, self.c["dim"], topleft=(tx, y))
                y += int(36 * s)
