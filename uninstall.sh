#!/usr/bin/env bash
# Retire la session « BC-250 Launcher » installée par install.sh et l'ancienne « Kyty minimal » (laisse labwc et
# pygame installés). Avec le paquet pacman : bc250-steam-shortcuts --undo, puis sudo pacman -R bc250-launcher-git.
# Le temps de jeu (~/.local/share/bc250-launcher, ~/.local/share/kyty-menu) et les captures sont gardés.
# --keep-config : garde aussi ~/.config/bc250-launcher (réglages, thèmes, retouches) sauf la config labwc, que la
# session du paquet recopie au prochain lancement (pour passer d'install.sh au paquet pacman).
set -euo pipefail
keep=0
[ "${1:-}" = "--keep-config" ] && keep=1
bin=/usr/local/bin
# remet d'abord les raccourcis Steam des jeux PS5 sur kytyps5-run (Steam doit être fermé)
for t in "$bin/bc250-steam-shortcuts" "$bin/kyty-steam-shortcuts"; do
    [ -x "$t" ] && { "$t" --undo || true; break; }
done
for n in launcher launcher-session handoff steam-shortcuts convert convert-hook add-shortcut update; do
    sudo rm -f "$bin/bc250-$n"
done
for n in menu minimal-session handoff steam-shortcuts convert convert-hook add-shortcut update; do
    sudo rm -f "$bin/kyty-$n"
done
sudo rm -f /etc/sudoers.d/bc250-update /etc/sudoers.d/kyty-update \
           /usr/share/wayland-sessions/bc250-launcher.desktop /usr/share/wayland-sessions/kyty-minimal.desktop
sudo rm -rf /usr/local/lib/bc250-launcher
if [ "$keep" = 1 ]; then
    rm -rf "$HOME/.config/bc250-launcher/labwc"
    echo "BC-250 Launcher retiré. Réglages gardés dans ~/.config/bc250-launcher, temps de jeu dans ~/.local/share/bc250-launcher."
else
    rm -rf "$HOME/.config/bc250-launcher" "$HOME/.cache/bc250-launcher" \
           "$HOME/.config/kyty-labwc" "$HOME/.config/kyty-menu" "$HOME/.cache/kyty-menu"
    echo "BC-250 Launcher retiré. Temps de jeu gardé dans ~/.local/share/bc250-launcher."
fi
