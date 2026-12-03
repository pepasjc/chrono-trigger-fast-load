# How the PlayStation Chrono Trigger works

This page describes the parts of the original game that the Fast Load patch depends on: memory
layout, executable and overlays, disc files, the CD loading path, and the differences between the
USA (SLUS-01363, from *Final Fantasy Chronicles*) and Japan (SLPS-02430) releases. Everything here
comes from the patch sources and tools in this repository; file paths are given so you can check
each point. Addresses are for the USA executable unless marked JP.

For how the patch changes all of this, see [patch.md](patch.md).

## A SNES game running on the R3000A

The PlayStation version is TOSE's port of the SNES game. Most of the game logic is SNES code
recompiled or emulated on the R3000A, and the code still keeps SNES-shaped state in PS1 RAM. The
places the patch touches show this directly:

- SNES block moves (the 65816 `MVN`/`MVP` instructions) are helper functions taking a source bank,
  a destination bank and pointers to the emulated X, Y and A registers. The bank byte becomes
  bits 16..23 of a KSEG0 address (`hooks/fast.c`, `fast_mvn` at 0x8003B404, `fast_mvp` at
  0x8003B49C).
- Graphics arrive in SNES 4bpp bitplane format and are converted to PS1 packed 4bpp tiles at
  run time (0x80038580; `fast_conv4bpp` in `hooks/fast.c`).
- The SNES game's own LZ decompressor survives inside each overlay (KOK 0x8010361C, KAZ
  0x800D8104, MENU 0x800D1EE4, BTL 0x800DE794), reading its parameters from a WRAM block at
  0x8002E300 (`fast_snes_lz` in `hooks/fast.c`).
- Controller state is kept in SNES-style pad buffers at 0x8002E0F0..0x8002E0FB and a copy of the
  SNES `$4218` joypad latch at 0x80032218 (end of `nmenu_main` in `nmenu/nmenu.c`).
- The world map keeps a SNES VRAM buffer in main RAM (0x80089902, `tools/test_v10_fixes.py`).

## Memory map

### SNES WRAM mirror

SNES WRAM bank `7E` is mirrored at 0x8001E000, so SNES `7E:xxxx` is at `0x8001E000 + xxxx`. The
NMENU source calls this `WRAM2(x)`; the following 64 KB, at 0x8002E000, is `WRAM0(x) =
0x8002E000 + x` (`nmenu/nmenu.c`).

Locations the patch and its tools use:

| Address | What | Source |
|---|---|---|
| 0x80020400 | inventory item ids (256) | `INV_ID` in `nmenu/nmenu.c` |
| 0x80020500 | inventory quantities (256) | `INV_QTY` |
| 0x80020600 | character records, 7 x 0x50 bytes | `CHAR_BASE`, `cptr()` |
| 0x80020830 | single-tech level per character | `TECH_LV` |
| 0x8002083E | dual-tech bits | `DUAL_BITS` |
| 0x8002084D | triple-tech bits | `TRIPLE_BITS` |
| 0x80020980 | party: three slots of character ids (an id of 7 or more means empty) | `PARTY_SLOT`, `party_count()` |
| 0x8002098F | music echo mode (2 bits, saved with the game; used by the patch) | `CFG_MUSIC` |
| 0x80020990 | config flags: battle speed (bits 0..2), mono (bit 3), cursor memory (bit 5), wait mode (bit 7) | `CFG_FLAGS` |
| 0x80020991 | message speed (bits 0..2) | `CFG_MSG` |
| 0x80020C23 | character names, 6 bytes each | `CHAR_NAMES` |
| 0x80020C53 | gold | `GOLD_PTR` |
| 0x8002E100 | current map id (u16) | `tools/map_sweep.py`, `nmenu/nmenu.c` |
| 0x8002E112..0x8002E117 | field exit request: map (u16), x, y, 0, 0x80 | end of `nmenu_main`; `tools/map_sweep.py` |
| 0x8002E400 | play time: frames, seconds, minutes (2), hours (2) | `PLAY_TIME` |
| 0x8002F803 / 0x8002F883 | party leader's tile x / y on the field | end of `nmenu_main` |

Writing the exit request is the same request a door makes: the field loads that map at that
tile. NMENU uses it to reload the current map after the party leader changes, and
`tools/map_sweep.py` uses it to warp to every map.

