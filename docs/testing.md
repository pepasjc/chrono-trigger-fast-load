# How the patch is tested

Testing runs in three automatic layers, driven by `uv run pepa check`, plus longer sweeps and
hardware runs started by hand. The test framework (layers, fixtures, golden values, `pepa doctor`)
comes from [pepa-tools](https://github.com/pepasjc/pepa-tools); see its `docs/testing.md`.

## `pepa check`

```bash
uv run pepa check                    # unit -> build -> scenario, one verdict table
uv run pepa check --fast             # unit + build only
uv run pepa check --strict           # a skipped layer counts as a failure (release gate)
uv run pepa check --update-goldens   # record current values as expected (check them first)
uv run pepa doctor psx               # what is missing for the scenario layer (cores, BIOS)
```

A layer that cannot run is reported as SKIP with its reason. A skip is not a pass.

Recorded values ("goldens") are in `tests/expected.json`: the SHA-1 of the USA and Japan builds
and the outputs of the unit tests on synthetic data. A golden changes only on purpose, after the
new output has been checked. A new build SHA-1 must also go into `EXPECTED_SHA1S` in
`tools/web_plugin.py`, which a unit test enforces.

### Layer 1: unit (`tests/test_unit.py`)

No disc image, no emulator. Synthetic data only.

- MIPS `j`/`jal` encodings used to patch the executable.
- Raw DEFLATE is deterministic and round-trips; Zopfli resources round-trip.
- Tail-split record layout (`pack_tail_split`) and the in-place margin bound (`inplace_margin`).
- `calc_sig` samples every 8th word plus the last word, as in `hooks/vcache.c` and `ram8/ram8.c`.
- `tools/web_plugin.py` expects the SHA-1s recorded for the build.
- Region helpers: executable name mapping and the Japanese kana encoder.
- `tools/prebuilt/` matches the sources in `hooks/`, `nmenu/`, `ram8/` and the boot cards (needs
  the MIPS toolchain). After changing those sources run `uv run python tools/build_prebuilt.py`.
- `bios_flush_cache` writes SR before and after its call to BIOS A0:44, for both regions (the
  FlushCache race, see [patch.md](patch.md#bugs-worth-knowing)).
- The screenshot corruption detectors still catch the real MiSTer bug screenshots.
- `tools/map_sweep.py` map lists, its report against a baseline and its `compare` against the
  unpatched run; `tools/title_soak.py` flags a garbled logo; `tools/map_savecard.py` picks the
  right maps from a sweep; the POPS `.VCD` header matches one known to boot (`tools/make_vcd.py`).
- `tests/test_snesmod.py`: `tools/prebuilt/snesmod.bin` matches `snesmod/`, holds no game data,
  and its table of game addresses matches the hook blob's for both regions.
- `tests/test_save_conv.py`: the save converter round-trips SNES SRAM and every card format.
- `tests/test_run_8mb_child.py`: an 8 MB child that hangs on exit after writing its result is
  killed and its result kept (SwanStation can fault or hang while its process exits).

### Layer 2: build (`tests/test_build.py`)

Needs a Redump dump in `disc/`; skips without it.

- The dump is the Redump image (SHA-1 check).
- The build's SHA-1 is the recorded one.
- Every sector the build changed has valid EDC/ECC.
- The web patcher (the same pipeline under Pyodide) produces the same bytes.
- An xdelta patch made from the dump and the build reproduces the build when applied (needs
  xdelta3).
- `tests/test_deadslots.py`: no code on the disc (executable, overlays raw and decompressed)
  calls a function entry inside a dead-code slot the hook blob reuses, USA and Japan.

The first four checks also run for the Japanese disc (`disc/Chrono Trigger (Japan).bin`) when it
is present.

### Layer 3: scenario (`tests/test_scenario_*.py`)

Each scenario test runs one of the emulator routes below in its own process (libretro cores keep
state across loads) and checks its summary line. Beetle PSX (`mednafen_psx`) stands for a 2 MB
PS1. SwanStation always runs with the 8 MB expansion (`tools/emu.py`). Cores and BIOS come from
the pepa configuration.

Most US routes start from two memory cards that are local game data and not in the repository:
`work/mister_v03.mcd` (a 600 A.D. save next to the Cathedral) and `work/card.mcd` (a late-game
save with the full party). Without them those tests skip. The Japanese routes start from New Game
and need only the cores.

| Test file | Runs | Checks |
|---|---|---|
| `test_scenario_2mb.py` | `regress.py --2mb`, `prerelease_check.py --ext2` | 2 MB route (below); Extras mode and the full-party save |
| `test_scenario_8mb.py` | `regress.py --8mb`, `prerelease_check.py --ext8` | 8 MB route; NMENU on 8 maps including Mt. Denadoro |
| `test_scenario_audit.py` | `audit.py --static --archives --vram --sound --spots`, `audit.py --vram496 --maps` | RAM/VRAM audits, all 496 maps |
| `test_scenario_menu_fixes.py` | `test_v10_fixes.py`, `test_v11_fixes.py`, `test_v11_save.py` | the eight 1.0 menu fixes; Config follows the original (issue #3); Save from the pause menu writes the same card as the original menu |
| `test_scenario_cache_sig.py` | `test_cache_sig.py`, `test_cache_sig.py --8mb` | a corrupted cached word is detected and the data comes from the disc |
| `test_scenario_battle.py` | `battle_sweep.py --only 0,2,4` | one party through every tech and battle items |
| `test_scenario_map_sweep.py` | `map_sweep.py emu` on 9 maps | towns, dungeons and a world map load cleanly |
| `test_scenario_map_savecard.py` | `map_savecard.py --maps 0x0c5,0x001 --verify` | saves made with a forced map id load into that map |
| `test_scenario_jp.py` | `test_jp.py --2mb`, `test_jp.py --8mb` | the Japanese build on both machines |
| `test_scenario_bios.py` | `bios_boot.py` | boot past the cards on OpenBIOS, the PS3 BIOS and SCPH-7001 (issue #2) |
| `test_scenario_saveconv.py` | `test_saveconv_live.py` | saves converted from the SNES load in Beetle PSX |
| `test_scenario_snesaudio.py` | `snesaudio/snesref.py compare`, `playbytes`, `test_snesaudio_live.py`, `test_bedroom_music.py` | SNES sound bank, live playback, music changes in the Cathedral and in Crono's bedroom on both 8 MB builds |
| `test_scenario_snes_load.py` | `test_snes_load.py` | SNES music mode loads a room as fast as PSX mode (song read-ahead) |
| `test_scenario_extras.py` | `test_extras.py` | Extras → Theater plays a movie, USA and Japan |
| `test_scenario_trapslots.py` | `trap_slots.py` | on the stock disc, no function the hook blob overwrites runs (traps, SwanStation) |
| `test_scenario_release_states.py` | `make_release_states.py` | the release screenshot route reaches every screen |

## Emulator routes

All of these run on the build in `build/` and can be started directly with `uv run python
tools/<name>.py`.

**`tools/regress.py --2mb | --8mb | --all`**: the main regression route. It covers the title badge
(`FAST LOAD 1.1`, and `8MB` only on 8 MB), the dialog border on the New Game dialog, NMENU on
several maps with all six screens (CLUT area and wallpaper not overwritten, atlas restored), a
battle, NMENU, a second battle and techs (battle VRAM cache, MONSTER.DAT exact), a memory card
save through the original MENU.BIN followed by a cold reboot and load, and on 8 MB the RAM8 cache
and timing captures.

**`tools/audit.py`**: release checks on the built image.

| Flag | Checks |
|---|---|
| `--static` | static MIPS pointer audit of the executable and overlays |
| `--archives` | every compressed record decodes byte for byte, with its in-place margin |
| `--vram` | the VRAM cache rectangles do not collide with game data in the saved states |
| `--vram496` | the same over all 496 maps |
| `--sound` | all 108 music records and the sound bank loads, live |
| `--maps` | all 496 maps live: heap ceiling, RES_PACK, NMENU, no crash |
| `--spots` | Cathedral organ, doors and battle; the Lavos song; the MENU.BIN fallback |

**`tools/prerelease_check.py`**: the full pre-release run: both audits, both regress modes,
`test_v10_fixes.py`, the extended 2 MB (`--ext2`) and 8 MB (`--ext8`) edge cases, and a hash
comparison between the build, the CHD and the deployed copy (`CT_DEPLOY_BIN`, skipped when not
configured).

**`tools/test_v10_fixes.py`**: the fixes made in the 1.0 review, each as a check. The world map
pause menu stays inside the hook stack. Double Cure charges both casters. A KO'd caster cannot
heal. Order reloads the leader's sprite in towns and the leader's graphics on the world map. Equip
has no empty-slot entry. An equip swap is refused when the old item does not fit in the
inventory. MegaElixir does not revive.

**`tools/test_cache_sig.py [--8mb]`**: corrupts one word of a cached copy (resident NMENU on
2 MB, the RAM8 KOK overlay cache on 8 MB) at an index the old 1-in-64 sampling never read, and
checks the game still gets the right data.

**`tools/test_jp.py --2mb | --8mb`**: Japanese build. 2 MB: boot cards, title, New Game to Crono's
bedroom, the Japanese NMENU screens, clean close, SELECT to MENU.BIN. 8 MB: RAM8 activation,
title, New Game to the bedroom.

## Sweeps

### Every map: `tools/map_sweep.py`

```bash
uv run python tools/map_sweep.py emu    [--maps 0x000-0x1f7] [--tag NAME]      # Beetle PSX, patched
uv run python tools/map_sweep.py orig   [--tag orig]                          # Beetle PSX, unpatched disc
uv run python tools/map_sweep.py mister [--tag NAME] [--ram8] [--jp] [--host user@addr] [--life SECONDS]
uv run python tools/map_sweep.py report  --tag NAME [--baseline emu]
uv run python tools/map_sweep.py compare --ref orig --tags emu,mister_2mb,mister_8mb
```

The sweep visits every map id from 0x000 to 0x1F7. It starts from the Cathedral save (Japan: New
Game, Crono's bedroom), maxes the party (level 99, HP 999, MP 99, stats at their caps, all techs;
`max_party_writes`) so story fights the warps land in are won, and then writes the field exit
request (0x8002E112..0x8002E117: map, x, y, 0, 0x80) for each map in turn. A map that does not load
(story-gated, or a scene that takes control away) is retried from the start save. On the MiSTer a
stuck game is reloaded from the CHD.

Per map it records: reached (map id), alive (the VSync counter advancing), RES_PACK intact, a
screenshot through the corruption detectors (vertical stripes, dialog border speckles), and NMENU
opened and closed. Results go to `shots/sweep_<tag>/results.json` with the screenshots.

- `report` draws a sheet with failures first. With `--baseline`, a detector hit only counts when
  the emulator run did not show it too.
- `orig` runs the unpatched disc: the reference for what each map looks like without the patch.
- `compare` checks every map the `orig` run reached against each listed run (reached too, and
  screenshot difference) and draws a side-by-side sheet of the maps that differ or were not
  reached.
- A map left unreached in the chain is re-run alone (`--maps`, with `SWEEP_TIMEOUT=1500`) before
  it is called a difference.

### Battles: `tools/battle_sweep.py`

```bash
uv run python tools/battle_sweep.py [--parties cover|all] [--tag NAME] [--only 0,2,4]
```

From the Cathedral save, the fight with Diablos in room 0x82 is started with a chosen trio. Every
tech is learned, and HP and MP are refilled each turn. The enemies are held at 30000 HP until each
character has gone through its single techs, then the dual and triple techs the party can do, then
a few battle items. Then the enemies are set to 1 HP and the party finishes the fight. Per battle:
every turn's menu came up, MP was actually spent, the field came back, RES_PACK is intact, the
post-battle screenshot passes the detectors, and NMENU opens and closes after the fight. `cover`
runs 7 trios (each character in each slot once), `all` runs all 35.

### Memory cards for checking maps by hand: `tools/map_savecard.py`

```bash
uv run python tools/map_savecard.py --maps 0xc5,0x139 --out work/mapcheck_1.mcd
uv run python tools/map_savecard.py --from-sweep mister_2mb --out work/mapcheck.mcd [--verify]
```

Makes memory cards with one save per map (14 per card, block 1 keeps the Cathedral save). Each save
is made through the game's own MENU.BIN save screen while the current-map word and the save point
flag are held, so loading it enters that map and runs its entry script. The party is maxed first.
`--from-sweep` takes the maps a sweep failed (except failures that were only a dialog box hit).
`--verify` boots each card and checks every block loads into its map.

### Title screen soak: `tools/title_soak.py`

```bash
uv run python tools/title_soak.py ref
uv run python tools/title_soak.py mister [--ram8] [--n 30]
```

Cold-loads the game on the MiSTer N times, goes through the boot cards and intro, and compares
the title logo with an emulator reference. It was written after a single report of a garbled title
logo on 8 MB, which has not been reproduced on cold loads.

## Hardware

**MiSTer.** The `PSX_Debug` core (`psx_dbg`) gives live RAM peek and poke, which the MiSTer modes
of the tools above use through `pepa.hw.mister`. The CHD is pushed to the MiSTer first
(`pepa.hw.mister.push`). The host comes from `--host` or `MISTER_HOST` (pepa configuration or the
git-ignored `local_paths.json`).

```bash
uv run python tools/mister_test.py --status                # is the MiSTer idle (read-only)
uv run python tools/mister_test.py --tag v11_2mb           # hardware route
uv run python tools/mister_test.py --selftest-detectors    # detectors on saved screenshots
```

The `mister_test.py` route loads the Cathedral save from the title. It enters the Cathedral, opens
and closes NMENU, plays the organ and opens the hidden door, fights Diablos and a second battle,
and opens NMENU again after the fights. On PSX_Debug it checks that the battle program loads
and the field program returns for each fight. The first victory screenshot must show the
experience message. The enemy HP box has the same border and shorter text. The 2 MB emulator
test replays the walk with zero and six extra frames of Up at the door.
Screenshots at each step go through the stripe, grey-tile
and dialog-border detectors and are compared with the pre-battle frames. `--core psx_stock` runs
on the stock core. Long MiSTer runs (`map_sweep.py mister`, overnight) have a watchdog (`--life`,
12 h by default).

**PSIO and real PS1.** No automatic route. Checked by playing.

**PS2 with POPStarter / OPL.** `tools/make_vcd.py` builds a POPS `.VCD` and the OPL Apps entry
from the patched `.bin`. On POPS the patch turns off overlay and SDZ streaming (see
[patch.md](patch.md#ps2-popstarter--opl)). The known issues there are listed in the README.

## What stays manual

Image quality on real hardware, audio, and anything an emulator route cannot reach. The README
and the release notes list the known issues. A map the MiSTer sweep flags gets a memory card from
`map_savecard.py` so it can be checked by hand on the console.
