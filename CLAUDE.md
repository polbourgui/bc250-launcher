# BC-250 Launcher (ex-« Kyty minimal ») — instructions pour Claude Code

Session « manette seule » pour une **AMD BC-250** (APU Cyan Skillfish, gfx1013) sous **CachyOS**, qui émule des jeux
PS5 avec **KytyPS5 Native** (paquet `kytyps5-native-git` du dépôt de MastaG) et lance aussi Steam Big Picture.
Propriétaire : Paul. **Réponds toujours en français.** Shell de l'utilisateur : fish (donne des commandes compatibles
fish : `; and`, pas de `&&` ni de `$(...)` dans ce que tu lui demandes de taper).

Contexte complet (matériel, chemins, historique, problèmes connus) : `docs/CONTEXTE.md`. Lis-le avant tout
changement qui touche le système, Steam, Kyty ou la session.

## Ce que contient le dépôt

| Fichier | Rôle | Installé dans |
| --- | --- | --- |
| `bc250_launcher/` | Le launcher plein écran (pygame/SDL2, Wayland), paquet Python (voir « Structure du paquet ») | `/usr/local/lib/bc250-launcher/` |
| `scripts/bc250-launcher` | Petit lanceur : trouve le paquet (dépôt, sinon `/usr/local/lib/bc250-launcher` ou `/usr/lib/bc250-launcher`) et lance `main()` ; `--save-info`, `--migrate` | `/usr/local/bin` |
| `scripts/bc250-launcher-session`, `bc250-launcher.desktop` | Session de connexion labwc (avec le paquet : copie la config par défaut au premier lancement) | `/usr/local/bin`, `/usr/share/wayland-sessions` |
| `labwc/` | rc.xml, environment, autostart (boucle qui relance le launcher) | `~/.config/bc250-launcher/labwc/` |
| `portal/labwc-portals.conf` | ScreenCast/Screenshot via xdg-desktop-portal-wlr (OBS) | `~/.config/xdg-desktop-portal/` |
| `scripts/bc250-handoff` | Remplace `kytyps5-run` dans les raccourcis Steam : ferme Steam, le launcher lance le jeu, puis rouvre Big Picture | `/usr/local/bin` |
| `scripts/bc250-steam-shortcuts` | Réécrit `shortcuts.vdf` (kytyps5-run → bc250-handoff), `--undo` | `/usr/local/bin` |
| `scripts/bc250-add-shortcut` | Ajoute un raccourci non-Steam (VDF binaire) | `/usr/local/bin` |
| `scripts/bc250-convert`, `bc250-convert-hook` | Dossier de jeu → .zar → .lz4.zar (hook Transmission) | `/usr/local/bin` |
| `scripts/bc250-update` | `pacman -Syu` lancé depuis le launcher (règle sudo NOPASSWD dédiée) | `/usr/local/bin`, `/etc/sudoers.d/bc250-update` |
| `themes/` | Thèmes JSON d'exemple | `~/.config/bc250-launcher/themes/` |
| `snippets/` | Retouches de personnalisation d'exemple (façon CSS Loader) | `~/.config/bc250-launcher/snippets/` |
| `install.sh` / `uninstall.sh` | Déploiement / retrait (`--keep-config` : garde les réglages) | — |
| `packaging/` | `PKGBUILD` (`bc250-launcher-git`), `.install`, `sudoers.example` : le même contenu dans `/usr` (`/usr/bin`, `/usr/lib/bc250-launcher`, `/usr/share/bc250-launcher`) | paquet pacman |
| `tests/` | Tests hors matériel (faux HOME, faux Steam/Kyty, SDL « dummy ») | — |

