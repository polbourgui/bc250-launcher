"""Tests de l'étape 3 : interface Source, uid, dossiers configurables, raccourcis non-Steam, relais."""
import json
import os
import time

from harness import load_menu, new_menu, calls, cleanup

km, home = load_menu()
km.MIN_SESSION_S = 1


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def wait_menu(m, limit=8):
    t = time.time()
    while time.time() - t < limit:
        m.tick()
        if m.state == "menu" and time.time() - t > 1:
            return
        time.sleep(0.3)


try:
    m = new_menu(km)
    ok([s.id for s in km.SOURCES][:3] == ["kyty", "steam", "heroic"] and km.SOURCES[3].id.startswith("emu."), "sources : Kyty, Steam, Heroic puis les émulateurs")
    gta = next(g for g in m.games if g.title_id == "PPSA38500")
    cp = next(g for g in m.games if g.appid == "1245620")
    ok(gta.source == "kyty" and gta.uid == "kyty:PPSA38500", "uid d'un jeu PS5 : kyty:<TITLEID>")
    ok(cp.source == "steam" and cp.uid == "steam:1245620", "uid d'un jeu Steam : steam:<appid>")
    ok(m.stats.get(gta.uid)["total"] > 100000, "temps de jeu existant retrouvé par uid")

    # --- filtres de la bibliothèque
    m.lib_filter = 1
    ok(all(g.source == "kyty" for g in m.library_games()), "filtre PS5 = source kyty")
    m.lib_filter = 2
    lib = m.library_games()
    ok(lib[0].kind == "steamui" and all(g.source == "steam" for g in lib), "filtre Steam : tuile Big Picture + jeux")
    m.lib_filter = 0

    # --- raccourcis non-Steam : désactivés par défaut
    ok(not any(g.shortcut for g in m.games), "raccourcis non-Steam absents par défaut")
    m.do_system("steam_shortcuts")
    sc = [g for g in m.games if g.shortcut]
    names = sorted(g.title for g in sc)
    ok(names == ["Firefox", "Test A", "Test B"], f"raccourcis non-Steam listés ({', '.join(names)})")
    ok(not any("(PS5)" in g.title for g in m.games), "raccourci PS5 (kyty-handoff) pas en double")
    ff = next(g for g in sc if g.title == "Firefox")
    ok(km.rungameid(ff) == str((2785434826 << 32) | 0x02000000), "identifiant steam://rungameid d'un raccourci")
    conf = json.load(open(os.path.join(home, ".config/bc250-launcher/config.json")))
    ok(conf.get("steam_shortcuts") is True, "réglage enregistré dans config.json")

    # --- lancement d'un raccourci via Steam, suivi et temps de jeu
    m.launch(ff)
    time.sleep(0.5)
    ok(f"rungameid/{km.rungameid(ff)}" in calls(home), "raccourci lancé par steam://rungameid")
    t = time.time()
    while time.time() - t < 5 and m.state != "running":
        m.tick(); time.sleep(0.2)
    ok(m.state == "running", "raccourci suivi (SteamLaunch AppId=<appid 32 bits>)")
    cleanup()                     # Steam fermé : retour au menu
    wait_menu(m)
    ok(m.state == "menu" and m.stats.get(ff.uid)["total"] > 0, "retour au menu, temps de jeu compté")

    # --- jeu Steam
    m.launch(cp)
    time.sleep(0.5)
    ok("steam -gamepadui steam://rungameid/1245620" in calls(home), "jeu Steam lancé dans Big Picture")
    t = time.time()
    while time.time() - t < 5 and m.state != "running":
        m.tick(); time.sleep(0.2)
    ok(m.state == "running", "jeu Steam suivi")
    m.quit_game()
    cleanup()
    wait_menu(m)
    ok(m.state == "menu", "jeu Steam quitté")

    # --- relais Steam (handoff) : actif si des raccourcis passent déjà par lui
    ok(m.handoff_on(), "relais actif : la fixture a un raccourci kyty-handoff")
    m.do_system("steam_handoff")
    ok(not m.handoff_on(), "relais désactivable")
    before = calls(home)
    m.fix_shortcuts()
    ok(calls(home) == before, "relais désactivé : shortcuts.vdf pas réécrit")
    m.do_system("steam_handoff")

    # --- dossiers configurables
    other = os.path.join(home, "Autres/PS5")
    os.makedirs(other)
    os.rename(os.path.join(home, "Jeux/PS5/PPSA28416.lz4.zar"), os.path.join(other, "PPSA28416.lz4.zar"))
    m.refresh()
    ok(not any("PPSA28416" in g.path for g in m.games), "jeu hors des dossiers par défaut : absent")
    m.conf["dirs"] = {"kyty": ["~/Autres/PS5"]}
    m.refresh()
    ps5 = [g for g in m.games if g.source == "kyty"]
    ok([os.path.basename(g.path) for g in ps5] == ["PPSA28416.lz4.zar"], "dirs.kyty remplace les dossiers par défaut")
    ok(m.dirs_label("kyty") == "~/Autres/PS5", "dossiers affichés dans les Réglages")

    # --- conversion des anciennes clés du temps de jeu
    d = {"PPSA1": {"total": 10, "sessions": 1, "last_end": 5},
         "kyty:PPSA1": {"total": 5, "sessions": 2, "last_end": 9}, "steam:7": {"total": 1}}
    ok(km.convert_keys(d) == 1 and d == {"kyty:PPSA1": {"total": 15, "sessions": 3, "last_end": 9, "title": ""},
                                         "steam:7": {"total": 1}}, "anciennes clés fusionnées avec l'uid")
    print("sources OK")
finally:
    cleanup()