Other game state used by the patch: the save point flag (0x800101CF bit 7) and three flags at
0x8002E294 / 0x8002E299 / 0x8002E29E (bit 6), which together decide whether Save is allowed
(`can_save_or_shelter` in `nmenu/nmenu.c`); a byte at 0x8002E407 that is non-zero while the
town fades out to the original menu, and 0x8002E27C, which is 5 when the world map pause is the
Triangle pause rather than a party switch (`hooks/start.S`).

### Character records

Seven records of 0x50 bytes at 0x80020600 + cid * 0x50 (cid 0..6). The fields read and written by
`calc_char_stats` and the item/tech code in `nmenu/nmenu.c`:

| Offset | Size | Field |
|---|---|---|
| +0x03 | u16 | HP |
| +0x05 | u16 | base max HP |
| +0x07 | u16 | MP |
| +0x09 | u16 | max MP |
| +0x0B..+0x11 | u8 x 7 | base power, stamina, speed, magic, hit, evade, magic defense |
| +0x12 | u8 | level |
| +0x27 | u8 | helmet item id |
| +0x28 | u8 | armor item id |
| +0x29 | u8 | weapon item id |
| +0x2A | u8 | accessory item id |
| +0x36..+0x3C | u8 x 7 | the seven stats with equipment applied |
| +0x3D | u8 | attack |
| +0x3E | u8 | defense |
| +0x3F | u16 | max HP with equipment |

Item id ranges used for equipment: weapons below 0x5B, armor 0x5B..0x7B, helmets 0x7C..0x94,
accessories 0x95..0xBC. The battle overlay reuses bytes +0x3D..+0x40 as scratch, which is why the
original menu, and NMENU, recompute the derived stats every time the menu opens (comment at the
start of `nmenu_main`).

### Battle stat blocks

In battle, the combatants have stat blocks of 0x80 bytes at 0x80023E30 + 0x80 * n: +0 HP, +2 max
HP, +4 MP. Blocks 0..2 are the party, 3..10 the enemies (`tools/battle_sweep.py`).

### Executable and overlay area

| Range (USA) | What |
|---|---|
| 0x80034500 | load address of the executable text (`EXE_BASE` in `tools/iso.py`) |
| 0x80062D00 | end of the executable image on the disc (`TEXT_END` in `tools/hooks_build.py`) |
| 0x80062D00..0x8009FC30 | BSS, zeroed by the entry code (0x80035EC0) |
| 0x80099F30..0x8009E338 | PsyQ debug-font buffers inside the BSS; `FntOpen` is never called, so they stay unused (`hooks/hooks.c` header) |
| 0x8009FC30 | overlay code area (the pointer at 0x80034758; `STREAM` comment in `tools/build.py`) |
| 0x800A0000 | where the tools sample overlay code to tell which overlay is resident (`OVL` in `tools/battle_sweep.py`) |
| 0x801EC000..0x801FA97E | the sound engine's data, per the comments in `hooks/hooks.c` and `tools/hooks_build.py` |
| 0x1F800000 | the 1 KB scratchpad; the world map overlay runs with its stack there (`hooks/start.S`) |

The game's global pointer is 0x8006258C (JP 0x80064790); the CD layer keeps its state at fixed
offsets from it (see below).

The program is split into overlays loaded into the overlay area:

| File | Role |
|---|---|
| `/GAME1/KOK.BIN` | towns and dungeons (the field) |
| `/GAME1/KAZ.BIN` | world map |
| `/GAME1/BTL.BIN` | battle |
| `/GAME1/MENU.BIN` | pause menu (status, equipment, items, techs, config, save) |
| `/GAME2/*.BIN` | other modes, for example the Time Gate warp (`WARP.BIN`) and the memory card screens (`MC_READ`, `MC_WRITE`, `MC_SYSTM`); `MC_READ.BIN` also draws the title menu (comment on `hook_title_badge` in `hooks/hooks.c`) |

An overlay file is a series of LZ16 blobs, each starting on a 2 KB boundary (`tools/blobs.py`).
The game loads the whole file into a "footprint" buffer, then decodes the blobs one by one: blob 0
into the overlay code area, the others to data addresses. The load sites the patch knows, with
their footprint address and blob destinations, are the `STREAM` / `STREAM_JP` tables in
`tools/build.py`, for example KOK.BIN loaded at 0x8010B800 with blob 0 to 0x8009FC30 and blob 1
to 0x80123000. KAZ.BIN and MENU.BIN each have two load sites. KOK.BIN is also read partially
(at 0x8003A058).

