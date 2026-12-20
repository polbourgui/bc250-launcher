"""Constantes de l'interface : boutons logiques, pages, libellés."""


# --------------------------------------------------------------- interface
# boutons « virtuels » (manette SDL ou clavier)
LEFT, RIGHT, UP, DOWN = "left", "right", "up", "down"
A, B, X, Y, L1, R1, START = "a", "b", "x", "y", "l1", "r1", "start"

PAGES = [("home", "Accueil", "⌂"), ("library", "Bibliothèque", "▦"),
         ("captures", "Captures", "◉"), ("settings", "Réglages", "⚙")]
LIB_FILTERS = [("all", "Tous"), ("kyty", "PS5"), ("steam", "Steam")]   # identifiants de source
CONFIRM_LABELS = {"desktop": "Passer au bureau KDE", "reboot": "Redémarrer", "poweroff": "Éteindre",
                  "delete": "Supprimer cette capture", "update": "Installer les mises à jour"}
SLEEP_CHOICES = [0, 2, 5, 10, 15, 30]   # minutes, 0 = jamais
CREATE_MAX_S = 0.8                       # appui court sur Create = capture (long, ou avec PS : rien)
FADE_S = 0.18                            # fondu entre deux écrans
