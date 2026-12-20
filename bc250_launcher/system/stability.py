"""Journal de stabilité : à chaque fin de partie, durée, fin (quittée ou arrêtée seule), erreurs GPU du noyau
pendant la partie, plantage du processus du jeu, versions du noyau et de Kyty, patchs actifs.

Enregistré dans ~/.local/share/bc250-launcher/stability.json ({uid: [partie la plus récente d'abord]}), lu par la
page du jeu (onglet Journal, ligne « Dernière partie » de l'Aperçu). L'analyse (journalctl, pacman) se fait dans un
fil : `Journal.finish()` rend la main tout de suite.
"""
import json
import os
import re
import subprocess
import threading
import time

from ..paths import APP_DATA, KYTY_LOG_DIR
from .bc250 import GPU_ERRORS, PROC, _read, kernel_issues
from ..sources.kyty import kyty_version

STABILITY_FILE = os.path.join(APP_DATA, "stability.json")
KEEP = 20                      # parties gardées par jeu
MIN_S = 20                     # en dessous (et sans erreur), la partie n'est pas notée : lancement annulé
# « kyty_emulator[1234]: segfault at 0 ip … », « traps: kyty_emulator[1234] general protection fault … »
CRASH = re.compile(r"(?:traps: )?([^\s\[]+)\[\d+\]:? (?:segfault at|general protection|trap (?:divide|invalid opcode)|"
                   r"potentially unexpected fatal signal)", re.I)
KYTY_ERR = re.compile(r"\b(error|fatal|assert(?:ion)?|exception|crash|abort)", re.I)
STATUSES = ("ok", "gpu", "crash", "nostart")


def session_kernel_log(start, end):
    """Messages du noyau entre start et end (secondes epoch), ou "" si journalctl est indisponible."""
    try:
        r = subprocess.run(["journalctl", "-k", "--no-pager", "-o", "cat", "--since", f"@{int(start)}",
                            "--until", f"@{int(end) + 2}"], capture_output=True, text=True, timeout=10)
        return r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def analyze(log, names):
    """Erreurs GPU et plantage d'un des processus `names` (noms courts du noyau, 15 caractères) dans `log`."""
    issues = kernel_issues(log)
    crash = ""
    short = {n[:15] for n in names}
    for line in log.splitlines():
        m = CRASH.search(line)
        if m and m.group(1)[:15] in short:
            crash = line.strip()
    return {"gpu": {k: v for k, v in issues["errors"].items() if v}, "gpu_line": issues["last_error"], "crash": crash}


def kyty_log_hint(title_id, start):
    """Dernière ligne d'erreur du journal Kyty du jeu, s'il a été écrit pendant la partie."""
    if not title_id:
        return ""
    path = os.path.join(KYTY_LOG_DIR, f"{title_id}.log")
    try:
        if os.path.getmtime(path) < start - 5:
            return ""
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 64 * 1024))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        if KYTY_ERR.search(line):
            return line.strip()[:200]
    return ""


def classify(entry):
    if entry.get("status") == "nostart":
        return "nostart"
    if entry.get("gpu"):
        return "gpu"
    if entry.get("crash"):
        return "crash"
    return "ok"


def build(info, end, log):
    """Entrée du journal à partir de ce qu'a noté le launcher (info) et du journal du noyau de la partie."""
    a = analyze(log, info.get("names", ()))
    entry = {"start": int(info["start"]), "duration": int(end - info["start"]),
             "quit": "user" if info.get("user_quit") else "self",
             "kernel": (_read(os.path.join(PROC, "sys/kernel/osrelease")) or "").strip()}
    if not info.get("started", True):
        entry["status"] = "nostart"
    if a["gpu"]:
        entry["gpu"] = a["gpu"]
        entry["detail"] = a["gpu_line"]
    if a["crash"]:
        entry["crash"] = True
        entry.setdefault("detail", a["crash"])
    if info.get("kyty"):
        v = kyty_version()
        if v != "?":
            entry["kyty"] = v
        hint = kyty_log_hint(info.get("title_id"), info["start"])
        if hint and (entry.get("gpu") or entry.get("crash") or entry["quit"] == "self"):
            entry["kyty_log"] = hint
    for k in ("patches", "gamescope"):
        if info.get(k):
            entry[k] = info[k]
    entry["status"] = classify(entry)
    return entry


class Journal:
    def __init__(self, path=STABILITY_FILE):
        self.path = path
        self.sync = False              # tests : analyse sans fil ni attente
        self.lock = threading.Lock()
        try:
            with open(path) as f:
                self.data = json.load(f)
            if not isinstance(self.data, dict):
                self.data = {}
        except (OSError, ValueError):
            self.data = {}

    def entries(self, uid):
        return list(self.data.get(uid, []))

    def last(self, uid):
        e = self.data.get(uid)
        return e[0] if e else None

    def add(self, uid, entry):
        with self.lock:
            self.data[uid] = ([entry] + self.data.get(uid, []))[:KEEP]
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                tmp = self.path + ".tmp"
                with open(tmp, "w") as f:
                    json.dump(self.data, f, indent=1)
                os.replace(tmp, self.path)
            except OSError:
                pass

    def finish(self, uid, info, end=None):
        """Note la partie décrite par info (start, names, user_quit, started, kyty, title_id, patches, gamescope).
        Une partie très courte, quittée par le joueur et sans erreur n'est pas notée."""
        end = end or time.time()

        def work():
            if not self.sync:
                time.sleep(1.5)                    # laisse le noyau écrire ses derniers messages
            entry = build(info, end, session_kernel_log(info["start"], end))
            if entry["status"] == "ok" and entry["duration"] < MIN_S and entry["quit"] == "user":
                return
            self.add(uid, entry)
        if self.sync:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()


GPU_KEYS = tuple(k for k, _ in GPU_ERRORS)
