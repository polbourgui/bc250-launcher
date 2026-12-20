"""Tests de comportement : capture sur Create, veille, temps de jeu, tailles, mises à jour."""
from harness import load_menu, new_menu, calls, cleanup
import time

km, home = load_menu()
import pygame  # noqa: E402

shots = []
km.take_capture = lambda g: shots.append(g.title)
km.MIN_SESSION_S = 1
m = new_menu(km)
D, U = pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP
CREATE, PS, A = pygame.CONTROLLER_BUTTON_BACK, pygame.CONTROLLER_BUTTON_GUIDE, pygame.CONTROLLER_BUTTON_A


def ev(t, b):
    m.handle(pygame.event.Event(t, button=b))


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


try:
    gta = next(g for g in m.games if g.title_id == "PPSA38500")

    # --- Create = capture, seulement en jeu PS5, appui court, sans PS
    m.current, m.state = gta, "running"
    ev(D, CREATE); ev(U, CREATE)
    ok(shots == [gta.title], "Create court en jeu PS5 -> capture")
    ev(D, PS); ev(D, CREATE); ev(U, CREATE); ev(U, PS)
    ok(len(shots) == 1, "PS + Create -> pas de capture")
    ev(D, CREATE); m.create_at -= 2; ev(U, CREATE)
    ok(len(shots) == 1, "Create long -> pas de capture")
    m.state = "menu"
    ev(D, CREATE); ev(U, CREATE)
    ok(len(shots) == 1, "Create dans le menu -> rien")

    # --- veille de l'écran
    m.conf["sleep_min"] = 5
    m.last_input = time.time() - 400
    m.tick()
    ok(m.blanked, "5 min sans entrée dans le menu -> écran éteint")
    page = m.page
    ev(D, A)
    ok(not m.blanked and m.page == page and not m.game_open, "un bouton rallume l'écran sans agir")
    m.state = "running"; m.last_input = time.time() - 4000; m.tick()
    ok(not m.blanked, "jamais de veille en jeu")
    m.state = "menu"; m.last_input = time.time()

    # --- tailles
    ok(gta.sizes and gta.sizes["jeu"] == 152 * 2**30, "taille du jeu mesurée")
    ok(km.fmt_size(152 * 2**30) == "152 Go" and km.fmt_size(3 * 2**29) == "1,5 Go", "format des tailles")
    ok(m.storage_games()[0] is gta, "stockage trié du plus gros au plus petit")

    # --- mises à jour (sans réseau : check_updates simulé)
    km.check_updates = lambda: {"mastag": [("kytyps5-native-git", "1-1", "2-1")], "others": 3, "reboot": False}
    m.start_check(); time.sleep(0.5)
    ok(m.upd["status"] == "available" and "kytyps5" in m.message, "mise à jour détectée et signalée")
    m.update_action()
    ok(m.confirm == "update", "A sur Mises à jour -> confirmation")
    m.confirm = None

    # --- lancement + temps de jeu
    before = m.stats.get("kyty:PPSA38500")["total"]
    m.launch(gta)
    t = time.time()
    while time.time() - t < 8 and not (m.state == "menu" and "kytyps5-run" in calls(home)):
        m.tick(); time.sleep(0.3)
    ok("kytyps5-run" in calls(home), "le jeu est lancé par kytyps5-run")
    ok(m.stats.get("kyty:PPSA38500")["total"] > before, "temps de jeu enregistré")
    print("logique OK")
finally:
    cleanup()
