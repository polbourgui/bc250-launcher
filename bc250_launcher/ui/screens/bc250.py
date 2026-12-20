"""Page BC-250 (Centre BC-250, plan §7.2) : actions à gauche (control center, audio, écran), cartes d'état à droite."""
import pygame

from ...system import bc250 as hw
from ...sources import BY_ID
from ...ui.constants import A, LEFT, RIGHT, UP, DOWN
from ...ui.fmt import fmt_size
from ...i18n import t

VOL_STEP = 5            # % par appui sur ‹ ›


class Bc250Mixin:
    # ------------------------------------------------------------ données
    def bc_data(self):
        return self.bc.data

    def cc_game(self):
        """Tuile « BC250 Control Center » (source applis), ou None s'il n'est pas installé."""
        src = BY_ID["apps"]
        if not src.all:
            src.scan(self.conf)
        return src.make_game(hw.CC_DESKTOP) if hw.CC_DESKTOP in src.all else None

    def bc_rows(self):
        d = self.bc_data()
        sinks = d.get("audio") or []
        cur = next((x for x in sinks if x["default"]), sinks[0] if sinks else None)
        installed = hw.CC_DESKTOP in BY_ID["apps"].all
        rows = [("action", t("BC250 Control Center"), t("Gouverneur GPU, ventilateurs, CU, VRAM, diagnostics"),
                 "" if installed else t("Non installé"), "cc")]
        if cur:
            rows.append(("value", t("Sortie audio"), t("{} sortie(s)", len(sinks)),
                         hw.short_sink(cur["name"]), "audio.out"))
            vol = t("Coupé") if cur["muted"] else (f"{round(cur['volume'] * 100)} %" if cur["volume"] is not None
                                                   else "?")
            rows.append(("value", t("Volume"), t("‹ › : volume · valider : couper ou remettre le son"), vol, "audio.vol"))
        else:
            rows.append(("action", t("Sortie audio"), t("Aucune sortie PipeWire trouvée (wpctl)"), "", "none"))
        rows.append(("action", t("Éteindre l'écran"), t("Une touche de la manette le rallume"), "", "screen"))
        return rows

    # ------------------------------------------------------------ boutons
    def on_bc250(self, b):
        rows = self.bc_rows()
        self.bc_i = min(self.bc_i, len(rows) - 1)
        kind, action = rows[self.bc_i][0], rows[self.bc_i][4]
        if b == LEFT and kind != "value":
            return self.to_side()
        if b == UP:
            self.bc_i = max(0, self.bc_i - 1)
        elif b == DOWN:
            self.bc_i = min(len(rows) - 1, self.bc_i + 1)
        elif b in (LEFT, RIGHT) and kind == "value":
            self.bc_action(action, -1 if b == LEFT else 1)
        elif b == A:
            self.bc_action(action, 0)

    def bc_action(self, action, step):
        if action == "cc":
            g = self.cc_game()
            if g is None:
                return self.flash(t("BC250 Control Center n'est pas installé (paquet AUR {}).", hw.CC_PACKAGE), 8)
            return self.launch(g)
        if action == "screen":
            self.input_block = 0.6
            return self.blank()
        sinks = self.bc_data().get("audio") or []
        if action == "audio.out" and sinks and step:
            i = next((k for k, x in enumerate(sinks) if x["default"]), 0)
            self.bc.do(hw.audio_set_default, sinks[(i + step) % len(sinks)]["id"])
        elif action == "audio.vol":
            if step:
                self.bc.do(hw.audio_volume, VOL_STEP * step)
            else:
                self.bc.do(hw.audio_mute)

    # ------------------------------------------------------------ dessin
    def draw_bc250(self):
        s = self.s
        area = self.content_rect()
        tr = self.text(self.f_h1, "BC-250", self.c["text"], topleft=(area.left, int(48 * s)))
        d = self.bc_data()
        warn = d.get("warning")
        if warn:                       # noyau BC-250 absent ou paramètres amdgpu ignorés
            x = tr.right + int(30 * s)
            self.text(self.f_small, self.fit(self.f_small, t(warn), area.right - x), self.c["warn"],
                      midleft=(x, tr.centery))
        rows = self.bc_rows()
        self.bc_i = min(self.bc_i, len(rows) - 1)
        lst = pygame.Rect(area.left, area.top, int(area.width * 0.42), area.height)
        self.draw_rows(rows, lst, self.bc_i, self.focus == "content" and not self.any_overlay(), key="bc")
        right = pygame.Rect(lst.right + int(30 * s), area.top, area.right - lst.right - int(30 * s), area.height)
        gap = int(20 * s)
        cw, ch = (right.w - gap) // 2, (right.h - gap) // 2
        cards = [self.bc_card_state(d), self.bc_card_power(d), self.bc_card_system(d), self.bc_card_stability(d)]
        for k, (title, lines) in enumerate(cards):
            r = pygame.Rect(right.left + (k % 2) * (cw + gap), right.top + (k // 2) * (ch + gap), cw, ch)
            self.draw_card(r, title, lines)

    def draw_card(self, r, title, lines):
        s = self.s
        self.rr(self.c["panel"], r, 14, alpha=220)
        pad = int(22 * s)
        self.section(title, r.left + pad, r.top + int(18 * s))
        y = r.top + int(52 * s)
        lh = max(int(34 * s), self.f_small.get_height() + int(6 * s))
        for label, value, col in lines:
            if y + lh > r.bottom - int(8 * s):
                break
            color = self.c.get(col, self.c["text"]) if col else self.c["text"]
            if label:
                vw = self.f_small.size(value)[0] if value else 0
                self.text(self.f_small, self.fit(self.f_small, label, r.w - 2 * pad - vw - int(12 * s)),
                          self.c["dim"], topleft=(r.left + pad, y))
                if value:
                    self.text(self.f_small, value, color, topright=(r.right - pad, y))
            else:
                self.text(self.f_small, self.fit(self.f_small, value, r.w - 2 * pad), color, topleft=(r.left + pad, y))
            y += lh

    # -- contenu des cartes : (titre, [(libellé, valeur, couleur du thème ou None)])
    @staticmethod
    def _deg(v):
        return f"{v:.0f} °C" if v is not None else "—"

    def bc_card_state(self, d):
        sn = d.get("sensors") or {}
        if not sn:
            return t("État"), [("", t("Lecture des capteurs…"), "dim")]
        hot = lambda v, lim: "warn" if v is not None and v >= lim else None  # noqa: E731
        lines = [(t("CPU"), self._deg(sn.get("cpu_temp")), hot(sn.get("cpu_temp"), 90)),
                 (t("VRM GPU"), self._deg(sn.get("gpu_vrm_temp")), hot(sn.get("gpu_vrm_temp"), 100)),
                 (t("VRM CPU"), self._deg(sn.get("cpu_vrm_temp")), hot(sn.get("cpu_vrm_temp"), 100))]
        if sn.get("gpu_temp") is not None:
            lines.insert(1, (t("GPU"), self._deg(sn["gpu_temp"]), hot(sn["gpu_temp"], 95)))
        lines.append((t("SSD"), self._deg(sn.get("nvme_temp")), hot(sn.get("nvme_temp"), 70)))
        fans = sn.get("fans") or []
        for lab, rpm in fans:
            lines.append((t("Ventilateur") if len(fans) == 1 else lab, t("{} tr/min", round(rpm)), None))
        if not sn.get("fans"):
            lines.append((t("Ventilateur"), "—", "dim"))
        return t("Températures"), lines

    def bc_card_power(self, d):
        sn, g = d.get("sensors") or {}, d.get("gpu") or {}
        w = lambda v: f"{v:.1f} W" if v is not None else "—"  # noqa: E731
        lines = [(t("GPU"), w(sn.get("gpu_power")), None), (t("CPU"), w(sn.get("cpu_power")), None)]
        if sn.get("vin") is not None:
            lines.append((t("Entrée 12 V"), f"{sn['vin']:.2f} V", "warn" if not 11.4 <= sn["vin"] <= 12.6 else None))
        if g.get("busy") is not None:
            lines.append((t("Charge GPU"), f"{g['busy']:.0f} %", None))
        if g.get("vram_total"):
            lines.append((t("VRAM"), f"{fmt_size(g.get('vram_used') or 0)} / {fmt_size(g['vram_total'])}", None))
        if sn.get("gpu_power") is None and sn.get("cpu_power") is None:
            lines.append(("", t("Puissances : pilote bc250_vrm absent"), "dim"))
        return t("Consommation"), lines

    def bc_card_system(self, d):
        k = d.get("kernel")
        if not k:
            return t("Système"), [("", t("Lecture…"), "dim")]
        lines = [(t("Noyau"), k["release"].replace("-cachyos", ""), None if k["bc250"] else "warn")]
        svc = d.get("services") or {}
        for unit, label in hw.SERVICES:
            st = svc.get(unit, "absent")
            if st == "absent" or (unit == "bc250-smu-oc" and st not in ("active", "failed")):
                continue
            name = {"active": t("actif"), "applied": t("appliqué"), "inactive": t("arrêté"), "failed": t("en échec")}
            lines.append((t(label), name.get(st, st), None if st in ("active", "applied") else "warn"))
        tel = d.get("telemetry") or {}
        if tel.get("status"):
            ok = tel["status"] in ("ok", "valid")
            lines.append((t("Télémétrie GPU"), t("valide") if ok else t("non fiable"), None if ok else "dim"))
        ver = d.get("versions") or {}
        for pkg, label in hw.PACKAGES:
            if pkg in ver and pkg != "linux-cachyos-bc250":
                lines.append((t(label), ver[pkg].split(".r")[0].split("-")[0], None))
        return t("Système"), lines

    def bc_card_stability(self, d):
        iss = d.get("issues")
        if not iss:
            return t("Stabilité"), [("", t("Lecture du journal du noyau…"), "dim")]
        e = iss["errors"]
        lines = [("", t("Depuis le démarrage :"), "dim"),
                 (t("Défauts de page GPU"), str(e["faults"]), "warn" if e["faults"] else None),
                 (t("Délais dépassés"), str(e["timeouts"]), "warn" if e["timeouts"] else None),
                 (t("Réinitialisations GPU"), str(e["resets"]), "warn" if e["resets"] else None)]
        if iss["ignored"]:
            lines.append((t("Paramètres ignorés"), str(len(iss["ignored"])), "warn"))
        if not any(e.values()) and not iss["ignored"]:
            lines.append(("", t("Aucune erreur GPU"), "accent"))
        elif iss["last_error"]:
            lines.append(("", iss["last_error"], "dim"))
        return t("Stabilité"), lines
