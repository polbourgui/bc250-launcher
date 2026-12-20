"""Clavier virtuel à la manette (bc250-launcher --keyboard), pour Firefox et les autres applis.

Processus à part, ouvert et fermé par le launcher (PS + Triangle pendant une appli). Sa fenêtre est une fenêtre
XWayland override-redirect (SDL_X11_FORCE_OVERRIDE_REDIRECT) de type _NET_WM_WINDOW_TYPE_UTILITY : labwc l'affiche
par-dessus l'appli sans lui donner le focus (wlroots : un tel type ne « veut » pas le focus), si bien que les
touches, envoyées par `wtype` (protocole virtual-keyboard de Wayland), arrivent dans l'appli. La manette est lue en arrière-plan (comme le launcher).

Commandes (boutons logiques, nommés selon la manette dans l'aide) : croix / stick = choisir, A = taper,
X = effacer, Y = espace, L1 = majuscule, R1 = symboles, Start = Entrée, B = fermer.
"""
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time

from .config import load_menu_conf
from .i18n import lang, set_lang, t
from .ui.look import compose, load_snippets
from .ui.theme import THEME_KEYS, hex_rgb, load_themes

# (étiquette, action, largeur en unités) ; action : texte à taper, ou ("key", nom X11), "shift", "sym", "close"
BKSP, ENTER, SHIFT, SYM, SPACE, CLOSE = ("key", "BackSpace"), ("key", "Return"), "shift", "sym", ("text", " "), "close"
LEFT_K, RIGHT_K, TAB = ("key", "Left"), ("key", "Right"), ("key", "Tab")


def _row(chars):
    return [(c, ("text", c), 1) for c in chars]


def _bottom(sym_label):
    return [(sym_label, SYM, 1.5), ("@", ("text", "@"), 1), ("espace", SPACE, 4.5), ("◂", LEFT_K, 1),
            ("▸", RIGHT_K, 1), ("↵", ENTER, 2)]


LAYOUTS = {
    "fr": [_row("1234567890"), _row("azertyuiop"), _row("qsdfghjklm"),
           [("⇧", SHIFT, 1.5)] + _row("wxcvbn") + _row(",.") + [("⌫", BKSP, 1.5)], _bottom("?123")],
    "en": [_row("1234567890"), _row("qwertyuiop"), _row("asdfghjkl'"),
           [("⇧", SHIFT, 1.5)] + _row("zxcvbnm") + _row(",.") + [("⌫", BKSP, 1.5)], _bottom("?123")],
    "sym": [_row("!?#&-_()/:"), _row(";\"'+=*%$€£"), _row("éèàçùêëîôû"),
            [("⇥", TAB, 1.5)] + _row("<>[]{}~|") + [("⌫", BKSP, 1.5)], _bottom("abc")],
}


class Osk:
    """État du clavier (indépendant de l'affichage, testé sans écran)."""

    def __init__(self, language="fr", send=None):
        self.base = "fr" if language == "fr" else "en"
        self.sym = False
        self.shift = False
        self.r, self.c = 1, 0
        self.send = send or (lambda args: None)
        self.closed = False

    def rows(self):
        return LAYOUTS["sym" if self.sym else self.base]

    def key(self, r=None, c=None):
        row = self.rows()[self.r if r is None else r]
        return row[min(self.c if c is None else c, len(row) - 1)]

    def label(self, k):
        lab, act, _ = k
        if lab == "espace":
            return t("espace")
        if self.shift and isinstance(act, tuple) and act[0] == "text" and len(act[1]) == 1:
            return lab.upper()
        return lab

    def move(self, dr, dc):
        rows = self.rows()
        if dc:
            self.c = (min(self.c, len(rows[self.r]) - 1) + dc) % len(rows[self.r])
        if dr:
            # garde la position horizontale (au centre de la touche) d'une rangée à l'autre
            x = self._center(self.r, min(self.c, len(rows[self.r]) - 1))
            self.r = (self.r + dr) % len(rows)
            self.c = min(range(len(rows[self.r])), key=lambda i: abs(self._center(self.r, i) - x))

    def _center(self, r, c):
        row = self.rows()[r]
        before = sum(w for _, _, w in row[:c])
        total = sum(w for _, _, w in row)
        return (before + row[c][2] / 2) / total

    def press(self, k=None):
        _, act, _ = k or self.key()
        if act == SHIFT:
            self.shift = not self.shift
        elif act == SYM:
            self.sym = not self.sym
            self.r = min(self.r, len(self.rows()) - 1)
        elif act == CLOSE:
            self.closed = True
        elif act[0] == "key":
            self.send(["-k", act[1]])
        else:
            text = act[1].upper() if self.shift else act[1]
            self.send([text])
            if self.shift:
                self.shift = False            # majuscule pour une lettre, comme sur un téléphone

    def button(self, b):
        """Bouton logique (ui.constants) ; renvoie False pour fermer."""
        from .ui.constants import A, B, DOWN, L1, LEFT, R1, RIGHT, START, UP, X, Y
        if b == B:
            self.closed = True
        elif b in (UP, DOWN, LEFT, RIGHT):
            self.move({UP: -1, DOWN: 1}.get(b, 0), {LEFT: -1, RIGHT: 1}.get(b, 0))
        elif b == A:
            self.press()
        elif b == X:
            self.send(["-k", "BackSpace"])
        elif b == Y:
            self.send([" "])
        elif b == L1:
            self.shift = not self.shift
        elif b == R1:
            self.press(("", SYM, 1))
        elif b == START:
            self.send(["-k", "Return"])
        return not self.closed


