"""Journal de stabilité : analyse du journal du noyau d'une partie, enregistrement à la fin de chaque partie,
affichage dans la page du jeu."""
import json
import os
import sys
import time

from harness import load_menu, new_menu, cleanup

km, home = load_menu()
sb = sys.modules["bc250_launcher.system.stability"]
SESSION_LOG = os.path.join(home, ".test-data", "journal-session.txt")


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def play(m, game, quit_after=None, limit=10):
    """Lance le jeu, le quitte (combo) au bout de quit_after s si demandé, attend le retour au menu."""
    m.launch(game)
    t = time.time()
    while time.time() - t < limit:
        m.tick()
        if quit_after is not None and m.state == "running" and time.time() - t > quit_after:
            m.quit_game()
        if m.state == "menu" and time.time() - t > 1:
            break
        time.sleep(0.2)


FAULT = "amdgpu 0000:01:00.0: [gfxhub] page fault (src_id:0 ring:24 vmid:3 pasid:32771)"
TIMEOUT = "amdgpu 0000:01:00.0: [drm] *ERROR* ring gfx_0.0.0 timeout, signaled seq=1234, emitted seq=1236"
SEGV = "kyty_emulator[4242]: segfault at 0 ip 00007f3a00001234 sp 00007ffd00000000 error 4 in libc.so.6"

