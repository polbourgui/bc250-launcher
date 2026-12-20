"""Tests de l'étape 5 : gamescope en option par jeu (réglages, composition de la commande, lancement)."""
import json
import os
import sys
import time

from harness import load_menu, new_menu, calls, cleanup

km, home = load_menu()
km.MIN_SESSION_S = 1

gs = sys.modules["bc250_launcher.launch.gamescope"]


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def play(m, game, limit=8):
    """Lance le jeu et attend le retour au menu."""
    m.launch(game)
    t = time.time()
    while time.time() - t < limit:
        m.tick()
        if m.state == "menu" and time.time() - t > 1:
            break
        time.sleep(0.3)


try:
    m = new_menu(km)
    m.conf["home"] = "menu"          # pas de retour automatique dans Big Picture après un jeu PS5
    gta = next(g for g in m.games if g.title_id == "PPSA38500")
    other = next(g for g in m.games if g.source == "kyty" and g is not gta)
    cp = next(g for g in m.games if g.appid == "1245620")

    # --- composition de la commande
    W = gs.wrap(["kytyps5-run", "/j.zar"], dict(gs.DEFAULTS, enabled=True), 1920, 1080)
    ok(W == ["gamescope", "-f", "-W", "1920", "-H", "1080", "--", "kytyps5-run", "/j.zar"], "commande de base")
    o = dict(gs.DEFAULTS, enabled=True, res="720", filter="fsr", fps=40)
    ok(gs.wrap(["x"], o, 1920, 1080) == ["gamescope", "-f", "-W", "1920", "-H", "1080", "-w", "1280", "-h", "720",
                                         "-F", "fsr", "--framerate-limit", "40", "--", "x"],
       "720p + FSR + 40 i/s")
    ok("-S" in gs.wrap(["x"], dict(o, filter="integer"), 1920, 1080), "mise à l'échelle entière : -S integer")
    ok("-w" not in gs.wrap(["x"], dict(o, res="1080"), 1920, 1080), "rendu 1080p sur écran 1080p : pas de -w/-h")
    ok(gs.wrap(["x"], dict(o, res="720"), 3840, 2160)[6:10] == ["-w", "1280", "-h", "720"], "720p sur écran 4K")
    ok("--mangoapp" not in gs.wrap(["x"], dict(o, overlay=True), 1920, 1080), "overlay ignoré sans MangoHud")
    mango = os.path.join(os.environ["BC250_TEST_BIN"], "mangoapp")
    open(mango, "w").write("#!/bin/sh\n")
    os.chmod(mango, 0o755)
    ok("--mangoapp" in gs.wrap(["x"], dict(o, overlay=True), 1920, 1080), "overlay avec MangoHud : --mangoapp")
    os.remove(mango)

    # --- onglet et réglages par jeu
    m.open_game(gta)
    tabs = m.game_tabs()
    ok(tabs[-3:] == ["Gamescope", "Images", "Journal"], "jeu PS5 : onglets Gamescope, Images et Journal")
    m.open_game(cp)
    ok("Gamescope" not in m.game_tabs(), "jeu Steam : pas d'onglet Gamescope (Steam lance ses jeux)")
    m.open_game(gta)
    ok(not gs.effective(m.conf, gta)["enabled"], "désactivé par défaut")
    play(m, gta)
    ok("gamescope" not in calls(home) and "kytyps5-run" in calls(home), "désactivé : lancé sans gamescope")

    m.gtab = tabs.index("Gamescope")
    m.on_button("down")
    ok(m.gfocus == "rows" and len(m.game_rows()) == len(gs.OPTIONS) + 1, "lignes : options + « appliquer à tous »")
    m.on_button("right")                       # activé
    m.on_button("down"); m.on_button("right")  # 720p
    m.on_button("down"); m.on_button("right")  # FSR
    e = gs.effective(m.conf, gta)
    ok(e["enabled"] and e["res"] == "720" and e["filter"] == "fsr", "réglages modifiés à la manette")
    conf = json.load(open(os.path.join(home, ".config/bc250-launcher/config.json")))
    ok(conf["gamescope"][gta.uid]["res"] == "720", "enregistrés dans config.json sous l'uid du jeu")
    ok(not gs.effective(m.conf, other)["enabled"], "l'autre jeu PS5 n'est pas touché")

    # --- lancement dans gamescope
    m.game_open = False
    play(m, gta)
    c = calls(home)
    ok("gamescope -f -W 1280 -H 720 -F fsr -- kytyps5-run" in c, "lancé dans gamescope (écran 1280x720)")
    ok(c.rstrip().splitlines()[-1].startswith("kytyps5-run"), "gamescope lance kytyps5-run")
    ok(m.state == "menu", "suivi du jeu et retour au menu")

    # --- appliquer à tous les jeux de la source
    m.open_game(gta)
    m.gtab, m.gfocus, m.gsel = tabs.index("Gamescope"), "rows", len(gs.OPTIONS)
    m.on_button("a")
    ok(gs.effective(m.conf, other)["res"] == "720" and gta.uid not in m.conf["gamescope"]
       and m.conf["gamescope"]["kyty"]["filter"] == "fsr", "appliquer à tous les jeux PS5")
    gs.set_option(m.conf, other, "res", "900")
    ok(gs.effective(m.conf, other)["res"] == "900" and gs.effective(m.conf, gta)["res"] == "720",
       "un jeu réglé à part garde ses réglages")
    ok("720p" in gs.summary(gs.effective(m.conf, gta)), "résumé sur la page du jeu")

    # --- gamescope absent
    real = gs.available
    gs.available = lambda: False
    m.game_open = False
    open(os.path.join(home, "calls.log"), "w").close()
    play(m, gta)
    ok("gamescope" not in calls(home) and "kytyps5-run" in calls(home) and "gamescope introuvable" in m.message,
       "gamescope absent : jeu lancé sans, avec un message")
    m.open_game(gta)
    m.gtab = tabs.index("Gamescope")
    ok(m.game_rows() == [], "gamescope absent : onglet sans réglages")
    gs.available = real
    print("gamescope OK")
finally:
    cleanup()
