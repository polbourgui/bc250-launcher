# BC-250 Launcher : session manette pour la BC-250

(Anciennement « Kyty minimal ». En cours de refonte en launcher multi-sources : voir `docs/PLAN-bc250-launcher.md`.)

Une session sans bureau : labwc (compositeur Wayland léger) + `bc250-launcher`, un menu plein écran qui réunit les jeux PS5 (KytyPS5 Native, lancés avec `kytyps5-run`), la bibliothèque Steam et les jeux Epic / GOG installés avec Heroic. Aucun réglage système n'est modifié : pas de GRUB, de PAM ni de service.

## Installation (sur la BC-250)

```
cd ~/kyty-minimal        # dossier où le dépôt est cloné
bash install.sh
```

Installe `labwc`, `xorg-xwayland` et `python-pygame`, puis :
- `/usr/local/bin/bc250-launcher` (lanceur), le code dans `/usr/local/lib/bc250-launcher/`, `/usr/local/bin/bc250-launcher-session`
  et les outils `bc250-handoff`, `bc250-steam-shortcuts`, `bc250-add-shortcut`, `bc250-convert`, `bc250-convert-hook`, `bc250-update`
- `/usr/share/wayland-sessions/bc250-launcher.desktop`
- `~/.config/bc250-launcher/` : `config.json`, `themes/`, `labwc/` (configuration labwc séparée de tout autre usage)

Déconnecte-toi et choisis **BC-250 Launcher (manette)** sur l'écran de connexion.

### Mise à jour depuis « Kyty minimal »

`bash install.sh` s'en charge :
- réglages, thèmes, temps de jeu et cache de `kyty-menu` sont **copiés** au nouvel emplacement (les anciens restent
  intacts ; journal : `~/.cache/bc250-launcher/migration.log`). À refaire à la main : `bc250-launcher --migrate` ;
- les anciens noms (`kyty-menu`, `kyty-handoff`, `kyty-convert-hook`, `kyty-steam-shortcuts`…) deviennent des liens vers
  les nouveaux : les raccourcis Steam et Transmission continuent de marcher sans rien changer ;
- si la connexion automatique désigne encore `kyty-minimal.desktop`, cette entrée est gardée (elle lance BC-250 Launcher)
  et `install.sh` indique le fichier où remplacer le nom.

## Utilisation (interface façon Steam Deck)

**Barre latérale** : Accueil, Bibliothèque, Captures, Réglages (gauche depuis le bord du contenu).

- **Accueil** : grande carte « Reprendre » (dernier jeu joué) avec temps de jeu, dernière session et intitulé de la dernière sauvegarde ; rangée des jeux récents.
- **Bibliothèque** : tous les jeux, filtres Tous / PS5 / Steam / Epic / GOG (L1 / R1), tuile Steam (Big Picture).
- **Captures** : toutes les captures d'écran, visionneuse plein écran, suppression.
- **Réglages** : OBS (NDI), accueil au démarrage, thème, langue, boutons, marge TV, animations, veille de l'écran, mises à jour, stockage, actualiser, dossiers des jeux PS5, raccourcis non-Steam, jeux PS5 depuis Big Picture, bureau, redémarrer, éteindre, informations.
- **Stockage** : barre du disque, puis chaque jeu du plus gros au plus petit (jeu, sauvegardes, captures).
- **Page d'un jeu** : bannière, bouton Jouer, temps de jeu ; onglets Aperçu, Captures, Émulateur, Patchs (L1 / R1).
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

**Temps de jeu** : compté pour les jeux lancés depuis ce menu ou via Big Picture (jeux PS5 et Steam), enregistré toutes les 30 s dans `~/.local/share/bc250-launcher/stats.json`, par identifiant unique (`kyty:<TITLEID>`, `steam:<AppID>`, `heroic:<appName>`). Les clés de l'ancien format sont converties au premier démarrage (copie `stats.json.bak-bc250-launcher` gardée).

**Dernière sauvegarde** : le texte que le jeu écrit dans les informations de sa sauvegarde (comme la liste des sauvegardes de la PS5). Pour voir ce qui est lu : `bc250-launcher --save-info PPSA38500`.

**Captures** : `~/Images/Captures Kyty/<jeu>/`. Appui court sur Create pendant un jeu PS5 ; PS + Create sert à quitter, et dans les jeux Steam Create reste au jeu (capture Steam : Steam + R1).

**Mises à jour** : le menu vérifie toutes les 6 h (`checkupdates`) et signale celles de KytyPS5 Native (dépôt `bc250-emulators`) et des paquets de MastaG (`bc250-cachyos`) par une pastille sur Réglages. L'installation fait un `pacman -Syu` complet via `/usr/local/bin/bc250-update`, seule commande autorisée sans mot de passe (`/etc/sudoers.d/bc250-update`). Journal : `~/.cache/bc250-launcher/update.log`. Après un nouveau noyau, la ligne propose de redémarrer.

