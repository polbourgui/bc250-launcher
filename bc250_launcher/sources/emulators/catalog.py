"""Catalogue des émulateurs et des plateformes.

Un émulateur : binaires natifs (dans l'ordre), identifiant Flatpak, arguments (« {rom} » = fichier ou EBOOT du
jeu), paquet à installer (affiché si aucun n'est trouvé). Le launcher ne les installe pas, et les BIOS, clés et
firmwares restent à la charge de l'utilisateur (comme le .pkg PS5 : hors périmètre).

Une plateforme : dossiers de jeux par défaut (~/Games/<Plateforme>, configurables : conf["dirs"]["emu.<id>"]),
extensions reconnues, type de jeu (« files » : un fichier par jeu ; « ps4 » / « ps3 » : dossiers de jeu avec
PARAM.SFO), émulateurs proposés dans l'ordre de préférence (choix dans les Réglages : conf["emulators"][id]).

Lignes de commande : vérifiées dans le code source (shadPS4 src/main.cpp, lichii-steam-sync de MastaG) ou d'après la
documentation des émulateurs ; celles marquées « à vérifier » restent à confirmer sur la BC-250.
"""
import re


class Emulator:
    def __init__(self, key, name, bins, args, package, flatpak="", env=None, note=""):
        self.key, self.name, self.bins, self.args = key, name, list(bins), list(args)
        self.package, self.flatpak, self.env, self.note = package, flatpak, env, note


# --- Lichii (Switch 2, dépôt de MastaG) : mêmes variables que les raccourcis Steam de lichii-steam-sync
LICHII_BASE_ENV = ["DISABLE_VK_LAYER_VALVE_steam_fossilize_1=1", "DISABLE_BGFX=1"]
LICHII_MESH_FALLBACK = "EDEN_NX2_FORCE_MESH_FALLBACK=1"     # lichii-bc250 le règle lui-même
LICHII_GAME_ENV = [   # (identifiant du jeu, motif du titre, variables) : Zelda Ocarina of Time (Switch 2) à 30 i/s
    ("0400486024dec000", re.compile(r"ocarina of time", re.IGNORECASE),
     ["EDEN_NX2_VSYNC_HZ=30", "EDEN_NX2_SWAP_INTERVAL=2", "EDEN_VI2_MAX_RESOLUTION_MODE=1"]),
]


def lichii_env(emu, game):
    out = list(LICHII_BASE_ENV)
    if emu.key == "lichii":
        out.append(LICHII_MESH_FALLBACK)
    tid = (game.title_id or "").lower()
    for gid, pattern, extra in LICHII_GAME_ENV:
        if (tid == gid) if tid else bool(pattern.search(game.title)):
            out += extra
    return out


EMULATORS = {e.key: e for e in [
    Emulator("shadps4", "shadPS4", ["shadps4", "shadPS4"], ["-f", "true", "-g", "{rom}"],
             "shadps4-git (AUR) / Flatpak net.shadps4.shadPS4", flatpak="net.shadps4.shadPS4"),
    Emulator("rpcs3", "RPCS3", ["rpcs3"], ["--no-gui", "--fullscreen", "{rom}"],
             "rpcs3-git (AUR) / Flatpak net.rpcs3.RPCS3", flatpak="net.rpcs3.RPCS3"),
    Emulator("pcsx2", "PCSX2", ["pcsx2-qt", "pcsx2"], ["-batch", "-nogui", "-fullscreen", "--", "{rom}"],
             "pcsx2 / Flatpak net.pcsx2.PCSX2", flatpak="net.pcsx2.PCSX2"),
    Emulator("duckstation", "DuckStation", ["duckstation-qt", "duckstation"],
             ["-batch", "-nogui", "-fullscreen", "--", "{rom}"],
             "duckstation (AUR) / Flatpak org.duckstation.DuckStation", flatpak="org.duckstation.DuckStation"),
    Emulator("ppsspp", "PPSSPP", ["PPSSPPSDL", "ppsspp", "PPSSPPQt"], ["--fullscreen", "{rom}"],
             "ppsspp / Flatpak org.ppsspp.PPSSPP", flatpak="org.ppsspp.PPSSPP"),
    Emulator("dolphin", "Dolphin", ["dolphin-emu"], ["-b", "-C", "Dolphin.Display.Fullscreen=True", "-e", "{rom}"],
             "dolphin-emu / Flatpak org.DolphinEmu.dolphin-emu", flatpak="org.DolphinEmu.dolphin-emu"),
    Emulator("cemu", "Cemu", ["cemu", "Cemu"], ["-f", "-g", "{rom}"],
             "cemu / Flatpak info.cemu.Cemu", flatpak="info.cemu.Cemu"),
    Emulator("lichii-bc250", "Lichii BC-250", ["lichii-bc250"], ["-f", "-g", "{rom}"],
             "lichii-bc250 (MastaG)", env=lichii_env),
    Emulator("lichii", "Lichii", ["lichii"], ["-f", "-g", "{rom}"], "lichii (MastaG)", env=lichii_env),
    Emulator("eden", "Eden", ["eden"], ["-f", "-g", "{rom}"], "eden (AUR)", note="à vérifier"),
    Emulator("ryujinx", "Ryujinx", ["ryujinx", "Ryujinx"], ["--fullscreen", "{rom}"],
             "ryujinx (AUR) / Flatpak io.github.ryubing.Ryujinx", flatpak="io.github.ryubing.Ryujinx",
             note="à vérifier"),
]}


class Platform:
    def __init__(self, pid, name, exts, emulators, kind="files", dirs=None, extra_dirs=()):
        self.id, self.name, self.exts, self.emulators, self.kind = pid, name, tuple(exts), list(emulators), kind
        self.dirs = dirs or [f"~/Games/{name.replace(' ', '')}"]
        self.extra_dirs = tuple(extra_dirs)      # dossiers lus en plus (jeux installés par l'émulateur)


PLATFORMS = [
    Platform("ps4", "PS4", (), ["shadps4"], kind="ps4"),
    Platform("ps3", "PS3", (".iso",), ["rpcs3"], kind="ps3", extra_dirs=("~/.config/rpcs3/dev_hdd0/game",)),
    Platform("ps2", "PS2", (".iso", ".chd", ".cso", ".zso", ".gz"), ["pcsx2"]),
    Platform("ps1", "PS1", (".chd", ".cue", ".pbp", ".m3u", ".ecm"), ["duckstation"]),
    Platform("psp", "PSP", (".iso", ".cso", ".chd", ".pbp"), ["ppsspp"]),
    Platform("gc", "GameCube", (".rvz", ".iso", ".gcz", ".ciso", ".gcm"), ["dolphin"]),
    Platform("wii", "Wii", (".rvz", ".iso", ".wbfs", ".wad"), ["dolphin"]),
    Platform("wiiu", "Wii U", (".wua", ".wux", ".wud", ".rpx"), ["cemu"]),
    Platform("switch", "Switch", (".nsp", ".xci"), ["eden", "ryujinx"]),
    Platform("switch2", "Switch 2", (".nup", ".nx", ".xci", ".nsp"), ["lichii-bc250", "lichii"]),
]
