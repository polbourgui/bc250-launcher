"""Module optionnel : patchs PS (PS Patch System) par jeu."""
import html
import os
import re

from ..paths import KYTY_CONF
from ..config import atomic_write, read_text
from ..sources.kyty import PRESETS


PATCH_GROUPS = [
    r"^(Unlock FPS|\d+ FPS|60 FPS Unlock)$|" + PRESETS[1:],             # un seul réglage de FPS ou preset
    r"^(\d+p|.*Internal Resolution)$|" + PRESETS[1:],                   # une seule résolution ou preset
    r"^HSgod v1\.21 \| Shadows \|",                                     # un seul niveau d'ombres
    r"\| Draw distance \|",                                              # une seule distance d'affichage
    r"^(No Motion Blur|HSgod v1\.21 \| Motion blur off)$",              # un seul patch de flou
    r"^Weather fix", r"^Dismemberment", r"^Ultrawide", r"^PS5 [Pp]reset", r"replaces ",
]


class Patch:
    def __init__(self, name, author, note):
        self.name, self.author, self.note = name, author, note
        self.on = False


def load_patches(tid):
    xml = read_text(os.path.join(KYTY_CONF, "patches", tid + ".xml"))
    if xml is None:
        return []
    patches, seen = [], set()
    for tag in re.findall(r"<[^>]*\bName=\"[^\"]*\"[^>]*>", xml):
        def attr(a):
            m = re.search(r"\b" + a + r"=\"([^\"]*)\"", tag)
            return html.unescape(m.group(1)) if m else ""
        name = attr("Name")
        if name and name not in seen:
            seen.add(name)
            patches.append(Patch(name, attr("Author"), attr("Note")))
    enabled = read_text(os.path.join(KYTY_CONF, "patches", tid + ".xml.enabled")) or ""
    on = {line.strip() for line in enabled.splitlines() if line.strip() and not line.startswith("#")}
    for p in patches:
        p.on = p.name in on
    return patches


def save_patches(tid, patches):
    lines = ["# patches of %s.xml that are on, one Name per line" % tid]
    lines += [p.name for p in patches if p.on]
    atomic_write(os.path.join(KYTY_CONF, "patches", tid + ".xml.enabled"), "\n".join(lines) + "\n")


def toggle_patch(patches, idx):
    p = patches[idx]
    p.on = not p.on
    if p.on:
        for g in PATCH_GROUPS:
            if re.search(g, p.name):
                for q in patches:
                    if q is not p and re.search(g, q.name):
                        q.on = False
