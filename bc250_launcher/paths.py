"""Chemins et délais communs (calculés à l'import depuis $HOME et XDG)."""
import os


HOME = os.path.expanduser("~")
DATA = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share"))
CONF = os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config"))
GAME_DIRS = [os.path.join(HOME, "Jeux/PS5"), os.path.join(HOME, "Games/PS5")]
EMU = os.path.join(DATA, "KytyPS5-Native/package/kyty_emulator")
KYTY_CONF = os.path.join(CONF, "KytyPS5-Native")
KYTY_LOG_DIR = os.path.join(DATA, "KytyPS5-Native/logs")
APP = "bc250-launcher"
CACHE_HOME = os.environ.get("XDG_CACHE_HOME", os.path.join(HOME, ".cache"))
MENU_CONF = os.path.join(CONF, APP)             # config.json, themes/, labwc/
APP_DATA = os.path.join(DATA, APP)              # stats.json
CACHE = os.path.join(CACHE_HOME, APP)
RUNTIME = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), APP)
REQUEST = os.path.join(RUNTIME, "request")     # écrit par bc250-handoff (raccourcis PS5 de Steam)
RUN_CMD = "kytyps5-run"
QUIT_HOLD_S = 2.0
START_TIMEOUT_S = 120
STEAM_START_TIMEOUT_S = 600   # premier lancement : mise à jour de Steam, shaders, Proton
