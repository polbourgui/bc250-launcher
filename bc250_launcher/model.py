"""Modèle de données : un jeu (PS5 ou Steam)."""
import os


# --------------------------------------------------------------- jeux
class Game:
    def __init__(self, path):
        self.path = path
        base = os.path.basename(path.rstrip("/"))
        for ext in (".lz4.zar", ".zar"):
            if base.endswith(ext):
                base = base[: -len(ext)]
        self.title = base
        self.title_id = ""
        self.icon_path = None
        self.hero_path = None
        self.kind = "ps5"        # ps5 | steam
        self.appid = ""
        self.sizes = None        # {"jeu", "sauvegardes", "captures"} en octets, calculé en arrière-plan
        self.disk_hint = 0       # Steam : SizeOnDisk du manifeste
