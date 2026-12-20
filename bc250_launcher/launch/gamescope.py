"""gamescope en option par jeu (plan §3.2) : réglages et composition de la commande.

Réglages dans config.json, clé "gamescope" : {"<uid du jeu>": {...}, "<id de source>": {...}}. Valeur effective
d'un jeu = défauts < réglages de sa source (« Appliquer à tous les jeux ») < réglages du jeu.
Seules les sources qui lancent le jeu elles-mêmes (Source.gamescope_ok) sont concernées : pas Steam, qui lance
ses jeux dans son propre processus.
"""
import shutil

from ..i18n import N, t

DEFAULTS = {"enabled": False, "res": "native", "filter": "none", "fps": 0, "overlay": False}

OPTIONS = [
    dict(key="enabled", label=N("gamescope"),
         help=N("Désactivé par défaut : la BC-250 n'a que 512 Mo de VRAM"),
         choices=[(False, N("Désactivé")), (True, N("Activé"))]),
    dict(key="res", label=N("Résolution de rendu"), help=N("Agrandie ensuite à la taille de l'écran"),
         choices=[("native", N("Native")), ("720", "720p"), ("900", "900p"), ("1080", "1080p")]),
    dict(key="filter", label=N("Mise à l'échelle"), help=N("Méthode d'agrandissement de l'image"),
         choices=[("none", N("Aucune")), ("fsr", "FSR"), ("nis", "NIS"), ("integer", N("Entier"))]),
    dict(key="fps", label=N("Limite d'images"), help=N("Images par seconde au maximum"),
         choices=[(0, N("Aucune")), (30, "30"), (40, "40"), (60, "60")]),
    dict(key="overlay", label=N("Overlay de performances"), help=N("MangoHud : i/s, charge, températures"),
         choices=[(False, N("Non")), (True, N("Oui"))]),
]


def available():
    return shutil.which("gamescope") is not None


def overlay_available():
    return shutil.which("mangoapp") is not None or shutil.which("mangohud") is not None


def effective(conf, game):
    store = conf.get("gamescope") or {}
    out = dict(DEFAULTS)
    for key in (game.source, game.uid):
        v = store.get(key)
        if isinstance(v, dict):
            out.update({k: v[k] for k in DEFAULTS if k in v})
    return out


def has_own(conf, game):
    return isinstance((conf.get("gamescope") or {}).get(game.uid), dict)


def set_option(conf, game, key, value):
    """Change une option pour ce jeu (on part de ses valeurs effectives)."""
    store = conf.setdefault("gamescope", {})
    cur = effective(conf, game)
    cur[key] = value
    store[game.uid] = cur


def apply_to_source(conf, game):
    """Les réglages de ce jeu deviennent ceux de tous les jeux de sa source (les jeux réglés à part le restent)."""
    store = conf.setdefault("gamescope", {})
    store[game.source] = effective(conf, game)
    store.pop(game.uid, None)


def summary(opts):
    """Résumé court pour la page du jeu : ["720p", "FSR", "60 i/s"]."""
    out = [t("rendu natif") if opts["res"] == "native" else f"{opts['res']}p"]
    if opts["filter"] != "none":
        out.append(t("entier") if opts["filter"] == "integer" else opts["filter"].upper())
    if opts["fps"]:
        out.append(t("{} i/s", opts["fps"]))
    return out


def wrap(cmd, opts, out_w, out_h):
    """gamescope -f -W <écran> -H <écran> [-w -h] [-F fsr|nis | -S integer] [--framerate-limit] [--mangoapp] -- cmd"""
    args = ["gamescope", "-f", "-W", str(out_w), "-H", str(out_h)]
    if opts.get("res", "native") != "native":
        h = int(opts["res"])
        w = round(h * out_w / out_h / 2) * 2
        if h < out_h:
            args += ["-w", str(w), "-h", str(h)]
    f = opts.get("filter", "none")
    if f in ("fsr", "nis"):
        args += ["-F", f]
    elif f == "integer":
        args += ["-S", "integer"]
    if opts.get("fps"):
        args += ["--framerate-limit", str(int(opts["fps"]))]
    if opts.get("overlay") and overlay_available():
        args.append("--mangoapp")
    return args + ["--"] + list(cmd)
