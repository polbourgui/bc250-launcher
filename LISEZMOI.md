# BC-250 Launcher : session manette pour la BC-250

(Anciennement « Kyty minimal ». English version: [README.md](README.md). Feuille de route : `docs/PLAN-bc250-launcher.md`.)

Une session sans bureau : labwc (compositeur Wayland léger) + `bc250-launcher`, un menu plein écran qui réunit les jeux PS5 (KytyPS5 Native, lancés avec `kytyps5-run`), la bibliothèque Steam, les jeux Epic / GOG installés avec Heroic, les jeux des émulateurs (PS4, PS3, PS2, PS1, PSP, GameCube, Wii, Wii U, Switch, Switch 2) et des applis (Firefox, Kodi, OBS…). Aucun réglage système n'est modifié : pas de GRUB, de PAM ni de service.

## Installation (sur la BC-250)

Deux façons, au choix (pas les deux à la fois : `install.sh` refuse de tourner si le paquet est installé).

### Avec install.sh (depuis le dépôt cloné)

```
git clone https://github.com/polbourgui/bc250-launcher ~/bc250-launcher
cd ~/bc250-launcher; and bash install.sh
```

Mise à jour : `cd ~/bc250-launcher; and git pull; and bash install.sh`.

Installe `labwc`, `xorg-xwayland` et `python-pygame`, puis :
- `/usr/local/bin/bc250-launcher` (lanceur), le code dans `/usr/local/lib/bc250-launcher/`, `/usr/local/bin/bc250-launcher-session`
  et les outils `bc250-handoff`, `bc250-steam-shortcuts`, `bc250-add-shortcut`, `bc250-convert`, `bc250-convert-hook`, `bc250-update`
- `/usr/share/wayland-sessions/bc250-launcher.desktop`
- `~/.config/bc250-launcher/` : `config.json`, `themes/`, `snippets/` (retouches), `labwc/` (configuration labwc séparée de tout autre usage)

Déconnecte-toi et choisis **BC-250 Launcher (manette)** sur l'écran de connexion.

### Avec le paquet pacman (`packaging/PKGBUILD`)

```
cd ~/bc250-launcher/packaging; and makepkg -si
```

(`makepkg` récupère le dépôt sur GitHub ; pour construire le clone local, avec ses commits seulement :
`env BC250_REPO=git+file://(realpath ..) makepkg -si`.) Le paquet `bc250-launcher-git` installe tout dans `/usr` :

- `/usr/bin/bc250-*`, le code dans `/usr/lib/bc250-launcher/`, la session dans `/usr/share/wayland-sessions/` ;
- la configuration par défaut dans `/usr/share/bc250-launcher/` (labwc, portail, thèmes, retouches), copiée dans
  `~/.config/bc250-launcher/` à la première connexion par `bc250-launcher-session`, jamais par-dessus tes fichiers ;
- **pas** de règle sudo : pour les mises à jour depuis la manette, ajoute-la toi-même (commande affichée à
  l'installation, modèle dans `/usr/share/bc250-launcher/sudoers.example`) ;
- **pas** les anciens noms `kyty-*` (reste sur `install.sh` si tes raccourcis Steam ou Transmission les utilisent).

Passer d'`install.sh` au paquet : Steam fermé, `bash uninstall.sh --keep-config` (remet les raccourcis PS5 sur
`kytyps5-run`, garde tes réglages), puis
`makepkg -si`, puis `bc250-steam-shortcuts`. Les raccourcis changent alors de chemin (`/usr/bin/bc250-handoff`), donc
d'identifiant pour Steam : leurs images personnalisées et le temps de jeu compté par Steam repartent de zéro (celui du
launcher est gardé). Retirer le paquet : `sudo pacman -R bc250-launcher-git`.

### Mise à jour depuis « Kyty minimal »

`bash install.sh` s'en charge :
- réglages, thèmes, temps de jeu et cache de `kyty-menu` sont **copiés** au nouvel emplacement (les anciens restent
  intacts ; journal : `~/.cache/bc250-launcher/migration.log`). À refaire à la main : `bc250-launcher --migrate` ;
- les anciens noms (`kyty-menu`, `kyty-handoff`, `kyty-convert-hook`, `kyty-steam-shortcuts`…) deviennent des liens vers
  les nouveaux : les raccourcis Steam et Transmission continuent de marcher sans rien changer ;
