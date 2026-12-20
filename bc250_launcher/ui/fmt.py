"""Mise en forme des durées, dates, tailles et versions."""
import re
import time


def fmt_playtime(sec):
    sec = int(sec)
    if sec < 60:
        return "moins d'une minute"
    h, m = sec // 3600, sec % 3600 // 60
    return f"{h} h {m:02d}" if h else f"{m} min"


def fmt_ago(ts):
    if not ts:
        return "jamais"
    d = time.time() - ts
    if d < 120:
        return "à l'instant"
    if d < 3600:
        return f"il y a {int(d // 60)} min"
    if d < 86400:
        return f"il y a {int(d // 3600)} h"
    if d < 2 * 86400:
        return "hier"
    if d < 30 * 86400:
        return f"il y a {int(d // 86400)} jours"
    return time.strftime("le %d/%m/%Y", time.localtime(ts))


def fmt_clock(sec):
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def fmt_size(b):
    if b >= 10 * 2**30:
        return f"{b / 2**30:.0f} Go"
    if b >= 2**30:
        return f"{b / 2**30:.1f} Go".replace(".", ",")
    if b >= 2**20:
        return f"{b / 2**20:.0f} Mo"
    return f"{b / 2**10:.0f} Ko" if b else "0"


def short_ver(v):
    return re.sub(r"\.g[0-9a-f]{7,}", "", v)
