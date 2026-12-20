"""Émulateurs : une source par plateforme (catalog.PLATFORMS), toutes construites par EmulatorSource."""
from .catalog import EMULATORS, PLATFORMS
from .emulator import EmulatorSource

EMU_SOURCES = [EmulatorSource(p) for p in PLATFORMS]

__all__ = ["EMULATORS", "PLATFORMS", "EMU_SOURCES", "EmulatorSource"]