- si la connexion automatique désigne encore `kyty-minimal.desktop`, cette entrée est gardée (elle lance BC-250 Launcher)
  et `install.sh` indique le fichier où remplacer le nom.

## Utilisation (interface façon Steam Deck)

**Barre latérale** : Accueil, Bibliothèque, Captures, Réglages, BC-250 (gauche depuis le bord du contenu).

- **Accueil** : grande carte « Reprendre » (dernier jeu joué) avec temps de jeu, dernière session et intitulé de la dernière sauvegarde ; rangée des jeux récents.
- **Bibliothèque** : tous les jeux, filtres Tous / PS5 / Steam, puis Epic / GOG et chaque plateforme émulée qui a des jeux (L1 / R1 ; la rangée défile s'il y en a beaucoup), tuile Steam (Big Picture).
- **Captures** : toutes les captures d'écran, visionneuse plein écran, suppression.
- **Réglages** : OBS (NDI), accueil au démarrage, thème, langue, boutons, marge TV, animations, veille de l'écran, mises à jour, stockage, actualiser, dossiers des jeux PS5, applis de la bibliothèque, raccourcis non-Steam, jeux PS5 depuis Big Picture, émulateur à utiliser (plateformes qui en ont plusieurs d'installés), bureau, redémarrer, éteindre, informations.
- **Stockage** : barre du disque, puis chaque jeu du plus gros au plus petit (jeu, sauvegardes, captures).
- **Page d'un jeu** : bannière, bouton Jouer, temps de jeu ; onglets Aperçu, Captures, Émulateur, Patchs, Gamescope, Images, Journal (L1 / R1).
- **Accès rapide** (bouton Options / Start) : panneau à droite façon Decky.

| Action | Manette | Clavier |
| --- | --- | --- |
| Naviguer | Croix / stick gauche | Flèches |
| Valider / ouvrir | A | Entrée |
| Retour | B | Échap |
| Jouer directement | Y | Y |
| Supprimer une capture | X | X |
| Onglets, filtres | L1 / R1 | Q / E |
| Accès rapide | Options | Tab |
| Capture d'écran en jeu PS5 | Create (appui court) | — |
| Quitter le jeu en cours | Maintenir PS + Create 2 s | — |
| Clavier virtuel (dans une appli) | PS + Triangle | — |

**Temps de jeu** : compté pour les jeux lancés depuis ce menu ou via Big Picture (jeux PS5 et Steam), enregistré toutes les 30 s dans `~/.local/share/bc250-launcher/stats.json`, par identifiant unique (`kyty:<TITLEID>`, `steam:<AppID>`, `heroic:<appName>`, `emu.<plateforme>:<identifiant ou nom du fichier>`). Les clés de l'ancien format sont converties au premier démarrage (copie `stats.json.bak-bc250-launcher` gardée).

**Dernière sauvegarde** : le texte que le jeu écrit dans les informations de sa sauvegarde (comme la liste des sauvegardes de la PS5). Pour voir ce qui est lu : `bc250-launcher --save-info PPSA38500`.

**Captures** : `~/Images/Captures Kyty/<jeu>/`. Appui court sur Create pendant un jeu PS5 ; PS + Create sert à quitter, et dans les jeux Steam Create reste au jeu (capture Steam : Steam + R1).

**Mises à jour** : le menu vérifie toutes les 6 h (`checkupdates`) et signale celles de KytyPS5 Native (dépôt `bc250-emulators`) et des paquets de MastaG (`bc250-cachyos`) par une pastille sur Réglages. L'installation fait un `pacman -Syu` complet via `bc250-update` (`/usr/local/bin` avec `install.sh`, `/usr/bin` avec le paquet), seule commande autorisée sans mot de passe (`/etc/sudoers.d/bc250-update`). Journal : `~/.cache/bc250-launcher/update.log`. Après un nouveau noyau, la ligne propose de redémarrer.

**Veille de l'écran** : après 5 min sans toucher la manette dans ce menu (réglable, ou Jamais), l'écran est éteint avec `wlopm` ; n'importe quel bouton le rallume (cet appui n'agit pas). Jamais pendant un jeu ni quand Steam est ouvert (Steam a son propre réglage).

**Animations** : défilements, sélection, onglets, fondus entre écrans et panneau d'accès rapide. Désactivables dans Réglages.

## Langue, manettes, écran