## Disc files

The executable does not find its files through ISO9660. It has its own file table (US 0x800589DC,
87 entries; JP 0x8005AE30, 71 entries), each entry 0x28 bytes: a 32-byte name, a pointer to the
file's MSF and a sector count (`FileEnt` in `hooks/game.h`, `table_names` / `patch_table` in
`tools/iso.py`). Names are the path with `/` and `.` replaced by `_`, for example
`GAME1_MENU_BIN`; the Japanese executable's own entry is `MAIN_EXE`. Only the BIOS uses ISO9660
(`SYSTEM.CNF` points at the executable).

The patch refers to entries by index (`IDX_*` in `hooks/hooks.c`):

| Index (US / JP) | File | Structure |
|---|---|---|
| 2 | `/ROM.BIN` | 4 MB, read as 64 records of 32 sectors (64 KB); `tools/audit.py` calls them ROM banks |
| 4 | `/GAME1/BTL.BIN` | battle overlay |
| 6 | `/GAME1/KOK.BIN` | field overlay |
| 8 | `/GAME1/PLYRCHR.BIN` | party character graphics: 7 records of 24 sectors (48 KB) |
| 9 | `/GAME1/KAZ.BIN` | world map overlay |
| 11 | `/GAME1/MENU.BIN` | pause menu overlay |
| 29 / 28 | `/DATA/SUBMAP.DAT` | 496 per-map records of 22 sectors |
| 30 / 29 | `/DATA/MONSTER.DAT` | 496 per-map records of 23 sectors, directly after SUBMAP.DAT |
| 33 / 32 | `/SND/CROBGM.BIN` | music: 108 records of 10 sectors (20 KB), one per song |

On every map change the game reads one SUBMAP record and one MONSTER record. On every music change
it reads one CROBGM record. Record sizes and counts are asserted in `build_archives` in
`tools/build.py`.

Other files that matter to the patch: `/VRAMBIN.BIN` and the `/BIN` boot files, the small TIM
images in `/IMAI` (fonts, window graphics, battle graphics; listed as `TINY` and `EMBED` in
`tools/build.py`), and a few files that only the table references and whose contents duplicate
data inside other files (`EVICT` in `tools/build.py`: `YANBIN6`, `K_NEW3`, `KAZ_ROM`, `LX01.SAV`,
`JWKBIN`, `SUGIDAT`).

### LZ16

The game's general decompressor (0x80047044, JP 0x80046FE0) works on 16-bit units
(`tools/lz16.py`): a u32 output size, then items, with a u16 control word every 8 items. A set bit
is a literal halfword; a clear bit is a back-reference halfword `v` with distance `v >> 5`
halfwords and length `(v & 31) + 2` halfwords. Overlays, and the NMENU tables built from
MENU.BIN, use it.

## The CD loading path

All file loads go through one function, `load(name, dst, nsect, offset, wait)` at 0x8003B7E8
(JP 0x8003B784), which the patch replaces (`hook_load` in `hooks/hooks.c`). It normalizes the name
(0x8003B788), looks it up in the file table, and queues a read. `nsect <= 0` means the whole file
(the offset is then ignored); otherwise `nsect` sectors are read starting `offset` sectors into the
file. A null `dst` allocates the buffer (0x80056D64). With `wait` set, it then blocks until the
drive is idle.

The game's CD layer (addresses in `hooks/game.h` and the `#define`s at the top of `hooks/hooks.c`):

- **Command queue.** `cdq_pause` (0x8003D180) and `cdq_read` (0x8003D3DC) add commands to a ring at
  `gp+0x64` with its head at `gp+0x1AC`; both return -1 while the queue is full.
- **Dispatcher.** The queue dispatcher (0x8003DAA0) runs only from the VSync callback. Every queued
  command (pause, setmode, setloc, read) therefore waits for the next vertical blank after the
  drive finished the previous one. It calls blocking libcd functions, so it must never run inside
  the CD interrupt; a flag at 0x8005A5DE says the callback is running.
- **Sector pointer.** Sectors are written to the address at `gp+0x1C8`, which advances as data
  arrives. The patch watches it to know how much of a file is already in RAM.
- **Read watchdog.** A counter at `gp+0x198` goes up by one per dispatcher call while no sector has
  arrived, and raises an error at 300 (5 s at 60 Hz).
