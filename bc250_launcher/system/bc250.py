"""Centre BC-250 (plan §7) : lecture seule de l'état de la carte, sortie audio, ouverture de BC250 Control Center.

Rien n'est écrit dans le matériel : capteurs hwmon / sysfs, journal du noyau, services, versions des paquets,
télémétrie du control center (`bc250-control-center-cli --json telemetry`). Les réglages matériels se font dans
BC250 Control Center (movacx). L'audio passe par `wpctl` (PipeWire), sans privilège.

Sur la BC-250 les capteurs `amdgpu` (température, puissance, tension) renvoient des valeurs fausses (0 °C, 1200 W…) :
les mesures utiles viennent de `bc250_vrm` (puissances et températures CPU/GPU), `k10temp` (CPU) et `nct6686`
(ventilateurs). Tests : BC250_SYSFS, BC250_PROCFS, BC250_MODULES_DIR pointent vers des copies (tests/fixtures).
"""
import glob
import json
import os
import re
import subprocess
import threading
import time

from ..i18n import N

SYS = os.environ.get("BC250_SYSFS", "/sys")
PROC = os.environ.get("BC250_PROCFS", "/proc")
MODULES = os.environ.get("BC250_MODULES_DIR", "/usr/lib/modules")

CC_DESKTOP = "io.github.movacx.bc250-control-center.desktop"
CC_CLI = "bc250-control-center-cli"
CC_PACKAGE = "bc250-control-center-git"
BC250_PARAMS = ("bc250_cc_write_mode", "bc250_gfx_eop_events")     # paramètres amdgpu du noyau BC-250
SERVICES = [("cyan-skillfish-governor-smu", N("Gouverneur GPU")), ("kyty-lodhw", N("Aide GPU de Kyty")),
            ("bc250-ksoftirqd-rt", N("ksoftirqd temps réel")), ("bc250-smu-oc", N("Overclock SMU"))]
PACKAGES = [("linux-cachyos-bc250", N("Noyau")), ("kytyps5-native-git", "KytyPS5"), ("mesa", "Mesa"),
            (CC_PACKAGE, "Control Center"), ("cyan-skillfish-governor-smu", N("Gouverneur"))]
FAST_S, SLOW_S = 2.0, 60.0          # capteurs / reste (journal, services, versions, télémétrie, audio)

# erreurs GPU comptées dans le journal du noyau (les messages bénins du démarrage ne le sont pas)
GPU_ERRORS = [
    ("faults", re.compile(r"page fault|VM_L2_PROTECTION_FAULT|\[gfxhub\].*fault", re.I)),
    ("timeouts", re.compile(r"ring \S+ timeout|job timed out|timeout, signaled seq", re.I)),
    ("resets", re.compile(r"GPU reset begin|GPU reset\(\d+\) succeeded|gpu reset", re.I)),
]


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return None


def _num(path, scale=1.0):
    v = _read(path)
    try:
        return float(v) / scale
    except (TypeError, ValueError):
        return None


def _run(cmd, timeout=5):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return None


# ------------------------------------------------------------------ capteurs
def hwmon():
    """{nom du capteur: {libellé: (type, valeur)}} ; température °C, ventilateur tr/min, puissance W, tension V."""
    out = {}
    for d in sorted(glob.glob(os.path.join(SYS, "class/hwmon/hwmon*"))):
        name = _read(os.path.join(d, "name"))
        if not name:
            continue
        vals = out.setdefault(name, {})
        for f in sorted(glob.glob(os.path.join(d, "*_input"))):
            base = os.path.basename(f)[:-len("_input")]
            kind = re.match(r"[a-z]+", base).group(0)
            scale = {"temp": 1000, "in": 1000, "power": 1e6, "fan": 1, "curr": 1000}.get(kind)
            if scale is None:
                continue
            v = _num(f, scale)
            if v is None:
                continue
            label = _read(os.path.join(d, base + "_label")) or base
            vals[label] = (kind, v)
    return out


def _first(sensor, kind, *labels):
    for lab in labels:
        v = sensor.get(lab)
        if v and v[0] == kind:
            return v[1]
    return None