class Sender:
    """Envoie les touches avec wtype, dans l'ordre, sans bloquer l'affichage."""

    def __init__(self):
        self.q = queue.Queue()
        self.missing = not shutil.which("wtype")
        threading.Thread(target=self._loop, daemon=True).start()

    def __call__(self, args):
        self.q.put(args)

    def _loop(self):
        while True:
            args = self.q.get()
            try:
                subprocess.run(["wtype"] + args, timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.TimeoutExpired):
                pass


def colors(conf):
    themes = load_themes()
    theme = themes.get(conf.get("theme", "Steam Deck"), themes["Steam Deck"])
    try:
        _, hexes = compose(theme, load_snippets(), conf.get("look", {}))
    except Exception:          # retouche illisible : couleurs du thème seules
        hexes = {k: theme[k] for k in THEME_KEYS}
    return {k: hex_rgb(v) for k, v in hexes.items()}


def geometry(sw, sh):
    """Taille et position (bas de l'écran, centré) de la fenêtre du clavier pour un écran sw × sh."""
    s = sh / 1080
    w = min(sw - int(40 * s), int(1180 * s))
    h = int(430 * s)
    return w, h, (sw - w) // 2, sh - h - int(30 * s)


SHAPE_TEXT = {"cross": "✕", "circle": "○", "square": "□", "triangle": "△", "OPT": "Options"}


def button_names(family):
    """Noms des boutons de l'aide, selon la famille de la manette (✕ □ △ sur PlayStation, LB RB sur Xbox…)."""
    from .ui.glyphs import label
    shoulders = label(family, "L1/R1").split(" / ")
    names = {b: SHAPE_TEXT.get(label(family, b), label(family, b)) for b in ("A", "B", "X", "Y", "OPT")}
    names["L1"], names["R1"] = (shoulders + ["R1"])[:2] if len(shoulders) == 2 else ("L1", "R1")
    return names