Le dépôt est la **source** ; le système n'utilise que les copies installées. Après une modification :
`bash install.sh` puis relancer le launcher avec `pkill -HUP -f 'bin/bc250-launcher$'` (le `$` exclut le processus de connexion
de la session, dont la ligne contient `bc250-launcher-session` ; jamais avec sudo) (code de sortie 75 :
l'autostart le relance). **Pas `pkill` seul** : sur SIGTERM le launcher sort avec le code 0 et la boucle d'autostart
s'arrête (plus de menu). Ou relancer la session (`loginctl terminate-user $USER`, **demande avant** : ça coupe la
session de Paul).

**Anciens noms** (« Kyty minimal », étape 2 du plan) : `install.sh` laisse `/usr/local/bin/kyty-*` comme liens vers
les `bc250-*` (raccourcis Steam sur `kyty-handoff`, Transmission sur `kyty-convert-hook`, autologin éventuel sur
`kyty-minimal.desktop`). Ne les supprime pas et ne réécris pas les raccourcis Steam existants sans accord de Paul.
Les réglages de `~/.config/kyty-menu`, `~/.local/share/kyty-menu` et `~/.cache/kyty-menu` sont copiés par
`bc250_launcher/migrate.py` au premier démarrage (jamais déplacés ni écrasés).

## Où tu tournes : session cloud ou BC-250

- **Session cloud** (cas habituel : Paul pilote depuis son téléphone) : tu n'as **pas** accès à la BC-250, ni à Kyty,
  Steam, labwc, systemd de la machine ou au réseau local. Tu écris le code, tu lances `tests/setup-cloud.sh` puis
  `tests/run_all.sh`, tu regardes les PNG, tu commites sur une branche et tu ouvres une pull request. Tout ce qui
  dépend du vrai matériel (chemins sysfs, `amdgpu_top`, `journalctl -k`, sorties de Kyty) doit avoir une fixture ou
  un faux binaire dans `tests/`, et ce qui reste à vérifier sur la machine est listé dans la description de la PR.
- **Sur la BC-250** (Remote Control ou SSH) : tu peux tester pour de vrai, en respectant les règles de sécurité.
- Déploiement par Paul sur la BC-250 : `cd ~/bc250-launcher; and git pull; and bash install.sh` (Paul reste sur `install.sh` :
  ses raccourcis Steam passent par `/usr/local/bin`). Le paquet (`packaging/PKGBUILD`) est pour les nouvelles installations ;
  aucun chemin `/usr/local` codé en dur dans le code ni la config : `tests/test_package.sh` le vérifie.
- Documentation : `LISEZMOI.md` (français, complet) et `README.md` (anglais) ; un changement visible va dans les deux.

## Tester

```
tests/run_all.sh            # compile, vérifie les scripts bash, tests de logique + rendu PNG de chaque écran
python3 tests/record_demo.py  # vidéo des animations dans tests/out/ (ffmpeg)
```

- Après tout changement visuel : **regarde** les PNG de `tests/out/` (lis les images), pas seulement le code.
- Les tests ne touchent ni au vrai HOME ni à Steam : `tests/harness.py` copie `tests/fixtures/home` dans un dossier
  temporaire et met de faux `steam`, `kytyps5-run`, `grim`, `kyty_emulator`, `gamescope`, `heroic`, `journalctl`, `systemctl`, `pacman -Q`, `wpctl`, `bc250-control-center(-cli)` et des émulateurs (copies de `fakebin/fake-emu`) en tête du PATH
  (`@HOME@` dans les `.json` de `fixtures/home/.config` est remplacé par le HOME temporaire ; `XDG_DATA_DIRS` pointe vers
  `fixtures/home/usr/share` : applis et icônes « système » factices).
- Journal de stabilité : le faux `journalctl` renvoie `.test-data/journal-session.txt` quand on lui passe `--since`.
- Centre BC-250 : `BC250_SYSFS`, `BC250_PROCFS`, `BC250_MODULES_DIR` pointent vers `fixtures/home/.test-{sys,proc,modules}`
  (relevés réels de la BC-250, capteurs amdgpu faux compris) ; données des faux binaires dans `fixtures/home/.test-data/`.
