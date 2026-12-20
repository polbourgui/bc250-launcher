#!/usr/bin/env bash
# Lance tous les tests hors matériel. Les images sont dans tests/out/.
set -eo pipefail
cd "$(dirname "$0")"
python3 -m compileall -q ../bc250_launcher
# syntaxe des scripts (sans écrire de __pycache__ dans scripts/)
for s in ../scripts/* ../install.sh ../uninstall.sh ../labwc/autostart ../packaging/PKGBUILD; do
    [ -f "$s" ] || continue
    first=$(head -1 "$s")
    case "$first" in
        *python3*) python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read(), sys.argv[1])' "$s" ;;
        *) bash -n "$s" ;;
    esac
done
echo "== logique";   python3 test_logic.py     2>&1 | grep -v ALSA
echo "== migration"; python3 test_migration.py 2>&1 | grep -v ALSA
echo "== sources";   python3 test_sources.py   2>&1 | grep -v ALSA
echo "== gamescope"; python3 test_gamescope.py  2>&1 | grep -v ALSA
echo "== heroic";    python3 test_heroic.py    2>&1 | grep -v ALSA
echo "== émulateurs"; python3 test_emulators.py 2>&1 | grep -v ALSA
echo "== applis";    python3 test_apps.py      2>&1 | grep -v ALSA
echo "== jaquettes"; python3 test_artwork.py   2>&1 | grep -v "ALSA\|pygame \|pygame.org"
echo "== clavier virtuel"; python3 test_osk.py 2>&1 | grep -v "ALSA\|pygame \|pygame.org"
echo "== stabilité"; python3 test_stability.py 2>&1 | grep -v "ALSA\|pygame \|pygame.org"
echo "== centre BC-250"; python3 test_bc250.py 2>&1 | grep -v "ALSA\|pygame \|pygame.org"
echo "== personnalisation"; python3 test_look.py 2>&1 | grep -v ALSA
echo "== paquet";     bash test_package.sh
echo "== langues";   python3 test_i18n.py      2>&1 | grep -v ALSA
echo "== rendu";     python3 test_render.py    2>&1 | grep -v ALSA
echo "== rendu en anglais"
BC250_TEST_LANG=en BC250_RENDER_SUFFIX=_en python3 test_render.py 2>&1 | grep -v ALSA | tail -1
echo "== rendu glyphes PlayStation / Xbox"
BC250_RENDER_PAD=playstation BC250_RENDER_SUFFIX=_ps BC250_RENDER_ONLY=home,captures,viewer,game_overview,running \
    python3 test_render.py 2>&1 | grep -v ALSA | tail -1
BC250_RENDER_PAD=xbox BC250_RENDER_SUFFIX=_xbox BC250_RENDER_ONLY=library,game_overview,running \
    python3 test_render.py 2>&1 | grep -v ALSA | tail -1
echo "== rendu 1080p et 4K"
BC250_LAUNCHER_SIZE=1920x1080 BC250_RENDER_SUFFIX=_1080p BC250_RENDER_ONLY=home,settings,game_overview \
    python3 test_render.py 2>&1 | grep -v ALSA | tail -1
BC250_LAUNCHER_SIZE=3840x2160 BC250_RENDER_SUFFIX=_4k BC250_RENDER_ONLY=home,game_overview \
    python3 test_render.py 2>&1 | grep -v ALSA | tail -1
