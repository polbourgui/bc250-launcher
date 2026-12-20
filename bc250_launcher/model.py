"""Modèle de données : un jeu, quelle que soit sa source."""
import os


# --------------------------------------------------------------- jeux
class Game:
    def __init__(self, path, source="kyty"):
        self.path = path
        base = os.path.basename(path.rstrip("/"))
        for ext in (".lz4.zar", ".zar"):
            if base.endswith(ext):
                base = base[: -len(ext)]
        self.title = base
        self.source = source     # identifiant de la source (sources/__init__.py)
        self.title_id = ""
        self.icon_path = None
        self.hero_path = None
        self.kind = "ps5"        # ps5 | steam | steamui | heroic | emu | app : affichage et cas particuliers de l'interface
        self.appid = ""
        self.sizes = None        # {"jeu", "sauvegardes", "captures"} en octets, calculé en arrière-plan
        self.disk_hint = 0       # Steam : SizeOnDisk du manifeste
        self.shortcut = False    # Steam : raccourci non-Steam
        self.store = ""          # Heroic : legendary | gog | nile | sideload
        self.art_fit = "cover"   # cover : image recadrée ; contain : icône centrée sur un fond (applis)
        self.rom = ""            # émulateurs : fichier passé à l'émulateur (ROM, ISO, eboot.bin…)

    @property
    def uid(self):
        """Clé unique « <source>:<id> » : temps de jeu, et plus tard réglages par jeu et jaquettes."""
        if self.source == "steam":
            return f"steam:{self.appid}" if self.appid else "steam:bigpicture"
        if self.source == "heroic":
            return f"heroic:{self.appid}"          # appName d'Heroic (Epic : nom, GOG : nombre, Amazon : id)
        return f"{self.source}:{self.title_id or os.path.basename(self.path.rstrip('/'))}"
