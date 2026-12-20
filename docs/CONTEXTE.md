# Contexte du projet (état au 20 décembre 2026)

Résumé de plusieurs semaines de travail mené avec Claude dans claude.ai, pour reprendre dans Claude Code sans rien perdre.
Ce qui est marqué « non vérifié » n'a pas été confirmé sur la machine.

## Matériel et système

- **AMD BC-250** (carte ex-minage, APU Cyan Skillfish / gfx1013, 16 Go partagés), BIOS flashé 8 cœurs.
- **CachyOS** (Arch), GRUB, btrfs + **snapper** (instantanés avant/après pacman), UFW actif, login manager
  `plasma-login-manager`, bureau KDE Plasma disponible à côté de la session minimale.
- Utilisateur `paulb`, shell **fish** ; `ls` est un alias vers eza (utiliser `command ls` dans les scripts).
- Accès : SSH depuis le PC Windows de Paul (`paulb@192.168.1.102`), copies par `scp` depuis
  `C:\Users\Admin\Downloads\`.
- Sortie vidéo : **DP-1** vers une TV. Manette : **DualSense** en USB (sink audio `alsa_output.usb-Sony_..._DualSense...`).
- Paramètres noyau actuels :
  `ttm.pages_limit=3670016 amdgpu.sched_policy=2 amdgpu.vm_update_mode=0 amdgpu.bc250_cc_write_mode=3
  amdgpu.bc250_gfx_eop_events=2 amdgpu.cwsr_enable=0 nowatchdog`. Les anciens `gfx_queues/tlb_flush_type/
  flush_by_runlist` (AppImage) ont été retirés. `bc250-fixes` installé, service `bc250-ksoftirqd-rt` activé.
- Capteurs (relevé du 20/12/2026) : `amdgpu` hwmon **faux** (temp 0, PPT 1200 W, vddgfx 47 V ; le control center
  dit `status: invalid`, `recommendation: enable_smu_reporting_patch`). Justes : `bc250_vrm` (VIN, puissances,
  températures VRM CPU/GPU), `k10temp` (Tctl), `nct6686` (ventilateur « Pump Fan » ~1700 tr/min), `nvme`.
  Installés : `bc250-control-center-git` 1.23.1, `cyan-skillfish-governor-smu` 0.4.15 (service actif), `kyty-lodhw`,
  `polkit-kde-agent` (pas lancé dans labwc avant l'étape 10). Audio : une sortie HDMI « Philips FHDTV ».
- Dépôts pacman de MastaG : `bc250-emulators` (kytyps5-native-git) et `bc250-cachyos` (noyau, Mesa, Proton).
- **Noyau : toujours `linux-cachyos-bc250`** (`uname -r` finit par `-cachyos-bc250`). `linux-cachyos` (générique) et
  `linux-cachyos-lts` sont aussi installés. Piège vu le 20/12/2026 : après une mise à jour des noyaux (7.3.8 → 7.3.9),
  `grub-mkconfig` a mis le noyau générique en entrée par défaut ; `amdgpu.bc250_*` est alors ignoré
  (`journalctl -k -b | grep "unknown parameter"`) et GTA VI saccade fortement. Vérifier après chaque mise à jour
  de noyau. Cause : `GRUB_DEFAULT=saved` mémorisait l'entrée « bc250 7.3.8 », disparue à la mise à jour, et
  `GRUB_TOP_LEVEL` (réglage CachyOS) désignait le noyau générique. **Corrigé le 20/12/2026** :
  `GRUB_TOP_LEVEL='/boot/vmlinuz-linux-cachyos-bc250'` (ligne 66 de `/etc/default/grub`), `saved_entry` effacé
  (`grub-editenv - unset saved_entry`), `grub-mkconfig` ; instantané snapper avant.

## KytyPS5 Native

- Version installée en dernier : `20261219.r5820.g3524ab1-177` (20/12/2026 ; r5691-173 encore dans le cache pacman) (le paquet installe aussi un plugin Decky).
- `kytyps5-run <jeu>` détache le jeu. Binaire : `kyty_emulator` (`--zar-cat <archive> <membre>` sert au menu).
- Jeux : `~/Jeux/PS5/*.lz4.zar` (ou dossiers avec `eboot.bin`).
- Sauvegardes : `~/.local/share/KytyPS5-Native/data/_SaveData/<TITLEID>/…/param.bin` ; lien
  `package/_SaveData -> ../data/_SaveData` (Steam et le lanceur utilisaient deux chemins différents) ; l'AppImage
  `KytyPS5-Beta/runtime/_SaveData` est aussi liée.
- Réglages par jeu : `~/.config/KytyPS5-Native/{menu,env,vblank,patches}/<TITLEID>`, défauts du paquet dans
  `/usr/share/kytyps5-native/title-defaults/*.json`. Journaux : `~/.local/share/KytyPS5-Native/logs/<id>.log`.
- GTA VI = `PPSA38500`. Pack de patchs v4.0 `PPSA38500.xml` ; actifs : « HSgod v1.21 | Low BVH quality »,
  « HSgod v1.21 | Low volumetrics », compteur FPS (R1 + R3). Les groupes d'exclusion des patchs sont dans
  `PATCH_GROUPS` du menu.
- Star Wars Galactic Racer = `PPSA28416` (converti, 40 Gio) : ne démarre pas (blocage GPU, erreurs `s_setreg_b32`
  hwreg 0x14/0x15).
- Ghost of Yōtei = `PPSA26344` : extrait sur Windows (204 Gio), copie/conversion jamais confirmées.

## Steam

- `shortcuts.vdf` binaire, doit finir par `0x08`. Un bug passé (octet final manquant) a fait supprimer le fichier par
  Steam : restauré depuis `.bak-kyty-20261213-123557`.
- Lancement : `steam -gamepadui steam://rungameid/<id>` ; processus de jeu trouvés par
  `pgrep -f "SteamLaunch AppId=<id>"`. `steam -shutdown` seulement si `pgrep -x steam`.
- Handoff : tous les raccourcis PS5 de Steam pointent vers `kyty-handoff` (via l'ancien `kyty-steam-shortcuts`), devenu
  un lien vers `bc250-handoff` ; les nouveaux raccourcis passent par `bc250-handoff`. Si le launcher
  tourne (`$XDG_RUNTIME_DIR/bc250-launcher/pid`), il écrit la demande et ferme Steam ; le menu lance le jeu puis rouvre Big
  Picture. Sinon `exec kytyps5-run`.
- Raccourcis ajoutés : VacuumTube (plein écran forcé par rc.xml), Firefox (X11 : `MOZ_ENABLE_WAYLAND=0`, clavier
  virtuel Steam), OBS (NDI).

## Session minimale

- labwc avec la config `~/.config/bc250-launcher/labwc/` (avant l'étape 2 : `~/.config/kyty-labwc/`), autologin, accueil au choix Big Picture ou menu.
- `XDG_CURRENT_DESKTOP` doit valoir `labwc:wlroots` (le login manager écrit `labwc;wlroots`, ce qui casse le portail) :
  corrigé dans `labwc/environment` + `dbus-update-activation-environment` dans l'autostart.
- OBS 33 + DistroAV 6.2.2 + NDI SDK 6.3.2, capture via xdg-desktop-portal-wlr (+ grim, slurp). Sous Plasma, le portail
  wlr échoue (normal).
- pygame : `SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS=1` pour recevoir la manette quand un jeu est au premier plan
  (combo PS + Create pour quitter, Create pour la capture).

## Menu (v19 ; paquet `bc250_launcher/` lancé par `bc250-launcher`, ex-`kyty-menu`)

Style Steam Deck / Decky : barre latérale (Accueil, Bibliothèque, Captures, Réglages), accès rapide (Options),
page jeu (Aperçu, Captures, Émulateur, Patchs), écran « en cours de jeu ».

- Temps de jeu : `~/.local/share/bc250-launcher/stats.json` (copié depuis `~/.local/share/kyty-menu/`), écrit toutes les 30 s, session comptée si ≥ 30 s ; jeux Steam
  lancés depuis Big Picture suivis aussi.
- « Dernière quête » : chaînes lisibles du `param.bin` le plus récent (`bc250-launcher --save-info PPSA38500`). Heuristique
  **non calibrée** : Paul doit encore envoyer la sortie réelle pour GTA VI.
- Captures : `~/Images/Captures Kyty/<jeu>/`, `grim` + son, bouton Create (appui court, jeux PS5 seulement).
- Stockage : `measure_sizes` en arrière-plan, cache `~/.cache/bc250-launcher/sizes.json`.
- Mises à jour : `checkupdates` toutes les 6 h, paquets des deux dépôts MastaG signalés à part, installation par
  `sudo -n /usr/local/bin/bc250-update`, journal `~/.cache/bc250-launcher/update.log`.
- Veille écran : `wlopm --off '*'` après 5 min d'inactivité dans le menu (réglable), jamais en jeu ni sous Steam.
- Conversion : `bc250-convert` (journal `~/.cache/bc250-launcher/convert.log`), mis en pause (SIGSTOP) quand un jeu tourne.

## Problèmes connus / en attente d'un retour de Paul

1. Voix des appels dans GTA VI saturée et sortant de la TV au lieu de la manette depuis la mise à jour. Piste :
   nouveau défaut `KYTY_STEAM_GRIP_SPEAKER=1` (gain 1.5). Test proposé : `KYTY_STEAM_GRIP_SPEAKER=0` dans
   `~/.config/KytyPS5-Native/env/PPSA38500`. Résultat inconnu.
2. Plantage GPU (page fault) après ~2 h 40 de jeu : stabilisé par les paramètres ci-dessus, à surveiller.
3. Performances GTA VI : chutes à 20–25 i/s ; effet des patchs HSgod non mesuré.
4. ScreenCast dans la session labwc (OBS/NDI) : correctif appliqué, vérification finale non faite ; OBS survit-il
   au handoff ? Non vérifié.
5. v19 non encore testée sur la BC-250 : rallumage de l'écran après `wlopm` (TV comprise), Kyty qui réagirait au
   bouton Create, première vérification de mises à jour.
6. Mode photo de GTA VI : utilise les captures système PS5, non prises en charge par Kyty.

## Services embarqués envisagés (prochaines étapes)

Classés par intérêt pour Paul :

1. ✅ **Journal de stabilité** (`system/stability.py`, onglet Journal de la page jeu) : durée, fin (quittée / arrêtée
   seule), erreurs GPU et segfault du jeu dans `journalctl -k` pendant la partie, dernière erreur du journal Kyty, noyau,
   version de Kyty, patchs actifs. Pas de code de sortie : `kytyps5-run` ne le transmet pas forcément (à vérifier).
2. **Sauvegarde des sauvegardes** en un bouton (et automatique avant mise à jour) : archive datée, vers le NAS de Paul
   (CM3588, OMV7) ou en local.
3. **Menu en jeu** (appui long PS) : fenêtre labwc par-dessus le jeu (quitter, capture, OBS, volume, perfs) ; vérifier
   l'impact sur les i/s de Kyty.
4. **Overlay de performances** : i/s, charge et fréquence GPU (`amdgpu_top`), températures (`sensors`), mémoire.
5. **Progression des conversions** `bc250-convert` dans le menu.
6. **Sortie audio** TV / DualSense et volume dans l'accès rapide.
7. **Services systemd utilisateur** plutôt que des fils dans le menu (vérification de mises à jour, mesures, sauvegardes),
   avec une petite API locale (socket Unix) que le menu interroge.
8. Profils de réglages par jeu (Qualité / Performance), images personnalisées pour les jeux sans illustration.

## Refonte bc250-launcher (décidée le 20/12/2026)

Étape 1 (paquet `bc250_launcher/`) et étape 2 (renommage kyty-* → bc250-*, migration des réglages) faites.

Le projet devient un launcher manette générique pour la BC-250 (multi-sources, centre BC-250, communauté).
Plan, décisions et étapes : [PLAN-bc250-launcher.md](PLAN-bc250-launcher.md).