def summary(hw):
    """Mesures utiles, en ignorant les valeurs aberrantes (capteurs amdgpu de la BC-250)."""
    vrm = hw.get("bc250_vrm", {})
    cpu = hw.get("k10temp", {})
    s = {
        "cpu_temp": _first(cpu, "temp", "Tctl", "Tdie", "temp1"),
        "cpu_vrm_temp": _first(vrm, "temp", "CPU VRM Temp"),
        "gpu_vrm_temp": _first(vrm, "temp", "GPU VRM Temp"),
        "cpu_power": _first(vrm, "power", "CPU Power"),
        "gpu_power": _first(vrm, "power", "GPU Power"),
        "vin": _first(vrm, "in", "VIN (12V Input)"),
        "nvme_temp": _first(hw.get("nvme", {}), "temp", "Composite", "temp1"),
        "fans": [],
    }
    gpu_t = _first(hw.get("amdgpu", {}), "temp", "edge", "junction", "temp1")
    s["gpu_temp"] = gpu_t if gpu_t and 5 < gpu_t < 125 else None          # 0 °C sur la BC-250 : invalide
    for name, vals in hw.items():
        if name.startswith("nct"):
            s["fans"] += [(lab, v) for lab, (k, v) in vals.items() if k == "fan" and 100 < v < 20000]
    return s


def gpu():
    """Charge GPU (%) et VRAM (octets) de la première carte qui les donne."""
    for d in sorted(glob.glob(os.path.join(SYS, "class/drm/card*/device"))):
        total = _num(os.path.join(d, "mem_info_vram_total"))
        if total:
            return {"busy": _num(os.path.join(d, "gpu_busy_percent")),
                    "vram_used": _num(os.path.join(d, "mem_info_vram_used")), "vram_total": total}
    return {}


# ------------------------------------------------------------------ système
def kernel():
    release = _read(os.path.join(PROC, "sys/kernel/osrelease")) or ""
    cmdline = _read(os.path.join(PROC, "cmdline")) or ""
    installed = sorted(os.path.basename(p) for p in glob.glob(os.path.join(MODULES, "*bc250*")))
    return {"release": release, "bc250": "bc250" in release, "bc250_installed": installed,
            "params": [p for p in BC250_PARAMS if f"amdgpu.{p}=" in cmdline]}


def kernel_log():
    return _run(["journalctl", "-k", "-b", "0", "--no-pager", "-o", "cat"], timeout=8) or ""


def kernel_issues(log):
    ignored = sorted(set(re.findall(r"unknown parameter '([\w.]+)' ignored", log)))
    counts = {k: 0 for k, _ in GPU_ERRORS}
    last = ""
    for line in log.splitlines():
        if "amdgpu" not in line and "drm" not in line:
            continue
        for k, rx in GPU_ERRORS:
            if rx.search(line):
                counts[k] += 1
                last = line.strip()
                break
    return {"ignored": ignored, "errors": counts, "last_error": last}


def kernel_warning(k, issues):
    """Texte d'alerte si le noyau BC-250 n'est pas celui qui tourne ou si ses paramètres amdgpu sont ignorés."""
    if any(p in issues["ignored"] for p in BC250_PARAMS):
        return N("Paramètres amdgpu de la BC-250 ignorés : démarre le noyau linux-cachyos-bc250 (menu GRUB).")
    if k["bc250_installed"] and not k["bc250"]:
        return N("Le noyau BC-250 est installé mais n'a pas démarré : choisis-le dans le menu GRUB.")
    return ""


def services():
    """{unité: état} : active, inactive, failed…, « applied » pour un service à exécution unique (oneshot) qui a
    réussi (inactif une fois son travail fait, comme bc250-ksoftirqd-rt), « absent » si l'unité n'existe pas."""
    out = {}
    for unit, _ in SERVICES:
        txt = _run(["systemctl", "show", unit + ".service", "-p", "LoadState", "-p", "ActiveState",
                    "-p", "Type", "-p", "Result"]) or ""
        kv = dict(line.split("=", 1) for line in txt.splitlines() if "=" in line)
        state = kv.get("ActiveState", "inactive")
        if kv.get("LoadState", "not-found") == "not-found":
            state = "absent"
        elif state == "inactive" and kv.get("Type") == "oneshot" and kv.get("Result") == "success":
            state = "applied"
        out[unit] = state
    return out


