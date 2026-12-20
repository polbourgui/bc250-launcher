#!/usr/bin/env bash
# Installe la session « Kyty minimal » sur la BC-250. Lancer avec : bash install.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

sudo pacman -S --needed labwc xorg-xwayland python-pygame zarchive xdg-desktop-portal-wlr grim \
    pacman-contrib wlopm

# le code du menu (paquet Python) dans /usr/local/lib/bc250-launcher, lancé par /usr/local/bin/kyty-menu
pkgdst=/usr/local/lib/bc250-launcher
sudo rm -rf "$pkgdst/bc250_launcher"
sudo mkdir -p "$pkgdst"
tar -C "$here" --exclude=__pycache__ -cf - bc250_launcher | sudo tar -C "$pkgdst" --no-same-owner -xf -
sudo chmod -R u=rwX,go=rX "$pkgdst"
sudo install -Dm755 "$here/kyty-menu.py"           /usr/local/bin/kyty-menu
sudo install -Dm755 "$here/kyty-minimal-session"   /usr/local/bin/kyty-minimal-session
sudo install -Dm755 "$here/kyty-handoff"           /usr/local/bin/kyty-handoff
sudo install -Dm755 "$here/kyty-steam-shortcuts"   /usr/local/bin/kyty-steam-shortcuts
sudo install -Dm755 "$here/kyty-convert"           /usr/local/bin/kyty-convert
sudo install -Dm755 "$here/kyty-convert-hook"      /usr/local/bin/kyty-convert-hook
sudo install -Dm755 "$here/kyty-add-shortcut"      /usr/local/bin/kyty-add-shortcut
sudo install -Dm755 -o root -g root "$here/kyty-update" /usr/local/bin/kyty-update

# mises à jour depuis la manette : autorise uniquement « sudo kyty-update » sans mot de passe
rule="$(mktemp)"
echo "$USER ALL=(root) NOPASSWD: /usr/local/bin/kyty-update" > "$rule"
if sudo visudo -cqf "$rule"; then
    sudo install -m440 -o root -g root "$rule" /etc/sudoers.d/kyty-update
else
    echo "Règle sudo invalide, mises à jour depuis le menu désactivées."
fi
rm -f "$rule"
sudo install -Dm644 "$here/kyty-minimal.desktop"   /usr/share/wayland-sessions/kyty-minimal.desktop

install -Dm644 "$here/labwc/rc.xml"      "$HOME/.config/kyty-labwc/rc.xml"
install -Dm644 "$here/labwc/environment" "$HOME/.config/kyty-labwc/environment"
install -Dm755 "$here/labwc/autostart"   "$HOME/.config/kyty-labwc/autostart"
install -Dm644 "$here/portal/labwc-portals.conf" "$HOME/.config/xdg-desktop-portal/labwc-portals.conf"
mkdir -p "$HOME/.config/kyty-menu/themes"
cp -n "$here"/themes/*.json "$HOME/.config/kyty-menu/themes/" 2>/dev/null || true

echo
echo "Installé. Déconnecte-toi et choisis la session « Kyty minimal (manette) »."
echo "Pour revenir au bureau : menu > Bureau KDE, ou Ctrl+Alt+Retour arrière."