- SteamGridDB : `tests/fake_sgdb.py` est un faux serveur local (`BC250_SGDB_URL`), clé de test « testkey ».
- Sur la BC-250, valide ensuite pour de vrai (menu relancé, manette) et dis à Paul ce qui reste à vérifier à l'écran.

## Structure du paquet

Découpé depuis l'ancien `kyty-menu.py` (étape 1 de `docs/PLAN-bc250-launcher.md`), sans changement de comportement.
La classe `Menu` (`app.py` : état, `tick`, boucle `run`) hérite de mixins, un par domaine :

| Où | Quoi |
| --- | --- |
| `paths.py`, `config.py`, `migrate.py` | chemins XDG, config du launcher, `atomic_write`, migration depuis kyty-menu |
| `model.py`, `sources/` | `Game` (`source`, `uid = "<source>:<id>"`) ; `sources/base.py` : interface `Source` (scan, lancement, suivi, arrêt) ; `sources/__init__.py` : liste `SOURCES`, `source_of(jeu)` ; `kyty.py` (PS5 .zar, réglages Kyty par jeu), `steam.py` (bibliothèque, raccourcis non-Steam), `heroic.py` (Epic/GOG/Amazon via Heroic, natif ou Flatpak), `emulators/` (une source par plateforme : `catalog.py` = émulateurs et plateformes, `emulator.py`, `sfo.py`), `apps.py` (applis `.desktop` choisies, suivies par session de processus) |
| `modules/` | optionnels : `kyty_patches`, `save_info` (dernière quête), `captures`, `artwork` (jaquettes : locales, source, SteamGridDB) |
| `system/` | `stats` (temps de jeu), `storage`, `updates` + `updates_ui`, `power` (veille écran, OBS, alimentation), `display`, `net`, `bc250` (Centre BC-250 : capteurs hwmon, noyau, journal, services, versions, audio `wpctl` ; lecture seule, fil `Monitor`), `stability` (journal de stabilité : fin de partie, erreurs GPU et plantages du journal du noyau, `stability.json` ; `Source.crash_names`) |
| `launch/` | `runner` (détaché, processus), `session` (lancement, suivi, handoff Steam), `gamescope` (options par jeu / source, `wrap()`) |
| `input/controller.py` | manette / clavier, combos |
| `osk.py` | clavier virtuel (`bc250-launcher --keyboard`, ouvert par PS + Triangle pendant une appli) : processus à part, fenêtre X11 override-redirect de type utility (pas de focus), touches par `wtype` |
| `ui/` | `theme`, `look` (retouches empilables : `self.look`, `self.R(px)` pour les rayons), `fmt`, `anim`, `assets` (images), `widgets`, `glyphs` (familles de manette), `nav` (réaction aux boutons), `constants` |
| `i18n/` | `t()`, `N()`, `set_lang()`, `en.json` ; `keys.py` liste les textes marqués |
| `ui/screens/` | `frame` (image complète, barre latérale), `home`, `library`, `captures`, `settings`, `game`, `dialogs`, `bc250` (page Centre BC-250) |

Une nouvelle source = une sous-classe de `Source` ajoutée à `SOURCES` (un nouvel émulateur ou une nouvelle plateforme : une entrée dans `sources/emulators/catalog.py`) ; le lancement, le suivi, le
temps de jeu et les filtres de la bibliothèque passent par elle (`launch/session.py`, `app.py`). Le temps de jeu est
indexé par `game.uid`.

Dans les tests, `km` (voir `tests/harness.py`) donne accès à tous les noms du paquet ; `km.nom = …` remplace ce nom
dans **chaque** module qui le définit ou l'importe (un `from .x import f` crée une copie locale du nom).

## Règles de code du menu

