# BC-250 Launcher

A controller-only gaming session for the **AMD BC-250** (Cyan Skillfish APU) on **CachyOS** / Arch: a fullscreen,
Steam Deck-style launcher running in its own lightweight Wayland session (labwc). It brings together PS5 games
(**KytyPS5 Native**), the **Steam** library and Big Picture, **Epic / GOG / Amazon** games installed with Heroic,
**emulated** games (PS4, PS3, PS2, PS1, PSP, GameCube, Wii, Wii U, Switch, Switch 2) and desktop apps, all driven
with a gamepad.

(Formerly "Kyty minimal". Version française : [LISEZMOI.md](LISEZMOI.md).)

- English and French interface (follows `LANG`, or Settings > Language).
- Any controller: PlayStation, Xbox, Nintendo or generic button prompts.
- 720p, 1080p and 4K, with TV overscan margins.
- Nothing system-wide is changed: no GRUB, PAM or service edits.

## Install

Pick **one** of the two methods (`install.sh` refuses to run while the package is installed).

### Arch package (recommended for new installs)

```
git clone https://github.com/polbourgui/bc250-launcher
cd bc250-launcher/packaging
makepkg -si
```

`makepkg` fetches the repository from GitHub. To build your local clone instead (committed changes only):
`BC250_REPO="git+file://$(realpath ..)" makepkg -si` (fish: `env BC250_REPO=git+file://(realpath ..) makepkg -si`).

The `bc250-launcher-git` package installs:

| Path | What |
| --- | --- |
| `/usr/bin/bc250-launcher` | the launcher (code in `/usr/lib/bc250-launcher/`) |
| `/usr/bin/bc250-launcher-session` | the login session: labwc with its own configuration |
| `/usr/share/wayland-sessions/bc250-launcher.desktop` | the "BC-250 Launcher" entry of your display manager |
| `/usr/share/bc250-launcher/` | default labwc config, portal config, example theme and snippet, sudo rule example |
| `/usr/bin/bc250-handoff`, `bc250-steam-shortcuts`, `bc250-add-shortcut` | Steam integration tools |
| `/usr/bin/bc250-convert`, `bc250-convert-hook` | game folder → `.zar` → `.lz4.zar` (Transmission hook) |
| `/usr/bin/bc250-update` | full `pacman -Syu`, started from the launcher |

At first login, `bc250-launcher-session` copies the default configuration to `~/.config/bc250-launcher/` (never over
existing files). The keyboard layout of the session is set in `~/.config/bc250-launcher/labwc/environment`
(`XKB_DEFAULT_LAYOUT`, `fr` by default: change it to yours).

**Updates from the controller** (Settings > Updates) need one sudo rule, for your user and that exact command only.
The package does not add it; to enable it:

```
echo "$USER ALL=(root) NOPASSWD: /usr/bin/bc250-update" | sudo tee /etc/sudoers.d/bc250-update
sudo chmod 440 /etc/sudoers.d/bc250-update; sudo visudo -c
```

Optional packages: `kytyps5-native-git` (PS5), `zarchive` (bc250-convert), `steam`, `heroic-games-launcher-bin`,
`gamescope`, `mangohud`, `wireplumber`, `bc250-control-center-git`, `polkit-kde-agent`, `obs-studio`, `snapper`.

Remove: `sudo pacman -R bc250-launcher-git` (run `bc250-steam-shortcuts --undo` first, with Steam closed, if you used it).

### install.sh (from a clone, into /usr/local)

```
git clone https://github.com/polbourgui/bc250-launcher ~/bc250-launcher
cd ~/bc250-launcher; bash install.sh
```

Installs the dependencies with pacman, copies everything to `/usr/local`, adds the sudo rule for `bc250-update`,
keeps the old `kyty-*` names as links (Steam shortcuts and Transmission keep working) and copies the settings of a
previous "Kyty minimal" install. Update: `git pull; bash install.sh`. Remove: `bash uninstall.sh`.

Switching from `install.sh` to the package: with Steam closed, `bash uninstall.sh --keep-config`, then `makepkg -si`,
then `bc250-steam-shortcuts`. The PS5 shortcuts then point to `/usr/bin/bc250-handoff`, which gives them a new Steam ID
(custom artwork and Steam's own play time start over; the launcher's play time is kept).

Then log out and pick **BC-250 Launcher** on the login screen. Once it works, you can set it as the automatic login
session.

## Using it

**Sidebar**: Home, Library, Captures, Settings, BC-250.

- **Home**: "Resume" card (last game played, play time, last save title) and recent games.
- **Library**: every game and app, with filters (All, PS5, Steam, Epic / GOG, each emulated platform, Apps).
- **Captures**: screenshots, fullscreen viewer, deletion.
- **Settings**: OBS, start screen, theme and customization, language, buttons, TV margin, animations, screen blanking,
  updates, storage, game folders, apps, non-Steam shortcuts, emulator choice, desktop, restart, power off.
- **Game page**: Play button, play time; tabs Overview, Captures, Emulator, Patches, Gamescope, Images, Log.
- **Log** (stability log, game page): every session started from the launcher, with its length, how it ended
  (quit or ended by the game), GPU errors from the kernel log during the session (page faults, timeouts, resets),
  crash of the game process, kernel (BC-250 or generic), Kyty version and active patches; 20 sessions per game in
  `~/.local/share/bc250-launcher/stability.json`.
- **Quick access** (Options / Start): Decky-style side panel.
- **BC-250**: read-only hardware page (see below).

