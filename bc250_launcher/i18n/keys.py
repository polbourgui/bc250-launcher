"""Liste des textes marqués t("…") / N("…") dans le paquet (tests, et pour compléter une traduction).

    python3 -m bc250_launcher.i18n.keys en    # clés absentes de en.json
"""
import ast
import json
import os
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def keys():
    found = {}
    for d, _, files in os.walk(PKG):
        for f in files:
            if not f.endswith(".py"):
                continue
            p = os.path.join(d, f)
            tree = ast.parse(open(p, encoding="utf-8").read())
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("t", "N") \
                        and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                    found.setdefault(n.args[0].value, f"{os.path.relpath(p, PKG)}:{n.lineno}")
    return found


if __name__ == "__main__":
    lang = sys.argv[1] if len(sys.argv) > 1 else "en"
    with open(os.path.join(os.path.dirname(__file__), f"{lang}.json"), encoding="utf-8") as f:
        table = json.load(f)
    for k, where in sorted(keys().items(), key=lambda kv: kv[1]):
        if k not in table:
            print(f"{where}\t{k!r}")