def versions():
    txt = _run(["pacman", "-Q"] + [p for p, _ in PACKAGES]) or ""
    return dict(line.split(None, 1) for line in txt.splitlines() if len(line.split()) == 2)


def cc_telemetry():
    """Statut de la télémétrie SMU d'après le control center (status, recommendation), ou {} s'il est absent."""
    txt = _run([CC_CLI, "--json", "telemetry"], timeout=10)
    try:
        d = json.loads(txt or "")
    except ValueError:
        return {}
    return {"status": d.get("status"), "recommendation": d.get("recommendation"), "bios": d.get("bios_version")}


# ------------------------------------------------------------------ audio (PipeWire)
_SINK = re.compile(r"^[\s│├└─]*(\*)?\s*(\d+)\.\s+(.*?)\s*(?:\[vol:\s*([\d.]+)(\s+MUTED)?\])?\s*$")


def parse_wpctl(text):
    """Sorties audio de `wpctl status` : [{id, name, volume, muted, default}] (section Audio > Sinks)."""
    sinks, section, sub = [], None, None
    for line in (text or "").splitlines():
        bare = line.strip(" │├└─")
        if line and not line[0].isspace() and line[0] not in "│├└":
            section = line.strip()
            continue
        if bare.endswith(":"):
            sub = bare[:-1]
            continue
        if section != "Audio" or sub != "Sinks":
            continue
        m = _SINK.match(line)
        if m and m.group(3):
            sinks.append({"id": int(m.group(2)), "name": m.group(3), "default": bool(m.group(1)),
                          "volume": float(m.group(4)) if m.group(4) else None, "muted": bool(m.group(5))})
    return sinks


def short_sink(name):
    """« HD-Audio Generic Stéréo numérique (HDMI) [Philips FHDTV] » -> « Philips FHDTV (HDMI) »."""
    m = re.search(r"\[([^\]]+)\]\s*$", name)
    kind = re.search(r"\((HDMI|DisplayPort|USB|S/PDIF|Analog\w*)\)", name, re.I)
    base = m.group(1) if m else re.sub(r"\s*\[.*\]$", "", name)
    if "dualsense" in name.lower() or "wireless controller" in name.lower():
        return "DualSense"
    return f"{base} ({kind.group(1)})" if kind and m else base


def audio():
    return parse_wpctl(_run(["wpctl", "status"]))


def audio_set_default(sink_id):
    _run(["wpctl", "set-default", str(sink_id)])


def audio_volume(step):
    _run(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{abs(step)}%{'+' if step > 0 else '-'}"])


def audio_mute():
    _run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])


# ------------------------------------------------------------------ suivi en arrière-plan
class Monitor:
    """Fil de lecture : capteurs toutes les 2 s tant que la page BC-250 est affichée, le reste toutes les 60 s.
    `data` est remplacé d'un bloc (lecture sans verrou depuis l'interface)."""

    def __init__(self):
        self.data = {}
        self.active = False
        self._wake = threading.Event()
        self._slow_at = 0.0
        self._actions = []
        self._thread = None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def poke(self, slow=False):
        """Relit tout de suite (slow : aussi le journal, les services, l'audio…)."""
        if slow:
            self._slow_at = 0.0
        self._wake.set()

    def do(self, fn, *args):
        """Action audio dans le fil (wpctl), puis relecture de l'audio."""
        self._actions.append((fn, args))
        self._wake.set()

    def poll(self, slow):
        d = dict(self.data)
        d["sensors"] = summary(hwmon())
        d["gpu"] = gpu()
        if slow:
            k = kernel()
            log = kernel_log()
            iss = kernel_issues(log)
            d.update(kernel=k, issues=iss, warning=kernel_warning(k, iss), services=services(),
                     versions=versions(), telemetry=cc_telemetry())
        if slow or "audio" not in d:
            d["audio"] = audio()
        d["at"] = time.time()
        self.data = d

    def _loop(self):
        while True:
            while self._actions:
                fn, args = self._actions.pop(0)
                fn(*args)
                d = dict(self.data)
                d["audio"] = audio()
                self.data = d
            now = time.time()
            slow = now - self._slow_at > SLOW_S
            if slow or self.active:
                if slow:
                    self._slow_at = now
                self.poll(slow)
            self._wake.wait(FAST_S)
            self._wake.clear()
