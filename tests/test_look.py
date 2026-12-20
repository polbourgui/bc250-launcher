"""Personnalisation façon CSS Loader : retouches empilables (ui/look.py), écran Réglages > Personnalisation."""
import json
import os
import sys

from harness import load_menu, new_menu, OUT, cleanup

km, home = load_menu()
import pygame  # noqa: E402

lk = sys.modules["bc250_launcher.ui.look"]
CONF = os.path.join(home, ".config/bc250-launcher")


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def shot(m, name):
    for _ in range(8):
        m.load_thumbs()
        m.draw()
    pygame.image.save(m.screen, os.path.join(OUT, f"{name}.png"))
    print("  ", name)


def saved():
    with open(os.path.join(CONF, "config.json")) as f:
        return json.load(f).get("look", {})


try:
    # --- format des retouches
    ok(lk.clean_look({"radius": 9, "tile_shape": "rond", "captions": "non", "focus": "zoom", "inconnu": 1}) ==
       {"radius": 2.5, "focus": "zoom"}, "valeurs filtrées : bornes, listes, types, clés inconnues")
    ok(lk.clean_colors({"accent": "#ff0000", "text": "rouge", "pas_une_couleur": "#000"}) == {"accent": "#ff0000"},
       "couleurs : seulement des clés de thème en hexadécimal valide")
    with open(os.path.join(CONF, "snippets", "casse.json"), "w") as f:
        f.write("{ pas du json")
    with open(os.path.join(CONF, "snippets", "z-perso.json"), "w") as f:
        json.dump({"name": "Perso", "look": {"tile_size": 1.3, "captions": False}, "builtin": True}, f)
    sn = lk.load_snippets()
    ids = [x["id"] for x in sn]
    ok(ids[:9] == ["corners", "portrait", "grid", "captions", "text", "background", "sidebar", "focus", "accent"],
       "9 retouches intégrées, dans l'ordre")
    ok(ids[9:] == ["user:exemple-neon", "user:z-perso"], "retouches de l'utilisateur ensuite ; JSON cassé ignoré")
    neon = sn[9]
    ok(len(neon["choices"]) == 2 and neon["look"] == {"focus": "ring", "radius": 0.4}, "exemple Néon : look et variantes")
    ok(not sn[10]["builtin"], "« builtin » d'un fichier utilisateur ignoré")

    # --- composition
    theme = dict(km.BUILTIN_THEMES["Nord"], look={"radius": 0, "focus": "ring"})
    look, colors = lk.compose(theme, sn, {})
    ok(look["radius"] == 0 and look["focus"] == "ring" and look["tile_shape"] == "square", "look porté par le thème")
    look, colors = lk.compose(theme, sn, {"corners": 1, "user:exemple-neon": 1, "accent": 0})
    ok(look["radius"] == 0.4, "ordre de la liste : la retouche suivante l'emporte (Néon après Coins)")
    ok(colors["accent"] == "#ff2bd6" and colors["focus"] == "#3d1238",
       "couleurs : Néon Magenta, plus loin dans la liste, l'emporte sur l'accent Orange")
    ok(lk.active_choice(sn[0], {"corners": 7}) == 0 and lk.active_choice(sn[1], {"portrait": False}) is None,
       "variante hors limites -> 1re ; false = désactivée")
    states, cur = [], {}
    for _ in range(4):
        v = lk.step_snippet(sn[0], cur)
        cur = {} if v is None else {"corners": v}
        states.append(v)
    ok(states == [0, 1, None, 0], "‹ › : désactivée -> Carrés -> Très arrondis -> désactivée")
    ok(lk.step_snippet(sn[1], {}) == 0 and lk.step_snippet(sn[1], {"portrait": 0}) is None, "interrupteur")

    # --- dans le menu
    m = new_menu(km)
    m.conf["anim"] = False
    m.conf.pop("home", None)
    tile, m.steam_ui = m.steam_ui, m.steam_ui or True
    ok(m.home() == "menu", "accueil au démarrage : le launcher par défaut, même avec Steam installé")
    m.conf["home"] = "steam"
    ok(m.home() == "steam", "accueil au démarrage : Steam si choisi")
    m.conf["home"] = "menu"
    m.steam_ui = tile
    m.snippets = lk.load_snippets()
    row = next(r for r in m.settings_rows() if r[4] == "look")
    ok(row[1] == "Personnalisation" and row[3] == "", "réglage « Personnalisation », rien d'actif")
    m.do_system("look")
    ok(m.look_open and m.any_overlay() and m.view_key()[8], "écran Personnalisation ouvert")
    rows = m.look_rows()
    ok(rows[0][4] == "theme" and rows[-1][4] == "look:reset" and len(rows) == 1 + 11 + 1,
       "lignes : thème, 11 retouches, réinitialiser")
    w0, h0, _, cols0, _ = m.lib_grid()
    m.look_i = 2                                  # Jaquettes en boîte
    m.on_look("a")
    w1, h1, _, cols1, _ = m.lib_grid()
    ok(m.look["tile_shape"] == "portrait" and h1 > w1 and w1 < w0 and cols1 > cols0,
       "jaquettes en boîte : 2:3, plus de colonnes")
    ok(saved() == {"portrait": 0}, "enregistré dans config.json")
    acc = m.c["accent"]
    m.look_i = 9                                  # Couleur d'accent
    m.on_look("right")
    ok(m.c["accent"] == (255, 138, 31) and acc != m.c["accent"], "accent Orange appliqué tout de suite")
    m.on_look("left")
    ok(m.c["accent"] == acc and "accent" not in saved(), "‹ : retour à l'accent du thème")
    fh = m.f_row.get_height()
    m.look_i = 5                                  # Texte agrandi
    m.on_look("right")
    m.on_look("right")
    ok(m.look["font_scale"] == 1.25 and m.f_row.get_height() > fh, "texte très grand : polices recréées")
    m.on_look("right")
    ok(m.f_row.get_height() == fh, "texte normal à nouveau")
    m.look_i = 1                                  # Coins
    m.on_look("a")
    ok(m.R(12) == 0 and m.look["radius"] == 0, "coins carrés : rayon 0")
    row = next(r for r in m.settings_rows() if r[4] == "look")
    ok(row[3] == "2 active(s)", "Réglages : 2 retouches actives")
    m.look_i = 0
    m.on_look("right")
    ok(m.theme_name == "PS5" and m.conf["theme"] == "PS5", "thème changé depuis cet écran")

    # rendus : écran de personnalisation et bibliothèque avec des retouches
    m.look_i = 2
    shot(m, "look_portrait")
    m.on_look("b")
    ok(not m.look_open, "B : retour aux Réglages")
    m.conf["look"] = {"portrait": 0, "focus": 0, "user:exemple-neon": 0}
    m.apply_theme()
    m.page, m.focus, m.lib_filter, m.lib_i = "library", "content", 0, 2
    shot(m, "library_look_portrait")
    m.conf["look"] = {"captions": 0, "focus": 1, "grid": 0, "corners": 0, "background": 1, "sidebar": 1}
    m.apply_theme()
    ok(m.look["sidebar_clock"] is False and m.look["background"] == "game", "barre épurée, fond du jeu")
    shot(m, "library_look_zoom")
    m.page = "home"
    m.home_row, m.home_col = 1, 1
    shot(m, "home_look_zoom")

    # réinitialiser
    m.do_system("look")
    m.look_i = len(m.look_rows()) - 1
    m.on_look("a")
    ok(saved() == {} and m.theme_name == "Steam Deck" and m.look == lk.DEFAULT_LOOK, "tout réinitialisé")
    m.look_open = False

    # thème JSON avec un look
    os.makedirs(os.path.join(CONF, "themes"), exist_ok=True)
    with open(os.path.join(CONF, "themes", "Carré.json"), "w") as f:
        json.dump({"name": "Carré", "accent": "#00ff00", "look": {"radius": 0, "captions": False}}, f)
    m.themes = km.load_themes()
    m.theme_name = "Carré"
    m.apply_theme()
    ok(m.look["radius"] == 0 and not m.look["captions"] and m.c["accent"] == (0, 255, 0),
       "thème utilisateur avec mise en page")
    print("personnalisation OK")
finally:
    cleanup()
