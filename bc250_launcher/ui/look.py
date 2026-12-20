"""Personnalisation façon CSS Loader : des « retouches » empilables, en plus du thème de couleurs.

Une retouche change des variables de mise en page (LOOK) et/ou des couleurs du thème. Retouches intégrées
(BUILTIN_SNIPPETS) + celles de ~/.config/bc250-launcher/snippets/*.json :

    {
      "name": "Mon style",
      "description": "Ce que ça change",
      "look":   {"radius": 0, "tile_shape": "portrait"},
      "colors": {"accent": "#ff8a1f"},
      "choices": [ {"name": "Variante 1", "look": {...}, "colors": {...}}, ... ]
    }

« choices » est facultatif : sans lui la retouche est un interrupteur ; avec, ‹ › choisit la variante (le « look »
et les « colors » communs s'appliquent à toutes). Un thème JSON peut aussi porter un « look ».
Ordre d'application : valeurs par défaut, look du thème, puis retouches actives dans l'ordre de la liste.
Réglage : conf["look"] = {id de la retouche: n° de variante}, absente = désactivée.
"""
import glob
import json
import os

from ..paths import MENU_CONF
from ..i18n import N
from .theme import THEME_KEYS, hex_rgb

SNIPPETS_DIR = os.path.join(MENU_CONF, "snippets")

# variable -> (valeur par défaut, valeurs permises : tuple = liste, (min, max) en liste = bornes numériques)
LOOK_SPEC = {
    "radius": (1.0, [0.0, 2.5]),                         # facteur des coins arrondis
    "tile_shape": ("square", ("square", "portrait")),    # jaquettes de la bibliothèque
    "tile_size": (1.0, [0.7, 1.4]),                      # taille des jaquettes de la bibliothèque
    "captions": (True, (True, False)),                   # titres sous les jaquettes
    "font_scale": (1.0, [0.85, 1.35]),                   # taille du texte (TV vue de loin)
    "background": ("gradient", ("gradient", "flat", "game")),
    "sidebar_clock": (True, (True, False)),
    "sidebar_ip": (True, (True, False)),
    "focus": ("halo", ("halo", "ring", "zoom")),         # sélection : fond coloré, contour ou jaquette agrandie
}
DEFAULT_LOOK = {k: v[0] for k, v in LOOK_SPEC.items()}

BUILTIN_SNIPPETS = [
    dict(id="corners", name=N("Coins"), description=N("Forme des tuiles, boutons et panneaux"),
         choices=[dict(name=N("Carrés"), look={"radius": 0}), dict(name=N("Très arrondis"), look={"radius": 2.0})]),
    dict(id="portrait", name=N("Jaquettes en boîte"), description=N("Format 2:3 dans la bibliothèque, comme une étagère"),
         look={"tile_shape": "portrait"}),
    dict(id="grid", name=N("Taille des jaquettes"), description=N("Plus ou moins de jeux par ligne"),
         choices=[dict(name=N("Petites"), look={"tile_size": 0.8}), dict(name=N("Grandes"), look={"tile_size": 1.25})]),
    dict(id="captions", name=N("Masquer les titres"), description=N("Seulement les jaquettes dans la bibliothèque"),
         look={"captions": False}),
    dict(id="text", name=N("Texte agrandi"), description=N("Pour une TV vue de loin"),
         choices=[dict(name=N("Grand"), look={"font_scale": 1.12}), dict(name=N("Très grand"), look={"font_scale": 1.25})]),
    dict(id="background", name=N("Fond"), description=N("Derrière les menus"),
         choices=[dict(name=N("Uni"), look={"background": "flat"}),
                  dict(name=N("Image du jeu"), look={"background": "game"})]),
    dict(id="sidebar", name=N("Barre latérale épurée"), description=N("Moins d'informations sous les pages"),
         choices=[dict(name=N("Sans adresse SSH"), look={"sidebar_ip": False}),
                  dict(name=N("Sans heure ni adresse"), look={"sidebar_ip": False, "sidebar_clock": False})]),
    dict(id="focus", name=N("Style de sélection"), description=N("Comment la jaquette choisie ressort"),
         choices=[dict(name=N("Contour"), look={"focus": "ring"}), dict(name=N("Agrandie"), look={"focus": "zoom"})]),
    dict(id="accent", name=N("Couleur d'accent"), description=N("Remplace celle du thème"),
         choices=[dict(name=N("Orange"), colors={"accent": "#ff8a1f"}), dict(name=N("Vert"), colors={"accent": "#3ddc84"}),
                  dict(name=N("Rose"), colors={"accent": "#ff5fa2"}), dict(name=N("Violet"), colors={"accent": "#a78bfa"}),
                  dict(name=N("Rouge"), colors={"accent": "#ff4d4d"}), dict(name=N("Jaune"), colors={"accent": "#ffd23f"})]),
]


