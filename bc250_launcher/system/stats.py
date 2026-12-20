"""Temps de jeu (stats.json)."""
import json
import os
import time

from ..paths import DATA


# --------------------------------------------------------------- temps de jeu
STATS_FILE = os.path.join(DATA, "kyty-menu", "stats.json")
MIN_SESSION_S = 30          # en dessous : lancement raté, pas compté comme session


def game_key(g):
    if g.kind == "steam":
        return f"steam:{g.appid}"
    return g.title_id or os.path.basename(g.path.rstrip("/"))


class Stats:
    """Temps de jeu par jeu, enregistré toutes les 30 s (résiste à un plantage)."""

    def __init__(self):
        try:
            with open(STATS_FILE) as f:
                self.data = json.load(f)
        except (OSError, ValueError):
            self.data = {}
        self.open = {}      # clé -> [début, dernier enregistrement]

    def save(self):
        try:
            os.makedirs(os.path.dirname(STATS_FILE), exist_ok=True)
            tmp = STATS_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.data, f, indent=1)
            os.replace(tmp, STATS_FILE)
        except OSError:
            pass

    def get(self, key):
        d = self.data.get(key, {})
        total = d.get("total", 0)
        if key in self.open:
            total += time.time() - self.open[key][1]
        return {"total": total, "sessions": d.get("sessions", 0),
                "last": d.get("last_end", 0) if key not in self.open else time.time()}

    def start(self, key, title=""):
        if key in self.open:
            return
        now = time.time()
        self.open[key] = [now, now]
        d = self.data.setdefault(key, {"total": 0, "sessions": 0})
        if title:
            d["title"] = title
        d["last_start"] = now
        self.save()

    def flush(self, key):
        now = time.time()
        start, last = self.open[key]
        d = self.data.setdefault(key, {"total": 0, "sessions": 0})
        d["total"] = d.get("total", 0) + (now - last)
        d["last_end"] = now
        self.open[key][1] = now

    def tick(self):
        now = time.time()
        changed = False
        for key, (start, last) in list(self.open.items()):
            if now - last >= 30:
                self.flush(key)
                changed = True
        if changed:
            self.save()

    def stop(self, key):
        if key not in self.open:
            return
        self.flush(key)
        start = self.open.pop(key)[0]
        if time.time() - start >= MIN_SESSION_S:
            self.data[key]["sessions"] = self.data[key].get("sessions", 0) + 1
        self.save()

    def session_time(self, key):
        return time.time() - self.open[key][0] if key in self.open else 0
