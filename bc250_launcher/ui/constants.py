"""Constantes de l'interface : boutons logiques, pages, libellés."""
from ..i18n import N


# --------------------------------------------------------------- interface
# boutons « virtuels » (manette SDL ou clavier)
LEFT, RIGHT, UP, DOWN = "left", "right", "up", "down"
A, B, X, Y, L1, R1, START = "a", "b", "x", "y", "l1", "r1", "start"

PAGES = [("home", N("Accueil"), "⌂"), ("library", N("Bibliothèque"), "▦"),
         ("captures", N("Captures"), "◉"), ("settings", N("Réglages"), "⚙")]
LIB_FILTERS = [("all", N("Tous")), ("kyty", "PS5"), ("steam", "Steam"), ("heroic", "Epic / GOG")]   # identifiants de source
CONFIRM_LABELS = {"desktop": N("Passer au bureau KDE"), "reboot": N("Redémarrer"), "poweroff": N("Éteindre"),
                  "delete": N("Supprimer cette capture"), "update": N("Installer les mises à jour")}
SLEEP_CHOICES = [0, 2, 5, 10, 15, 30]   # minutes, 0 = jamais
LANG_CHOICES = ["auto", "fr", "en"]
LANG_NAMES = {"fr": "Français", "en": "English"}
OVERSCAN_CHOICES = [0, 2, 4, 6]         # marge TV, % de chaque côté
CREATE_MAX_S = 0.8                       # appui court sur Create = capture (long, ou avec PS : rien)
FADE_S = 0.18                            # fondu entre deux écrans