**Veille de l'écran** : après 5 min sans toucher la manette dans ce menu (réglable, ou Jamais), l'écran est éteint avec `wlopm` ; n'importe quel bouton le rallume (cet appui n'agit pas). Jamais pendant un jeu ni quand Steam est ouvert (Steam a son propre réglage).

**Animations** : défilements, sélection, onglets, fondus entre écrans et panneau d'accès rapide. Désactivables dans Réglages.

## Langue, manettes, écran

- **Langue** : français ou anglais. « Auto » suit la langue du système (`LANG` : `fr_…` → français, sinon anglais). Réglages > Langue pour la forcer.
- **Boutons** : les icônes d'aide suivent la manette utilisée en dernier : PlayStation (Croix, Rond, Carré, Triangle, PS, Create), Xbox (A B X Y, View, Menu), Nintendo (lettres de la manette, +, −, Home) ou générique. Réglages > Boutons pour forcer une famille. Les commandes ne changent pas : bouton du bas pour valider (Croix / A), droite pour revenir (Rond / B) ; sur une manette Nintendo, SDL suit les lettres imprimées (A à droite).
- **Écran** : l'interface s'adapte à la définition (720p, 1080p, 4K). Si la TV coupe les bords, Réglages > Marge TV (2, 4 ou 6 % de chaque côté).

## Steam Big Picture comme accueil

Par défaut (« Accueil : Steam » dans la barre système), la session s'ouvre directement sur **Steam Big Picture**. Le launcher reste en arrière-plan :

- Un jeu PS5 lancé depuis Steam passe par `bc250-handoff` : Steam se ferme (mémoire libérée), le menu lance le jeu, puis rouvre Big Picture quand tu le quittes.
- Quitter Steam (Alimentation > Quitter Steam) affiche le launcher : réglages des jeux PS5, thèmes, Bureau KDE, Éteindre. La tuile Steam y rouvre Big Picture.
- « Accueil : Menu » revient au fonctionnement précédent (le launcher d'abord).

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

## gamescope (option par jeu)

Page du jeu > onglet **Gamescope** (jeux PS5 pour l'instant ; pas les jeux Steam, que Steam lance lui-même) :
activé ou non, résolution de rendu (native, 720p, 900p, 1080p, agrandie à la taille de l'écran), mise à l'échelle
(FSR, NIS, entier), limite d'images (30, 40, 60), overlay MangoHud. « Appliquer à tous les jeux PS5 » en fait le
réglage par défaut ; un jeu réglé à part garde le sien. Commande lancée :
`gamescope -f -W <écran> -H <écran> [-w -h] [-F fsr|nis | -S integer] [--framerate-limit N] [--mangoapp] -- kytyps5-run <jeu>`.

**Désactivé par défaut** : la BC-250 n'a que 512 Mo de VRAM et gamescope ajoute une composition (un peu de
performances et de latence). Kyty a déjà ses propres réglages d'image (onglet Émulateur). Paquet : `gamescope`
(et `mangohud` pour l'overlay). Si gamescope n'est pas installé, le jeu est lancé sans, avec un message.

## Thèmes

Comme CSS Loader : « Thème » dans la barre du bas fait défiler les thèmes (Steam Deck, PS5, Catppuccin Mocha, Nord, puis les tiens). Pour en créer un, copie `~/.config/bc250-launcher/themes/exemple-orange.json`, change le nom et les couleurs, puis relance la session.

## Vue épurée

« Vue » dans la barre du bas bascule entre **Épurée** (par défaut) et **Classique**. La vue épurée reprend l'esprit de deux thèmes CSS Loader de SuchMeme :
- **Switch Like Home** pour l'accueil : jeux alignés en bas, nom du jeu au-dessus de celui sélectionné, pas de titre de section ;
- **Clean Gameview** pour la page du jeu : illustration en plein écran, titre en grand, bouton Jouer et une ligne de résumé, onglets en pastilles. Elle se combine avec n'importe quel thème de couleurs. L'illustration est `sce_sys/pic0.png`, extraite de l'archive du jeu au premier affichage.

## Démarrage direct

Une fois testé : Paramètres système > Écran de connexion > connexion automatique, session **BC-250 Launcher (manette)**.

## En cas de souci

- Journal du launcher : `~/.cache/bc250-launcher/launcher.log`
- Journal du jeu : `~/.local/share/KytyPS5-Native/logs/`
- Quitter le jeu à distance : `pkill -x kyty_emulator` en SSH
- Revenir au bureau : `loginctl terminate-user paulb` en SSH, puis choisir Plasma
- Désinstaller : `bash uninstall.sh`
