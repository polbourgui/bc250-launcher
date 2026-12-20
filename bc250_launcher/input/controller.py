"""Manette et clavier : boutons, répétition, combos."""
import time

import pygame
from pygame._sdl2 import controller as sdlctl

from ..modules.captures import take_capture
from ..ui.glyphs import FAMILIES, detect_family
from ..ui.constants import A, B, CREATE_MAX_S, DOWN, L1, LEFT, R1, RIGHT, START, UP, X, Y


class InputMixin:
    # ------------------------------------------------------------ entrées
    def add_controller(self, index):
        try:
            c = sdlctl.Controller(index)
            joy = c.as_joystick()
            iid = joy.get_instance_id()
            self.controllers[iid] = c
            self.pad_families[iid] = detect_family(getattr(c, "name", "") or joy.get_name())
        except pygame.error:
            pass

    def pad_family(self):
        """Famille des glyphes : réglage « buttons », sinon la manette utilisée en dernier."""
        f = self.conf.get("buttons", "auto")
        if f in FAMILIES:
            return f
        if self.last_pad in self.pad_families:
            return self.pad_families[self.last_pad]
        return next(iter(self.pad_families.values()), "generic")

    PAD = {
        pygame.CONTROLLER_BUTTON_DPAD_LEFT: LEFT, pygame.CONTROLLER_BUTTON_DPAD_RIGHT: RIGHT,
        pygame.CONTROLLER_BUTTON_DPAD_UP: UP, pygame.CONTROLLER_BUTTON_DPAD_DOWN: DOWN,
        pygame.CONTROLLER_BUTTON_A: A, pygame.CONTROLLER_BUTTON_B: B, pygame.CONTROLLER_BUTTON_X: X,
        pygame.CONTROLLER_BUTTON_Y: Y, pygame.CONTROLLER_BUTTON_LEFTSHOULDER: L1,
        pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: R1, pygame.CONTROLLER_BUTTON_START: START,
    }

    KEYS = {
        pygame.K_LEFT: LEFT, pygame.K_RIGHT: RIGHT, pygame.K_UP: UP, pygame.K_DOWN: DOWN,
        pygame.K_RETURN: A, pygame.K_ESCAPE: B, pygame.K_x: X, pygame.K_y: Y,
        pygame.K_q: L1, pygame.K_e: R1, pygame.K_TAB: START,
    }

    def press(self, btn):
        if time.time() < self.input_block:      # entrée qui vient de rallumer l'écran
            return
        if btn in (LEFT, RIGHT, UP, DOWN):
            self.dir_held[btn] = time.time() + 0.4
        self.on_button(btn)

    def release(self, btn):
        self.dir_held.pop(btn, None)

    def note_input(self):
        """Activité : repousse la veille. Si l'écran dormait, le rallume et ignore cette entrée."""
        self.last_input = time.time()
        if self.blanked:
            self.unblank()
            self.input_block = time.time() + 0.5

    def handle(self, ev):
        if ev.type == pygame.QUIT:
            return False
        BACK, GUIDE = pygame.CONTROLLER_BUTTON_BACK, pygame.CONTROLLER_BUTTON_GUIDE
        if ev.type == pygame.CONTROLLERDEVICEADDED:
            self.note_input()
            self.add_controller(ev.device_index)
        elif ev.type == pygame.CONTROLLERDEVICEREMOVED:
            self.controllers.pop(ev.instance_id, None)
            self.pad_families.pop(ev.instance_id, None)
        elif ev.type == pygame.CONTROLLERBUTTONDOWN:
            self.note_input()
            self.last_pad = getattr(ev, "instance_id", self.last_pad)
            self.held.add(ev.button)
            if ev.button == BACK:
                self.create_at, self.create_combo = time.time(), GUIDE in self.held
            elif ev.button == GUIDE and BACK in self.held:
                self.create_combo = True
            if ev.button in self.PAD:
                self.press(self.PAD[ev.button])
        elif ev.type == pygame.CONTROLLERBUTTONUP:
            self.held.discard(ev.button)
            if ev.button == BACK:
                self.on_create()
            if ev.button in self.PAD:
                self.release(self.PAD[ev.button])
        elif ev.type == pygame.CONTROLLERAXISMOTION and ev.axis in (
                pygame.CONTROLLER_AXIS_LEFTX, pygame.CONTROLLER_AXIS_LEFTY):
            v = ev.value / 32767
            if abs(v) > 0.5:
                self.note_input()
            neg, pos = (LEFT, RIGHT) if ev.axis == pygame.CONTROLLER_AXIS_LEFTX else (UP, DOWN)
            cur = self.stick.get(ev.axis)
            new = pos if v > 0.6 else neg if v < -0.6 else (cur if abs(v) > 0.35 else None)
            if new != cur:
                if cur:
                    self.release(cur)
                if new:
                    self.press(new)
                self.stick[ev.axis] = new
        elif ev.type == pygame.KEYDOWN:
            self.note_input()
            if ev.key in self.KEYS:
                self.press(self.KEYS[ev.key])
        elif ev.type == pygame.KEYUP and ev.key in self.KEYS:
            self.release(self.KEYS[ev.key])
        return True

    def on_create(self):
        """Create (bouton de partage) relâché vite et sans PS : capture d'écran du jeu PS5 en cours.
        PS + Create reste le raccourci pour quitter ; dans les jeux Steam, Create appartient au jeu."""
        if self.create_combo or time.time() - self.create_at > CREATE_MAX_S:
            return
        g = self.current
        if self.state == "running" and g and g.kind == "ps5":
            take_capture(g)

    def repeat_dirs(self):
        now = time.time()
        for btn, nxt in list(self.dir_held.items()):
            if now >= nxt:
                self.dir_held[btn] = now + 0.09
                self.on_button(btn)

    # ------------------------------------------------------------ navigation
    def on_button(self, b):
        if self.state != "menu":
            return
        if self.confirm:
            return self.on_confirm(b)
        if b == START:
            self.qam_open = not self.qam_open
            self.qam_i = 0
            return
        if self.qam_open:
            return self.on_qam(b)
        if self.viewer_open:
            return self.on_viewer(b)
        if self.game_open:
            return self.on_game(b)
        if self.storage_open:
            return self.on_storage(b)
        if self.apps_open:
            return self.on_apps(b)
        if self.look_open:
            return self.on_look(b)
        if self.focus == "side":
            return self.on_side(b)
        {"home": self.on_home, "library": self.on_library,
         "captures": self.on_captures, "settings": self.on_settings,
         "bc250": self.on_bc250}[self.page](b)
