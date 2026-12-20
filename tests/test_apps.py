"""Tests de l'étape 8 : source applis (fichiers .desktop) — catalogue, choix, lancement, suivi, arrêt."""
import json
import os
import sys
import time

from harness import load_menu, new_menu, calls, cleanup

km, home = load_menu()
km.MIN_SESSION_S = 1
ap = sys.modules["bc250_launcher.sources.apps"]


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def wait(m, state, limit=8):
    t = time.time()
    while time.time() - t < limit and m.state != state:
        m.tick()
        time.sleep(0.2)
    return m.state == state


try:
    m = new_menu(km)
    m.conf["home"] = "menu"
    src = km.BY_ID["apps"]

    # --- lecture des .desktop
    e = ap.parse_desktop(os.path.join(home, "usr/share/applications/firefox.desktop"))
    ok(e["Exec"] == "firefox %u" and e["Name[fr]"] == "Navigateur Firefox", "[Desktop Entry] lu (pas les actions)")
    ok(ap.exec_args({"Exec": 'app --x "%f" %U --name=%c %%done %i', "Name": "Mon appli", "Icon": "ic"}, "/p") ==
       ["app", "--x", "--name=Mon appli", "%done", "--icon", "ic"], "codes %f %U %c %% %i de la ligne Exec")

    # --- catalogue
    ok(sorted(src.all) == ["com.obsproject.Studio.desktop", "firefox.desktop", "io.github.movacx.bc250-control-center.desktop", "kodi.desktop",
                           "org.gnome.Calculator.desktop", "org.kde.konsole.desktop"],
       "catalogue : terminal, NoDisplay, TryExec absent et Steam exclus ; exports Flatpak lus")
    ok(src.all["org.gnome.Calculator.desktop"][1]["Name"] == "Calculatrice", ".desktop de l'utilisateur prioritaire")

    # --- défauts
    apps = {g.appid: g for g in m.games if g.kind == "app"}
    ok(sorted(apps) == ["com.obsproject.Studio.desktop", "firefox.desktop", "io.github.movacx.bc250-control-center.desktop", "kodi.desktop"],
       "rien de choisi : Firefox, Kodi, OBS, BC250 Control Center installés proposés d'office")
    fx, kodi, obs = apps["firefox.desktop"], apps["kodi.desktop"], apps["com.obsproject.Studio.desktop"]
    ok(fx.title == "Navigateur Firefox" and fx.uid == "apps:firefox.desktop", "nom localisé, uid apps:<id>")
    ok(fx.icon_path.endswith("256x256/apps/firefox.png"), "icône : la plus grande du thème hicolor")
    ok(kodi.icon_path.endswith("scalable/apps/kodi.svg"), "icône SVG si pas de PNG")
    ok("flatpak/exports/share/icons" in obs.icon_path, "icône d'une appli Flatpak")
    ok(m.lib_filters()[-1] == ("apps", "Applis"), "filtre « Applis » en dernier")
    ok(not any(g.kind == "app" for g in m.storage_games()), "applis absentes de Stockage")
    ok(any(g.source == "emu.ps2" for g in m.storage_games()), "Stockage : jeux émulés et Heroic aussi")

    # --- tuile : icône centrée
    img = m.art(kodi, 200, 200, 10)
    ok(img is not None and img.get_size() == (200, 200), "tuile d'appli : icône centrée sur un fond")
    ok(m.art(kodi, 400, 200, wide=True) is None, "pas d'image large pour une appli")

    # --- choix dans les Réglages
    row = next(r for r in m.settings_rows() if r[4] == "apps")
    ok(row[3] == "4 choisie(s)", "réglage « Applis » : 4 choisies")
    m.do_system("apps")
    ok(m.apps_open and m.view_key()[7], "écran de choix des applis ouvert")
    names = [r[1] for r in m.apps_rows()]
    ok(names == ["BC250 Control Center", "Calculatrice", "Kodi", "Konsole", "Navigateur Firefox", "OBS Studio"], "liste triée par nom")
    m.apps_i = names.index("Konsole")
    m.on_apps("a")
    m.apps_i = names.index("OBS Studio")
    m.on_apps("a")
    conf = json.load(open(os.path.join(home, ".config/bc250-launcher/config.json")))
    ok(sorted(conf["apps"]) == ["firefox.desktop", "io.github.movacx.bc250-control-center.desktop", "kodi.desktop", "org.kde.konsole.desktop"],
       "Konsole ajoutée, OBS retirée (config.json)")
    m.on_apps("b")
    ok(not m.apps_open and sorted(g.appid for g in m.games if g.kind == "app") ==
       ["firefox.desktop", "io.github.movacx.bc250-control-center.desktop", "kodi.desktop", "org.kde.konsole.desktop"], "retour : bibliothèque mise à jour")

    # --- lancement et suivi (Firefox rend la main tout de suite, son enfant garde la fenêtre)
    m.launch(fx)
    time.sleep(0.5)
    ok("firefox \n" in calls(home) or calls(home).rstrip().endswith("firefox"), "lancé par la ligne Exec (sans %u)")
    ok(wait(m, "running"), "appli suivie par sa session de processus (enfant de firefox)")
    ok(wait(m, "menu"), "appli fermée : retour au menu")
    ok(m.stats.get(fx.uid)["total"] > 0, "temps d'utilisation compté")

    # --- arrêt
    os.environ["BC250_FAKE_GAME_S"] = "60"
    m.launch(kodi)
    ok(wait(m, "running"), "Kodi suivi")
    ok("kodi --standalone" in calls(home), "Kodi lancé avec --standalone")
    m.quit_game()
    ok(wait(m, "menu") and not src._pids(kodi), "quitter : session de l'appli arrêtée")
    os.environ["BC250_FAKE_GAME_S"] = "3"

    # --- appli qui ne démarre pas (programme introuvable ou fin immédiate)
    kon = next(g for g in m.games if g.appid == "org.kde.konsole.desktop")
    m.launch(kon)
    ok(m.state == "menu" and "konsole" in m.message, "programme introuvable : message")
    m.message = ""
    calc = ap.catalog()["org.gnome.Calculator.desktop"]
    g = km.Game(calc[0], source="apps")
    g.kind, g.appid, g.title = "app", "org.gnome.Calculator.desktop", "Calculatrice"
    open(os.path.join(os.environ["BC250_TEST_BIN"], "gnome-calculator"), "w").write("#!/bin/sh\nexit 0\n")
    os.chmod(os.path.join(os.environ["BC250_TEST_BIN"], "gnome-calculator"), 0o755)
    m.launch(g)
    t0 = time.time()
    ok(wait(m, "menu", 10) and time.time() - t0 < 8 and "pas démarré" in m.message,
       "appli finie aussitôt : abandon après 3 s, sans attendre 30 s")

    # --- tout décocher
    m.conf["apps"] = []
    m.refresh()
    ok(not any(g.kind == "app" for g in m.games) and "apps" not in [f for f, _ in m.lib_filters()],
       "aucune appli choisie : ni tuiles ni filtre")
    print("applis : tout est bon")
finally:
    cleanup()
