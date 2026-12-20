"""Jaquettes et images de fond : images locales, images des sources, SteamGridDB (docs/PLAN §6).

Ordre, pour la jaquette (« grid ») comme pour l'image de fond (« hero ») :
1. image locale de l'utilisateur : ~/.local/share/bc250-launcher/artwork/<uid>/grid.png|jpg, hero.png|jpg ;
2. image SteamGridDB choisie à la main dans la page du jeu (onglet Images) ;
3. image fournie par la source (Kyty .zar, Steam librarycache, Heroic, PARAM.SFO…) ;
4. image SteamGridDB trouvée d'office (seulement si la source n'en a pas) ;
5. sinon, tuile générée (titre + couleur de la plateforme, ui/widgets.py).

SteamGridDB : clé gratuite (steamgriddb.com, Préférences > API) dans $SGDB_API_KEY, conf["steamgriddb_key"] ou le
fichier ~/.config/steamgriddb_api_key (le même que lichii-steam-sync de MastaG). Recherche par nom, une requête à la
fois dans un fil, résultats et images en cache dans ~/.cache/bc250-launcher/artwork/<uid>/ (meta.json : jeu trouvé,
listes d'images, choix). Un jeu introuvable n'est recherché à nouveau qu'au bout de 7 jours.
"""
import difflib
import json
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from ..paths import APP_DATA, CACHE, CONF
from ..config import atomic_write

SGDB_URL = os.environ.get("BC250_SGDB_URL", "https://www.steamgriddb.com/api/v2")
KEY_FILE = os.path.join(CONF, "steamgriddb_api_key")
LOCAL_DIR = os.path.join(APP_DATA, "artwork")
CACHE_DIR = os.path.join(CACHE, "artwork")
UA = "bc250-launcher (artwork)"
FILTERS = "mimes=image/png,image/jpeg&types=static&nsfw=false&humor=false&epilepsy=false"
QUERIES = {   # type d'image -> requêtes (la première a priorité : jaquettes carrées, puis portrait recadrées)
    "grid": ["grids/game/{id}?dimensions=512x512,1024x1024&" + FILTERS, "grids/game/{id}?dimensions=600x900&" + FILTERS],
    "hero": ["heroes/game/{id}?" + FILTERS],
}
MAX_CHOICES = 12
RETRY_NONE_S = 7 * 86400
PAUSE_S = 0.25           # entre deux requêtes
SKIP_KINDS = ("steamui", "app")


def sgdb_key(conf=None):
    key = os.environ.get("SGDB_API_KEY", "").strip() or str((conf or {}).get("steamgriddb_key") or "").strip()
    if not key:
        try:
            with open(KEY_FILE) as f:
                key = f.read().strip()
        except OSError:
            key = ""
    return key or None


def slug(uid):
    return re.sub(r"[^\w.-]+", "_", uid).strip("_") or "_"


def _find(d, name):
    for ext in (".png", ".jpg", ".jpeg"):
        p = os.path.join(d, name + ext)
        if os.path.isfile(p):
            return p
    return None


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


