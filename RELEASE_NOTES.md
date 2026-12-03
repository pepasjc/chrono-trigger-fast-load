# Chrono Trigger Fast Load 1.0

The PlayStation release of Chrono Trigger is known for its loading: the pause menu alone takes about
5.5 seconds to open. Fast Load 1.0 replaces that menu with one that stays in memory and opens
instantly, and speeds up the rest of the game's loading. It works on a stock PS1 with 2 MB of RAM,
and uses the 8 MB expansion on emulators and MiSTer when it is there.

Video: https://youtu.be/R1N3Guo6xb8

| Transition | Original | Fast Load |
|---|---:|---:|
| Pause menu open | 5.48 s | **instant** |
| Pause menu close | 4.85 s | **instant** |
| Room transition | 3.82 s | **1.28 s** |
| Town → World map | 5.18 s | **2.18 s** |
| World map → Town | 5.67 s | **3.18 s** |

## What it does

- **Instant pause menu.** Equip (with stat previews), Item, Tech, Config and Order, drawn with the
  game's own portraits, font and sounds, all taken from your disc when you patch it. SELECT, or Save
  at a save point or on the world map, opens the original menu for saving.
- **SNES-style music.** A new Music setting in the pause menu's Config: **SNES** (the default)
  gives the music the echo of the Super Nintendo original, **DRY** turns the echo off, and **PSX**
  keeps the PlayStation port's reverb. The choice is saved with your game.
- **Faster loading everywhere.** Towns, the world map, battles, music and sprites are recompressed
  with DEFLATE and decompressed while the CD is still reading, and laid out on the disc to cut seeks.
- **8 MB RAM cache.** With the 8 MB expansion (DuckStation, SwanStation, MiSTer), most areas come
  from a RAM cache after the first visit.
- **USA and Japan.** Final Fantasy Chronicles - Chrono Trigger (USA, SLUS-01363) and Chrono Trigger
  (Japan, SLPS-02430), with the Japanese font in the Japanese menu.

## How to patch

You need your own Redump dump (`.bin`, MODE2/2352):

| Disc | Size | SHA-1 |
|---|---|---|
| Final Fantasy Chronicles - Chrono Trigger (USA) | 547,470,336 bytes | `7cc5ae691eeb92584d74db45be4d971bc6bb3366` |
| Chrono Trigger (Japan) | 610,367,520 bytes | `af9a47c3aaf72581c1d57eb23b52b7124e47d429` |

- **In your browser:** open the web patcher at https://pepasjc.github.io/chrono-trigger-fast-load/ (or the HTML file attached to this release), pick your
  `.bin`, and download the patched image. Nothing is uploaded.
- **With xdelta:** unzip the release and run `apply.bat` (Windows) or `apply.sh` (Linux, macOS)
  next to your `.bin`. The script checks the dump first.

## Tested on

- MiSTer (PSX core, 2 MB and 8 MB), Beetle PSX, SwanStation, and PS2 through OPL (see below).
- Every map in the game was visited on emulator and compared against the unpatched game; every
  party combination fought through all of its techs, dual techs and triple techs.

## Known issues

- **PS2 with POPStarter / OPL:** the game boots and plays, but the pause menu is the original one,
  and the game stutters whenever it loads from the disc (opening a dialog, changing rooms). Use a
  PS1, MiSTer or an emulator for the full patch.

## Fixed during testing

- A rare hang (black screen) after loads: the patch called the BIOS cache
  flush with interrupts on, and an interrupt at the wrong moment left the CPU looping inside the
  BIOS. Seen on MiSTer after New Game; also possible on a real PS1.
- The CHRONO TRIGGER logo was missing from the US title menu.

How it all works: [docs/patch.md](https://github.com/pepasjc/chrono-trigger-fast-load/blob/main/docs/patch.md) and [docs/architecture.md](https://github.com/pepasjc/chrono-trigger-fast-load/blob/main/docs/architecture.md).

Not affiliated with or endorsed by Square Enix. The patch contains no game data.
