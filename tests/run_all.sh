#!/usr/bin/env bash
# Lance tous les tests hors matériel. Les images sont dans tests/out/.
set -eo pipefail
cd "$(dirname "$0")"
python3 -m compileall -q ../bc250_launcher
# syntaxe des scripts (sans écrire de __pycache__ dans scripts/)
for s in ../scripts/* ../install.sh ../uninstall.sh ../labwc/autostart; do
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
echo "== rendu";     python3 test_render.py    2>&1 | grep -v ALSA