- Python 3 + pygame uniquement (paquets Arch), pas de dépendance pip.
- Dessin sur une surface hors écran 32 bits (`self.screen`) puis blit sur l'écran : contourne un bug alpha Wayland
  qui transformait le texte en blocs. Ne dessine jamais directement sur `self.display`.
- Tailles toujours multipliées par `self.s` (échelle 1080p) ; teste en 720p (tests) et pense au 1080p/4K de la TV.
- Personnalisation (`ui/look.py`) : rayons d'arrondi par `self.R(px)` (ou `rr`), jamais `int(N * s)` en dur ;
  grille de la bibliothèque par `lib_grid()` ; une nouvelle variable de mise en page va dans `LOOK_SPEC`.
- Tout ce qui est lent (disque, réseau, `pacman`, lecture d'archives .zar) va dans un fil `threading` en arrière-plan ;
  la boucle d'affichage ne doit jamais bloquer (30 i/s au repos, 60 pendant une animation, 4 en jeu).
- Animations : `self.ease(clé, cible)` / `self.ease_rect(...)` en pixels ; une clé non utilisée à l'image précédente
  repart de la cible. Fondu entre écrans via `view_key()`. Respecte `self.anim_on()`.
- Écritures de fichiers de config : `atomic_write` + copie `.bak-bc250-launcher` (une seule : un `.bak-kytymenu` existant compte) ; les valeurs utilisateur dans
  `~/.config/KytyPS5-Native/{menu,env,vblank,patches}/<TITLEID>` priment sur `/usr/share/kytyps5-native/title-defaults`.
- Textes de l'interface en français, ton court, façon Steam Deck / Decky, **toujours dans `t("…")`** (le texte
  français sert de clé ; valeurs : `t("{} jeu(x)", n)`) ou `N("…")` pour une constante de module traduite à l'affichage
  avec `t(label)`. Ajoute la traduction dans `bc250_launcher/i18n/en.json` : `python3 -m bc250_launcher.i18n.keys en`
  liste celles qui manquent, et `tests/test_i18n.py` échoue tant qu'il en manque. Regarde aussi les PNG `*_en`.
- Boutons : dans les aides, les noms logiques (`A`, `B`, `X`, `Y`, `OPT`, `L1R1`, `+` = croix) ; dans une phrase,
  `self.bname("GUIDE")` / `self.bname("BACK")` (PS / Create, Xbox / View…), jamais « PS » ou « Create » en dur.
- Garde `LISEZMOI.md` et `README.md` (anglais) à jour (commandes manette, fichiers installés) à chaque changement visible.

## Sécurité et précautions (obligatoire)

- **Jamais** de `shortcuts.vdf` modifié pendant que Steam tourne (Steam l'écrase ou le supprime). Le VDF binaire doit
  se terminer par l'octet `0x08` final. Toujours une sauvegarde unique (`backup()` dans les scripts) avant écriture.
- Avant toute modification système (paquets, noyau, GRUB, cmdline, `/etc`) : instantané **snapper**
  (`sudo snapper -c root create -d "..."`), et demande à Paul.
- Ne touche pas aux paramètres noyau amdgpu ni au BIOS sans accord explicite : la carte a été stabilisée à grand-peine
  (voir CONTEXTE.md).
- Pas de suspension/veille machine : seulement l'extinction de l'écran (`wlopm`).
- Ne supprime jamais de sauvegardes de jeu (`~/.local/share/KytyPS5-Native/data/_SaveData`) ni de captures sans
  confirmation.
- **Hors périmètre** : déchiffrement ou extraction de paquets PS5 (.pkg). Paul fait cette étape lui-même sur Windows ;
  ne l'écris pas et ne l'automatise pas. `bc250-convert` part d'un dossier de jeu déjà extrait.
- Les règles sudo NOPASSWD restent limitées à une commande exacte sans argument (modèle : `bc250-update`).

## Pistes ouvertes

Voir la fin de `docs/CONTEXTE.md` (services embarqués à ajouter, tests en attente côté Paul).
