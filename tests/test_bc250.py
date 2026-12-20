"""Étape 10 : Centre BC-250 (lecture des capteurs, noyau, journal, services, audio, ouverture du control center).

Les fixtures sont des relevés réels de la BC-250 de Paul (20/12/2026) : capteurs amdgpu faux (0 °C, 1200 W),
bc250_vrm / k10temp / nct6686 justes, journal du noyau, `wpctl status`, télémétrie du control center « invalid ».
"""
import os
import sys
import time

import pygame

from harness import load_menu, new_menu, calls, OUT, cleanup

km, home = load_menu()
hw = sys.modules["bc250_launcher.system.bc250"]

WPCTL_REEL = """PipeWire 'pipewire-0' [1.6.12, paulb@cachyos-x8664, cookie:365796631]
 └─ Clients:
        32. xdg-desktop-portal                  [1.6.12, paulb@cachyos-x8664, pid:945]
        56. wpctl                               [1.6.12, paulb@cachyos-x8664, pid:2023]

Audio
 ├─ Devices:
 │      44. HD-Audio Generic                    [alsa]
 │
 ├─ Sinks:
 │  *   51. HD-Audio Generic Stéréo numérique (HDMI) [Philips FHDTV] [vol: 0.71]
 │
 ├─ Sources:
 │
 └─ Streams:

Video
 ├─ Devices:
 │
 ├─ Sinks:
 │
 └─ Streams:

Settings
 └─ Default Configured Devices:
         0. Audio/Sink    alsa_output.pci-0000_01_00.1.hdmi-stereo
"""


def ok(cond, label):
    print(("  OK   " if cond else "  ÉCHEC ") + label)
    if not cond:
        raise SystemExit(1)


def until(cond, limit=6):
    t0 = time.time()
    while time.time() - t0 < limit:
        if cond():
            return True
        time.sleep(0.1)
    return False


def shot(m, name):
    for _ in range(6):
        m.draw()
    pygame.image.save(m.screen, os.path.join(OUT, f"{name}.png"))
    print("  ", name)


