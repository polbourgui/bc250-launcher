"""Rend chaque écran du menu en PNG dans tests/out/ (à regarder après chaque changement visuel).

Variantes (tests/run_all.sh) : BC250_TEST_LANG=en, BC250_LAUNCHER_SIZE=1920x1080, BC250_RENDER_PAD=playstation
(glyphes), BC250_RENDER_SUFFIX=_en (nom des images), BC250_RENDER_ONLY=home,settings (sous-ensemble).
"""
from harness import load_menu, new_menu, OUT, cleanup
import os

km, home = load_menu()
import pygame  # noqa: E402
import time  # noqa: E402

# horloge figée : images identiques d'une exécution à l'autre (comparaison pixel à pixel)
_strftime = time.strftime
time.strftime = lambda fmt, *t: "20:30" if fmt == "%H:%M" and not t else _strftime(fmt, *t)

SUFFIX = os.environ.get("BC250_RENDER_SUFFIX", "")
ONLY = set(filter(None, os.environ.get("BC250_RENDER_ONLY", "").split(",")))
m = new_menu(km)
m.conf["anim"] = False          # images nettes, sans transition en cours
# journal de stabilité d'exemple (onglet Journal de GTA VI) ; en mémoire seulement
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "stability.json")) as _f:
    m.journal.data = __import__("json").load(_f)
if os.environ.get("BC250_RENDER_PAD"):
    m.conf["buttons"] = os.environ["BC250_RENDER_PAD"]


def k(*bs):
    for b in bs:
        m.on_button(b)


def shot(name):
    if ONLY and name not in ONLY:
        return
    for _ in range(8):
        m.load_thumbs()
        m.draw()
    pygame.image.save(m.screen, os.path.join(OUT, f"{name}{SUFFIX}.png"))
    print("  ", name)


try:
    assert m.games, "aucun jeu trouvé dans les fixtures"
    gta = next(g for g in m.games if g.title_id == "PPSA38500")
    shot("home")
    k("down"); shot("home_row")
    k("up", "left", "down"); shot("library")
    k("right", "r1"); shot("library_ps5")
    k("r1", "r1"); shot("library_heroic"); k("l1", "l1", "l1")
    k("l1"); shot("library_apps")
    k("l1"); shot("library_switch2"); k("l1", "l1", "l1"); shot("library_ps2"); k("r1", "r1", "r1", "r1", "r1")
    k("left", "down"); shot("captures")
    k("right", "a"); shot("viewer"); k("b")
    k("left", "down"); shot("settings")
    k("right", *["down"] * 9); shot("settings_updates")
    k("down", "a"); shot("storage"); k("b")
    k(*["down"] * 4); shot("settings_sources")
    k("start"); shot("qam"); k("b")
    m.open_game(gta); shot("game_overview")
    k("r1"); shot("game_captures")
    k("r1"); shot("game_emulator")
    k("r1"); shot("game_patches")
    m.conf["gamescope"] = {gta.uid: {"enabled": True, "res": "720", "filter": "fsr"}}
    k("r1", "down", *["down"] * 2); shot("game_gamescope")
    m.conf.pop("gamescope")
    k("r1", "r1", "down", "down"); shot("game_journal")
    k("b")
    m.open_game(next(g for g in m.games if g.appid == "Fortress")); shot("game_heroic"); k("b")
    m.open_game(next(g for g in m.games if g.title == "Sky Ruins")); shot("game_emu"); k("b")
    m.open_game(next(g for g in m.games if g.title == "Kart Party")); shot("game_emu_missing"); k("b")
    m.open_game(next(g for g in m.games if g.appid == "kodi.desktop")); shot("game_app"); k("b")
    m.do_system("apps"); k("down"); shot("apps"); m.apps_open = False
    m.do_system("look"); k("down", "down", "a"); shot("look"); k("a", "b")
    m.page, m.focus, m.bc_i = "bc250", "content", 0; shot("center"); m.page = "settings"
    m.ask("poweroff"); shot("confirm"); k("b")
    m.upd = {"status": "available", "others": 4, "reboot": True, "checked": 0,
             "mastag": [("kytyps5-native-git", "20261218.r5691.g25e839f-173", "20261219.r5702.g8a1c3d0-174")]}
    m.ask("update"); shot("confirm_update"); k("b")
    m.current = gta; m.stats.start(gta.uid, gta.title); m.state = "running"; shot("running")
    print("rendu OK ->", OUT)
finally:
    cleanup()
