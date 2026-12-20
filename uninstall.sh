#!/usr/bin/env bash
# Retire la session « Kyty minimal » (laisse labwc et pygame installés).
set -euo pipefail
# remet d'abord les raccourcis Steam des jeux PS5 sur kytyps5-run
[ -x /usr/local/bin/kyty-steam-shortcuts ] && /usr/local/bin/kyty-steam-shortcuts --undo || true
sudo rm -f /usr/local/bin/kyty-menu /usr/local/bin/kyty-minimal-session \
           /usr/local/bin/kyty-handoff /usr/local/bin/kyty-steam-shortcuts \
           /usr/local/bin/kyty-convert /usr/local/bin/kyty-convert-hook /usr/local/bin/kyty-add-shortcut \
           /usr/local/bin/kyty-update /etc/sudoers.d/kyty-update \
           /usr/share/wayland-sessions/kyty-minimal.desktop
sudo rm -rf /usr/local/lib/bc250-launcher
rm -rf "$HOME/.config/kyty-labwc" "$HOME/.config/kyty-menu" "$HOME/.cache/kyty-menu"
echo "Session Kyty minimal retirée."
