"""Sources de jeux. L'ordre de SOURCES est celui de la bibliothèque (et des filtres)."""
from .kyty import KytySource
from .steam import SteamSource
from .heroic import HeroicSource

SOURCES = [KytySource(), SteamSource(), HeroicSource()]
BY_ID = {s.id: s for s in SOURCES}


def source_of(game):
    return BY_ID.get(game.source)


def scan_all(conf):
    """Jeux de toutes les sources disponibles ; une source en erreur n'empêche pas les autres."""
    games = []
    for src in SOURCES:
        try:
            if src.available():
                games += src.scan(conf)
        except OSError:
            pass
    return games
