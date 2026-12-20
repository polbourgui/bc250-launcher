"""Mises à jour pacman (checkupdates, dépôts de MastaG)."""
import os
import re
import shutil
import subprocess

from ..paths import CACHE
from ..i18n import t


# --------------------------------------------------------------- mises à jour (KytyPS5 et MastaG)
# KytyPS5 Native vient du dépôt pacman bc250-emulators, le noyau/Mesa/Proton de bc250-cachyos (MastaG).
UPDATE_REPOS = ("bc250-emulators", "bc250-cachyos")
# pacman -Syu, autorisé sans mot de passe par une règle sudo (install.sh : /usr/local/bin, paquet : /usr/bin)
UPDATE_CMD = next((p for p in ("/usr/local/bin/bc250-update", "/usr/bin/bc250-update") if os.path.exists(p)),
                  "/usr/local/bin/bc250-update")
UPDATE_LOG = os.path.join(CACHE, "update.log")
UPDATE_EVERY_S = 6 * 3600


def check_updates():
    """{'mastag': [(paquet, ancien, nouveau)], 'others': n, 'reboot': bool} ou {'error': texte}."""
    if not shutil.which("checkupdates"):
        return {"error": t('checkupdates absent (paquet pacman-contrib)')}
    db = os.path.join(CACHE, "checkup-db")
    os.makedirs(CACHE, exist_ok=True)
    env = dict(os.environ, CHECKUPDATES_DB=db, LC_ALL="C")
    try:
        r = subprocess.run(["checkupdates"], capture_output=True, text=True, timeout=600, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}
    if r.returncode not in (0, 2):          # 2 = rien à mettre à jour
        return {"error": (r.stderr.strip().splitlines() or [t('échec de checkupdates')])[-1]}
    ours = set()
    for repo in UPDATE_REPOS:
        try:
            p = subprocess.run(["pacman", "-Sl", "--dbpath", db, repo], capture_output=True, text=True,
                               timeout=30, env=env)
            ours.update(line.split()[1] for line in p.stdout.splitlines() if len(line.split()) >= 2)
        except (OSError, subprocess.TimeoutExpired):
            pass
    mastag, others, reboot = [], 0, False
    for line in r.stdout.splitlines():
        m = re.match(r"(\S+) (\S+) -> (\S+)", line)
        if not m:
            continue
        if re.match(r"linux(-|$)", m.group(1)) and not m.group(1).startswith("linux-api"):
            reboot = True
        if m.group(1) in ours:
            mastag.append(m.groups())
        else:
            others += 1
    mastag.sort(key=lambda t: (not t[0].startswith("kyty"), t[0]))
    return {"mastag": mastag, "others": others, "reboot": reboot}


def last_log_line(path):
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 4096))
            lines = [x.strip() for x in f.read().decode("utf-8", "replace").splitlines() if x.strip()]
        return lines[-1] if lines else ""
    except OSError:
        return ""
