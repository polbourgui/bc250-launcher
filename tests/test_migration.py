"""Tests de l'étape 2 : migration kyty-menu -> bc250-launcher, sauvegardes .bak, scripts renommés."""
import json
import os
import shutil
import subprocess
import time

from harness import load_menu, new_menu, cleanup, ROOT

km, home = load_menu()


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def read(path):
    with open(path) as f:
        return f.read()


H = lambda *p: os.path.join(home, *p)  # noqa: E731
try:
    # --- ancienne installation : config, thème, cache, journal de conversion (+ stats.json des fixtures)
    write(H(".config/kyty-menu/config.json"), json.dumps({"sleep_min": 10, "anim": False}))
    write(H(".config/kyty-menu/themes/Test.json"), json.dumps({"name": "Test migré", "accent": "#ff0000"}))
    write(H(".cache/kyty-menu/update.log"), "ancien journal\n")
    write(H(".cache/kyty-menu/sizes.json.tmp"), "temporaire")
    write(H(".cache/kyty-convert.log"), "conversion\n")
    old_stats = read(H(".local/share/kyty-menu/stats.json"))
    ok(not os.path.exists(H(".local/share/bc250-launcher")), "rien au nouvel emplacement avant le démarrage")

    m = new_menu(km)
    new_conf = json.loads(read(H(".config/bc250-launcher/config.json")))
    new_conf.pop("lang", None)
    ok(new_conf == json.loads(read(H(".config/kyty-menu/config.json"))), "config copiée")
    ok(m.conf.get("sleep_min") == 10, "le menu utilise la config migrée")
    ok(m.conf.get("lang") == "fr", "ancienne installation : langue fixée en français")
    ok("Test migré" in m.themes, "thème personnel migré")
    ok(os.path.exists(H(".cache/bc250-launcher/update.log")), "cache copié (journal des mises à jour)")
    ok(not os.path.exists(H(".cache/bc250-launcher/sizes.json.tmp")), "fichiers temporaires ignorés")
    ok(read(H(".cache/bc250-launcher/convert.log")) == "conversion\n", "journal de conversion copié")
    ok(m.stats.get("kyty:PPSA38500")["total"] > 0, "temps de jeu migré et lu (clé kyty:<id>)")
    saved = json.loads(read(H(".local/share/bc250-launcher/stats.json")))
    ok(all(":" in k for k in saved) and "steam:1245620" in saved, "clés du temps de jeu converties en uid")
    ok("PPSA38500" in json.loads(read(H(".local/share/bc250-launcher/stats.json.bak-bc250-launcher"))),
       "copie de stats.json avant conversion")
    ok(read(H(".local/share/kyty-menu/stats.json")) == old_stats, "anciens fichiers intacts (copie, pas déplacement)")
    ok(os.path.exists(km.migrate.MARKER), "marqueur de migration posé")
    ok("migration depuis kyty-menu" in read(km.migrate.LOG), "journal de migration écrit")

    # --- pas de seconde migration ; même forcée, rien n'est écrasé
    write(H(".config/bc250-launcher/config.json"), json.dumps({"sleep_min": 30}))
    ok(km.migrate.run()["done"], "pas de nouvelle migration au démarrage suivant")
    r = km.migrate.run(force=True)
    ok(r["copied"] == 0 and r["kept"] > 0 and json.loads(read(H(".config/bc250-launcher/config.json")))
       ["sleep_min"] == 30, "--migrate ne réécrase pas les fichiers déjà migrés")

    # --- erreur de copie : pas de marqueur, nouvel essai au démarrage suivant
    os.remove(km.migrate.MARKER)
    write(H(".config/kyty-menu/nouveau.json"), "{}")
    real_copy = km.migrate.shutil.copy2
    km.migrate.shutil.copy2 = lambda *a, **k: (_ for _ in ()).throw(OSError("disque plein"))
    r = km.migrate.run()
    km.migrate.shutil.copy2 = real_copy
    ok(r["errors"] and not os.path.exists(km.migrate.MARKER), "erreur de copie -> pas de marqueur")
    r = km.migrate.run()
    ok(r["copied"] == 1 and os.path.exists(km.migrate.MARKER), "nouvel essai : copie du manquant, puis marqueur")

    # --- sauvegarde .bak : une seule, l'ancienne (.bak-kytymenu) compte
    tid_file = H(".config/KytyPS5-Native/menu/PPSA38500")
    km._backed_up.clear()
    write(tid_file + ".bak-kytymenu", "original")
    km.atomic_write(tid_file, "modifié")
    ok(not os.path.exists(tid_file + ".bak-bc250-launcher"), "pas de 2e sauvegarde si .bak-kytymenu existe")
    other = H(".config/KytyPS5-Native/env/PPSA38500")
    write(other, "A=1\n")
    km.atomic_write(other, "A=2\n")
    ok(read(other + ".bak-bc250-launcher") == "A=1\n", "sauvegarde .bak-bc250-launcher de l'original")

    # --- bc250-steam-shortcuts : kytyps5-run -> bc250-handoff, kyty-handoff laissé tel quel ; --undo
    vdf = H(".local/share/Steam/userdata/1325595909/config/shortcuts.vdf")
    data = open(vdf, "rb").read()
    ok(data.count(b"/usr/local/bin/kyty-handoff") == 1, "fixture : un raccourci passe par kyty-handoff")
    # ajoute un 2e raccourci (copie du 1er) qui passe encore par kytyps5-run
    body = data[:-2]                     # sans les deux 0x08 de fin (fin de liste, fin de fichier)
    start = body.index(b"\x000\x00")     # premier raccourci (clé « 0 »)
    first = body[start:]
    second = first.replace(b"\x000\x00", b"\x001\x00", 1).replace(b"/usr/local/bin/kyty-handoff",
                                                                    b"/usr/bin/kytyps5-run")
    with open(vdf, "wb") as f:
        f.write(body + second + b"\x08\x08")
    env = dict(os.environ, HOME=home)
    tool = os.path.join(ROOT, "scripts", "bc250-steam-shortcuts")
    subprocess.run([tool], env=env, capture_output=True)
    data = open(vdf, "rb").read()
    ok(data.count(b"/usr/local/bin/bc250-handoff") == 1 and data.count(b"/usr/local/bin/kyty-handoff") == 1
       and b"kytyps5-run" not in data, "raccourci PS5 passé par bc250-handoff, l'ancien kyty-handoff gardé")
    ok(data.endswith(b"\x08"), "shortcuts.vdf se termine par 0x08")
    baks = [f for f in os.listdir(os.path.dirname(vdf)) if ".bak-bc250-" in f]
    ok(len(baks) == 1, "sauvegarde datée de shortcuts.vdf avant écriture")
    subprocess.run([tool, "--undo"], env=env, capture_output=True)
    data = open(vdf, "rb").read()
    ok(data.count(b"/usr/bin/kytyps5-run") == 2 and b"handoff" not in data, "--undo remet les deux sur kytyps5-run")

    # --- bc250-handoff : écrit la demande dans le dossier du launcher et ferme Steam
    os.makedirs(km.RUNTIME, exist_ok=True)
    write(os.path.join(km.RUNTIME, "pid"), str(os.getpid()))
    subprocess.run([os.path.join(ROOT, "scripts", "bc250-handoff"), "/jeux/PPSA38500.lz4.zar"], env=env)
    ok(read(km.REQUEST).strip() == "/jeux/PPSA38500.lz4.zar", "bc250-handoff transmet le jeu au launcher")
    time.sleep(0.3)

    # --- une installation neuve, sans ancien dossier : marqueur posé, rien copié
    for d in (".config/kyty-menu", ".local/share/kyty-menu", ".cache/kyty-menu"):
        shutil.rmtree(H(d))
    os.remove(H(".cache/kyty-convert.log"))
    os.remove(km.migrate.MARKER)
    r = km.migrate.run()
    ok(r["copied"] == 0 and not r["errors"] and os.path.exists(km.migrate.MARKER), "installation neuve : rien à migrer")
    print("migration OK")
finally:
    cleanup()
