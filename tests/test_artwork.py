"""Tests de l'étape 9 : jaquettes (images locales, source, SteamGridDB via un faux serveur, tuiles générées)."""
import json
import os
import sys
import time

import shutil

import pygame

from fake_sgdb import Server   # noqa: E402

srv = Server()
os.environ["BC250_SGDB_URL"] = srv.url
os.environ.pop("SGDB_API_KEY", None)

from harness import OUT, load_menu, new_menu, cleanup   # noqa: E402

km, home = load_menu()
aw = sys.modules["bc250_launcher.modules.artwork"]


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def idle(m):
    m.artwork.q.join()
    time.sleep(0.1)


def shot(m, name):
    for _ in range(6):
        m.draw()
        m.fade_from = None       # pas de fondu entre écrans dans la capture
    m.draw()
    pygame.image.save(m.screen, os.path.join(OUT, name + ".png"))


def by_title(m, title):
    return next(g for g in m.games if g.title == title)


try:
    m = new_menu(km)
    kq = by_title(m, "Kingdom Quest")

    # --- sans clé : rien n'est demandé
    ok(aw.sgdb_key(m.conf) is None and not srv.api_calls(), "sans clé : aucune requête")
    ok(next(r for r in m.settings_rows() if r[4] == "sgdb")[3] == "Pas de clé", "Réglages : « Pas de clé »")
    m.open_game(kq)
    m.gtab = m.game_tabs().index("Images")
    ok(m.game_rows() == [], "onglet Images sans clé : explication seulement")
    m.game_open = False
    ok(kq.icon_path is None and m.art(kq, 100, 100) is None, "jeu sans image : tuile générée")

    # --- clé (fichier de MastaG) : recherche des images manquantes
    with open(os.path.join(home, ".config/steamgriddb_api_key"), "w") as f:
        f.write("testkey\n")
    m.refresh()
    time.sleep(2)             # métadonnées des jeux PS5 lues avant leur recherche
    idle(m)
    kq, nr = by_title(m, "Kingdom Quest"), by_title(m, "Neon Rally")
    sky, gta = by_title(m, "Sky Ruins"), by_title(m, "Grand Theft Auto VI")
    calls = srv.api_calls()
    ok(any("autocomplete/Kingdom%20Quest" in c for c in calls), "recherche par titre")
    ok(kq.icon_path and kq.icon_path.endswith("grid-0.png") and kq.hero_path.endswith("hero-0.png"),
       "jaquette et fond téléchargés pour un jeu sans image")
    meta = json.load(open(os.path.join(aw.CACHE_DIR, aw.slug(kq.uid), "meta.json")))
    ok(meta["game"] == {"id": 100, "name": "Kingdom Quest"}, "résultat le plus ressemblant choisi (pas le premier)")
    ok(len(meta["choices"]["grid"]) == 3 and "portrait" in meta["choices"]["grid"][-1],
       "jaquettes carrées d'abord, puis portrait")
    ok(not any("Sky%20Ruins" in c or "Grand%20Theft" in c for c in calls),
       "jeux qui ont leurs images (PS4, PS5) : pas de recherche")
    ok(nr.icon_path is None and meta and json.load(open(os.path.join(aw.CACHE_DIR, aw.slug(nr.uid),
                                                                     "meta.json")))["none"], "jeu introuvable noté")
    ok(not any("autocomplete/" + t in c for c in calls for t in ("Kodi", "Navigateur", "Steam")),
       "applis et tuile Steam : pas de recherche")
    ok(all(os.path.getsize(p) > 0 for p in (kq.icon_path, kq.hero_path)), "fichiers d'images valides")
    ok(m.art(kq, 120, 120) is not None, "tuile affichée avec la jaquette")
    m.page, m.focus = "library", "content"
    m.lib_filter = [f for f, _ in m.lib_filters()].index("emu.ps1")
    shot(m, "library_sgdb")
    m.lib_filter = 0

    # --- cache : pas de nouvelle requête
    n = len(srv.api_calls())
    m.refresh()
    time.sleep(2)
    idle(m)
    kq = by_title(m, "Kingdom Quest")
    ok(len(srv.api_calls()) == n and kq.icon_path.endswith("grid-0.png"),
       "deuxième scan : images du cache, aucune requête (jeu introuvable pas recherché avant 7 jours)")

    # --- onglet Images : autre jaquette, autre fond
    m.open_game(kq)
    m.gtab = m.game_tabs().index("Images")
    rows = m.game_rows()
    ok([r[1]["key"] for r in rows] == ["game", "grid", "hero", "reset"], "onglet Images : 4 lignes")
    ok(rows[0][1]["value"] == "Kingdom Quest" and rows[1][1]["value"].startswith("1 / 3"), "jeu trouvé, jaquette 1 / 3")
    m.gfocus, m.gsel = "rows", 1
    shot(m, "game_images")
    m.on_button("right")
    idle(m)
    ok(kq.icon_path.endswith("grid-1.png"), "› : jaquette suivante téléchargée")
    m.on_button("left"); m.on_button("left")
    idle(m)
    ok(kq.icon_path.endswith("grid-2.png"), "‹ ‹ : tourne dans la liste (portrait)")
    ok(m.art(kq, 120, 120).get_size() == (120, 120), "jaquette portrait recadrée en carré")

    # --- mauvaise correspondance : autre jeu SteamGridDB
    m.gsel = 0
    m.on_button("right")
    idle(m)
    meta = json.load(open(os.path.join(aw.CACHE_DIR, aw.slug(kq.uid), "meta.json")))
    ok(meta["game"]["id"] == 101 and kq.icon_path.endswith("grid-0.png") and "grid-101-0" in meta["choices"]["grid"][0],
       "jeu suivant de la recherche : nouvelles images")
    m.game_open = False

    # --- remplacer l'image d'origine d'un jeu (PS4) puis la rétablir
    src_icon = sky.icon_path
    m.open_game(sky)
    m.gtab = m.game_tabs().index("Images")
    m.gfocus, m.gsel = "rows", 2
    m.on_button("right")
    idle(m)
    ok(sky.hero_path.endswith(".png") and "artwork" in sky.hero_path and sky.icon_path == src_icon,
       "fond SteamGridDB choisi à la main : remplace celui du jeu ; jaquette d'origine gardée")
    m.gsel = 3
    m.on_button("a")
    ok(sky.hero_path.endswith("pic1.png") and "rétablies" in m.message, "« Revenir aux images d'origine »")
    m.game_open = False

    # --- image locale de l'utilisateur : prioritaire
    d = os.path.join(home, ".local/share/bc250-launcher/artwork", aw.slug(kq.uid))
    os.makedirs(d)
    pygame.image.save(pygame.Surface((64, 64)), os.path.join(d, "grid.png"))
    m.artwork.apply(kq)
    ok(kq.icon_path == os.path.join(d, "grid.png") and kq.art_from["grid"] == "local", "image locale prioritaire")
    ok(aw.slug("emu.ps2:Kingdom Quest (Europe).chd") == "emu.ps2_Kingdom_Quest_Europe_.chd", "nom de dossier sûr")

    # --- réglage désactivé, clé refusée
    m.do_system("sgdb")
    ok(m.conf["sgdb"] is False and next(r for r in m.settings_rows() if r[4] == "sgdb")[3] is False,
       "réglage désactivable")
    n = len(srv.api_calls())
    m.refresh()
    time.sleep(2)
    idle(m)
    ok(len(srv.api_calls()) == n, "désactivé : aucune requête")
    m.do_system("sgdb")
    idle(m)
    with open(os.path.join(home, ".config/steamgriddb_api_key"), "w") as f:
        f.write("mauvaise\n")
    shutil.rmtree(os.path.join(aw.CACHE_DIR, aw.slug(by_title(m, "Space Race").uid)))
    m.refresh()
    time.sleep(2)
    idle(m)
    ok(m.artwork.status == "key" and "refusée" in next(r for r in m.settings_rows() if r[4] == "sgdb")[2],
       "clé refusée (401) : signalée dans les Réglages")
    print("jaquettes : tout est bon")
finally:
    cleanup()
    srv.stop()
