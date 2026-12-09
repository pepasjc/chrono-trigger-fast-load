# Chrono Trigger (PlayStation) Fast Load v1.0

[![Chrono Trigger (PlayStation) Fast Load trailer](https://img.youtube.com/vi/R1N3Guo6xb8/maxresdefault.jpg)](https://youtu.be/R1N3Guo6xb8)

A load-time patch for the PlayStation release of Chrono Trigger, USA (`SLUS-01363`, from *Final
Fantasy Chronicles*) and Japan (`SLPS-02430`). The pause menu opens and closes with no loading at
all, and room changes, world map transitions, save/load screens and Time Gate warps load 44% to
93% faster. The patch runs on a stock PS1 with 2 MB of RAM. On emulators and FPGA cores with the
8 MB RAM expansion it uses the extra RAM as a cache.

- **Patch in your browser:** https://pepasjc.github.io/chrono-trigger-fast-load/
- **Download (xdelta patches):** https://github.com/pepasjc/chrono-trigger-fast-load/releases/tag/v1.0
- **Video:** https://youtu.be/R1N3Guo6xb8

## What it does

- **Resident pause menu (NMENU).** In towns, dungeons and on the world map, Triangle opens a native
  PS1 pause menu that stays in RAM, so opening and closing it takes 0 black frames instead of
  about 5.5 s. It has Equip (stat previews with the game's own formulas), Item (Use/Move,
  Organize), Tech (single, dual and triple techs, healing out of battle), Config (battle mode and
  speed, message speed, stereo/mono, cursor memory, music reverb) and Order. Its graphics, fonts
  and tables are taken from your own disc when the patch is applied. Selecting Save, or pressing
  SELECT anywhere in the menu, opens the original menu with the memory card screen.
- **SNES-style music.** A Music setting in the pause menu's Config: **SNES** (the default) gives
  the music an echo set up like the Super Nintendo original, **DRY** turns the echo off, and **PSX**
  keeps the PlayStation port's reverb. The choice is saved with your game (details in
  [docs/patch.md](docs/patch.md#music)).
- **Streamed DEFLATE overlays.** The town, world map, battle and menu programs (`KOK`, `KAZ`,
  `BTL`, `MENU`) are DEFLATE-compressed and decompressed while the sectors are still arriving from
  the CD.
- **Compressed archives.** Map records (`SUBMAP` + `MONSTER`, stored as pairs), music (`CROBGM`),
  character graphics (`PLYRCHR`), `ROM.BIN` and 14 single-load files (`/SDZ.DZ`, 15 on the
  Japanese disc) are compressed per record. Time Gate warps read 7 sectors instead of 95.
- **Disc layout.** Files used together are placed together in front of the map data.
- **CD scheduling.** CD commands are issued as soon as the drive is ready instead of once per
  frame. The drive is paused after 8 idle frames instead of about 3 minutes, so it stays near the
  game's data.
- **Caches.** On 2 MB machines, free VRAM and RAM hold the town overlay, recent map records and the
  music. On 8 MB machines, 6 MB of cache holds the decoded overlays and the archives. Every cached
  copy is verified with a signature before it is used, and read from the disc again if it fails.

How each part works: [docs/architecture.md](docs/architecture.md) (the game),
[docs/patch.md](docs/patch.md) (the patch), [docs/testing.md](docs/testing.md) (the tests).

## Load times

Black frames at 60 fps, USA version.

| Transition | Original | Fast Load v1.0 | Change |
|---|---:|---:|---|
| Pause menu open (town and world map) | 329 f (5.48 s) | 0 f (0.00 s) | -100% |
| Pause menu close (town and world map) | 291 f (4.85 s) | 0 f (0.00 s) | -100% |
| Room transition (`SUBMAP` + `ROM`) | 229 f (3.82 s) | 77 f (1.28 s) | -66% |
| Town to world map | 311 f (5.18 s) | 131 f (2.18 s) | -58% |
| World map to town | 340 f (5.67 s) | 191 f (3.18 s) | -44% |
| Cold boot to loaded save (Beetle PSX) | 654 f (10.90 s) | 407 f (6.78 s) | -38% |
| Cold boot to loaded save (SwanStation) | about 650 f (10.8 s) | 401 f (6.68 s) | -38% |
| Original menu (Save / SELECT), open / close | 329 f / 291 f | 155 f / 150 f | -51% |
| Time Gate warp read (`WARP.BIN`) | 95 sectors | 7 sectors | -93% of the data |

## Pause menu controls

| Button | Action |
|---|---|
| Triangle | open / close the menu |
| D-pad | move between icons, lists, tabs and characters |
| Cross | confirm, use, cast, equip, swap |
| Circle | back / close |
| Square | pick and swap item slots in Item, Use/Move |
| L1 / R1 | change character in the main screen and Equip, change tab in Tech, switch Use/Move and Organize in Item |
| SELECT | open the original menu |

## Where it runs

- **PS1 with 2 MB RAM**: CD-R, PSIO, XStation, and emulators without the RAM expansion.
- **8 MB RAM emulators and FPGA** (DuckStation, SwanStation, MiSTer with the expansion): detected
  automatically. The title menu then shows an `8MB` badge.
- **PS2 with POPStarter / OPL**: boots and plays, with two known issues in 1.0. The pause menu is
  the original one, not the instant menu, and the game stutters whenever it loads from the disc
  (opening a dialog, changing rooms). Use a PS1, a MiSTer or an emulator for the full patch.

## Supported discs

You need your own Redump dump, `.bin` in `MODE2/2352`:

| Region | Redump name | Size | SHA-1 |
|---|---|---:|---|
| USA `SLUS-01363` | Final Fantasy Chronicles - Chrono Trigger (USA) | 547,470,336 bytes | `7cc5ae691eeb92584d74db45be4d971bc6bb3366` |
| Japan `SLPS-02430` | Chrono Trigger (Japan) | 610,367,520 bytes | `af9a47c3aaf72581c1d57eb23b52b7124e47d429` |

Patched results:

| Region | Size | SHA-1 |
|---|---:|---|
| USA | 562,325,568 bytes | `344694cbd2f65303d758eed423f83bb6fdafbbac` |
| Japan | 625,168,656 bytes | `0cfaeddc82036b31d76a43a8c0253735fe8a2b64` |

## Applying the release patch

The release zip (`ct-fastload-v1.0.zip`) has one xdelta patch per region (`ct-fastload-v1.0.xdelta`
for USA, `ct-fastload-jp-v1.0.xdelta` for Japan), `.cue` sheets, and `apply.bat` / `apply.sh`.

- **Easiest:** put your dump next to the scripts and run `apply.bat` (Windows) or `sh apply.sh`
  (Linux/macOS). They check the dump, apply the patch and check the result.
- **By hand**, with xdelta3 or a front-end such as Delta Patcher:

  ```bash
  xdelta3 -d -s "Final Fantasy Chronicles - Chrono Trigger (USA).bin" ct-fastload-v1.0.xdelta "Chrono Trigger (USA) [Fast Load v1.0].bin"
  xdelta3 -d -s "Chrono Trigger (Japan).bin" ct-fastload-jp-v1.0.xdelta "Chrono Trigger (Japan) [Fast Load v1.0].bin"
  ```

  Pair the result with the matching `.cue` from the zip. Converting it to CHD with chdman works
  too.
- **In the browser:** the web patcher (https://pepasjc.github.io/chrono-trigger-fast-load/) builds the patched image in your browser.
  The disc image is never uploaded, and the page contains no game data.

## Source code

This repository has the patch's own code:

| Path | Contents |
|---|---|
| `hooks/` | resident hook blob: loader, streaming inflater, CD scheduling, caches, boot cards (C and MIPS assembly) |
| `nmenu/` | resident pause menu |
| `ram8/` | 8 MB RAM cache module |

The build tools, the web patcher sources and the tests are being reorganized and will be
published here again. The documents below describe them and cite their file paths:

- [docs/architecture.md](docs/architecture.md): how the PlayStation port of the game works.
- [docs/patch.md](docs/patch.md): how the patch works, end to end.
- [docs/testing.md](docs/testing.md): how it was tested.

No game data is in this repository: no disc images, extracted files, graphics, saves or
screenshots.

## Credits

- Patch, tools and patcher: pepa. Follow me @pepasjc.
- Reverse engineering, design and testing were done by hand; AI tools were used for parts of the coding, documentation and troubleshooting.