- **Busy test.** 0x8003C1A8 reports whether the drive still has work.
- **Wait loops.** 0x8003BB74 is the wait after a load: `while (busy) { VSync(0); frame_service(); }
  VSync(0);`, where `frame_service` (0x8003FE10) is the game's per-frame service. A second variant
  at 0x8003BB34 skips the service call. The frame wait at 0x8005178C spins on the VSync counter
  (0x8005B6A4) with a timeout. The patch replaces all three (see `hook_wait`, `hook_wait2` and
  `hook_vwait`).
- **Drive idle timer.** After 0x2A31 idle frames (about 3 minutes) the drive is paused (the
  instruction at 0x8003FE40 that the patch changes, `tools/hooks_build.py`). Until then the drive
  keeps reading ahead across the disc.

## Why the original is slow

- Overlays are read whole into RAM and only then decoded, so the CPU waits for the CD and the CD
  waits for nothing.
- Each CD command waits for the next vertical blank before it is issued.
- Opening the pause menu loads MENU.BIN (634 KB on the US disc), and closing it brings the field
  back. In the original this takes 329 black frames (5.48 s) to open and 291 (4.85 s) to close, in
  towns and on the world map (`README.md`).
- Every room change reads a SUBMAP record and a MONSTER record (45 sectors) and ROM.BIN records,
  plus a CROBGM record when the music changes: 229 black frames (3.82 s) per room transition in
  the original (`README.md`).
- Files used together are not stored together: the hot overlays, the map data and the many small
  TIM files sit apart, and table-only duplicate files sit between them (`EVICT` and `TINY` in
  `tools/build.py`).

## USA and Japan

Both releases have the same overall design and most of the same files. The patch handles the
differences with `REGION_JP` blocks in `hooks/`, `nmenu/`, and the region tables in
`tools/build.py` (`_rcfg`), `tools/hooks_build.py` (`REGION_CFG`), `tools/iso.py` (`REGIONS`) and
`tools/bootcards.py`. The region is detected from the executable's name on the disc
(`detect_region` in `tools/iso.py`).

| | USA (SLUS-01363) | Japan (SLPS-02430) |
|---|---|---|
| Executable | `/SLUS_013.63` | `/SLPS_024.30` |
| Entry point | 0x80035E98 | 0x80035FE8 |
| End of executable image | 0x80062D00 | 0x80064D00 |
| Original BSS end / overlay code area | 0x8009FC30 | 0x800A1F50 |
| Debug-font buffers (hook blob area) | 0x80099F30..0x8009E338 | 0x8009C140..0x800A0548 |
| File table | 0x800589DC, 87 entries | 0x8005AE30, 71 entries |
| Global pointer | 0x8006258C | 0x80064790 |
| `load()` / LZ16 / wait loop | 0x8003B7E8 / 0x80047044 / 0x8003BB74 | 0x8003B784 / 0x80046FE0 / 0x8003BB10 |
| CD state offsets (watchdog, queue head, sector pointer) | gp+0x198, +0x1AC, +0x1C8 | gp+0x19C, +0x1B0, +0x1CC |
| Table index of SUBMAP / MONSTER / CROBGM | 29 / 30 / 33 | 28 / 29 / 32 |
| End of the original file area in front of `/DATA` | sector 5617 | sector 5551 |

Other differences the code shows:

- The Japanese disc has fewer files in `/IMAI` (no `8X8E`, `ADBC`, `FONT8`, `BTLFONT8`, `AGE`,
  `LIGHT4`, `BTL8X8`, `8X81E`, `MISS`, `TECH02`, `TECH`, `2001`, `MARU`) and no `/BIN/SQEA.TIM`,
  which is why the file table is shorter and the indices from SUBMAP onward are one lower.
- Overlay footprints differ (`STREAM_JP` in `tools/build.py`), as do the patched sites inside the
  overlays (`SNES_LZ_SITES_JP`, `kok_nmenu`, `kaz_menu`, `kaz_nmenu`, `mc_read_epi`).
- Text: the Japanese 8x8 menu font uses a kana encoding (`_JP_CHAR_MAP` in `tools/nmenu_data.py`),
  character names are stored in that encoding instead of the US letter codes (`get_char_name` in
  `nmenu/nmenu.c`), and NMENU's strings come from `nmenu/nmenu_lang.h`.