try:
    # --- capteurs (valeurs réelles)
    sn = hw.summary(hw.hwmon())
    ok(round(sn["cpu_temp"], 1) == 50.6 and sn["gpu_vrm_temp"] == 42 and sn["cpu_vrm_temp"] == 41, "températures CPU, VRM")
    ok(round(sn["gpu_power"], 1) == 15.2 and round(sn["cpu_power"], 2) == 6.88 and sn["vin"] == 11.96,
       "puissances et entrée 12 V (bc250_vrm)")
    ok(sn["gpu_temp"] is None, "température amdgpu à 0 °C ignorée (capteur faux sur la BC-250)")
    ok(sn["fans"] == [("Pump Fan", 1704)], "ventilateur qui tourne seulement (nct6686)")
    ok(round(sn["nvme_temp"], 1) == 23.9, "SSD")
    g = hw.gpu()
    ok(g["busy"] == 37 and g["vram_total"] == 512 * 2**20, "charge GPU et VRAM (512 Mo)")

    # --- noyau et journal
    k = hw.kernel()
    ok(k["bc250"] and k["params"] == list(hw.BC250_PARAMS), "noyau BC-250 et ses paramètres amdgpu")
    iss = hw.kernel_issues(open(os.path.join(home, ".test-data/journal-k.txt")).read())
    ok(iss["errors"] == {"faults": 0, "timeouts": 0, "resets": 0} and not iss["ignored"],
       "messages bénins du démarrage non comptés (dal_irq, Unsupported clock type)")
    ok(hw.kernel_warning(k, iss) == "", "aucune alerte sur le bon noyau")
    generic = dict(k, release="7.3.9-1-cachyos", bc250=False, params=[])
    bad = hw.kernel_issues("amdgpu: unknown parameter 'bc250_cc_write_mode' ignored\n"
                           "amdgpu: unknown parameter 'bc250_gfx_eop_events' ignored\n")
    ok("ignorés" in hw.kernel_warning(generic, bad), "alerte : paramètres BC-250 ignorés (noyau générique)")
    ok("n'a pas démarré" in hw.kernel_warning(generic, hw.kernel_issues("")), "alerte : noyau BC-250 installé non démarré")
    ok(hw.kernel_warning(dict(generic, bc250_installed=[]), hw.kernel_issues("")) == "",
       "pas d'alerte sans noyau BC-250 installé (autre machine)")
    err = hw.kernel_issues("amdgpu 0000:01:00.0: [gfxhub] page fault (src_id:0 ring:24 vmid:3 pasid:32789)\n"
                           "amdgpu 0000:01:00.0: amdgpu: ring gfx_0.0.0 timeout, signaled seq=1, emitted seq=3\n"
                           "amdgpu 0000:01:00.0: amdgpu: GPU reset begin!\n")
    ok(err["errors"] == {"faults": 1, "timeouts": 1, "resets": 1} and "reset" in err["last_error"],
       "défaut de page, délai dépassé, réinitialisation comptés")

    # --- services, versions, télémétrie
    svc = hw.services()
    ok(svc["cyan-skillfish-governor-smu"] == "active" and svc["bc250-ksoftirqd-rt"] == "applied", "services (systemctl show ; oneshot réussi = appliqué)")
    ver = hw.versions()
    ok(ver["kytyps5-native-git"].startswith("20261219") and ver["bc250-control-center-git"].startswith("1.23.1"),
       "versions (pacman -Q)")
    ok(hw.cc_telemetry() == {"status": "invalid", "recommendation": "enable_smu_reporting_patch", "bios": "P3.00"},
       "télémétrie du control center")

    # --- audio : sortie réelle de wpctl status
    sinks = hw.parse_wpctl(WPCTL_REEL)
    ok(sinks == [{"id": 51, "name": "HD-Audio Generic Stéréo numérique (HDMI) [Philips FHDTV]", "default": True,
                  "volume": 0.71, "muted": False}], "wpctl status réel : une sortie, la TV (Video et Settings ignorés)")
    ok(hw.short_sink(sinks[0]["name"]) == "Philips FHDTV (HDMI)", "nom court de la sortie")
    ok(hw.short_sink("DualSense Wireless Controller Stéréo analogique") == "DualSense", "nom court : DualSense")

    # --- dans le menu
    m = new_menu(km)
    m.conf["anim"] = False
    m.conf["home"] = "menu"
    ok(until(lambda: "kernel" in m.bc.data and "audio" in m.bc.data), "lecture au démarrage (fil d'arrière-plan)")
    ok(not m.bc.data["warning"] and not m.bc_warned, "bon noyau : pas d'alerte au démarrage")
    apps = [x for x in m.games if x.kind == "app"]
    ok(any(x.appid == hw.CC_DESKTOP for x in apps), "BC250 Control Center proposé d'office dans les applis")
    k_side = [p[0] for p in km.PAGES].index("bc250")
    m.focus, m.side_i = "side", k_side - 1
    m.on_button("down")
    ok(m.page == "bc250", "page BC-250 dans la barre latérale")
    m.on_button("right")
    m.tick()
    ok(m.bc.active, "capteurs relus tant que la page est affichée")
    rows = m.bc_rows()
    ok([r[4] for r in rows] == ["cc", "audio.out", "audio.vol", "screen"], "lignes : control center, audio, écran")
    ok(rows[1][3] == "Philips FHDTV (HDMI)" and rows[2][3] == "71 %", "sortie et volume actuels")
    shot(m, "bc250")
    m.bc_i = 1
    m.on_bc250("right")
    ok(until(lambda: m.bc_rows()[1][3] == "DualSense"), "› : sortie suivante (DualSense)")
    ok("wpctl set-default 63" in calls(home), "wpctl set-default")
    m.bc_i = 2
    m.on_bc250("right")
    ok(until(lambda: m.bc_rows()[2][3] == "55 %"), "› : volume +5 %")
    m.on_bc250("a")
    ok(until(lambda: m.bc_rows()[2][3] == "Coupé"), "A : son coupé")
    m.on_bc250("a")
    ok(until(lambda: m.bc_rows()[2][3] == "55 %"), "A : son remis")

    # alerte de noyau : flash une fois, pastille dans la barre latérale
    m.bc.data = dict(m.bc.data, warning=hw.kernel_warning(generic, bad))
    m.tick()
    ok(m.bc_warned and "linux-cachyos-bc250" in m.message, "alerte affichée une fois au démarrage")
    m.message = ""
    m.focus = "content"
    shot(m, "bc250_warning")
    m.bc.data = dict(m.bc.data, warning="")

    # ouvrir le control center : lancé comme une appli, retour au launcher quand il se ferme
    m.bc_i = 0
    m.on_bc250("a")
    ok(until(lambda: "bc250-control-center" in calls(home)), "BC250 Control Center lancé")
    ok(until(lambda: (m.tick() or m.state) == "running"), "suivi comme une appli")
    ok(until(lambda: (m.tick() or m.state) == "menu", 10), "retour au launcher à la fermeture")
    print("Centre BC-250 : tout est bon")
finally:
    cleanup()