try:
    # --- analyse
    a = sb.analyze("\n".join([FAULT, FAULT, TIMEOUT, "usb 1-2: new device"]), {"kyty_emulator"})
    ok(a["gpu"] == {"faults": 2, "timeouts": 1} and "timeout" in a["gpu_line"] and not a["crash"],
       "erreurs GPU comptées, dernière ligne gardée")
    ok(sb.analyze(SEGV, {"kyty_emulator"})["crash"] == SEGV, "segfault du processus du jeu")
    ok(not sb.analyze("steam[99]: segfault at 0 ip 1", {"kyty_emulator"})["crash"], "segfault d'un autre programme ignoré")
    ok(sb.analyze("traps: kyty_emulator[12] general protection fault ip:1 sp:2", {"kyty_emulator"})["crash"],
       "« traps: … general protection » reconnu")
    ok(sb.analyze("verylongprogram[3]: segfault at 0", {"verylongprogramname"})["crash"],
       "nom tronqué à 15 caractères par le noyau")

    # --- noms des processus suivis
    src = km.source_of
    m = new_menu(km)
    m.conf["home"] = "menu"
    m.journal.sync = True
    gta = next(g for g in m.games if g.title_id == "PPSA38500")
    cp = next(g for g in m.games if g.appid == "1245620")
    emu = next(g for g in m.games if g.title == "Sky Ruins")
    ok(src(gta).crash_names(gta, ["kytyps5-run", "x"]) == {"kyty_emulator"}, "PS5 : kyty_emulator")
    ok(src(cp).crash_names(cp, ["steam", "-gamepadui"]) == set(), "Steam : aucun (le jeu passe par Steam)")
    ok(src(emu).crash_names(emu, ["env", "A=1", "B=2", "/usr/bin/pcsx2-qt", "-batch"]) == {"pcsx2-qt"},
       "émulateur lancé avec env : nom du programme")
    ok(src(emu).crash_names(emu, ["flatpak", "run", "net.pcsx2.PCSX2"]) == set(), "Flatpak : aucun")

    # --- journal Kyty : dernière ligne d'erreur, seulement si écrit pendant la partie
    logs = os.path.join(home, ".local/share/KytyPS5-Native/logs")
    os.makedirs(logs, exist_ok=True)
    with open(os.path.join(logs, "PPSA38500.log"), "w") as f:
        f.write("info: start\n[Error] Vulkan: VK_ERROR_DEVICE_LOST\ninfo: bye\n")
    ok(sb.kyty_log_hint("PPSA38500", time.time() - 60) == "[Error] Vulkan: VK_ERROR_DEVICE_LOST",
       "journal Kyty : dernière ligne d'erreur")
    ok(sb.kyty_log_hint("PPSA38500", time.time() + 3600) == "", "journal Kyty plus ancien que la partie : ignoré")

    # --- partie quittée depuis le menu, sans erreur
    os.makedirs(os.path.dirname(SESSION_LOG), exist_ok=True)
    open(SESSION_LOG, "w").write("usb 1-2: new device\n")
    sb.MIN_S = 0
    km.MIN_SESSION_S = 1
    before = len(m.journal.entries(gta.uid))
    play(m, gta, quit_after=1)
    e = m.journal.last(gta.uid)
    ok(len(m.journal.entries(gta.uid)) == before + 1, "fin de partie : une entrée de plus")
    ok(e["status"] == "ok" and e["quit"] == "user" and e["duration"] >= 0, "quittée depuis le menu, sans erreur")
    ok(e["kernel"].endswith("bc250") and e.get("kyty"), "noyau et version de Kyty notés")
    ok("kyty_log" not in e, "pas de ligne du journal Kyty pour une partie sans erreur quittée par le joueur")

    # --- partie arrêtée seule avec erreurs GPU et plantage
    open(SESSION_LOG, "w").write("\n".join([FAULT, SEGV]) + "\n")
    play(m, gta)
    e = m.journal.last(gta.uid)
    ok(e["status"] == "gpu" and e["gpu"] == {"faults": 1} and e.get("crash"), "erreur GPU (prime sur le plantage)")
    ok(e["quit"] == "self" and e["detail"] == FAULT, "arrêtée par le jeu ; détail = ligne du noyau")
    ok(e.get("kyty_log", "").startswith("[Error]"), "ligne d'erreur du journal Kyty gardée")
    saved = json.load(open(os.path.join(home, ".local/share/bc250-launcher/stability.json")))
    ok(saved[gta.uid][0]["status"] == "gpu", "écrit dans stability.json (plus récente d'abord)")

    # --- partie très courte quittée sans erreur : pas notée ; limite de KEEP entrées
    open(SESSION_LOG, "w").write("")
    sb.MIN_S = 3600
    n = len(m.journal.entries(gta.uid))
    play(m, gta, quit_after=1)
    ok(len(m.journal.entries(gta.uid)) == n, "lancement annulé aussitôt : rien de noté")
    for i in range(sb.KEEP + 5):
        m.journal.add("test:x", {"start": i, "status": "ok"})
    ok(len(m.journal.entries("test:x")) == sb.KEEP and m.journal.entries("test:x")[0]["start"] == sb.KEEP + 4,
       f"{sb.KEEP} parties gardées par jeu")

    # --- jeu qui ne démarre pas
    open(SESSION_LOG, "w").write("")
    m.play = {"uid": "test:y", "start": time.time() - 5, "names": [], "user_quit": False}
    m.end_play(started=False)
    ok(m.journal.last("test:y")["status"] == "nostart" and m.play is None, "« Pas démarré »")

    # --- page du jeu
    m.open_game(gta)
    tabs = m.game_tabs()
    ok(tabs[-1] == "Journal", "onglet Journal en dernier")
    m.gtab = tabs.index("Journal")
    rows = m.game_rows()
    ok(rows and rows[0][0] == "log" and rows[0][1]["status"] == "gpu", "lignes du journal, plus récente d'abord")
    ok(m.last_play_line(gta) == ["Dernière partie : Erreur GPU"], "Aperçu : « Dernière partie »")
    m.draw()
    ok(km.fmt_kernel("7.3.9-1-cachyos") == "noyau 7.3.9 générique" and
       km.fmt_kernel("7.3.9-2.523-cachyos-bc250") == "noyau 7.3.9 BC-250", "noyau BC-250 ou générique")
    ok(km.fmt_session_cause({"status": "gpu", "gpu": {"faults": 2, "resets": 1}}) ==
       "GPU : 2 défaut(s) de page, 1 réinitialisation(s)", "résumé des erreurs GPU")
    m.game = m.steam_ui
    ok("Journal" not in m.game_tabs(), "tuile Steam (Big Picture) : pas de journal")
    print("journal de stabilité : tout est bon")
finally:
    cleanup()