def draw(surf, osk, c, fonts, missing=False, family="generic"):
    import pygame
    w, h = surf.get_size()
    s = h / 430
    surf.fill(c["panel"])
    pygame.draw.rect(surf, c["accent"], (0, 0, w, max(2, int(3 * s))))
    pad, gap = int(16 * s), int(8 * s)
    top = int(18 * s)
    help_h = int(44 * s)
    rows = osk.rows()
    rh = (h - top - help_h - pad - gap * (len(rows) - 1)) // len(rows)
    f, fs = fonts
    for r, row in enumerate(rows):
        units = sum(k[2] for k in row)
        uw = (w - 2 * pad - gap * (len(row) - 1)) / units
        x = pad
        y = top + r * (rh + gap)
        for i, k in enumerate(row):
            kw = int(k[2] * uw)
            rect = pygame.Rect(int(x), y, kw, rh)
            sel = (r, i) == (osk.r, min(osk.c, len(row) - 1))
            lit = (k[1] == SHIFT and osk.shift) or (k[1] == SYM and osk.sym)
            bg = c["accent"] if sel else c["focus"] if lit else c["row"]
            pygame.draw.rect(surf, bg, rect, border_radius=int(8 * s))
            fg = c["bg"] if sel and sum(c["accent"]) > 450 else c["text"]
            img = f.render(osk.label(k), True, fg)
            surf.blit(img, img.get_rect(center=rect.center))
            x += kw + gap
    n = button_names(family)
    msg = t("wtype manquant : installe le paquet wtype pour taper.") if missing else \
        t("{} taper · {} effacer · {} espace · {} majuscule · {} symboles · {} Entrée · {} fermer",
          n["A"], n["X"], n["Y"], n["L1"], n["R1"], n["OPT"], n["B"])
    img = fs.render(msg, True, c["warn"] if missing else c["dim"])
    surf.blit(img, img.get_rect(midbottom=(w // 2, h - int(12 * s))))


def run():
    """Boucle du clavier : fenêtre infobulle XWayland, manette en arrière-plan."""
    os.environ["SDL_VIDEODRIVER"] = "x11"                    # fenêtre override-redirect : XWayland seulement
    os.environ["SDL_X11_FORCE_OVERRIDE_REDIRECT"] = "1"
    os.environ["SDL_X11_WINDOW_TYPE"] = "_NET_WM_WINDOW_TYPE_UTILITY"   # SDL2 et SDL3 (sdl2-compat)
    os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
    import pygame
    from pygame._sdl2 import controller as sdlctl
    from pygame._sdl2.video import Renderer, Texture, Window
    from .input.controller import InputMixin
    from .ui.constants import DOWN, LEFT, RIGHT, UP

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    conf = load_menu_conf()
    set_lang(conf.get("lang", "auto"))
    pygame.display.init()
    pygame.font.init()
    sdlctl.init()
    sizes = pygame.display.get_desktop_sizes() or [(1920, 1080)]
    w, h, x, y = geometry(*sizes[0])
    # utility : type _NET_WM_WINDOW_TYPE_UTILITY, que wlroots ne met pas au premier plan du clavier (focus)
    win = Window("bc250-keyboard", size=(w, h), position=(x, y), utility=True, borderless=True,
                 always_on_top=True, skip_taskbar=True)
    ren = Renderer(win)
    s = h / 430
    fonts = (pygame.font.SysFont("notosans,dejavusans,sans", int(30 * s), bold=True),
             pygame.font.SysFont("notosans,dejavusans,sans", int(20 * s)))
    sender = Sender()
    osk = Osk(lang(), sender)
    c = colors(conf)
    surf = pygame.Surface((w, h), 0, 32)
    pads = {}
    for i in range(sdlctl.get_count()):
        if sdlctl.is_controller(i):
            pads[i] = sdlctl.Controller(i)
    from .ui.glyphs import FAMILIES, detect_family
    family = conf.get("buttons", "auto")
    if family not in FAMILIES:
        family = detect_family(next((getattr(p, "name", "") for p in pads.values()), ""))
    held, stick, rep = set(), {}, {}
    guide = pygame.CONTROLLER_BUTTON_GUIDE
    dirty, clock = True, pygame.time.Clock()
    while not osk.closed:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                osk.closed = True
            elif ev.type == pygame.CONTROLLERDEVICEADDED:
                pads[ev.device_index] = sdlctl.Controller(ev.device_index)
            elif ev.type == pygame.CONTROLLERBUTTONDOWN:
                held.add(ev.button)
                b = InputMixin.PAD.get(ev.button)
                if b is not None and guide not in held:     # PS + … appartient au launcher
                    osk.button(b)
                    if b in (UP, DOWN, LEFT, RIGHT):
                        rep[b] = time.time() + 0.4
                    dirty = True
            elif ev.type == pygame.CONTROLLERBUTTONUP:
                held.discard(ev.button)
                rep.pop(InputMixin.PAD.get(ev.button), None)
            elif ev.type == pygame.CONTROLLERAXISMOTION and ev.axis in (
                    pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY):
                v = ev.value / 32767
                neg, pos = (LEFT, RIGHT) if ev.axis == pygame.CONTROLLER_AXIS_LEFTX else (UP, DOWN)
                cur = stick.get(ev.axis)
                new = pos if v > 0.6 else neg if v < -0.6 else (cur if abs(v) > 0.35 else None)
                if new != cur:
                    rep.pop(cur, None)
                    if new:
                        osk.button(new)
                        rep[new] = time.time() + 0.4
                        dirty = True
                    stick[ev.axis] = new
        now = time.time()
        for b, nxt in list(rep.items()):
            if now >= nxt:
                rep[b] = now + 0.11
                osk.button(b)
                dirty = True
        if dirty:
            draw(surf, osk, c, fonts, sender.missing, family)
            ren.clear()
            Texture.from_surface(ren, surf).draw()
            ren.present()
            dirty = False
        clock.tick(60)
    return 0
