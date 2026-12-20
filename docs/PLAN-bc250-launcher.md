# Plan : de « Kyty minimal » à **bc250-launcher**

Document de conception à relire par Paul **avant tout code**. État au 20 décembre 2026.
Ce qui est marqué *(à vérifier)* n'a pas été confirmé sur une BC-250 ni dans la documentation à jour du projet cité.

---

## 1. Objectif

Faire du menu actuel (`kyty-menu.py`, centré sur KytyPS5) un **launcher manette générique pour la BC-250**, partageable
avec la communauté :

- un accueil unique, plein écran, façon Steam Deck / Decky, qui réunit **toutes les bibliothèques** (PS5 via Kyty,
  Steam, Epic/GOG via Heroic, émulateurs, applis multimédia) ;
- un **centre BC-250** intégré à l'interface, qui s'appuie sur les outils de la communauté (bc250-control-center,
  télémétrie, gouverneur GPU, audio, veille) au lieu de les réécrire ;
- une base de code modulaire, testée hors matériel, traduisible, installable par d'autres.

## 2. Décisions prises (questions du 20/12/2026)

| Sujet | Décision |
| --- | --- |
| Sources | PS5 (Kyty) · Steam · émulateurs PS4/PS3, PS2/PS1/PSP, Nintendo · applis multimédia · jeux PC hors Steam · Epic Games |
| Steam | **Une source parmi d'autres** : le launcher est l'accueil, Steam une bibliothèque. Big Picture reste ouvrable |
| Epic / GOG / PC | Par **Heroic** (lecture de sa bibliothèque, lancement délégué) |
| Jaquettes | **SteamGridDB** (clé API par utilisateur) + cache ; une image locale prime |
| Nom | **bc250-launcher** partout, **migration automatique** des réglages kyty-* |
| Public | Communauté BC-250 |
| Distribution système | **CachyOS** seule cible officielle ; dépôts MastaG (`bc250-emulators`, `bc250-cachyos`) supposés présents |
| Matériel | Toutes manettes (glyphes adaptés), toute sortie / résolution, interface FR + EN (langue du système, anglais par défaut) |
| Code | Paquet Python modulaire (un module par source) |
| Fonctions spécifiques (patchs Kyty, .zar, dernière quête, OBS/NDI, NAS) | **Modules optionnels**, activés s'ils sont détectés |
| Services embarqués | Architecture prévue (place réservée), implémentation **après** la refonte |
| Diffusion | `install.sh` maintenant, **PKGBUILD plus tard** (structure prête dès le début) |
| Session | **labwc** par défaut, **gamescope en option par jeu** |
| Méthode | Ce plan d'abord, puis une PR par étape |
| Licence | **MIT** (fichier `LICENSE`, 20/12/2026) : pas de code GPL copié dans le launcher ; les outils GPL sont seulement lancés ou lus |
| Contact amont (control center) | **Plus tard**, après la v1 du centre BC-250 |
| Dossiers de jeux | **`~/Games/<Plateforme>`** (convention MastaG) ; `~/Jeux/PS5` gardé chez Paul : dossiers configurables à l'étape 3 (d'ici là, `~/Jeux/PS5` et `~/Games/PS5` sont lus tous les deux) |
| Veille machine (bc250-sleep) | **Intégrée mais désactivée** par défaut (option des Réglages, visible seulement si bc250-sleep est installé). Sur la BC-250 de Paul, la règle « pas de veille » de `CLAUDE.md` reste en vigueur tant qu'il ne l'active pas |
| Steam | **En arrière-plan** (`steam -silent` au démarrage de la session) ; `kytyps5-run` le décharge pendant un jeu PS5 |
| Données réelles BC-250 (fixtures) | **Plus tard**, à l'étape 10 |

## 3. Session : labwc + gamescope par jeu

### 3.1 labwc reste la session

Raisons (évaluation détaillée faite avec Paul) : fonctionne déjà sur la BC-250 (portail OBS, `wlopm`, Steam, X11),
permet plusieurs fenêtres (indispensable pour Steam-comme-source et pour le futur menu en jeu), passage direct à
l'écran des jeux plein écran (wlroots), et aucune dépendance au rôle de « shell » que gamescope réserve à Steam.

