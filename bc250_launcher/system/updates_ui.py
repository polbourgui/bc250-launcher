"""Mises à jour : état affiché, vérification et installation en arrière-plan."""
import os
import subprocess
import threading
import time

from ..paths import CACHE
from ..sources.kyty import emu_running, kyty_version
from ..ui.fmt import fmt_ago, short_ver
from ..system.updates import UPDATE_CMD, UPDATE_EVERY_S, UPDATE_LOG, check_updates, last_log_line


class UpdatesMixin:
    # ------------------------------------------------------------ mises à jour
    def upd_value(self):
        u = self.upd
        if u["status"] == "available":
            return f"{len(u['mastag'])} Kyty / MastaG" if u["mastag"] else f"{u['others']} système"
        return {"idle": "Vérifier", "checking": "Vérification…", "ok": "À jour", "error": "Erreur",
                "installing": "En cours…", "failed": "Échec",
                "done": "Redémarrer" if u.get("reboot") else "Installées"}[u["status"]]

    def upd_sub(self):
        u, st = self.upd, self.upd["status"]
        if st == "available":
            if u["mastag"]:
                n, a, b = u["mastag"][0]
                more = f" (+{len(u['mastag']) - 1})" if len(u["mastag"]) > 1 else ""
                return f"{n} {short_ver(a)} → {short_ver(b)}{more} · {u['others']} autre(s)"
            return f"{u['others']} paquet(s) du système, rien pour Kyty ni MastaG"
        if st == "ok":
            return f"KytyPS5 et paquets de MastaG à jour · vérifié {fmt_ago(u['checked'])}"
        if st == "installing":
            return u.get("line") or "pacman -Syu…"
        if st in ("failed", "error"):
            return u.get("error", "")
        if st == "done":
            return "Nouveau noyau : redémarrage nécessaire" if u.get("reboot") else "Tout est installé"
        return "KytyPS5 Native, noyau et Mesa de MastaG (A pour vérifier)"

    def update_action(self, confirmed=False):
        st = self.upd["status"]
        if st in ("installing", "checking"):
            return self.flash("Opération en cours…", 3)
        if st == "available":
            if emu_running():
                return self.flash("Quitte le jeu avant de mettre à jour.")
            if not confirmed:
                return self.ask("update")
            return self.start_install()
        if st == "done" and self.upd.get("reboot"):
            return self.do_system("reboot")
        self.start_check()

    def start_check(self, quiet=False):
        if self.upd["status"] in ("checking", "installing"):
            return
        self.upd = {"status": "checking"}
        self.upd_next = time.time() + UPDATE_EVERY_S

        def work():
            r = check_updates()
            r["checked"] = time.time()
            if "error" in r:
                r["status"] = "error"
            else:
                r["status"] = "available" if (r["mastag"] or r["others"]) else "ok"
            self.upd = r
            new = {f"{n} {v}" for n, _, v in r.get("mastag", [])} - self.upd_seen
            if new:
                self.upd_seen |= new
                names = sorted({x.split()[0] for x in new})
                self.flash(f"Mise à jour disponible : {', '.join(names[:2])}"
                           + (" …" if len(names) > 2 else "") + "  (Réglages)", 7)
            elif not quiet:
                self.flash({"ok": "KytyPS5 et MastaG : tout est à jour.",
                            "error": "Vérification impossible : " + r.get("error", "")}.get(
                    r["status"], f"{r.get('others', 0)} mise(s) à jour du système disponible(s)."), 5)
        threading.Thread(target=work, daemon=True).start()

    def start_install(self):
        os.makedirs(CACHE, exist_ok=True)
        try:
            log = open(UPDATE_LOG, "a")
            log.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M')} =====\n")
            log.flush()
            self.upd_proc = subprocess.Popen(["sudo", "-n", UPDATE_CMD], stdin=subprocess.DEVNULL,
                                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError as e:
            return self.flash(f"Mise à jour impossible : {e}")
        self.upd = dict(self.upd, status="installing", line="")

    def poll_update(self):
        if not self.upd_proc:
            return
        if self.upd_proc.poll() is None:
            self.upd["line"] = last_log_line(UPDATE_LOG)
            return
        rc, self.upd_proc = self.upd_proc.returncode, None
        if rc == 0:
            self.upd = dict(self.upd, status="done")
            self.kyty_ver = kyty_version()
            self.flash("Mises à jour installées." + (" Redémarre pour le nouveau noyau."
                                                     if self.upd.get("reboot") else ""), 8)
        else:
            line = last_log_line(UPDATE_LOG)
            if "password" in line or line.startswith("sudo"):
                line = "sudo refuse la commande : relance bash install.sh"
            self.upd = dict(self.upd, status="failed", error=line)
            self.flash("Échec de la mise à jour (journal : ~/.cache/bc250-launcher/update.log)", 8)
