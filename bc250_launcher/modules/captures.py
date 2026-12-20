"""Captures d'écran (grim) et leur rangement par jeu."""
import os
import re
import shutil
import subprocess
import time

from ..paths import HOME
from ..launch.runner import run_detached


# --------------------------------------------------------------- captures
def pictures_dir():
    try:
        p = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True, timeout=3).stdout.strip()
        if p and os.path.realpath(p) != os.path.realpath(HOME):
            return p
    except (OSError, subprocess.TimeoutExpired):
        pass
    return os.path.join(HOME, "Images")


CAPTURES = os.path.join(pictures_dir(), "Captures Kyty")
SHUTTER_SOUNDS = ["/usr/share/sounds/freedesktop/stereo/camera-shutter.oga",
                  "/usr/share/sounds/ocean/stereo/camera-shutter.oga"]


def safe_name(s):
    return re.sub(r"[^\w .,'()&-]+", "_", s).strip(" ._") or "Jeu"


def capture_folder(game):
    return os.path.join(CAPTURES, safe_name(game.title if game else "Divers"))


def take_capture(game):
    if not shutil.which("grim"):
        return None
    folder = capture_folder(game)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("%Y-%m-%d %H-%M-%S") + ".png")
    if not run_detached(["grim", path]):
        return None
    snd = next((p for p in SHUTTER_SOUNDS if os.path.exists(p)), None)
    if snd and shutil.which("pw-play"):
        run_detached(["pw-play", snd])
    return path


def list_captures(game=None):
    root = capture_folder(game) if game else CAPTURES
    files = []
    for d, _, names in os.walk(root):
        for n in names:
            if n.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                p = os.path.join(d, n)
                try:
                    files.append((os.path.getmtime(p), p))
                except OSError:
                    pass
    files.sort(reverse=True)
    return [p for _, p in files]