class Artwork:
    """Images d'un jeu et recherche SteamGridDB en arrière-plan (un seul fil, une requête à la fois)."""

    def __init__(self):
        self.q = queue.Queue()
        self.thread = None
        self.status = ""         # dernier problème (clé refusée, réseau…), affiché dans les Réglages
        self.busy = 0

    # ------------------------------------------------------------ fichiers
    @staticmethod
    def meta_path(g):
        return os.path.join(CACHE_DIR, slug(g.uid), "meta.json")

    def load_meta(self, g):
        try:
            with open(self.meta_path(g)) as f:
                m = json.load(f)
                return m if isinstance(m, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_meta(self, g, m):
        os.makedirs(os.path.dirname(self.meta_path(g)), exist_ok=True)
        atomic_write(self.meta_path(g), json.dumps(m, ensure_ascii=False, indent=1))

    def apply(self, g):
        """Applique l'ordre de priorité aux chemins d'images du jeu (rapide : quelques stat)."""
        if g.kind in SKIP_KINDS:
            return
        if not hasattr(g, "src_art"):
            g.src_art = {"grid": g.icon_path, "hero": g.hero_path}     # images fournies par la source
        m = self.load_meta(g)
        cdir = os.path.join(CACHE_DIR, slug(g.uid))
        g.art_from = {}
        for kind, attr in (("grid", "icon_path"), ("hero", "hero_path")):
            local = _find(os.path.join(LOCAL_DIR, slug(g.uid)), kind)
            cached = _find(cdir, f"{kind}-{m.get('pick', {}).get(kind, 0)}")
            if local:
                path, origin = local, "local"
            elif cached and kind in m.get("override", []):
                path, origin = cached, "sgdb"
            elif g.src_art[kind]:
                path, origin = g.src_art[kind], "source"
            elif cached:
                path, origin = cached, "sgdb"
            else:
                path, origin = None, ""
            setattr(g, attr, path)
            g.art_from[kind] = origin

    def wanted(self, g):
        return g.kind not in SKIP_KINDS and (not g.icon_path or not g.hero_path)

    # ------------------------------------------------------------ fil de travail
    def queue_games(self, games, conf):
        """Après un scan : cherche les images manquantes (si une clé existe et que le réglage est actif)."""
        for g in games:
            self.apply(g)
        key = sgdb_key(conf)
        if not key or conf.get("sgdb") is False:
            return
        for g in games:
            if self.wanted(g):
                self.q.put(("fill", g, None))
        self._start(key)

    def request(self, conf, job, g, arg=None):
        """Action de l'onglet Images : ("pick", g, (type, pas)) ou ("game", g, pas)."""
        key = sgdb_key(conf)
        if not key:
            return False
        self.q.put((job, g, arg))
        self._start(key)
        return True

    def _start(self, key):
        self.key = key
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def _run(self):
        while True:
            try:
                job, g, arg = self.q.get(timeout=2)
            except queue.Empty:
                return
            self.busy += 1
            try:
                if job == "fill":
                    self._fill(g)
                elif job == "pick":
                    self._pick(g, *arg)
                elif job == "game":
                    self._switch_game(g, arg)
            except Exception as exc:          # réseau, JSON inattendu : le launcher continue sans images
                if not (isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403)):
                    self.status = f"{type(exc).__name__}: {exc}"[:120]
            finally:
                self.busy -= 1
                self.q.task_done()

    # ------------------------------------------------------------ SteamGridDB
    def _get(self, path):
        req = urllib.request.Request(f"{SGDB_URL}/{path}",
                                     headers={"Authorization": "Bearer " + self.key, "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                self.status = "key"
            raise
        finally:
            time.sleep(PAUSE_S)
        self.status = ""
        return (data.get("data") or []) if isinstance(data, dict) else []

    def search(self, title):
        """Jeux SteamGridDB proches du titre, le plus ressemblant d'abord : [{id, name}]."""
        res = self._get("search/autocomplete/" + urllib.parse.quote(title, safe=""))
        res = [r for r in res if isinstance(r, dict) and r.get("id")]
        res.sort(key=lambda r: -difflib.SequenceMatcher(None, norm(title), norm(r.get("name", ""))).ratio())
        return [{"id": r["id"], "name": r.get("name", "")} for r in res[:8]]

    def _lists(self, gid):
        out = {}
        for kind, qs in QUERIES.items():
            urls = []
            for q in qs:
                for item in self._get(q.format(id=gid)):
                    if isinstance(item, dict) and item.get("url") and item["url"] not in urls:
                        urls.append(item["url"])
            out[kind] = urls[:MAX_CHOICES]
        return out

    def _download(self, g, kind, idx, url):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read(16 << 20)
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            ext = ".png"
        elif data[:3] == b"\xff\xd8\xff":
            ext = ".jpg"
        else:
            return None
        d = os.path.join(CACHE_DIR, slug(g.uid))
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, f"{kind}-{idx}{ext}")
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return path

    def _ensure(self, g, m, kinds):
        for kind in kinds:
            urls = m.get("choices", {}).get(kind) or []
            idx = m.get("pick", {}).get(kind, 0)
            if urls and not _find(os.path.join(CACHE_DIR, slug(g.uid)), f"{kind}-{idx}"):
                self._download(g, kind, idx, urls[idx % len(urls)])

    def _fill(self, g):
        m = self.load_meta(g)
        if not m.get("game"):
            if m.get("none") and time.time() - m.get("checked", 0) < RETRY_NONE_S:
                return
            found = self.search(g.title)
            m["checked"] = time.time()
            if not found:
                m["none"] = True
                self.save_meta(g, m)
                return
            m.pop("none", None)
            m["found"], m["game"] = found, found[0]
            m["choices"] = self._lists(found[0]["id"])
            m.setdefault("pick", {})
            self.save_meta(g, m)
        self._ensure(g, m, [k for k, attr in (("grid", "icon_path"), ("hero", "hero_path")) if not getattr(g, attr)])
        self.apply(g)

    def _pick(self, g, kind, step):
        m = self.load_meta(g)
        if not m.get("game"):
            self._fill(g)
            m = self.load_meta(g)
        urls = m.get("choices", {}).get(kind) or []
        if not urls:
            return
        pick = m.setdefault("pick", {})
        pick[kind] = (pick.get(kind, 0) + step) % len(urls)
        if kind not in m.setdefault("override", []):
            m["override"].append(kind)
        self.save_meta(g, m)
        self._ensure(g, m, [kind])
        self.apply(g)

    def _switch_game(self, g, step):
        """Autre jeu SteamGridDB parmi les résultats de la recherche (mauvaise correspondance)."""
        m = self.load_meta(g)
        found = m.get("found") or self.search(g.title)
        if not found:
            return
        ids = [f["id"] for f in found]
        cur = ids.index(m["game"]["id"]) if m.get("game") and m["game"]["id"] in ids else 0
        m["found"], m["game"] = found, found[(cur + step) % len(found)]
        m["choices"] = self._lists(m["game"]["id"])
        m["pick"], m["override"] = {}, ["grid", "hero"]
        self.save_meta(g, m)
        self._ensure(g, m, ["grid", "hero"])
        self.apply(g)

    # ------------------------------------------------------------ affichage (onglet Images)
    def info(self, g):
        m = self.load_meta(g)
        ch = m.get("choices", {})
        return {"game": (m.get("game") or {}).get("name", ""), "none": bool(m.get("none")),
                "grid": (m.get("pick", {}).get("grid", 0), len(ch.get("grid") or [])),
                "hero": (m.get("pick", {}).get("hero", 0), len(ch.get("hero") or [])),
                "from": getattr(g, "art_from", {})}

    def reset(self, g):
        """Revenir aux images de la source (le cache SteamGridDB du jeu est oublié)."""
        d = os.path.join(CACHE_DIR, slug(g.uid))
        if os.path.isdir(d):
            for f in os.listdir(d):
                os.remove(os.path.join(d, f))
        self.apply(g)
