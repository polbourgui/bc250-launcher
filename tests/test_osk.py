"""Clavier virtuel (bc250-launcher --keyboard) : logique, rendu, ouverture par PS + Triangle pendant une appli,
fenêtre X11 override-redirect de type utility (sous Xvfb si disponible)."""
import os
import shutil
import subprocess
import sys
import time

import pygame

from harness import load_menu, new_menu, OUT, ROOT, cleanup

km, home = load_menu()
osk = sys.modules["bc250_launcher.osk"]
C = sys.modules["bc250_launcher.ui.constants"]


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


try:
    sent = []
    k = osk.Osk("fr", sent.append)
    ok(k.label(k.key()) == "a" and k.rows()[1][1][0] == "z", "AZERTY en français, sur « a » au départ")
    ok(osk.Osk("en").rows()[1][1][0] == "w", "QWERTY en anglais")
    k.button(C.A)
    ok(sent == [["a"]], "A : tape la lettre (wtype a)")
    k.button(C.L1)
    ok(k.label(k.key()) == "A", "L1 : majuscule")
    k.button(C.RIGHT); k.button(C.A)
    ok(sent[-1] == ["Z"] and not k.shift, "majuscule pour une seule lettre")
    k.button(C.X); k.button(C.Y); k.button(C.START)
    ok(sent[-3:] == [["-k", "BackSpace"], [" "], ["-k", "Return"]], "X effacer, Y espace, Start Entrée")
    k.button(C.LEFT); k.button(C.LEFT)
    ok(k.label(k.key()) == "p", "gauche depuis le bord : retour à l'autre bout de la rangée")
    k.button(C.DOWN)
    ok(k.label(k.key()) == "m", "bas : touche la plus proche dans la rangée suivante")
    k.button(C.DOWN); k.button(C.DOWN)
    ok(k.label(k.key()) == "↵", "rangée du bas : Entrée sous la droite du clavier")
    k.button(C.UP); k.button(C.UP); k.button(C.UP); k.button(C.UP); k.button(C.UP)
    ok(k.r == 4, "haut depuis la première rangée : retour en bas")
    k.r, k.c = 4, 0
    k.button(C.A)
    ok(k.sym and k.label(k.key()) == "abc", "?123 : symboles et accents")
    k.r, k.c = 2, 0
    k.button(C.A)
    ok(sent[-1] == ["é"], "accent tapé tel quel (wtype gère la disposition)")
    k.button(C.R1)
    ok(not k.sym, "R1 : retour aux lettres")
    k.r, k.c = 4, 2
    k.button(C.A)
    ok(sent[-1] == [" "] and k.label(k.key()) == "espace", "barre d'espace")
    ok(not k.button(C.B) and k.closed, "B : ferme le clavier")
    w, h, x, y = osk.geometry(1920, 1080)
    ok((w, h, x, y) == (1180, 430, 370, 620), "fenêtre en bas, centrée (1080p)")
    ok(osk.geometry(3840, 2160)[:2] == (2360, 860), "taille proportionnelle en 4K")

    # --- rendu
    pygame.font.init()
    c = osk.colors(km.load_menu_conf())
    fonts = (pygame.font.SysFont("notosans,dejavusans,sans", 30, bold=True),
             pygame.font.SysFont("notosans,dejavusans,sans", 20))
    ok(osk.button_names("playstation")["A"] == "✕" and osk.button_names("xbox")["L1"] == "LB" and
       osk.button_names("nintendo")["OPT"] == "+", "aide : boutons nommés selon la manette")
    for name, lang_, sym, miss, fam in (("osk", "fr", False, False, "playstation"), ("osk_sym", "fr", True, False, "xbox"),
                                        ("osk_en", "en", False, False, "generic"), ("osk_wtype", "fr", False, True, "generic")):
        km.set_lang(lang_)
        k = osk.Osk(lang_)
        k.sym, k.r, k.c = sym, 2, 3
        surf = pygame.Surface((1180, 430), 0, 32)
        osk.draw(surf, k, c, fonts, missing=miss, family=fam)
        pygame.image.save(surf, os.path.join(OUT, name + ".png"))
    km.set_lang("fr")
    ok(True, "rendus osk (PlayStation), osk_sym (Xbox), osk_en, osk_wtype (wtype manquant)")

    # --- launcher : PS + Triangle pendant une appli ouvre, puis ferme, le clavier
    m = new_menu(km)
    m.conf["home"] = "menu"
    km.KEYBOARD_CMD = ["sleep", "30"]
    fx = next(g for g in m.games if g.appid == "firefox.desktop")
    os.environ["BC250_FAKE_GAME_S"] = "60"
    m.launch(fx)
    t = time.time()
    while m.state != "running" and time.time() - t < 8:
        m.tick(); time.sleep(0.2)
    ok(m.state == "running", "Firefox lancé")
    G, Yb = pygame.CONTROLLER_BUTTON_GUIDE, pygame.CONTROLLER_BUTTON_Y
    m.held |= {G, Yb}
    m.tick(); m.tick()
    p = m.osk_proc
    ok(p is not None and p.poll() is None, "PS + Triangle : clavier ouvert (une seule fois tant qu'on maintient)")
    m.held -= {Yb}; m.tick(); m.held |= {Yb}; m.tick()
    ok(m.osk_proc is None and p.wait(3) is not None, "PS + Triangle à nouveau : clavier fermé")
    m.held -= {Yb}; m.tick(); m.held |= {Yb}; m.tick()
    p = m.osk_proc
    m.held.clear()
    m.quit_game()
    t = time.time()
    while m.state != "menu" and time.time() - t < 8:
        m.tick(); time.sleep(0.2)
    ok(m.state == "menu" and p.wait(3) is not None and m.osk_proc is None, "fin de l'appli : clavier fermé aussi")
    os.environ["BC250_FAKE_GAME_S"] = "3"
    gta = next(g for g in m.games if g.title_id == "PPSA38500")
    m.launch(gta)
    t = time.time()
    while m.state != "running" and time.time() - t < 8:
        m.tick(); time.sleep(0.2)
    m.held |= {G, Yb}; m.tick()
    ok(m.osk_proc is None, "jeu PS5 : PS + Triangle n'ouvre pas le clavier")
    m.held.clear()

    # --- vraie fenêtre X11 (Xvfb) : override-redirect, type utility, en bas de l'écran
    if shutil.which("xvfb-run"):
        script = (f"cd {ROOT}; python3 -m bc250_launcher --keyboard & p=$!; sleep 2.5; "
                  f"python3 {os.path.join(ROOT, 'tests', 'x11_windows.py')}; kill -TERM $p; wait $p; echo code=$?")
        r = subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24", "bash", "-c", script],
                           capture_output=True, text=True, timeout=60)
        out = r.stdout
        ok("override_redirect= 1" in out and "_NET_WM_WINDOW_TYPE_UTILITY" in out, "X11 : override-redirect, type utility")
        ok("370 620 1180 430" in out and "code=0" in out, "X11 : position et taille ; arrêt propre (SIGTERM)")
    else:
        print("  (xvfb-run absent : vérification X11 sautée)")
    print("clavier virtuel : tout est bon")
finally:
    cleanup()
