"""Rend chaque écran du menu en PNG dans tests/out/ (à regarder après chaque changement visuel)."""
from harness import load_menu, new_menu, OUT, cleanup
import os

km, home = load_menu()
import pygame  # noqa: E402
import time  # noqa: E402

# horloge figée : images identiques d'une exécution à l'autre (comparaison pixel à pixel)
_strftime = time.strftime
time.strftime = lambda fmt, *t: "20:30" if fmt == "%H:%M" and not t else _strftime(fmt, *t)

m = new_menu(km)
m.conf["anim"] = False          # images nettes, sans transition en cours


def k(*bs):
    for b in bs:
        m.on_button(b)


def shot(name):
    for _ in range(8):
        m.load_thumbs()
        m.draw()
    pygame.image.save(m.screen, os.path.join(OUT, f"{name}.png"))
    print("  ", name)


try:
    assert m.games, "aucun jeu trouvé dans les fixtures"
    gta = next(g for g in m.games if g.title_id == "PPSA38500")
    shot("home")
    k("down"); shot("home_row")
    k("up", "left", "down"); shot("library")
    k("right", "r1"); shot("library_ps5"); k("l1")
    k("left", "down"); shot("captures")
    k("right", "a"); shot("viewer"); k("b")
    k("left", "down"); shot("settings")
    k("right", *["down"] * 5); shot("settings_updates")
    k("down", "a"); shot("storage"); k("b")
    k(*["down"] * 4); shot("settings_sources")
    k("start"); shot("qam"); k("b")
    m.open_game(gta); shot("game_overview")
    k("r1"); shot("game_captures")
    k("r1"); shot("game_emulator")
    k("r1"); shot("game_patches")
    k("b")
    m.ask("poweroff"); shot("confirm"); k("b")
    m.upd = {"status": "available", "others": 4, "reboot": True, "checked": 0,
             "mastag": [("kytyps5-native-git", "20261218.r5691.g25e839f-173", "20261219.r5702.g8a1c3d0-174")]}
    m.ask("update"); shot("confirm_update"); k("b")
    m.current = gta; m.stats.start(gta.uid, gta.title); m.state = "running"; shot("running")
    print("rendu OK ->", OUT)
finally:
    cleanup()