- **Langue** : français ou anglais. « Auto » suit la langue du système (`LANG` : `fr_…` → français, sinon anglais). Réglages > Langue pour la forcer.
- **Boutons** : les icônes d'aide suivent la manette utilisée en dernier : PlayStation (Croix, Rond, Carré, Triangle, PS, Create), Xbox (A B X Y, View, Menu), Nintendo (lettres de la manette, +, −, Home) ou générique. Réglages > Boutons pour forcer une famille. Les commandes ne changent pas : bouton du bas pour valider (Croix / A), droite pour revenir (Rond / B) ; sur une manette Nintendo, SDL suit les lettres imprimées (A à droite).
- **Écran** : l'interface s'adapte à la définition (720p, 1080p, 4K). Si la TV coupe les bords, Réglages > Marge TV (2, 4 ou 6 % de chaque côté).

## Steam Big Picture comme accueil

Par défaut, la session s'ouvre sur le launcher. Avec **Réglages > Accueil au démarrage : Steam**, elle s'ouvre
directement sur **Steam Big Picture** et le launcher reste en arrière-plan :

- Un jeu PS5 lancé depuis Steam passe par `bc250-handoff` : Steam se ferme (mémoire libérée), le menu lance le jeu, puis rouvre Big Picture quand tu le quittes.
- Quitter Steam (Alimentation > Quitter Steam) affiche le launcher : réglages des jeux PS5, thèmes, Bureau KDE, Éteindre. La tuile Steam y rouvre Big Picture.
- « Accueil au démarrage : Launcher » (le défaut) remet le launcher en premier.

Ce relais est le réglage **Jeux PS5 depuis Big Picture** : activé d'office si tes raccourcis Steam passent déjà par `kyty-handoff`/`bc250-handoff` (installation Kyty minimal), désactivé sinon. Activé, le launcher fait passer les nouveaux raccourcis PS5 par `bc250-handoff` à chaque ouverture de Big Picture ; désactivé, il ne touche plus à `shortcuts.vdf` (les raccourcis déjà convertis restent tels quels).

Pour le faire à la main, Steam fermé (les raccourcis déjà passés par l'ancien `kyty-handoff` sont laissés tels quels, c'est un lien vers `bc250-handoff`) :

```
bc250-steam-shortcuts
```

À relancer après chaque `kytyps5-steam-sync` (qui remet `kytyps5-run` pour les nouveaux jeux). `bc250-steam-shortcuts --undo` remet tout comme avant. Hors de la session BC-250 Launcher (Plasma, mode Jeu), `bc250-handoff` lance simplement le jeu avec `kytyps5-run`.

## Conversion automatique des jeux téléchargés

`bc250-convert <dossier ou .zar>` : dossier du jeu (avec `eboot.bin`) → `.zar` → `.lz4.zar` rangé dans `~/Jeux/PS5` (nommé d'après l'identifiant du jeu). Le téléchargement d'origine n'est pas touché ; le `.zar` intermédiaire est supprimé. Une conversion à la fois, pause automatique pendant qu'un jeu PS5 tourne, vérification de l'archive avant de la ranger. Les `.pkg` ne sont pas pris en charge. Journal : `~/.cache/bc250-launcher/convert.log`.

