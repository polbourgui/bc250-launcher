"""Constantes de l'interface : boutons logiques, pages, libellés."""
from ..i18n import N


# --------------------------------------------------------------- interface
# boutons « virtuels » (manette SDL ou clavier)
LEFT, RIGHT, UP, DOWN = "left", "right", "up", "down"
A, B, X, Y, L1, R1, START = "a", "b", "x", "y", "l1", "r1", "start"

PAGES = [("home", N("Accueil"), "⌂"), ("library", N("Bibliothèque"), "▦"),
         ("captures", N("Captures"), "◉"), ("settings", N("Réglages"), "⚙"),
         ("bc250", N("BC-250"), "◈")]
LIB_ALL = ("all", N("Tous"))       # premier filtre de la bibliothèque ; les autres : une source chacun (app.lib_filters)
LIB_CORE = ("kyty", "steam")       # filtres toujours affichés, même sans jeu
CONFIRM_LABELS = {"desktop": N("Passer au bureau KDE"), "reboot": N("Redémarrer"), "poweroff": N("Éteindre"),
                  "delete": N("Supprimer cette capture"), "update": N("Installer les mises à jour")}
SLEEP_CHOICES = [0, 2, 5, 10, 15, 30]   # minutes, 0 = jamais
LANG_CHOICES = ["auto", "fr", "en"]
LANG_NAMES = {"fr": "Français", "en": "English"}
OVERSCAN_CHOICES = [0, 2, 4, 6]         # marge TV, % de chaque côté
CREATE_MAX_S = 0.8                       # appui court sur Create = capture (long, ou avec PS : rien)
FADE_S = 0.18                            # fondu entre deux écrans

# couleurs des tuiles générées (jeu sans image), par plateforme (pastille de la source)
PLATFORM_COLORS = {
    "PS5": (24, 58, 140), "PS4": (0, 70, 150), "PS3": (40, 40, 48), "PS2": (25, 35, 95), "PS1": (95, 95, 105),
    "PSP": (60, 60, 70), "STEAM": (27, 40, 56), "EPIC": (45, 45, 45), "GOG": (85, 30, 120), "AMAZON": (20, 60, 80),
    "PC": (40, 60, 80), "GameCube": (75, 60, 140), "Wii": (60, 130, 170), "Wii U": (0, 120, 160),
    "Switch": (200, 30, 40), "Switch 2": (170, 20, 35),
}
