"""Écran : extinction (wlopm)."""
import os
import shutil


def has_wlopm():
    return bool(shutil.which("wlopm")) and bool(os.environ.get("WAYLAND_DISPLAY"))
