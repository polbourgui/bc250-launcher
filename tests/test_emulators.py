"""Tests de l'étape 7 : sources émulateurs (PS4, PS3, PS2, PS1, PSP, Wii U, Switch, Switch 2)."""
import json
import os
import shutil
import sys
import time

from harness import load_menu, new_menu, calls, cleanup

km, home = load_menu()
km.MIN_SESSION_S = 1
emu = sys.modules["bc250_launcher.sources.emulators.emulator"]
cat = sys.modules["bc250_launcher.sources.emulators.catalog"]
sfo = sys.modules["bc250_launcher.sources.emulators.sfo"]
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
    eg = {g.title: g for g in m.games if g.kind == "emu"}

    # --- PARAM.SFO
    raw = sfo.build_sfo({"TITLE": "Été", "TITLE_ID": "CUSA00001", "RESOLUTION": 63})
    ok(sfo.parse_sfo(raw) == {"TITLE": "Été", "TITLE_ID": "CUSA00001", "RESOLUTION": 63}, "lecture d'un PARAM.SFO")
    ok(sfo.parse_sfo(b"pas un sfo") == {}, "fichier qui n'est pas un PARAM.SFO : ignoré")

    # --- découverte
    ok(sorted(eg) == ["Arcade Hero", "Iron Dawn", "Kart Party", "Kingdom Quest", "Mountain Climb", "Neon Rally",
                      "Sky Ruins", "Space Race", "The Legend of Zelda Ocarina of Time", "Tiny Tactics"],
       "jeux trouvés dans ~/Games/<Plateforme> (fichiers cachés, .bin et disques d'un .m3u ignorés)")
    sky, iron, neon = eg["Sky Ruins"], eg["Iron Dawn"], eg["Neon Rally"]
    ok(sky.source == "emu.ps4" and sky.title_id == "CUSA01234" and sky.uid == "emu.ps4:CUSA01234",
       "PS4 : titre et identifiant lus dans sce_sys/param.sfo, uid emu.ps4:<TITLE_ID>")
    ok(sky.icon_path.endswith("icon0.png") and sky.hero_path.endswith("pic1.png"), "PS4 : icon0.png et pic1.png")
    ok(iron.rom.endswith("PS3_GAME/USRDIR/EBOOT.BIN") and iron.icon_path.endswith("ICON0.PNG"),
       "PS3 sur disque : PS3_GAME/USRDIR/EBOOT.BIN, ICON0.PNG")
    ok(neon.source == "emu.ps3" and "dev_hdd0" in neon.rom, "PS3 installé dans RPCS3 (dev_hdd0/game) trouvé")
    ok(sum(g.title_id == "BLES01234" for g in m.games) == 1, "mise à jour PS3 (CATEGORY GD) pas listée comme jeu")
    ok(eg["Space Race"].rom.endswith("Space Race.m3u"), "PS1 multi-disque : le .m3u, pas chaque .cue")
    ok(eg["Arcade Hero"].source == "emu.ps1", "sous-dossiers parcourus")
    ok(eg["Kingdom Quest"].uid == "emu.ps2:Kingdom Quest (Europe).chd", "titre nettoyé ; uid = nom du fichier")
    mc = eg["Mountain Climb"]
    ok(mc.title_id == "0100abcdef000000" and mc.uid == "emu.switch:0100abcdef000000", "Switch : identifiant [0100…]")
    src = km.source_of(sky)
    ok(src.badge(sky) == "PS4" and km.source_of(mc).badge(mc) == "Switch", "pastilles PS4 / Switch")

    # --- filtres
    fl = [f for f, _ in m.lib_filters()]
    ok(fl[:4] == ["all", "kyty", "steam", "heroic"] and "emu.ps2" in fl and "emu.gc" not in fl,
       "filtres : une plateforme seulement si elle a des jeux")
    m.lib_filter = fl.index("emu.ps3")
    ok(sorted(g.title for g in m.library_games()) == ["Iron Dawn", "Neon Rally"], "filtre PS3")
    m.lib_filter = 99
    ok(m.lib_filter_id() == fl[-1], "filtre hors limites ramené au dernier")
    m.lib_filter = 0
    ok(("PS1", 2) in m.games_by_source(), "panneau d'infos : 2 jeux PS1")

    # --- commandes
    root = os.path.join(home, "Games")
    c = src.launch_cmd(sky, m.conf)
    ok(c[1:] == ["-f", "true", "-g", os.path.join(root, "PS4/CUSA01234/eboot.bin")], "shadPS4 -f true -g eboot.bin")
    c = km.source_of(eg["Kingdom Quest"]).launch_cmd(eg["Kingdom Quest"], m.conf)
    ok(os.path.basename(c[0]) == "pcsx2-qt" and c[1:5] == ["-batch", "-nogui", "-fullscreen", "--"], "PCSX2 -batch")
    zelda = eg["The Legend of Zelda Ocarina of Time"]
    c = km.source_of(zelda).launch_cmd(zelda, m.conf)
    ok(c[0] == "env" and "EDEN_NX2_VSYNC_HZ=30" in c and os.path.basename(c[c.index("-f") - 1]) == "lichii-bc250",
       "Switch 2 : lichii-bc250 préféré, variables d'Ocarina of Time (comme lichii-steam-sync)")
    ok(cat.LICHII_MESH_FALLBACK not in c, "lichii-bc250 : repli mesh réglé par l'émulateur lui-même")

    # --- choix de l'émulateur dans les Réglages
    rows = m.emulator_rows()
    ok([r[4] for r in rows] == ["emu.switch2"], "réglage seulement pour Switch 2 (deux émulateurs installés)")
    m.do_system("emu.switch2")
    c = km.source_of(zelda).launch_cmd(zelda, m.conf)
    ok(os.path.basename(c[c.index("-f") - 1]) == "lichii" and cat.LICHII_MESH_FALLBACK in c,
       "Lichii choisi : repli mesh ajouté")
    conf = json.load(open(os.path.join(home, ".config/bc250-launcher/config.json")))
    ok(conf["emulators"]["switch2"] == "lichii", "choix enregistré dans config.json")
    m.do_system("emu.switch2")

    # --- lancement, suivi, temps de jeu
    m.launch(eg["Kingdom Quest"])
    time.sleep(0.5)
    ok("pcsx2-qt -batch -nogui -fullscreen -- " + os.path.join(root, "PS2/Kingdom Quest (Europe).chd") in calls(home),
       "jeu PS2 lancé par PCSX2")
    ok(wait(m, "running"), "jeu suivi (fichier du jeu dans la ligne de commande)")
    ok(wait(m, "menu"), "fin du jeu : retour au menu")
    ok(m.stats.get("emu.ps2:Kingdom Quest (Europe).chd")["total"] > 0, "temps de jeu compté")

    # --- arrêt
    os.environ["BC250_FAKE_GAME_S"] = "60"
    m.launch(iron)
    ok(wait(m, "running"), "jeu PS3 suivi (chemin avec crochets)")
    m.quit_game()
    ok(wait(m, "menu") and not km.source_of(iron).game_pids(iron), "quitter : émulateur arrêté")

    # --- gamescope autorisé pour les émulateurs
    m.open_game(sky)
    ok("Gamescope" in m.game_tabs(), "page du jeu : onglet Gamescope")
    m.game_open = False
    m.conf["gamescope"] = {sky.uid: {"enabled": True}}
    m.launch(sky)
    time.sleep(0.5)
    ok("gamescope -f -W" in calls(home) and "-- " + os.path.join(bindir, "shadps4") + " -f true -g" in calls(home),
       "shadPS4 lancé dans gamescope")
    m.quit_game()
    wait(m, "menu")
    m.conf.pop("gamescope")
    os.environ["BC250_FAKE_GAME_S"] = "3"

    # --- émulateur absent
    kp = eg["Kart Party"]
    m.launch(kp)
    ok(m.state == "menu" and "Wii U" in m.message and "info.cemu.Cemu" in m.message, "Wii U sans Cemu : paquet à installer")
    m.message = ""

    # --- Flatpak
    real_which = shutil.which
    km.shutil.which = lambda x, *a, **k: (None if x in ("cemu", "Cemu") else real_which(x, *a, **k))
    flat = os.path.join(bindir, "flatpak")
    open(flat, "w").write("#!/bin/sh\necho \"flatpak $*\" >> \"$BC250_TEST_CALLS\"\n")
    os.chmod(flat, 0o755)
    os.makedirs(os.path.join(home, ".local/share/flatpak/app/info.cemu.Cemu"))
    c = km.source_of(kp).launch_cmd(kp, m.conf)
    ok(c[:3] == ["flatpak", "run", "info.cemu.Cemu"] and c[3:5] == ["-f", "-g"], "Cemu en Flatpak : flatpak run")
    km.shutil.which = real_which

    # --- dossiers configurables
    m.conf.setdefault("dirs", {})["emu.ps2"] = ["~/Ailleurs/PS2"]
    ok(km.source_of(eg["Kingdom Quest"]).scan(m.conf) == [], "dossier PS2 configurable (conf[\"dirs\"][\"emu.ps2\"])")
    print("émulateurs : tout est bon")
finally:
    cleanup()
