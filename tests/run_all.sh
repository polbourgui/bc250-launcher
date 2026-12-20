#!/usr/bin/env bash
# Lance tous les tests hors matériel. Les images sont dans tests/out/.
set -e
cd "$(dirname "$0")"
python3 -m py_compile ../kyty-menu.py
python3 -m compileall -q ../bc250_launcher
for s in ../kyty-handoff ../kyty-steam-shortcuts ../kyty-update ../install.sh ../uninstall.sh ../kyty-convert ../kyty-convert-hook; do
    [ -f "$s" ] && head -1 "$s" | grep -q bash && bash -n "$s"
done
echo "== logique";  python3 test_logic.py  2>&1 | grep -v ALSA
echo "== rendu";    python3 test_render.py 2>&1 | grep -v ALSA
