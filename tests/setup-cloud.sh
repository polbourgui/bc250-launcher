#!/usr/bin/env bash
# Prépare une session cloud Claude Code (Ubuntu, sans BC-250) pour lancer tests/run_all.sh.
# À mettre dans le script d'installation de l'environnement cloud, ou à lancer une fois par session.
set -e
SUDO=""; [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null && SUDO=sudo
python3 -c "import pygame" 2>/dev/null || pip install --quiet pygame || pip install --quiet --break-system-packages pygame
command -v ffmpeg >/dev/null || { command -v apt-get >/dev/null && $SUDO apt-get install -y -qq ffmpeg >/dev/null || true; }
fc-list | grep -qi dejavu || { command -v apt-get >/dev/null && $SUDO apt-get install -y -qq fonts-dejavu-core >/dev/null || true; }
echo "Environnement prêt : tests/run_all.sh"
