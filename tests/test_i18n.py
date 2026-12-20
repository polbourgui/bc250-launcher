"""Tests de l'étape 4 : traductions FR/EN, glyphes par famille de manette, taille d'écran et marge TV."""
import json
import os
import string

from harness import load_menu, new_menu, cleanup, ROOT

km, home = load_menu()


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def fields(s):
    return sorted((f or "") + (spec or "") for _, f, spec, _ in string.Formatter().parse(s) if f is not None)


try:
    from bc250_launcher.i18n import keys as keymod
    import bc250_launcher.i18n as i18n
    keys = keymod.keys()
    en = json.load(open(os.path.join(ROOT, "bc250_launcher/i18n/en.json"), encoding="utf-8"))
    missing = sorted(k for k in keys if k not in en)
    ok(not missing, f"{len(keys)} textes, tous traduits en anglais" + (f" (manque : {missing[:3]})" if missing else ""))
    stale = sorted(k for k in en if k not in keys)
    ok(not stale, "pas de traduction orpheline" + (f" ({stale[:3]})" if stale else ""))
    bad = [k for k, v in en.items() if len(fields(k)) != len(fields(v))]
    ok(not bad, "mêmes emplacements {} dans chaque traduction" + (f" ({bad[:2]})" if bad else ""))

    ok(i18n.detect_lang({"LANG": "fr_FR.UTF-8"}) == "fr", "LANG=fr_FR -> français")
    ok(i18n.detect_lang({"LANG": "de_DE.UTF-8"}) == "en", "autre langue -> anglais")
    ok(i18n.detect_lang({"LANG": "en_US.UTF-8", "LC_MESSAGES": "fr_CA.UTF-8"}) == "fr", "LC_MESSAGES prime sur LANG")
    ok(i18n.detect_lang({"LANG": "C.UTF-8"}) == "en", "C -> anglais")

    m = new_menu(km)
    ok(i18n.lang() == "fr", "langue auto du test : français")
    ok(km.fmt_size(3 * 2**29) == "1,5 Go" and km.fmt_ago(0) == "jamais", "formats en français")
    m.do_system("lang")                  # auto -> fr
    m.do_system("lang")                  # fr -> en
    ok(m.conf["lang"] == "en" and i18n.lang() == "en", "réglage Langue : anglais")
    ok(km.fmt_size(3 * 2**29) == "1.5 GB" and km.fmt_playtime(30) == "less than a minute", "formats en anglais")
    ok(m.settings_rows()[0][1] == "OBS (NDI output)" and km.t("{} jeu(x) trouvé(s).", 3) == "3 game(s) found.",
       "interface en anglais")
    conf = json.load(open(os.path.join(home, ".config/bc250-launcher/config.json")))
    ok(conf.get("lang") == "en", "langue enregistrée dans config.json")
    m.do_system("lang")
    ok(m.conf["lang"] == "auto" and i18n.lang() == "fr", "retour à Auto (langue du système)")

    # --- familles de manette
    D = km.detect_family
    ok(D("PS5 Controller") == "playstation" and D("DualSense Wireless Controller") == "playstation"
       and D("Wireless Controller") == "playstation", "DualSense / DualShock -> PlayStation")
    ok(D("Xbox Wireless Controller") == "xbox" and D("Microsoft X-Box 360 pad") == "xbox", "Xbox")
    ok(D("Nintendo Switch Pro Controller") == "nintendo", "Nintendo")
    ok(D("8BitDo SN30 Pro") == "generic" and D("") == "generic", "autres -> générique")
    ok(m.pad_family() == "generic" and m.bname("GUIDE") == "Guide", "sans manette : glyphes génériques")
    m.pad_families, m.last_pad = {1: "xbox", 2: "playstation"}, 2
    ok(m.pad_family() == "playstation" and m.bname("GUIDE") == "PS" and m.bname("BACK") == "Create",
       "auto : manette utilisée en dernier (PlayStation)")
    m.conf["buttons"] = "xbox"
    ok(m.pad_family() == "xbox" and m.bname("BACK") == "View", "réglage Boutons forcé : Xbox")
    m.do_system("buttons")
    ok(m.conf["buttons"] == "nintendo" and m.bname("OPT") == "+", "réglage Boutons : cycle vers Nintendo")
    m.conf["buttons"] = "auto"

    # --- taille d'écran et marge TV
    ok(km.window_size("1920x1080") == (1920, 1080) and km.window_size("n'importe") == (1280, 720),
       "BC250_LAUNCHER_SIZE")
    ok((m.W, m.H, m.ox, m.oy) == (1280, 720, 0, 0) and abs(m.s - 720 / 1080) < 1e-9, "720p : échelle 0,667")
    m.do_system("overscan")
    ok(m.conf["overscan"] == 2 and (m.W, m.H) == (1228, 690) and (m.ox, m.oy) == (26, 15), "marge TV 2 %")
    m.draw()
    ok(m.display.get_at((5, 5))[:3] == (0, 0, 0), "bord noir autour de l'image")
    for _ in range(3):
        m.do_system("overscan")
    ok(m.conf["overscan"] == 0 and (m.W, m.H) == (1280, 720), "marge TV : retour à Aucune")
    print("i18n OK")
finally:
    cleanup()