| Action | Controller | Keyboard |
| --- | --- | --- |
| Navigate | D-pad / left stick | Arrows |
| Select / open | A (Cross) | Enter |
| Back | B (Circle) | Esc |
| Play directly | Y (Triangle) | Y |
| Delete a capture | X (Square) | X |
| Tabs, filters | L1 / R1 | Q / E |
| Quick access | Options / Start | Tab |
| Screenshot in a PS5 game | Create / View (short press) | — |
| Quit the running PS5 game | Hold Guide + Create 2 s | — |
| Close a Steam game, emulator or app | Hold Guide + Select 2 s | — |
| On-screen keyboard (in an app) | Guide + Y | — |

Play time is counted for games started from the launcher or from Big Picture, saved every 30 s in
`~/.local/share/bc250-launcher/stats.json`.

## Sources

- **PS5 (KytyPS5 Native)**: `.lz4.zar` games in `~/Games/PS5` (and `~/Jeux/PS5`), started with `kytyps5-run`. Per-game
  emulator settings and patches are written to `~/.config/KytyPS5-Native/`, the same files the Kyty tools use (a
  single backup `*.bak-bc250-launcher` is kept).
- **Steam**: installed games with their Steam artwork, started through Big Picture; a Steam tile opens Big Picture.
  The session opens on the launcher by default; it can open on Big Picture instead (Settings > Start screen: Steam): PS5 shortcuts in Steam then go through
  `bc250-handoff`, which closes Steam, lets the launcher start the game and reopens Big Picture afterwards
  (`bc250-steam-shortcuts` converts the shortcuts, Steam closed; `--undo` reverts).
- **Heroic** (Epic, GOG, Amazon, sideloaded): installed games, native or Flatpak, started with `heroic --no-gui`.
- **Emulators**: put games in `~/Games/<Platform>` (`PS4`, `PS3`, `PS2`, `PS1`, `PSP`, `GameCube`, `Wii`, `WiiU`,
  `Switch`, `Switch2`). Supported emulators: shadPS4, RPCS3, PCSX2, DuckStation, PPSSPP, Dolphin, Cemu, Eden,
  Ryujinx, Lichii (package or Flatpak). The launcher installs no emulator and ships no BIOS, keys or firmware.
- **Apps**: any installed `.desktop` app can get a tile (Settings > Apps); Firefox, VacuumTube, Kodi, OBS Studio and
  BC250 Control Center by default.
  **On-screen keyboard**: Guide + Y in an app (Firefox…) shows a controller-driven keyboard at the bottom of the
  screen (A type, X delete, Y space, L1 shift, R1 symbols and accents, Start Enter, B close). Keys are sent with
  `wtype` (package `wtype`); the keyboard window never takes focus (XWayland override-redirect).

Folders can be changed in `~/.config/bc250-launcher/config.json`, e.g. `"dirs": {"emu.ps2": ["~/Games/PS2"]}`.

**Artwork**: games without images get a platform-coloured tile; with a free **SteamGridDB** API key in
`~/.config/steamgriddb_api_key` (or `SGDB_API_KEY`), covers and backgrounds are downloaded in the background. Your own
images go in `~/.local/share/bc250-launcher/artwork/<id>/grid.png` and `hero.png`.

**gamescope** (optional, per game, off by default): render resolution, FSR / NIS / integer scaling, frame limit,
MangoHud. The BC-250 has little VRAM, so test before enabling it for everything.

## BC-250 page

Read-only: temperatures (CPU, GPU and CPU VRMs, SSD, fan), power draw, GPU load and VRAM, kernel, GPU governor and
services, Kyty / Mesa / Control Center versions, GPU faults since boot, audio output and volume (`wpctl`), and a
button to turn the screen off. Hardware tuning is left to **BC250 Control Center** (`bc250-control-center-git`),
opened from this page. A warning is shown if the `linux-cachyos-bc250` kernel is installed but not running, or if the
kernel rejects the `amdgpu.bc250_*` parameters.

## Themes and customization

Like CSS Loader on the Steam Deck: a colour **theme** plus stackable **snippets** in Settings > Customization (live
preview): corner radius, boxed covers, cover size, hidden captions, larger text, background, cleaner sidebar,
selection style, accent colour. Your own themes go in `~/.config/bc250-launcher/themes/*.json` and your own snippets
in `~/.config/bc250-launcher/snippets/*.json` (see the installed examples and [LISEZMOI.md](LISEZMOI.md) for the
variables).

## Troubleshooting

- Launcher log: `~/.cache/bc250-launcher/launcher.log` (the session restarts the launcher if it crashes).
- Restart the launcher: `pkill -HUP -f 'bin/bc250-launcher$'` (not plain `pkill`: a clean exit ends the restart loop).
- Quit a game remotely: `pkill -x kyty_emulator` over SSH.
- Back to the desktop: Settings > KDE desktop, or `loginctl terminate-user $USER` over SSH.
- Stutter in every PS5 game after a kernel update: check `uname -r` ends with `-bc250` (GRUB may boot the generic
  kernel); see [docs/CONTEXTE.md](docs/CONTEXTE.md) (French).

## Development

- Tests without the hardware: `tests/setup-cloud.sh`, then `tests/run_all.sh` (logic tests, package build check and
  PNG renders of every screen in `tests/out/`).
- Code layout and rules: [CLAUDE.md](CLAUDE.md); roadmap: [docs/PLAN-bc250-launcher.md](docs/PLAN-bc250-launcher.md);
  hardware notes and history: [docs/CONTEXTE.md](docs/CONTEXTE.md) (French).
- UI strings are written in French and translated in `bc250_launcher/i18n/en.json`
  (`python3 -m bc250_launcher.i18n.keys en` lists missing translations).

Out of scope: decrypting or extracting PS5 packages (`.pkg`).

License: [MIT](LICENSE).
