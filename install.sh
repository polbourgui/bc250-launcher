#!/usr/bin/env bash
# Installe la session « BC-250 Launcher » sur la BC-250. Lancer avec : bash install.sh
# Remplace une ancienne installation « Kyty minimal » (kyty-*) : les anciens noms deviennent des liens,
# les réglages et le temps de jeu sont copiés (bc250-launcher --migrate), rien n'est supprimé.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
bin=/usr/local/bin
# le paquet pacman (packaging/PKGBUILD) installe la même chose dans /usr : ne pas mélanger les deux
if pacman -Qq bc250-launcher-git >/dev/null 2>&1; then
    echo "Le paquet bc250-launcher-git est installé : mets-le à jour (cd packaging; makepkg -si)"
    echo "ou retire-le (sudo pacman -R bc250-launcher-git) avant d'utiliser install.sh."
    exit 1
fi

sudo pacman -S --needed labwc xorg-xwayland python-pygame zarchive xdg-desktop-portal-wlr grim \
    pacman-contrib wlopm
# clavier virtuel (PS + Triangle dans une appli) : tape avec wtype ; facultatif
sudo pacman -S --needed wtype || echo "wtype non installé : le clavier virtuel s'affichera sans pouvoir taper."

# le code du launcher (paquet Python) dans /usr/local/lib/bc250-launcher, lancé par bc250-launcher
pkgdst=/usr/local/lib/bc250-launcher
sudo rm -rf "$pkgdst/bc250_launcher"
sudo mkdir -p "$pkgdst"
tar -C "$here" --exclude=__pycache__ -cf - bc250_launcher | sudo tar -C "$pkgdst" --no-same-owner -xf -
sudo chmod -R u=rwX,go=rX "$pkgdst"

for s in bc250-launcher bc250-launcher-session bc250-handoff bc250-steam-shortcuts bc250-convert \
         bc250-convert-hook bc250-add-shortcut; do
    sudo install -Dm755 "$here/scripts/$s" "$bin/$s"
done
sudo install -Dm755 -o root -g root "$here/scripts/bc250-update" "$bin/bc250-update"

# anciens noms -> liens vers les nouveaux : raccourcis Steam (kyty-handoff), Transmission (kyty-convert-hook),
# session et boucle d'autostart d'une session déjà ouverte (kyty-menu, kyty-minimal-session)
for old in menu:launcher minimal-session:launcher-session handoff:handoff steam-shortcuts:steam-shortcuts \
           convert:convert convert-hook:convert-hook add-shortcut:add-shortcut; do
    sudo ln -sfn "$bin/bc250-${old#*:}" "$bin/kyty-${old%%:*}"
done

# mises à jour depuis la manette : autorise uniquement « sudo bc250-update » sans mot de passe
rule="$(mktemp)"
echo "$USER ALL=(root) NOPASSWD: $bin/bc250-update" > "$rule"
if sudo visudo -cqf "$rule"; then
    sudo install -m440 -o root -g root "$rule" /etc/sudoers.d/bc250-update
    sudo rm -f /etc/sudoers.d/kyty-update "$bin/kyty-update"
else
    echo "Règle sudo invalide, mises à jour depuis le launcher désactivées."
fi
rm -f "$rule"

# session de connexion ; l'ancienne entrée n'est gardée que si la connexion automatique la désigne
sudo install -Dm644 "$here/bc250-launcher.desktop" /usr/share/wayland-sessions/bc250-launcher.desktop
autologin="$(sudo grep -rlsI 'kyty-minimal' /etc 2>/dev/null | grep -v '^/etc/sudoers' || true)"
if [ -n "$autologin" ]; then
    sed -e 's/^Name=.*/Name=BC-250 Launcher (ancien nom « Kyty minimal »)/' "$here/bc250-launcher.desktop" \
        | sudo tee /usr/share/wayland-sessions/kyty-minimal.desktop >/dev/null
else
    sudo rm -f /usr/share/wayland-sessions/kyty-minimal.desktop
fi

conf="$HOME/.config/bc250-launcher"
install -Dm644 "$here/labwc/rc.xml"      "$conf/labwc/rc.xml"
install -Dm644 "$here/labwc/environment" "$conf/labwc/environment"
install -Dm755 "$here/labwc/autostart"   "$conf/labwc/autostart"
install -Dm644 "$here/portal/labwc-portals.conf" "$HOME/.config/xdg-desktop-portal/labwc-portals.conf"
mkdir -p "$conf/themes"
cp -n "$here"/themes/*.json "$conf/themes/" 2>/dev/null || true
mkdir -p "$conf/snippets"            # retouches de personnalisation (Réglages > Personnalisation)
cp -n "$here"/snippets/*.json "$conf/snippets/" 2>/dev/null || true

# copie des réglages, thèmes et temps de jeu de kyty-menu (aussi fait au premier démarrage)
"$bin/bc250-launcher" --migrate || echo "Migration incomplète : voir ~/.cache/bc250-launcher/migration.log"

echo
echo "Installé. Déconnecte-toi et choisis la session « BC-250 Launcher (manette) »."
if [ -n "$autologin" ]; then
    echo "La connexion automatique désigne encore l'ancienne session (kyty-minimal) dans :"
    echo "$autologin" | sed 's/^/    /'
    echo "Elle lance désormais BC-250 Launcher. Pour passer au nouveau nom, remplace kyty-minimal.desktop"
    echo "par bc250-launcher.desktop dans ce fichier (avec sudo, après un instantané snapper)."
fi
echo "Pour revenir au bureau : Réglages > Bureau KDE, ou Ctrl+Alt+Retour arrière."
