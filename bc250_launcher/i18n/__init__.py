"""Traductions. Le texte français du code sert de clé ; en.json donne l'anglais.

    t("Réglages")                      -> "Settings" en anglais
    t("{} jeu(x) trouvé(s).", n)       -> format() avec les valeurs (positions {0}, {1} possibles dans la traduction)
    N("Accueil")                       -> marque une constante à traduire plus tard avec t(label)

Langue : réglage « lang » de config.json (auto, fr, en) ; auto = LC_ALL / LC_MESSAGES / LANG (fr… -> français,
sinon anglais). tests/test_i18n.py vérifie que chaque texte marqué a sa traduction.
"""
import json
import os

LANGS = ["fr", "en"]
_here = os.path.dirname(os.path.abspath(__file__))
_tables = {}
_lang = "fr"


def _table(lang):
    if lang not in _tables:
        try:
            with open(os.path.join(_here, f"{lang}.json"), encoding="utf-8") as f:
                _tables[lang] = json.load(f)
        except (OSError, ValueError):
            _tables[lang] = {}
    return _tables[lang]


def detect_lang(env=None):
    env = os.environ if env is None else env
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        v = env.get(var, "")
        if v and v not in ("C", "POSIX", "C.UTF-8"):
            return "fr" if v.lower().startswith("fr") else "en"
    return "en"


def set_lang(choice="auto"):
    """choice : auto, fr ou en. Renvoie la langue retenue."""
    global _lang
    _lang = choice if choice in LANGS else detect_lang()
    return _lang


def lang():
    return _lang


def t(text, *args, **kw):
    if _lang != "fr":
        text = _table(_lang).get(text, text)
    return text.format(*args, **kw) if (args or kw) else text


def N(text):
    return text
