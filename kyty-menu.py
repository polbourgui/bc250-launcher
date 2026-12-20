#!/usr/bin/env python3
"""kyty-menu : lanceur du menu manette (le code est dans le paquet bc250_launcher).

Cherche le paquet à côté de ce fichier (dépôt) puis dans /usr/local/lib/bc250-launcher (installé par install.sh).
"""
import os
import sys

here = os.path.dirname(os.path.realpath(__file__))
for d in (here, "/usr/local/lib/bc250-launcher"):
    if os.path.isfile(os.path.join(d, "bc250_launcher", "__init__.py")):
        sys.path.insert(0, d)
        break

from bc250_launcher.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
