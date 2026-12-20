"""Tests de l'étape 6 : source Heroic (Epic, GOG, ajouts manuels) — découverte, lancement, suivi, arrêt."""
import os
import shutil
import subprocess
import sys
import time

from harness import load_menu, new_menu, calls, cleanup

km, home = load_menu()
km.MIN_SESSION_S = 1
hr = sys.modules["bc250_launcher.sources.heroic"]
bindir = os.environ["BC250_TEST_BIN"]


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
    hg = [g for g in m.games if g.source == "heroic"]
    by = {g.appid: g for g in hg}

    # --- découverte
    ok(sorted(g.title for g in hg) == ["Fortress Siege", "Nebula Drift", "Pixel Quest"],
       "jeux Epic, GOG et ajout manuel trouvés (DLC et jeux non installés ignorés)")
    fs, nd, pq = by["Fortress"], by["1207658924"], by["sl-pixel"]
    ok(fs.uid == "heroic:Fortress" and fs.store == "legendary" and nd.store == "gog", "uid heroic:<appName>, boutique")
    ok(nd.title == "Nebula Drift", "titre GOG lu dans store_cache (installed.json n'a que l'identifiant)")
    ok(fs.icon_path and fs.hero_path and nd.icon_path, "jaquettes prises dans images-cache d'Heroic")
    ok(nd.hero_path.endswith(km.hashlib.sha256(b"https://example.invalid/art/nebula_cover.jpg").hexdigest()),
       "image de fond GOG : repli sur art_cover")
    ok(pq.icon_path is None, "jeu sans image : pas de jaquette (tuile par défaut)")
    src = km.source_of(fs)
    ok((src.badge(fs), src.badge(nd), src.badge(pq)) == ("EPIC", "GOG", "PC"), "badges EPIC / GOG / PC")
    ok((src.label(fs), src.label(nd)) == ("Epic Games", "GOG"), "libellés de boutique")
    ok(fs.disk_hint == 32 * 2**30, "taille d'installation Epic reprise de legendary")
    ok(("Epic / GOG", 3) in m.games_by_source(), "panneau d'infos : 3 jeux Epic / GOG")

    # --- filtre de la bibliothèque
    m.lib_filter = [f for f, _ in m.lib_filters()].index("heroic")
    lib = m.library_games()
    ok(len(lib) == 3 and all(g.source == "heroic" for g in lib), "filtre « Epic / GOG »")
    m.lib_filter = 0
    ok(fs in m.library_games(), "jeux Heroic dans « Tous »")

    # --- page du jeu : pas d'onglets Kyty ni gamescope
    m.open_game(fs)
    ok("Gamescope" not in m.game_tabs() and not m.patches, "page du jeu : ni gamescope ni patchs")
    m.game_open = False

    # --- lancement, suivi, fin du jeu
    m.launch(fs)
    time.sleep(0.5)
    ok("heroic --no-gui heroic://launch?appName=Fortress&runner=legendary" in calls(home),
       "lancé par heroic --no-gui heroic://launch?appName=…&runner=legendary")
    ok(wait(m, "running"), "jeu suivi (processus dans le dossier du jeu)")
    ok(wait(m, "menu"), "fin du jeu : retour au menu")
    ok(m.stats.get(fs.uid)["total"] > 0, "temps de jeu compté sous heroic:Fortress")

    # --- arrêt depuis le launcher (dossier avec espace, GOG)
    os.environ["BC250_FAKE_GAME_S"] = "60"
    m.launch(nd)
    ok(wait(m, "running"), "jeu GOG suivi (dossier avec espace)")
    pids = hr.game_pids(nd)
    ok(pids, "processus du jeu trouvés")
    m.quit_game()
    ok(wait(m, "menu"), "quitter le jeu : processus arrêtés, retour au menu")
    ok(not hr.game_pids(nd), "plus aucun processus du jeu")
    os.environ["BC250_FAKE_GAME_S"] = "3"

    # --- ligne de commande Wine (Z:\…) reconnue
    win = "Z:" + os.path.realpath(fs.path).replace("/", "\\") + "\\Siege.exe"
    p = subprocess.Popen(["sh", "-c", "sleep 30", win])
    time.sleep(0.2)
    ok(p.pid in hr.game_pids(fs), "processus Wine reconnu par son chemin Z:\\…")
    p.kill()
    p.wait()

    # --- Heroic en Flatpak, puis absent
    real_which = shutil.which
    km.shutil.which = lambda x, *a, **k: None if x == "heroic" else real_which(x, *a, **k)
    ok(hr.heroic_cmd() is None, "ni heroic ni Flatpak : source indisponible")
    ok(not src.available(), "available() faux sans Heroic")
    flat = os.path.join(bindir, "flatpak")
    open(flat, "w").write("#!/bin/sh\necho \"flatpak $*\" >> \"$BC250_TEST_CALLS\"\n")
    os.chmod(flat, 0o755)
    os.makedirs(os.path.join(home, ".var/app", hr.FLATPAK_ID), exist_ok=True)
    ok(hr.heroic_cmd() == ["flatpak", "run", hr.FLATPAK_ID], "Heroic Flatpak : flatpak run " + hr.FLATPAK_ID)
    ok(src.launch_cmd(pq)[:4] == ["flatpak", "run", hr.FLATPAK_ID, "--no-gui"], "lancement par Flatpak")
    km.shutil.which = real_which

    # --- config Flatpak seule
    flat_conf = os.path.join(home, ".var/app", hr.FLATPAK_ID, "config/heroic")
    os.makedirs(os.path.dirname(flat_conf), exist_ok=True)
    os.rename(os.path.join(home, ".config/heroic"), flat_conf)
    ok(len(hr.find_heroic_games()) == 3, "config Flatpak (~/.var/app/…/config/heroic) lue")
    shutil.rmtree(flat_conf)
    ok(hr.find_heroic_games() == [] and not src.available(), "pas de config Heroic : aucun jeu, source masquée")
    m.refresh()
    time.sleep(0.5)
    ok(not any(g.source == "heroic" for g in m.games), "rescan sans Heroic : jeux retirés")
    print("Heroic : tout est bon")
finally:
    cleanup()
