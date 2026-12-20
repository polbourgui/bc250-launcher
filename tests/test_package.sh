#!/usr/bin/env bash
# Paquet pacman (packaging/PKGBUILD) sans makepkg : check() et package() dans un dossier temporaire,
# puis le lanceur installé et la mise en place de la configuration au premier lancement de session.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
fail=0
ok() { if eval "$1"; then echo "  ok  $2"; else echo "  ÉCHEC  $2"; fail=1; fi; }

bash -n "$root/packaging/PKGBUILD"
mkdir -p "$tmp/src" "$tmp/pkg"
tar -C "$root" --exclude=.git --exclude=tests/out --exclude=__pycache__ -cf - . \
    | { mkdir "$tmp/src/bc250-launcher"; tar -C "$tmp/src/bc250-launcher" -xf -; }
(
    cd "$root/packaging"
    # shellcheck disable=SC1091
    source ./PKGBUILD
    export srcdir="$tmp/src" pkgdir="$tmp/pkg"
    cd "$srcdir"; check
    cd "$srcdir"; package
) >/dev/null
p="$tmp/pkg"
ok '[ -f "$p/usr/lib/bc250-launcher/bc250_launcher/app.py" ]' "paquet Python dans /usr/lib/bc250-launcher"
ok '! grep -rlq --include="*.pyc" "$tmp" "$p"' "pas de chemin temporaire dans le bytecode"
for s in bc250-launcher bc250-launcher-session bc250-handoff bc250-steam-shortcuts bc250-convert \
         bc250-convert-hook bc250-add-shortcut bc250-update; do
    ok '[ -x "$p/usr/bin/$s" ]' "/usr/bin/$s"
done
ok 'grep -q "^Exec=/usr/bin/bc250-launcher-session$" "$p/usr/share/wayland-sessions/bc250-launcher.desktop"' \
   "session de connexion vers /usr/bin"
ok '[ -x "$p/usr/share/bc250-launcher/labwc/autostart" ] && [ -f "$p/usr/share/bc250-launcher/portal/labwc-portals.conf" ]' \
   "configuration par défaut dans /usr/share/bc250-launcher"
ok 'grep -q "/usr/bin/bc250-update$" "$p/usr/share/bc250-launcher/sudoers.example"' "règle sudo d'exemple (commande exacte)"
ok '! grep -rq "/usr/local" "$p/usr/share/bc250-launcher" "$p/usr/share/wayland-sessions"' "aucun /usr/local dans la config installée"
ok '[ -f "$p/usr/share/licenses/bc250-launcher-git/LICENSE" ]' "licence"

# le lanceur installé trouve /usr/lib/bc250-launcher (chemin réécrit vers le dossier temporaire)
sed -e "s|\"/usr/lib/bc250-launcher\"|\"$p/usr/lib/bc250-launcher\"|" \
    -e 's|^from bc250_launcher.app import main.*|import bc250_launcher; print(bc250_launcher.__file__); raise SystemExit|' \
    "$p/usr/bin/bc250-launcher" > "$tmp/launcher.py"
ok '(cd / && python3 "$tmp/launcher.py") | grep -q "^$p/usr/lib/bc250-launcher/"' "bc250-launcher trouve /usr/lib/bc250-launcher"

# premier lancement de session : copie de la config, jamais par-dessus un fichier existant
home="$tmp/home"; mkdir -p "$home" "$tmp/bin"
printf '#!/bin/sh\necho "labwc $*"\n' > "$tmp/bin/labwc"; chmod +x "$tmp/bin/labwc"
out="$(HOME="$home" PATH="$tmp/bin:$PATH" sh "$p/usr/bin/bc250-launcher-session")"
ok '[ "$out" = "labwc -C $home/.config/bc250-launcher/labwc" ]' "la session lance labwc avec sa config"
ok '[ -x "$home/.config/bc250-launcher/labwc/autostart" ] && [ -f "$home/.config/bc250-launcher/labwc/rc.xml" ]' \
   "config labwc copiée au premier lancement"
ok '[ -f "$home/.config/xdg-desktop-portal/labwc-portals.conf" ] && ls "$home/.config/bc250-launcher/themes/"*.json >/dev/null' \
   "portail et thèmes copiés"
echo "<!-- retouche -->" >> "$home/.config/bc250-launcher/labwc/rc.xml"
HOME="$home" PATH="$tmp/bin:$PATH" sh "$p/usr/bin/bc250-launcher-session" >/dev/null
ok 'tail -1 "$home/.config/bc250-launcher/labwc/rc.xml" | grep -q retouche' "config de l'utilisateur gardée"
# installation par install.sh (pas de dossier share) : la session ne copie rien
home2="$tmp/home2"; mkdir -p "$home2"
HOME="$home2" PATH="$tmp/bin:$PATH" sh "$root/scripts/bc250-launcher-session" >/dev/null
ok '[ ! -e "$home2/.config/bc250-launcher/labwc/rc.xml" ]' "install.sh : rien copié par la session"

if command -v makepkg >/dev/null; then
    (cd "$root/packaging" && makepkg --printsrcinfo >/dev/null) && echo "  ok  makepkg --printsrcinfo"
fi
[ "$fail" = 0 ] && echo "paquet : tout est bon" || { echo "paquet : échecs"; exit 1; }