def clean_look(d):
    """Garde les variables connues avec une valeur permise (nombres ramenés dans leurs bornes)."""
    out = {}
    for k, v in (d or {}).items() if isinstance(d, dict) else ():
        if k not in LOOK_SPEC:
            continue
        allowed = LOOK_SPEC[k][1]
        if isinstance(allowed, list):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[k] = max(allowed[0], min(allowed[1], float(v)))
        elif v in allowed and type(v) is type(LOOK_SPEC[k][0]):
            out[k] = v
    return out


def clean_colors(d):
    out = {}
    for k, v in (d or {}).items() if isinstance(d, dict) else ():
        if k in THEME_KEYS and isinstance(v, str):
            try:
                hex_rgb(v)
                out[k] = v
            except ValueError:
                pass
    return out


def _clean_snippet(sid, d):
    choices = []
    for c in d.get("choices") or []:
        if isinstance(c, dict) and c.get("name"):
            choices.append(dict(name=str(c["name"]), look=clean_look(c.get("look")), colors=clean_colors(c.get("colors"))))
    return dict(id=sid, name=str(d.get("name") or sid), description=str(d.get("description") or ""),
                look=clean_look(d.get("look")), colors=clean_colors(d.get("colors")), choices=choices,
                builtin=d.get("builtin", False))


def load_snippets():
    """Retouches intégrées puis celles de l'utilisateur (id « user:<nom du fichier> »)."""
    out = [_clean_snippet(d["id"], dict(d, builtin=True)) for d in BUILTIN_SNIPPETS]
    for path in sorted(glob.glob(os.path.join(SNIPPETS_DIR, "*.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(d, dict):
            d.pop("builtin", None)
            out.append(_clean_snippet("user:" + os.path.splitext(os.path.basename(path))[0], d))
    return out


def active_choice(snip, conf_look):
    """None si la retouche est désactivée, sinon le n° de variante (0 sans variantes)."""
    v = (conf_look or {}).get(snip["id"])
    if v is None or v is False:
        return None
    n = len(snip["choices"])
    if not n:
        return 0
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < n else 0


def compose(theme, snippets, conf_look):
    """(look, couleurs hex) : thème puis retouches actives, dans l'ordre."""
    look = dict(DEFAULT_LOOK)
    look.update(clean_look(theme.get("look")))
    colors = {k: theme[k] for k in THEME_KEYS}
    for sn in snippets:
        c = active_choice(sn, conf_look)
        if c is None:
            continue
        look.update(sn["look"])
        colors.update(sn["colors"])
        if sn["choices"]:
            look.update(sn["choices"][c]["look"])
            colors.update(sn["choices"][c]["colors"])
    return look, colors


def step_snippet(snip, conf_look, step=1):
    """Valeur suivante d'une retouche : désactivée -> variante 1 -> … -> désactivée (interrupteur sans variantes)."""
    cur = active_choice(snip, conf_look)
    states = [None] + list(range(max(1, len(snip["choices"]))))
    return states[(states.index(cur) + step) % len(states)]
