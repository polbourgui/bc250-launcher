"""Mise en forme des durées, dates, tailles et versions (selon la langue)."""
import re
import time

from ..i18n import N, lang, t


def fmt_playtime(sec):
    sec = int(sec)
    if sec < 60:
        return t("moins d'une minute")
    h, m = sec // 3600, sec % 3600 // 60
    return t("{} h {:02d}", h, m) if h else t("{} min", m)


def fmt_ago(ts):
    if not ts:
        return t("jamais")
    d = time.time() - ts
    if d < 120:
        return t("à l'instant")
    if d < 3600:
        return t("il y a {} min", int(d // 60))
    if d < 86400:
        return t("il y a {} h", int(d // 3600))
    if d < 2 * 86400:
        return t("hier")
    if d < 30 * 86400:
        return t("il y a {} jours", int(d // 86400))
    return time.strftime(t("le %d/%m/%Y"), time.localtime(ts))


def fmt_clock(sec):
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def fmt_size(b):
    if b >= 10 * 2**30:
        return t("{} Go", f"{b / 2**30:.0f}")
    if b >= 2**30:
        v = f"{b / 2**30:.1f}"
        return t("{} Go", v.replace(".", ",") if lang() == "fr" else v)
    if b >= 2**20:
        return t("{} Mo", f"{b / 2**20:.0f}")
    return t("{} Ko", f"{b / 2**10:.0f}") if b else "0"


def short_ver(v):
    return re.sub(r"\.g[0-9a-f]{7,}", "", v)


STATUS_LABELS = {"ok": N("Sans erreur"), "gpu": N("Erreur GPU"), "crash": N("Plantage"), "nostart": N("Pas démarré")}


def fmt_kernel(release):
    """« 7.3.9 BC-250 » ou « 7.3.9 générique » (le noyau générique fait saccader les jeux PS5)."""
    if not release:
        return ""
    return t("noyau {} BC-250", release.split("-")[0]) if "bc250" in release else \
        t("noyau {} générique", release.split("-")[0])


def fmt_session_cause(e):
    """Ce qui s'est passé pendant la partie, en une ligne."""
    st = e.get("status", "ok")
    if st == "nostart":
        return t("Le jeu n'a pas démarré")
    if st == "gpu":
        g = e.get("gpu", {})
        parts = []
        if g.get("faults"):
            parts.append(t("{} défaut(s) de page", g["faults"]))
        if g.get("timeouts"):
            parts.append(t("{} délai(s) dépassé(s)", g["timeouts"]))
        if g.get("resets"):
            parts.append(t("{} réinitialisation(s)", g["resets"]))
        return t("GPU : {}", ", ".join(parts))
    if st == "crash":
        return t("Le processus du jeu a planté")
    return t("Quittée depuis le menu") if e.get("quit") == "user" else t("Arrêtée par le jeu")


def fmt_session_context(e):
    parts = [fmt_kernel(e.get("kernel", ""))]
    if e.get("kyty"):
        parts.append(t("Kyty {}", e["kyty"]))
    if e.get("patches"):
        parts.append(t("{} patch(s) actif(s)", len(e.get("patches", []))))
    if e.get("gamescope"):
        parts.append("gamescope")
    return " · ".join(p for p in parts if p)
