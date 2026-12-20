"""Glyphes des boutons selon la famille de manette (PlayStation, Xbox, Nintendo, générique).

Les boutons logiques suivent l'API GameController de SDL : A = bouton du bas (Croix sur PlayStation),
B = droite, X = gauche, Y = haut. Sur une manette Nintendo, SDL 2 suit par défaut les lettres imprimées
(A = bouton de droite) : les lettres affichées sont donc celles de la manette.
"""
import re

from ..i18n import N

FAMILIES = ["playstation", "xbox", "nintendo", "generic"]
FAMILY_NAMES = {"playstation": "PlayStation", "xbox": "Xbox", "nintendo": "Nintendo", "generic": N("Générique")}

# libellés : boutons de façade (A B X Y : forme dessinée pour PlayStation), puis Start, épaules, PS/Guide, Select
LABELS = {
    "playstation": {"A": "cross", "B": "circle", "X": "square", "Y": "triangle", "OPT": "OPT",
                    "L1R1": "L1R1", "L1/R1": "L1 / R1", "GUIDE": "PS", "BACK": "Create"},
    "xbox": {"A": "A", "B": "B", "X": "X", "Y": "Y", "OPT": "Menu", "L1R1": "LB RB", "L1/R1": "LB / RB",
             "GUIDE": "Xbox", "BACK": "View"},
    "nintendo": {"A": "A", "B": "B", "X": "X", "Y": "Y", "OPT": "+", "L1R1": "L R", "L1/R1": "L / R",
                 "GUIDE": "Home", "BACK": "−"},
    "generic": {"A": "A", "B": "B", "X": "X", "Y": "Y", "OPT": "Start", "L1R1": "L1R1", "L1/R1": "L1 / R1",
                "GUIDE": "Guide", "BACK": "Select"},
}
SHAPES = {"cross", "circle", "square", "triangle"}

# dans l'ordre : « Xbox Wireless Controller » est une Xbox, « Wireless Controller » seul une DualShock 4
_RULES = [
    ("xbox", r"xbox|x-box|microsoft|xinput"),
    ("nintendo", r"nintendo|switch|joy-?con|pro controller"),
    ("playstation", r"playstation|dualsense|dualshock|sony|\bps[345]\b|wireless controller"),
]


def detect_family(name):
    n = (name or "").lower()
    for fam, rx in _RULES:
        if re.search(rx, n):
            return fam
    return "generic"


def label(family, btn):
    """Libellé d'un bouton logique ; les autres textes (« + » = croix directionnelle) passent tels quels."""
    return LABELS.get(family, LABELS["generic"]).get(btn, btn)