À ajouter côté session :
- **Sortie vidéo** : plus de `DP-1` en dur. Détection par `wlr-randr` (sortie active, mode, fréquence) ; réglage
  « Écran » dans les Réglages (résolution, fréquence, échelle de l'interface).
- **VRR** : option `adaptiveSync` de labwc *(à vérifier : nom exact de l'option dans la version de labwc de CachyOS)*.
- `kyty-minimal-session` → `bc250-launcher-session`, `.desktop` → « BC-250 Launcher ».

### 3.2 gamescope en option par jeu

Réglage **par jeu** et **par défaut de source** (ex. tous les jeux PS2 en gamescope) :

| Réglage | Valeurs | Traduction gamescope |
| --- | --- | --- |
| gamescope | Désactivé / Activé | enveloppe ou non la commande |
| Résolution de rendu | Native, 720p, 900p, 1080p | `-w/-h` (sortie : `-W/-H` = écran détecté) |
| Mise à l'échelle | Aucune, FSR, NIS, entier | `-F fsr|nis|integer` *(à vérifier selon la version)* |
| Limite d'images | Aucune, 30, 40, 60 | `-r` |
| Overlay de perfs | Oui / Non | `--mangoapp` (si `mangohud` installé) |

Commande composée par le module `launch/` : `gamescope -f -W … -H … [options] -- <commande de la source>`.

Limites connues à documenter dans l'interface :
- gamescope imbriqué ajoute une composition : un peu de perf et de latence en moins, à mesurer jeu par jeu.
- **VRAM de 512 Mo** de la BC-250 : des plantages gamescope `-ENOMEM` / « flip error » sont signalés par la
  communauté (MastaG force `GAMESCOPE_COMPOSITE_FORCE` pour Lichii ; dépôt `alexcid123/bc250-512mb-dynamic-vram-patch`).
  → gamescope désactivé par défaut, activable par jeu.
- Kyty sous gamescope : non testé. Kyty a ses propres réglages d'upscaling (HLX FSR 4, profils `title-profiles`) :
  par défaut, **pas** de gamescope pour la source PS5.
- Steam : on ne met pas Steam lui-même dans gamescope (Steam a son propre mode Gaming).

## 4. Architecture du code

### 4.1 Arborescence cible

```
bc250_launcher/
  __main__.py            point d'entrée (bc250-launcher), options CLI (--save-info, --migrate, --version…)
  app.py                 boucle pygame, état global, navigation, fondus (repris de Menu)
  config.py              lecture/écriture de la config (atomic_write + .bak), valeurs par défaut
  paths.py               chemins XDG centralisés (+ anciens chemins pour la migration)
  migrate.py             migration kyty-* → bc250-launcher (une fois, journalisée)
  i18n/                  fr.json, en.json, t("clé"), détection de LANG
  ui/
    theme.py             thèmes JSON, couleurs, polices, échelle self.s
    widgets.py           tuiles, lignes, onglets, barres, confirmations, clavier virtuel (plus tard)
    glyphs.py            glyphes de boutons par famille de manette (PlayStation, Xbox, Nintendo, générique)
    screens/             home, library, game, captures, settings, storage, qam, running, bc250 (centre BC-250)
  input/
    controller.py        SDL GameController (pygame._sdl2.controller), détection de famille, combos (PS+Create…)
  model.py               Game, Launch, Artwork (dataclasses)
  sources/
    base.py              interface Source
    kyty.py              PS5 (KytyPS5 Native)
    steam.py             Steam (bibliothèque + raccourcis non-Steam)
    heroic.py            Epic / GOG / Amazon via Heroic
    emulators/           un descripteur par émulateur + emulator.py (logique commune ROMs)
    apps.py              applis (fichiers .desktop choisis + tuiles par défaut)
  launch/
    runner.py            lancement détaché, suivi des processus, code de sortie, temps de jeu
    gamescope.py         composition de la commande gamescope
    handoff.py           relais Steam ↔ launcher (optionnel)
  artwork/
    local.py, steamgriddb.py, cache.py
  integrations/          centre BC-250 (voir §7) : control_center.py, telemetry.py, governor.py, audio.py,
                         sleep.py, kyty_gpu_driver.py — chacun : detect() / status() / actions()
  modules/               fonctions optionnelles : kyty_patches.py, zar_convert.py, save_info.py, obs_ndi.py,
                         captures.py, nas_backup.py (plus tard)
  system/
    updates.py, storage.py, display.py (wlr-randr, wlopm), power.py, stats.py
  services/              place réservée : client du futur démon (socket Unix), voir §9
scripts/                 bc250-launcher-session, bc250-handoff, bc250-update, bc250-convert(-hook),
                         bc250-steam-shortcuts, bc250-add-shortcut
labwc/, portal/, themes/, packaging/ (PKGBUILD plus tard), tests/, docs/
```

Règles conservées de `CLAUDE.md` : pygame + paquets Arch seulement, dessin sur surface hors écran, `self.s`,
tout ce qui est lent dans un fil, `ease()`, écritures atomiques avec `.bak`.

### 4.2 Interface `Source`

```python
class Source:
    id: str                    # "kyty", "steam", "heroic", "emu.pcsx2", "apps"
    name: str                  # clé i18n
    platform: str              # "PS5", "PC", "PS2"… (filtres de la bibliothèque, glyphes)
    def available(self) -> bool            # binaire / dossier présent (rapide, pas d'E/S lourde)
    def scan(self) -> list[Game]           # appelé dans un fil, résultat mis en cache
    def launch_cmd(self, game, opts) -> Launch   # commande + env + cwd ; le runner fait le reste
    def is_running(self, game, proc) -> bool     # cas particuliers (Steam : pgrep SteamLaunch AppId)
    def artwork(self, game) -> Artwork | None    # images fournies par la source
    def game_tabs(self, game) -> list[Tab]       # onglets spécifiques (Kyty : Émulateur, Patchs)
    def settings(self) -> list[Row]              # réglages de la source (dossiers de jeux, options)
```

`Game.uid = "<source>:<id>"` sert de clé unique (temps de jeu, réglages par jeu, jaquettes, gamescope).
Le temps de jeu existant (clés Kyty / Steam actuelles) est converti par la migration.

### 4.3 Lancement

`runner` : construit `[gamescope …] + env + commande`, lance détaché, suit le groupe de processus,
compte le temps de jeu (toutes les 30 s, session ≥ 30 s comme aujourd'hui), mémorise code de sortie et durée
(base du futur journal de stabilité), gère le combo « quitter » et met en pause `bc250-convert` pendant un jeu.

## 5. Sources

| Source | Détection | Bibliothèque | Lancement | Notes |
| --- | --- | --- | --- | --- |
| **PS5 (Kyty)** | `kytyps5-run` | dossiers configurables (défaut `~/Games/PS5` comme MastaG ; Paul : `~/Jeux/PS5`) : `*.lz4.zar`, dossiers `eboot.bin` | `kytyps5-run <jeu>` | onglets Émulateur, Patchs, dernière quête (modules). `kytyps5-run` décharge déjà Steam par défaut *(cf. doc MastaG)* → simplifier le handoff |
| **Steam** | `~/.local/share/Steam` | `libraryfolders.vdf` + `appmanifest_*.acf` ; raccourcis non-Steam (`shortcuts.vdf`) en option | `steam steam://rungameid/<id>` (avec `-gamepadui` si Big Picture voulu) | tuile « Ouvrir Big Picture » conservée ; Steam démarre en arrière-plan avec la session (`-silent`) ; `kytyps5-run` le décharge pendant un jeu PS5 |
| **Heroic** | `heroic` ou Flatpak `com.heroicgameslauncher.hgl` | `legendaryConfig/legendary/installed.json`, `gog_store/installed.json`, `nile_config/nile/installed.json`, `sideload_apps/library.json` ; titres et images : `store_cache/*_library.json`, `images-cache/<sha256(url)>` (vérifié dans le code d'Heroic) | `heroic --no-gui "heroic://launch?appName=<id>&runner=<runner>"` | Heroic gère comptes, téléchargements, Wine/Proton, synchro des sauvegardes ; suivi du jeu : processus dont le dossier courant ou la ligne de commande (y compris `Z:\…` sous Wine) est dans le dossier du jeu |
| **PS4** | `shadps4` | `~/Games/PS4` (dossiers `eboot.bin` + `sce_sys/param.sfo`) | `shadps4 -f true -g <eboot.bin>` (vérifié dans `src/main.cpp`) | dépôt d'origine shadPS4 |
| **PS3** | `rpcs3` | `~/Games/PS3` (dossiers `PS3_GAME`, `EBOOT.BIN`) + jeux installés dans `~/.config/rpcs3/dev_hdd0/game` | `rpcs3 --no-gui <chemin>` | |
| **PS2** | `pcsx2-qt` | `~/Games/PS2` (`.iso .chd .cso`) | `pcsx2-qt -nogui -fullscreen -- <fichier>` *(à vérifier)* | |
| **PS1** | `duckstation-qt` | `~/Games/PS1` (`.chd .cue .pbp`) | `duckstation-qt -nogui -fullscreen <fichier>` *(à vérifier)* | |
| **PSP** | `PPSSPPSDL` / `ppsspp` | `~/Games/PSP` (`.iso .cso .chd`) | `PPSSPPSDL --fullscreen <fichier>` | |
| **GameCube / Wii** | `dolphin-emu` | `~/Games/GameCube`, `~/Games/Wii` (`.rvz .iso .wbfs`) | `dolphin-emu -b -e <fichier>` | |
| **Wii U** | `cemu` | `~/Games/WiiU` | `cemu -f -g <fichier>` *(à vérifier)* | |
| **Switch / Switch 2** | `eden`, `ryujinx`, **`lichii` / `lichii-bc250`** (dépôt MastaG) | `~/Games/Switch`, `~/Games/Switch2` (convention MastaG) | Lichii : `lichii[-bc250] -f -g <jeu>` + variables de `lichii-steam-sync` (vérifié) ; Eden `-f -g`, Ryujinx `--fullscreen` *(à vérifier)* | Lichii conseille beaucoup de swap ; MastaG documente ses variables BC-250 |
| **Applis** | fichiers `.desktop` | liste choisie dans les Réglages + défauts (Firefox, VacuumTube, Kodi, OBS) | `gtk-launch` / `Exec` du `.desktop` | règles de plein écran labwc par appli (comme VacuumTube aujourd'hui) |

Émulateurs : chaque descripteur déclare binaire(s) natifs et Flatpak, dossiers, extensions, commande, nom de
plateforme et glyphe. La plupart des paquets viennent des dépôts Arch, de l'AUR ou de Flatpak *(source exacte par
émulateur à confirmer sur CachyOS)* ; le launcher **ne les installe pas** en v1, il les détecte et indique le paquet.
Les BIOS / clés / firmwares restent à la charge de l'utilisateur (même règle que le .pkg PS5 : hors périmètre).

**Steam en arrière-plan (reporté après l'étape 3)** : le launcher sait aujourd'hui que Big Picture est fermé quand le
processus `steam` disparaît. Avec un Steam lancé en `-silent` au démarrage, il faudra détecter la fermeture de la
fenêtre Big Picture autrement (fenêtre labwc, ou `steam -shutdown` remplacé par un retour au launcher), et revoir la
fermeture de Steam avant un jeu PS5. À faire avec un test sur la BC-250.

**Conflit à régler** : MastaG fournit `kytyps5-steam-sync` et `lichii-steam-sync`, qui écrivent eux aussi
`shortcuts.vdf`. Avec « Steam = une source », le launcher n'a plus besoin de réécrire les raccourcis Steam
(`kyty-steam-shortcuts`) : on le garde en outil optionnel, et on documente qu'il ne faut pas mélanger les deux.

## 6. Jaquettes et métadonnées

Ordre : image locale (`~/.local/share/bc250-launcher/artwork/<uid>/`) → image de la source (Kyty `.zar`, Steam
`librarycache`, Heroic) → **SteamGridDB** (si une clé est saisie) → tuile générée (titre + couleur de plateforme).
SteamGridDB : fil en arrière-plan, limite de débit, cache `~/.cache/bc250-launcher/artwork/`, recherche par nom
(ou par AppID Steam). Clé saisie une fois dans les Réglages (clavier virtuel ou fichier de config).

## 7. Centre BC-250 : intégration des projets de la communauté

### 7.1 Projets évalués (GitHub, décembre 2026)

| Projet | ★ / activité / licence | Ce qu'il apporte | Comment l'intégrer | Verdict |
| --- | --- | --- | --- | --- |
| **movacx/bc250-control-center** | 284 ★, très actif (v1.23.1), MIT | Centre complet : tableau de bord, gouverneur GPU (Cyan/Oberon), CPU via SMU, unités de calcul, ventilateurs, VRAM/TTM, BIOS, FSR4, CEC, AC-3, diagnostics, « boîte noire ». Appli PyQt6 (navigation manette), TUI, CLI `--json`, web HTTPS local, plugin Decky, helpers root à protocole fermé, polkit, PKGBUILD AUR | 1) **détection** (paquet `bc250-control-center-git`) ; 2) **lecture** : `bc250-control-center-cli --json telemetry` / `diagnose` ; 3) **ouvrir l'appli complète** (PyQt6) dans labwc depuis le launcher ; 4) **actions** (profils GPU/ventilos) : voir §7.3 | **Partenaire principal.** On ne réimplémente aucun réglage matériel |
| **onlinermm/BC250-Telemetry** | 66 ★, MIT | Démon qui écrit `/run/apu_telemetry.json` toutes les ~700 ms (rails VRM via I2C si mod matériel, hwmon, températures GDDR6 en option) + tableau de bord web :8090 | Lecture directe du JSON (zéro privilège) | **Source de télémétrie optionnelle**, la plus simple à brancher |
| **bc250-collective/cyan-skillfish-governor** (et fork filippor `smu`) | gouverneur GPU de référence, MIT | Fréquence GPU dynamique, config TOML `/etc/cyan-skillfish-governor-smu*/config.toml`, service systemd | Afficher l'état du service et le profil actif ; changer de profil **via le control center** (pas d'écriture directe dans `/etc`) | Statut seulement en v1 |
| **Necrosiak/bc250-toolkit-decky** | 16 ★, actif, BSD-3 (fichier LICENSE ; `package.json` indique GPL-3.0 : à clarifier avec l'auteur) | Plugin Decky : **base communautaire de correctifs par jeu** (`games_db.json` : options de lancement, Proton, réglages GPU), déblocage 8 cœurs, CU, VRAM | Réutiliser la **base de correctifs par jeu** (licence BSD-3, avec crédit) pour proposer des réglages dans la page d'un jeu Steam/Heroic ; le reste via le control center | Données à réutiliser, pas le plugin |
| **zxcvbinz/bc250-gaming-control-center** | 7 ★, GPL-3 | Limiteur d'images (couche Vulkan + shim LD_PRELOAD), overlay « bulle », profils par jeu, historique de sessions (Plasma/Bazzite) | Source d'idées pour l'overlay et le journal ; code GPL-3 non mélangeable tel quel si le launcher reste sous une autre licence | Inspiration ; gamescope `-r` + MangoHud couvrent le besoin en v1 |
| **MastaG/bc250-emulators** | dépôt pacman de référence | `kytyps5-native-git`, `lichii`, `lichii-bc250`, `helixsr`, scripts `*-steam-sync`, service `kyty-lodhw` | Source PS5 + Switch 2 ; lire la doc pour les variables BC-250 ; afficher les versions dans « Mises à jour » | **Base obligatoire** (choix CachyOS + MastaG) |
| **MastaG/bc250-dual-audio** | MastaG, CachyOS/PipeWire | Sortie AC-3 5.1 en direct à côté de la sortie native, arbitre WirePlumber | La sortie est un **sink PipeWire normal** → le futur réglage « Sortie audio » (TV / AC-3 / DualSense) via `wpctl`, sans code spécifique | Intégration naturelle (module audio) |
| **superkeka/bc250-sleep** | actif, GPL-2 | Vraie veille (S3 / hibernation) et extinction réveillable à la manette (USB bleu) | Si installé : proposer « Veille » et « Éteindre (réveil manette) » dans le menu d'alimentation | **Respecte la règle actuelle « pas de veille machine »** : désactivé par défaut, à activer explicitement par Paul après accord |
| **loddi-o/bc250-gpu-driver** | Decky, GPL-2.0-only, proposé dans KytyPS5-Native | Bascule amdgpu « PS5 » ↔ amdgpu d'origine au prochain démarrage, avec retour automatique | Statut (pilote actif) affiché dans le centre BC-250 ; **aucune bascule depuis le launcher** sans accord explicite (règle : ne pas toucher aux paramètres amdgpu) | Statut seulement |
| redbeard1083/bc250-toolkit, rpf16rj/bc250-steamos-real-toolkit, keyboardspecialist/bc250-steamos, NeOdYmS/bazzite-bc250-toolkit | scripts d'installation | Préparation système (gouverneurs, swap, CU, noyau) | Pas d'intégration : scripts interactifs à lancer une fois, recouverts par le control center | Lien dans la doc |
| duggasco/bc250-40cu-unlock, WinnieLV/bc250-cu-live-manager, rw-r-r-0644/bc250-core-unlock, fanoush/bc250_memcfg | outils bas niveau | 40 CU, cœurs, VRAM CMOS | Uniquement à travers le control center, qui les intègre déjà avec vérifications | Jamais appelés directement |
| elektricM/amd-bc250-docs, katzzero/bc250-unofficial-community-guide | documentation | Référence communautaire | Liens dans « À propos » / doc | — |

### 7.2 Ce que montre l'onglet « BC-250 » du launcher

Nouvelle entrée de la barre latérale **BC-250** (et un résumé dans l'accès rapide). Chaque carte n'apparaît que
si l'outil correspondant est détecté ; sinon une ligne « Non installé — paquet X » avec lien vers la doc.

| Carte | Contenu | Données | Action v1 |
| --- | --- | --- | --- |
| **État** | températures CPU/GPU/VRAM, fréquences, puissance, ventilateur, charge | `/run/apu_telemetry.json` ou CLI control center, sinon hwmon/sysfs | — |
| **Performances** | gouverneur GPU actif et profil, cœurs CPU actifs, CU actifs, pilote GPU (stock / PS5) | CLI control center, `systemctl is-active`, sysfs | « Ouvrir BC250 Control Center » |
| **Ventilateurs** | mode, PWM, courbe active | control center | idem |
| **Audio** | sortie active (TV / AC-3 / DualSense), volume | `wpctl` | changer de sortie, volume (sans privilège) |
| **Alimentation** | écran (wlopm), veille bc250-sleep si installé et activé | — | éteindre l'écran, redémarrer, éteindre |
| **Stabilité** | derniers blocages GPU (resets, page faults) depuis le démarrage, dernier code de sortie par jeu | `journalctl -k` (lecture), runner | — (base du futur journal de stabilité) |
| **Outils** | versions (Kyty, noyau MastaG, Mesa, control center), liens docs | pacman | « Ouvrir BC250 Control Center », « Mises à jour » |

### 7.3 Actions matérielles : la contrainte polkit

Les helpers root du control center sont protégés par polkit en `auth_admin_keep` (mot de passe). Le plugin Decky
n'a pas ce problème car Decky tourne en root. Dans notre session labwc **il n'y a pas d'agent polkit** et taper
un mot de passe à la manette est pénible. Options, par ordre de préférence :

1. **v1 : lecture seule + ouvrir l'appli control center** (qui gère elle-même ses demandes d'autorisation et la
   navigation manette). Zéro privilège côté launcher. Il faudra un agent polkit dans la session labwc
   (ex. `polkit-kde-agent` déjà présent avec Plasma, lancé dans l'autostart) *(à vérifier)*.
2. **v2 : proposer en amont à movacx** un petit protocole « launcher » (comme celui de Quick Access) : quelques
   actions sûres et bornées (profil GPU prédéfini, profil ventilateurs, retour automatique) autorisées
   `allow_active=yes` pour l'utilisateur de la session active. Le launcher appellerait alors `pkexec` sans mot
   de passe sur ce seul helper. Contribution par PR chez eux plutôt qu'un contournement chez nous.
3. Alternative : utiliser l'API web locale du control center (`/api/live`, `/api/action` sur 127.0.0.1) avec
   appairage. Plus de surface (HTTPS, clé), à garder en réserve.

**Règles de sécurité conservées** : le launcher n'écrit jamais lui-même dans le SMU, les CU, les ventilateurs,
la VRAM CMOS, GRUB/Limine ou les paramètres amdgpu ; tout passe par l'outil d'origine, avec instantané snapper
avant toute modification système, et rien de tout ça n'est fait sans accord explicite de l'utilisateur.

## 8. Manettes, écrans, langues

- **Manettes** : passage à l'API *GameController* de SDL (`pygame._sdl2.controller`) pour une disposition
  uniforme ; famille détectée par nom/GUID → glyphes PlayStation (Croix/Rond…), Xbox (A/B/X/Y), Nintendo
  (inversion A/B en option), générique. Combos configurables (quitter : PS/Guide + Create/Back maintenus 2 s ;
  capture : Create/Share/Capture) *(reportés : les combos restent fixes à l'étape 4 ; l'inversion A/B Nintendo
  n'est pas nécessaire tant que SDL 2 suit les lettres imprimées, à vérifier avec une vraie manette)*. Les touches clavier restent.
- **Écrans** : échelle `self.s` calculée sur la résolution réelle ; tests de rendu en 720p, 1080p et 4K ;
  marges « TV » (overscan) réglables.
- **Langues** *(fait à l'étape 4, avec le texte français comme clé : pas de `fr.json`)* : `i18n/fr.json` et `en.json`, `t("clé", **valeurs)`, langue = `LANG`/`LC_MESSAGES` (fr → français,
  sinon anglais), réglage manuel possible. Un test vérifie que chaque clé existe dans les deux langues et que les
  textes tiennent dans leur zone (rendu PNG dans les deux langues). Le LISEZMOI aura une version anglaise
  (`README.md` devient la doc anglaise, `LISEZMOI.md` la française).

## 9. Services embarqués (architecture seulement)

Place réservée, rien d'implémenté dans cette refonte :
- `services/` contient le client d'un futur démon utilisateur `bc250-launcherd` (unité systemd `--user`,
  socket Unix `$XDG_RUNTIME_DIR/bc250-launcher/sock`, messages JSON ligne par ligne).
- Ce démon reprendra ce qui tourne aujourd'hui en fils dans le menu (vérification des mises à jour, mesures de
  stockage, conversions) puis les services prévus : journal de stabilité, sauvegarde des sauvegardes (local/NAS),
  overlay de perfs, menu en jeu (deuxième processus en fenêtre labwc « toujours au-dessus »).
- En attendant, le launcher garde ses fils, mais derrière une interface (`system/updates.py` etc.) qui pourra
  basculer vers le démon sans toucher à l'interface.

## 10. Renommage et migration

| Avant | Après |
| --- | --- |
| `/usr/local/bin/kyty-menu` | `/usr/local/bin/bc250-launcher` (puis `/usr/bin` avec le PKGBUILD) |
| `kyty-minimal-session`, `kyty-minimal.desktop` | `bc250-launcher-session`, `bc250-launcher.desktop` |
| `~/.config/kyty-labwc/` | `~/.config/bc250-launcher/labwc/` |
| `~/.config/kyty-menu/` (conf, thèmes) | `~/.config/bc250-launcher/` |
| `~/.local/share/kyty-menu/stats.json` | `~/.local/share/bc250-launcher/stats.json` (clés converties en `uid` à l'étape 3 : `PPSA…` → `kyty:PPSA…`, copie `.bak-bc250-launcher` avant) |
| `~/.cache/kyty-menu/` | `~/.cache/bc250-launcher/` |
| `$XDG_RUNTIME_DIR/kyty-menu/pid` | `$XDG_RUNTIME_DIR/bc250-launcher/pid` |
| `kyty-handoff`, `kyty-update`, `kyty-convert*`, `kyty-steam-shortcuts`, `kyty-add-shortcut` | `bc250-*` (dans `scripts/`) ; les anciens noms restent des liens (`kyty-update` est retiré). `kyty-handoff` reste tant que des raccourcis Steam le désignent : les réécrire changerait leur identifiant Steam |
| `/etc/sudoers.d/kyty-update` | `/etc/sudoers.d/bc250-update` (même règle : une commande exacte sans argument) |
| `~/.config/kyty-menu/themes/`, `config.json` | `~/.config/bc250-launcher/` |
| `~/.cache/kyty-convert.log`, `~/.cache/kyty-menu.log` | `~/.cache/bc250-launcher/convert.log`, `launcher.log` |
| `.bak-kytymenu` (copie de l'original avant 1re écriture) | `.bak-bc250-launcher` (pas de seconde copie si `.bak-kytymenu` existe) |

**Inchangés** (appartiennent à Kyty) : `~/.config/KytyPS5-Native/…`, `~/.local/share/KytyPS5-Native/…`,
sauvegardes, `~/Images/Captures Kyty/` (dossier de captures déplaçable en option, jamais supprimé).

Migration : au premier lancement (ou `bc250-launcher --migrate`), copie (pas de déplacement) des anciens fichiers,
journal dans `~/.cache/bc250-launcher/migration.log`, marqueur pour ne pas recommencer. `install.sh` détecte
l'ancienne installation, la remplace et laisse un `uninstall.sh` qui sait retirer les deux.

## 11. Tests hors matériel

Étendre `tests/` (faux HOME, faux binaires, SDL « dummy ») :
- fixtures Steam (`libraryfolders.vdf`, `appmanifest`), Heroic (JSON Legendary/GOG, natif et Flatpak), dossiers de
  ROMs par plateforme, faux `gamescope`, `heroic`, émulateurs (enregistrent la commande reçue) ;
- fixtures BC-250 : `/run/apu_telemetry.json`, sortie `bc250-control-center-cli --json telemetry` (à capturer sur la
  BC-250 de Paul), `wpctl status`, `wlr-randr`, extrait `journalctl -k` avec un reset GPU ;
- migration : ancien HOME kyty-* → vérification des nouveaux fichiers et des `.bak` ;
- rendu PNG de chaque écran en **fr et en**, en **720p / 1080p / 4K**, avec glyphes PlayStation et Xbox ;
- test i18n (clés manquantes), test « la boucle ne bloque pas » (sources lentes simulées).

## 12. Étapes et pull requests

Chaque étape = une PR testée hors matériel, avec la liste de ce que Paul doit vérifier sur la BC-250.

| # | Étape | Changement visible | À vérifier sur la BC-250 |
| --- | --- | --- | --- |
| 0 | **Ce plan** | — | relecture |
| 1 ✅ | Découpage de `kyty-menu.py` en paquet `bc250_launcher/` **sans changement de comportement** (PNG identiques) | aucun | le menu se lance et tout marche comme avant |
| 2 ✅ | Renommage + migration + `install.sh`/`uninstall.sh` + session `bc250-launcher` | nom, session | migration de ses réglages, stats, thèmes ; raccourcis Steam toujours OK |
| 3 ✅ | Interface `Source`, Kyty et Steam portés ; Steam devient une bibliothèque, handoff optionnel (réglage) ; raccourcis non-Steam (réglage) ; temps de jeu par `uid` ; dossiers PS5 configurables (`config.json`, sélecteur à la manette plus tard) ; Steam en arrière-plan reporté (voir §5) | bibliothèque Steam complète | lancement jeux PS5 / Steam, temps de jeu, retour au launcher |
| 4 ✅ | i18n FR/EN (clé = texte français, `en.json`), glyphes par famille de manette (API GameController déjà en place), échelle sur la définition réelle + marge TV, rendus 720p/1080p/4K et anglais | anglais, glyphes | DualSense + une autre manette si dispo ; TV 1080p/4K |
| 5 ✅ | Option gamescope par jeu (onglet de la page jeu, défaut par source, `Source.gamescope_ok` : Kyty oui, Steam non) ; `--framerate-limit` et `-F` à vérifier avec la version de gamescope de CachyOS | réglage dans la page jeu | un jeu avec / sans gamescope, perfs et VRAM |
| 6 ✅ | Source Heroic (Epic, GOG, Amazon, ajouts manuels ; natif ou Flatpak), filtre « Epic / GOG », pastilles par boutique, uid `heroic:<appName>` | jeux Epic/GOG | lancement via Heroic (`--no-gui`), suivi des processus Wine/Proton, arrêt PS + Select, chemins Flatpak |
| 7 ✅ | Sources émulateurs : une source par plateforme (`sources/emulators/` : `catalog.py` décrit émulateurs et plateformes, `emulator.py` la logique commune, `sfo.py` les PARAM.SFO), PS4/PS3/PS2/PS1/PSP, GameCube/Wii/Wii U, Switch (Eden, Ryujinx), Switch 2 (Lichii BC-250, Lichii) ; natif ou Flatpak ; choix de l'émulateur dans les Réglages ; filtres de la bibliothèque dynamiques ; gamescope proposé | nouvelles plateformes | un jeu par émulateur installé ; lignes de commande marquées « à vérifier » (Eden, Ryujinx, Flatpak : accès à `~/Games`) ; l'émulateur quitte-t-il à la fin du jeu |
| 8 ✅ | Source applis (`sources/apps.py`) : catalogue des `.desktop` (XDG, Flatpak), choix dans Réglages > Applis (défauts : Firefox, VacuumTube, Kodi, OBS, BC-250 Control Center), lancement par `Exec`, suivi par session de processus, icônes du thème hicolor ; règles labwc (Firefox, OBS agrandis) | tuiles applis | plein écran, retour au launcher (PS + Select) ; identifiants de fenêtre de Firefox/OBS pour labwc ; applis Flatpak |
| 9 ✅ | Jaquettes (`modules/artwork.py`) : image locale > choix manuel > source > SteamGridDB > tuile générée (couleur de plateforme) ; clé dans `~/.config/steamgriddb_api_key` (comme MastaG) ou `SGDB_API_KEY` ; onglet Images de la page jeu ; cache `~/.cache/bc250-launcher/artwork/` | images | clé réelle, recherche et téléchargements, temps de réponse ; saisie de la clé au clavier virtuel : plus tard |
| 9 bis ✅ | Personnalisation façon CSS Loader (`ui/look.py`) : retouches empilables (coins, jaquettes en boîte, taille, titres, texte agrandi, fond, barre latérale, style de sélection, accent), les siennes en JSON dans `~/.config/bc250-launcher/snippets/`, `look` dans un thème ; écran Réglages > Personnalisation avec aperçu | mise en page | lisibilité sur la TV (texte agrandi), fluidité de « Agrandie » et du fond « Image du jeu » |
| 10 ✅ | **Centre BC-250** v1 (`system/bc250.py`, page BC-250) : capteurs utiles (`bc250_vrm`, `k10temp`, `nct6686` ; `amdgpu` ignoré, faux sur la carte), noyau et alerte « noyau BC-250 non démarré / paramètres ignorés », services, versions, télémétrie du control center, erreurs GPU du journal, sortie audio et volume (`wpctl`), ouvrir BC250 Control Center ; agent polkit dans l'autostart | onglet BC-250 | valeurs cohérentes avec le control center ; agent polkit ; type des services (oneshot) ; sortie DualSense |
| 11 | Actions BC-250 v2 (selon réponse de movacx) | profils en un appui | — |
| 12 ✅ | `packaging/PKGBUILD` (`bc250-launcher-git` : `/usr/bin`, `/usr/lib/bc250-launcher`, config par défaut dans `/usr/share/bc250-launcher` copiée à la première connexion par la session ; règle sudo laissée à l'utilisateur, modèle fourni ; pas de liens `kyty-*`), scripts indépendants de `/usr/local`, `install.sh` refuse de tourner si le paquet est là, `uninstall.sh --keep-config` ; `README.md` en anglais, `LISEZMOI.md` en français ; `tests/test_package.sh` | paquet | `makepkg -si` réel (dépendances, `namcap`), première connexion avec le paquet, règle sudo et mises à jour depuis la manette |

Ensuite : services embarqués (§9) dans l'ordre de `docs/CONTEXTE.md`.

## 13. Questions encore ouvertes

1. ~~Licence~~ : **MIT**, décidé le 20/12/2026. Reste à faire clarifier par Necrosiak la licence de bc250-toolkit-decky
   (BSD-3 dans `LICENSE`, GPL-3.0 dans `package.json`) avant de réutiliser sa base de correctifs par jeu.
2. ~~Contact amont~~ : plus tard (après l'étape 10).
3. ~~Dossiers de jeux~~ : `~/Games/<Plateforme>`.
4. ~~Veille machine~~ : intégrée, désactivée par défaut.
5. ~~Steam au démarrage~~ : en arrière-plan.
6. Fixtures réelles de la BC-250 : à l'étape 10 (`bc250-control-center-cli --json telemetry`, `wpctl status`,
   `wlr-randr`, `pacman -Qs bc250`).