Avec Transmission, `bc250-convert-hook` (ou l'ancien nom `kyty-convert-hook`) la lance à la fin de chaque téléchargement (voir `settings.json` : `script-torrent-done-enabled` et `script-torrent-done-filename`).

## Steam (Big Picture)

- **Tuile Steam** (entre les jeux PS5 et les jeux Steam) : ouvre Steam en **Big Picture** (`steam -gamepadui`) pour la boutique, les téléchargements, les réglages et tous tes jeux. Quitter Steam (menu Alimentation > Quitter Steam) ramène au menu ; PS + Select 2 s ferme Steam.
- **Jeux Steam installés** : ils apparaissent dans la rangée avec leurs images Steam et une pastille STEAM. Ils se lancent aussi via Big Picture (`steam -gamepadui steam://rungameid/<AppID>`). À la fin du jeu tu restes dans Big Picture ; quitte Steam pour revenir au menu. PS + Select 2 s ferme le jeu en cours.
- Les outils (Proton, runtimes) ne sont pas affichés.
- **Raccourcis non-Steam** (réglage, désactivé par défaut) : les applis et jeux ajoutés à Steam apparaissent dans la bibliothèque et se lancent via Big Picture. Les raccourcis PS5 (`kytyps5-run`, `kyty-handoff`, `bc250-handoff`) ne sont pas listés en double.
- Avant un jeu PS5, Steam est fermé automatiquement pour libérer la mémoire.
- Premier lancement : Steam peut demander la connexion ou se mettre à jour ; le menu attend jusqu'à 10 min.
- Un jeu installé depuis Steam apparaît après « Actualiser ».

## Epic, GOG et Amazon (Heroic)

Les jeux installés avec **Heroic Games Launcher** (paquet `heroic-games-launcher-bin` ou Flatpak
`com.heroicgameslauncher.hgl`) apparaissent dans la bibliothèque avec une pastille EPIC, GOG, AMAZON ou PC (jeu
ajouté à la main dans Heroic) et leurs images déjà téléchargées par Heroic. Filtre « Epic / GOG » (L1 / R1).

- Lancement : `heroic --no-gui "heroic://launch?appName=<id>&runner=<legendary|gog|nile|sideload>"` (ou
  `flatpak run com.heroicgameslauncher.hgl …`). Heroic garde la main sur les comptes, les téléchargements,
  Wine/Proton et la synchro des sauvegardes : règle-les une fois dans Heroic (Bureau KDE ou Steam).
- Suivi : le jeu est « en cours » tant qu'un processus tourne dans son dossier d'installation. PS + Select 2 s le
  ferme. Le menu attend jusqu'à 10 min au premier lancement (préfixe Wine, synchro).
- Un jeu installé ou désinstallé dans Heroic apparaît ou disparaît après « Actualiser ».
- Les jeux Heroic ne passent pas par gamescope depuis ce menu (Heroic a son propre réglage gamescope par jeu).

## Émulateurs

Range tes jeux dans `~/Games/<Plateforme>` (sous-dossiers acceptés) : ils apparaissent dans la bibliothèque avec une
pastille de plateforme. Les jeux sont listés même si l'émulateur manque : « Jouer » dit alors quel paquet installer.
Le launcher n'installe aucun émulateur et ne fournit ni BIOS, ni clés, ni firmware : règle chaque émulateur une fois
depuis le Bureau KDE.

| Plateforme | Dossier | Fichiers | Émulateur (ordre de préférence) | Commande |
| --- | --- | --- | --- | --- |
| PS4 | `~/Games/PS4` | dossiers de jeu (`eboot.bin`, `sce_sys/param.sfo`) | shadPS4 | `shadps4 -f true -g <eboot.bin>` |
| PS3 | `~/Games/PS3` + jeux installés dans RPCS3 (`~/.config/rpcs3/dev_hdd0/game`) | dossiers `PS3_GAME`, `.iso` | RPCS3 | `rpcs3 --no-gui --fullscreen <EBOOT.BIN>` |
| PS2 | `~/Games/PS2` | `.iso .chd .cso .zso .gz` | PCSX2 | `pcsx2-qt -batch -nogui -fullscreen -- <jeu>` |
| PS1 | `~/Games/PS1` | `.chd .cue .pbp .m3u .ecm` (les disques d'un `.m3u` ne sont pas listés en double) | DuckStation | `duckstation-qt -batch -nogui -fullscreen -- <jeu>` |
| PSP | `~/Games/PSP` | `.iso .cso .chd .pbp` | PPSSPP | `PPSSPPSDL --fullscreen <jeu>` |
| GameCube / Wii | `~/Games/GameCube`, `~/Games/Wii` | `.rvz .iso .gcz .ciso .wbfs .wad` | Dolphin | `dolphin-emu -b -C Dolphin.Display.Fullscreen=True -e <jeu>` |
| Wii U | `~/Games/WiiU` | `.wua .wux .wud .rpx` | Cemu | `cemu -f -g <jeu>` |
| Switch | `~/Games/Switch` | `.nsp .xci` | Eden, Ryujinx | `eden -f -g <jeu>`, `ryujinx --fullscreen <jeu>` |
| Switch 2 | `~/Games/Switch2` (comme `lichii-steam-sync`) | `.nup .nx .xci .nsp` | Lichii BC-250, Lichii (dépôt de MastaG) | `lichii-bc250 -f -g <jeu>` |

- Chaque émulateur est cherché en paquet, puis en Flatpak (`flatpak run <id>`).
- Plusieurs émulateurs installés pour une plateforme (Switch 2 : `lichii-bc250` et `lichii`) : Réglages > Émulateur
  Switch 2. Les jeux Switch 2 reçoivent les mêmes variables que les raccourcis de `lichii-steam-sync`
  (`DISABLE_BGFX=1`…, repli mesh pour `lichii`, 30 i/s pour Ocarina of Time).
- Titres : lus dans `param.sfo` / `PARAM.SFO` (PS4, PS3, avec leurs images), sinon nom du fichier sans `(Europe)`,
  `[identifiant]`… Les jaquettes des autres plateformes viennent de SteamGridDB (voir « Jaquettes »).
- Suivi : le jeu est « en cours » tant qu'un processus a le fichier du jeu dans sa ligne de commande ; PS + Select
  2 s ferme l'émulateur. Pense à régler l'émulateur pour qu'il quitte à la fin du jeu.
- Dossiers modifiables dans `~/.config/bc250-launcher/config.json` : `"dirs": {"emu.ps2": ["~/Games/PS2", "/mnt/jeux/ps2"]}`.
- gamescope : proposé dans la page du jeu (désactivé par défaut), comme pour les jeux PS5.

## Applis

Les applis de bureau ont leurs tuiles dans la bibliothèque (filtre « Applis », pastille APPLI). Par défaut, celles
qui sont installées parmi Firefox, VacuumTube, Kodi, OBS Studio et BC-250 Control Center. **Réglages > Applis**
liste toutes les applis installées (paquets et Flatpak) : A affiche ou masque chacune (`"apps"` dans `config.json`).

- Lancement : la ligne `Exec` de son fichier `.desktop`. L'appli est « en cours » tant qu'un de ses processus vit ;
  PS + Select 2 s la ferme et ramène au menu (pratique pour un navigateur, qui n'a pas de bouton pour quitter).
- Plein écran : règles de fenêtre de labwc (`rc.xml`) : VacuumTube en plein écran, Firefox et OBS agrandis. Kodi se
  met lui-même en plein écran.
- Une appli déjà ouverte ailleurs qui rend la main aussitôt : retour au menu après 3 s, avec un message.
- **Clavier virtuel** : **PS + Triangle** (Guide + Y) pendant une appli l'ouvre en bas de l'écran, par-dessus l'appli ;
  le même raccourci le ferme, et il se ferme avec l'appli. Croix / stick pour choisir une touche, Croix (A) tape,
  Carré (X) efface, Triangle (Y) espace, L1 majuscule (une lettre), R1 symboles et accents, Options Entrée, Rond (B)
  ferme. AZERTY en français, QWERTY en anglais. Les touches sont envoyées à l'appli par `wtype` (paquet `wtype`,
  installé par `install.sh`) ; le clavier ne prend pas le focus (fenêtre XWayland override-redirect).

## Jaquettes (SteamGridDB)

Les jeux sans image (émulateurs surtout) reçoivent une tuile à la couleur de leur plateforme, et, si tu as une clé
**SteamGridDB**, leurs jaquettes et images de fond sont téléchargées d'office :

1. crée un compte gratuit sur steamgriddb.com, puis Préférences > API > clé ;
2. copie-la dans `~/.config/steamgriddb_api_key` (le même fichier que `lichii-steam-sync` de MastaG), ou dans la
   variable `SGDB_API_KEY` ;
3. Réglages > Jaquettes SteamGridDB : activé (désactivable).

Recherche par nom, en arrière-plan, une requête à la fois ; images en cache dans `~/.cache/bc250-launcher/artwork/`.
Un jeu introuvable n'est cherché à nouveau qu'au bout de 7 jours. Les images fournies par la source (jeux PS5, Steam,
Heroic, PS4/PS3) sont gardées : SteamGridDB ne complète que ce qui manque.

**Page du jeu > Images** : jeu SteamGridDB trouvé (‹ › si la correspondance est fausse), jaquette et image de fond
(‹ › pour parcourir les propositions ; une image choisie à la main remplace aussi celle d'origine), « Revenir aux
images d'origine ».

**Tes propres images** : `~/.local/share/bc250-launcher/artwork/<identifiant>/grid.png` (jaquette) et `hero.png`
(fond), prioritaires sur tout le reste. L'identifiant est l'uid du jeu avec `:`, espaces et parenthèses remplacés par
`_` (ex. `emu.ps2_Kingdom_Quest_Europe_.chd`, `kyty_PPSA38500`).

## Dossiers des jeux PS5

Par défaut `~/Games/PS5` (convention des paquets MastaG) et `~/Jeux/PS5`. Pour en choisir d'autres, dans `~/.config/bc250-launcher/config.json` :

```json
"dirs": {"kyty": ["~/Games/PS5", "/mnt/jeux/PS5"]}
```

puis Réglages > Actualiser la bibliothèque. La liste remplace les dossiers par défaut ; deux sous-dossiers de profondeur sont parcourus.

## Page du jeu

- **Jouer** : bouton de lancement et résumé des réglages et patchs actifs.
- **Émulateur** : mise à l'échelle, génération d'images, limite d'images, fréquence de l'écran (vblank), priorité temps réel, journal. « Par défaut » retire la ligne du fichier : Kyty applique alors sa valeur par défaut pour le jeu.
- **Patchs** : tous les patchs du fichier `patches/<ID>.xml`, avec interrupteurs. Les patchs incompatibles se désactivent entre eux (60/40 FPS/Unlock, 1080p/720p, les deux corrections météo, etc.).

Les changements sont écrits tout de suite dans `~/.config/KytyPS5-Native/`, les mêmes fichiers que le lanceur et Steam. Au premier changement, une copie de l'ancien fichier est gardée en `*.bak-bc250-launcher` (sauf si une copie `*.bak-kytymenu` de l'ancien nom existe déjà : c'est elle, l'original).

**Journal** (onglet de la page du jeu) : chaque partie lancée depuis le launcher y est notée à sa fin, la plus récente
en haut (20 par jeu, dans `~/.local/share/bc250-launcher/stability.json`) :

- date, durée, et comment elle s'est terminée : quittée depuis le menu ou arrêtée par le jeu ;
- **Sans erreur**, **Erreur GPU** (défauts de page, délais dépassés, réinitialisations du GPU dans le journal du noyau
  pendant la partie), **Plantage** (segfault du processus du jeu : `kyty_emulator` pour un jeu PS5, l'émulateur ou
  l'appli sinon ; pas pour Steam, Heroic ni Flatpak), **Pas démarré** ;
- le noyau (BC-250 ou générique : le générique fait saccader les jeux PS5), la version de Kyty et le nombre de patchs
  actifs, pour juger une mise à jour ou un patch ;
- la ligne sélectionnée montre la ligne d'erreur du noyau, ou la dernière erreur du journal de Kyty du jeu.

L'Aperçu rappelle l'état de la dernière partie. Un lancement quitté aussitôt (moins de 20 s, sans erreur) n'est pas noté.

## gamescope (option par jeu)

Page du jeu > onglet **Gamescope** (jeux PS5 et émulateurs ; pas les jeux Steam ni Heroic, qui lancent leurs jeux eux-mêmes) :
activé ou non, résolution de rendu (native, 720p, 900p, 1080p, agrandie à la taille de l'écran), mise à l'échelle
(FSR, NIS, entier), limite d'images (30, 40, 60), overlay MangoHud. « Appliquer à tous les jeux PS5 » en fait le
réglage par défaut ; un jeu réglé à part garde le sien. Commande lancée :
`gamescope -f -W <écran> -H <écran> [-w -h] [-F fsr|nis | -S integer] [--framerate-limit N] [--mangoapp] -- kytyps5-run <jeu>`.

**Désactivé par défaut** : la BC-250 n'a que 512 Mo de VRAM et gamescope ajoute une composition (un peu de
performances et de latence). Kyty a déjà ses propres réglages d'image (onglet Émulateur). Paquet : `gamescope`
(et `mangohud` pour l'overlay). Si gamescope n'est pas installé, le jeu est lancé sans, avec un message.

## Centre BC-250

Entrée **BC-250** de la barre latérale. Le launcher **ne fait que lire** l'état de la carte : les réglages matériels
(gouverneur GPU, ventilateurs, CU, VRAM…) se font dans **BC250 Control Center** (movacx, paquet AUR
`bc250-control-center-git`), qu'on ouvre d'ici (et qui est aussi une tuile de la bibliothèque).

- **Températures** : CPU (`k10temp`), VRM GPU et CPU (`bc250_vrm`), SSD, ventilateur (`nct6686`). Les capteurs `amdgpu`
  de la BC-250 renvoient des valeurs fausses (0 °C, 1200 W) : ils sont ignorés.
- **Consommation** : puissance GPU et CPU, entrée 12 V (`bc250_vrm`), charge GPU, VRAM utilisée.
- **Système** : noyau, gouverneur GPU, `kyty-lodhw`, `bc250-ksoftirqd-rt`, télémétrie du control center, versions de
  Kyty, Mesa, du control center et du gouverneur.
- **Stabilité** : défauts de page GPU, délais dépassés et réinitialisations GPU depuis le démarrage (journal du noyau).
- **Audio** : sortie (TV, DualSense…) et volume avec ‹ ›, valider coupe le son (`wpctl`, PipeWire).
- **Éteindre l'écran** (`wlopm`) ; une touche de la manette le rallume.

**Alerte noyau** : si le noyau `linux-cachyos-bc250` est installé mais n'a pas démarré, ou si le noyau refuse les
paramètres `amdgpu.bc250_*`, un message s'affiche au démarrage et une pastille orange marque l'entrée BC-250. Après
une mise à jour des noyaux, GRUB peut repartir sur le noyau générique : voir `docs/CONTEXTE.md`.

La session lance un agent polkit (`polkit-kde-agent`) : le control center peut demander le mot de passe pour ses
réglages.

## Thèmes et personnalisation

Comme CSS Loader sur le Steam Deck : un **thème** de couleurs plus des **retouches** empilables, dans
**Réglages > Personnalisation** (aperçu en direct à droite ; ‹ › change une variante, A active ou désactive) :

| Retouche | Variantes |
| --- | --- |
| Coins | Carrés, Très arrondis |
| Jaquettes en boîte | format 2:3 dans la bibliothèque |
| Taille des jaquettes | Petites, Grandes |
| Masquer les titres | seul le jeu choisi garde son nom, en bandeau |
| Texte agrandi | Grand, Très grand (TV vue de loin) |
| Fond | Uni, Image du jeu (dernier jeu joué, flouté) |
| Barre latérale épurée | Sans adresse SSH, Sans heure ni adresse |
| Style de sélection | Contour, Agrandie |
| Couleur d'accent | Orange, Vert, Rose, Violet, Rouge, Jaune |

Thèmes : Steam Deck, PS5, Catppuccin Mocha, Nord, puis les tiens (`~/.config/bc250-launcher/themes/*.json`, voir
`exemple-orange.json`). Un thème peut aussi porter une mise en page (`"look": {"radius": 0, ...}`).

Tes propres retouches : un fichier JSON par retouche dans `~/.config/bc250-launcher/snippets/` (exemple installé :
`exemple-neon.json`), pris en compte au prochain démarrage du launcher. Elles s'appliquent après les retouches
intégrées, dans l'ordre alphabétique des fichiers.

```json
{
  "name": "Néon",
  "description": "Contours fins, coins discrets, accent lumineux",
  "look": {"focus": "ring", "radius": 0.4},
  "choices": [
    {"name": "Cyan", "colors": {"accent": "#00e5ff"}},
    {"name": "Magenta", "colors": {"accent": "#ff2bd6"}}
  ]
}
```

Variables de `look` : `radius` (0 à 2.5), `tile_shape` (`square`, `portrait`), `tile_size` (0.7 à 1.4), `captions`
(true/false), `font_scale` (0.85 à 1.35), `background` (`gradient`, `flat`, `game`), `sidebar_clock`, `sidebar_ip`
(true/false), `focus` (`halo`, `ring`, `zoom`). `colors` : les clés d'un thème (`bg`, `bg2`, `panel`, `row`, `focus`,
`accent`, `text`, `dim`, `off`, `warn`). Une valeur inconnue ou hors limites est ignorée.

## Démarrage direct

Une fois testé : Paramètres système > Écran de connexion > connexion automatique, session **BC-250 Launcher (manette)**.

## En cas de souci

- Journal du launcher : `~/.cache/bc250-launcher/launcher.log`
- Journal du jeu : `~/.local/share/KytyPS5-Native/logs/`
- Quitter le jeu à distance : `pkill -x kyty_emulator` en SSH
- Revenir au bureau : `loginctl terminate-user $USER` en SSH, puis choisir Plasma
- Désinstaller : `bash uninstall.sh` (installation par `install.sh`) ou `sudo pacman -R bc250-launcher-git`
