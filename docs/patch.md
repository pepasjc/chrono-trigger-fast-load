# How the Fast Load patch works

This page follows the patch from the build to what runs on the console. It assumes the game
structure described in [architecture.md](architecture.md). Addresses are for the USA build unless
marked JP; the Japanese values are in the same tables in the sources cited.

## Overview

The patch changes three things:

1. **The disc layout.** Hot files are DEFLATE-compressed and placed next to each other in front of
   the map data. Record archives (maps, music, character graphics, ROM.BIN) are compressed record by
   record. Files that are never read by name are moved out of the way.
2. **The executable.** A resident block of hook code (the hook blob) replaces the game's loader, its
   LZ16 decompressor, its CD wait loops and a few CPU-heavy routines.
3. **New resident modules.** A native pause menu (NMENU) replaces the 5.5 s MENU.BIN load for
   everyday use. On machines with 8 MB of RAM, a cache module (RAM8) keeps overlays and archives in
   the extra RAM.

Nothing in the original game data is replaced with new content. NMENU's graphics, fonts and tables,
and the portraits on the second boot card, are extracted from the player's own disc when the patch
is applied.

## Build pipeline

`tools/build.py` builds the patched image (`run_build`). `tools/web_plugin.py` runs the same
`run_build` in the browser under Pyodide, so the command-line build and the web patcher produce
byte-identical images. The steps:

1. **Detect the region** from the executable name (`iso.detect_region`).
2. **Compress the single-load files** listed in `SINGLE_DZ` (`SINGLE_DZ_JP`) into `/SDZ.DZ`, one
   tail-split record each (see below). These are boot files, memory card screens, `WARP.BIN`, the
   extras and credits overlays and a few TIM images.
3. **Compress the archives** (`build_archives`): `CROBGM.DZ` (108 songs), `PLYRCHR.DZ` (7
   characters), `ROM.DZ` (64 x 64 KB records) and the 496 SUBMAP+MONSTER pairs, every record as a
   tail-split record. The map pairs are written interleaved over SUBMAP.DAT's original position, so
   a map's MONSTER record directly follows its SUBMAP record.
4. **Make the streamed overlays** (`make_dz`): KOK, KAZ, BTL and MENU are split into their LZ16
   blobs, each blob is decoded and re-compressed as raw DEFLATE into `<name>.DZ`. Blob 0 (the code)
   is patched first (see "Overlay patches" below). Trailing zeros of 256 bytes or more are trimmed
   and restored at run time. `check_stream` verifies, for every known load site, that decoding a
   blob in place never overwrites compressed input that has not been read yet.
5. **Build the resources**: `RES.DZ` (`build_res_pack`), `NMENU.DZ` (`build_nmenu`) and
   `RAM8.BIN` (the prebuilt RAM8 module).
6. **Patch the executable** (`hooks_build.patch_exe`): fill the hook blob's configuration (disc
   positions of every new file, overlay blob offsets, archive offsets), rewrite the file table,
   install the jumps, then add the boot cards (`bootcards.apply_to_exe`).
7. **Write the image** (`iso.build`): new layout, ISO9660 directory records and path tables, the
   volume size, and EDC/ECC for every sector written.

### No compiler needed

The MIPS code (hook blob, NMENU code, RAM8 module, boot card stubs) is compiled once into
`tools/prebuilt/` (`tools/prebuilt/jp/` for Japan) by `tools/build_prebuilt.py`. The build and the
web patcher only read those binaries. They contain no game data: NMENU's tables are appended at
patch time (`__nmenu_tables` in `nmenu/nmenu.ld`). The unit test
`test_prebuilt_binaries_match_sources` fails when `hooks/`, `nmenu/` or `ram8/` changed without
`build_prebuilt.py` being run.

### Deterministic output

Every compressor is deterministic across platforms: `hooks_build.deflate` (zlib level 9, raw
DEFLATE, identical on CPython and Pyodide 0.25.1) and `hooks_build.deflate_tight` (Zopfli,
identical between the Python package and zopfli.js). The SHA-1 of each patched image is recorded in
`tests/expected.json` and in `EXPECTED_SHA1S` in `tools/web_plugin.py`; the web page checks its
result against it. For 1.1:

| Region | Patched image | SHA-1 |
|---|---|---|
| USA | 562,325,568 bytes | `b25c6831ca68c791fa9bdd48a90050da3ed50aec` |
| Japan | 625,093,392 bytes | `7c05fb138147c0766e796dfed241398fe87cee93` |

## Disc layout

The front of the disc (from sector 23 up to the `/DATA` directory, sector 5617 US / 5551 JP) is
rebuilt in this order (`plan` in `tools/build.py`):

- `SYSTEM.CNF`, the executable, then the new `/RES.DZ`, `/NMENU.DZ`, `/RAM8.BIN` and `/SDZ.DZ`
  (all read at boot or rarely).
- The remaining files: the `/GAME1`, `/GAME2` and `/BIN` files that are not compressed elsewhere,
  with the small `/IMAI` TIM files (`TINY`) moved in among them so every small read is a short
  seek (docstring of `tools/build.py`).
- The hot files last, directly in front of the map data: `KAZ.DZ`, `MENU.DZ`, `KOK.BIN`, `ROM.DZ`,
  `PLYRCHR.DZ`, `BTL.DZ`, `KOK.DZ`, `CROBGM.DZ`.

The files that only serve as table entries (`EVICT`), the uncompressed originals of the streamed
overlays (except `KOK.BIN`, still used for a partial load), `ROM.BIN`, `PLYRCHR.BIN`,
`CROBGM.BIN` and the originals of the SDZ files move to the end of the disc. They stay
valid: the file table points at them, and they are what an unhooked load path or POPS reads.

The game's file table is rewritten to the new positions and sizes (`iso.patch_table`), so the game
code needs no other change to find moved files.

## The executable

### Growing the executable into its BSS

The hook blob is linked into the PsyQ debug-font buffers at 0x80099F30..0x8009E338 (JP
0x8009C140..0x800A0548), which lie in the BSS (`hooks/hooks.ld`, `hooks/hooks_jp.ld`). The
executable file is extended up to the end of the blob, so the BIOS loads the blob with the rest of
the program, and the header's size field is updated (`patch_exe`).

The original entry code zeroes the BSS, which would erase the blob. The patch changes the end of
that loop to stop at the blob (0x80035EA4) and calls `boot_clear` (`hooks/start.S`) from
0x80035EC0. `boot_clear` zeroes what the loop no longer covers: from the end of the blob to the
original BSS end, the blob's own BSS, the two RAM scratch areas the patch uses
(0x80031000..0x80031900 and 0x80032E00..0x800341E0) and the first word of RES_PACK and of NMENU,
so neither looks resident until it has been read from the disc. The scratch areas avoid 0x80032400..0x80032DFF, which the game
uses as a copy of the save data (comment in `hooks/start.S`).

The part of the file between the end of the original image (0x80062D00) and the blob is zeros.
The boot cards are placed there (see below).

### Reused code slots

Besides the 17 KB font area, the blob places code in 23 slots inside the original executable
(`MEMORY` in `hooks/hooks.ld`, `dead_specs` in `tools/hooks_build.py`). Most are the bodies of the
functions the patch replaces, after the 8-byte jump written at their start: `DEADLOAD` follows the
loader at 0x8003B7E8, `DEADMVN` and `DEADMVP` follow the block-move helpers, `DEADW1` and `DEADW2`
the two CD wait loops, `DEADVW` the frame wait, `DEADCONV` the 4bpp converter. `FNTDEAD` holds the
unused debug-font functions. `DEAD57`, `DEAD53`, `DEAD52`, `DEAD47`, `DEAD3C`, `DEAD8E`, `DEADC2`,
`DEAD46S`, `DEAD53S`, `DEADSFL`, `DEADVWM`, `DEADVBC`, `DEADHSC` and `DEADAUX` are functions that
nothing calls or points to (`tools/deadcode.py` finds such functions across the executable and
overlays). `DEADREV` is
libspu's `_spu_setReverbAttr` (1232 bytes), replaced in place by `hook_rev_attr` (see "Music").

A function `deadcode.py` lists is not proven unused: it does not see relative branches or every
way a code address can be built. The libcd functions at 0x8004E958..0x8004EAA0 have no reference
the tool finds, yet filling them with zeros stops the game loading a save. Before a new slot is
used, fill it with zeros in a test build and run the scenario tests.

The overlays mix LZ16 blobs with raw bytes, and `deadcode.py` once read only the blobs. It then
passed 0x8003A4A8..0x8003A617 (the FMV player and the system demo loader), which `GAME2/OMAKE.BIN`
and `GAME2/MC_SYSTM.BIN` call from their raw part; 1.1 beta builds held hook code there and the
Extras Theater played no movie. The scan now reads both. Two checks guard the slots:
`tests/test_deadslots.py` fails when any overlay on the disc has a `j`/`jal` to a function entry
inside a slot listed in `UNUSED` (`tools/trap_slots.py`), and `tools/trap_slots.py` fills those slots
with traps and plays the stock disc (boot, load, world map, Cathedral, menu, a battle).
`tools/test_extras.py` plays Theater movie 1.

### Patched sites

`patch_exe` in `tools/hooks_build.py` writes these jumps (US addresses; JP in `REGION_CFG`):

| Address | Original | Now |
|---|---|---|
| 0x8003B7E8 | `load()` | `hook_load_entry` |
| 0x80047044 | LZ16 decompressor | `hook_lz_entry` |
| 0x8003BB74, 0x8003BB34 | CD wait loops | `hook_wait_entry`, `hook_wait2_entry` |
| 0x8005178C | frame wait | `hook_vwait` |
| 0x8003B404, 0x8003B49C | SNES MVN / MVP helpers | `fast_mvn`, `fast_mvp` |
| 0x80038580 | SNES 4bpp to PS1 tile converter | `fast_conv4bpp` |
| 0x80053254 | `ClearImage` | `hook_ClearImage` |
| 0x80043A78, 0x8004559C | calls to the reverb depth setter | `hook_rev_depth` |
| 0x8003FE40 | drive idle timer (0x2A31 frames) | 8 frames (`--park`) |

Four more jumps at 0x80038588, 0x80038590, 0x80038598 and 0x800385A0 are fixed trampolines that
the patched overlays jump to (`hook_nmenu_kok`, `fast_snes_lz`, `hook_nmenu_kaz`,
`hook_title_badge`): the overlays always reach the blob through the same addresses.

`--no-irq` leaves the wait loops and the frame wait unpatched, `--park 0` keeps the 3-minute idle
timer, and further `--no-*` switches turn off single steps to measure them (`main` in
`tools/build.py`).

### Overlay patches

Patched in blob 0 of the decoded overlays before they are re-compressed (`make_dz`):

- KOK, KAZ, MENU, BTL: the SNES LZ decompressor call site jumps to `fast_snes_lz`.
- KOK: the town pause path jumps to `hook_nmenu_kok`, and a hard-coded 13-frame sleep when the
  leader character spawns is shortened to 1 frame.
- KAZ: the world map pause path jumps to `hook_nmenu_kaz`, and its call to the MENU.BIN loader
  goes through `hook_kaz_menu`.
- `/GAME2/MC_READ.BIN`: the title menu's draw epilogue jumps to `hook_title_badge` (`patch_mc_read`).

Each overlay patch, and the idle timer patch, first checks the word it replaces, so an unexpected
executable or overlay fails the build instead of producing a broken image.

### The hook entry stubs

The world map overlay runs with its stack in the 1 KB scratchpad, where the inflater also keeps
its tables. So that the hooks and the inflater never touch or overflow the caller's stack, every
hook entry point goes through `spad_check` (`hooks/start.S`): if `$sp` is in 0x1F80xxxx, it switches to a 2.25 KB
stack in main RAM (0x801FC700..0x801FCFE0) for the duration of the call.

## Intercepting loads

`hook_load` (`hooks/hooks.c`) replaces `load(name, dst, nsect, offset, wait)`:

1. Normalize the name and find its index in the file table (unknown names return 0, as before).
2. `cd_quiesce`: finish whatever the previous load left running (a prefetch, a streamed overlay
   or a record still decoding) and stop the CD stream.
3. On the first load after boot, read RES_PACK (and NMENU) from the disc if they are not resident,
   and probe for 8 MB of RAM once (`ram8_boot`).
4. A whole-file load of a file embedded in RES_PACK is decoded from RAM; no CD access.
5. Track which mode the game is in (field, world map, battle, menu, other) from the overlay being
   loaded; the caches use this.
6. Unless running under POPS: a whole-file load of a streamed overlay goes to `stream_load`; a
   whole-file (or full-size) load of an SDZ file goes to `single_stream_load`.
7. A partial load whose shape matches an archive record (CROBGM: 10 sectors at a multiple of 10;
   PLYRCHR: 24; ROM: 32; SUBMAP: 22; MONSTER: 23) is mapped to that record in the compressed
   archive through the offset tables in RES_PACK and goes to `single_stream_load`. Music loads are
   always made synchronous.
8. Anything else is read as in the original, through the same CD queue.

## Streaming DEFLATE

### Overlays

`stream_load` reads `<name>.DZ` into the top of the overlay's original footprint
(`dst + orig - nsect * 2048`) and returns immediately. The game then does what it always did: waits
for the CD and calls LZ16 on each blob in the footprint.

- The CD wait (`wait_common`) returns at once while a streamed overlay is arriving.
- `hook_lz` recognizes the source address as blob *k* of the streamed overlay (`src == footprint +
  orig_off[k]`) and inflates the matching DEFLATE blob straight to the destination. It zero-fills
  any trimmed tail and returns the original size. Other LZ16 calls go to the original decompressor
  (`lz_orig`).
- The inflater's input callback, `in_more`, blocks until the CD's sector pointer (`gp+0x1C8`) has
  passed the bytes it needs, keeping a 16-byte margin. It services the CD queue while it waits.
  Decoding therefore runs while sectors arrive, instead of after the last one.
- After the last blob, `stream_finish` waits for the read to end.

The input sits at the top of the footprint and the output starts below it, so each blob decodes in
place. The build checks that this is safe (`check_stream`, `inplace_margin` in `tools/build.py`).

### Tail-split records

Archive records and SDZ files are decoded into the caller's buffer, which is exactly the record's
size, so there is no room below the compressed data. `pack_tail_split` (`tools/build.py`) stores a
record as:

```
u16 c0_off   offset of c0 from the record start (4-aligned)
u16 c1_len   length of c1 (4-aligned, at most 2560)
...          padding
c0           DEFLATE of everything except the last 2 KB, ending where c1 starts
c1           DEFLATE of the last 2 KB, at the very end of the last sector
```

The record is read into the top of the destination buffer. `single_decode` (`hooks/hooks.c`)
inflates c0 to the start of the buffer while the sectors arrive. It then copies c1 to a side buffer
(0x800339B0) and inflates it into the last 2 KB, the only part of the output that would overlap
compressed data. The build asserts the in-place margin for every record.

### The inflater

`hooks/inflate.c` is a raw DEFLATE (RFC 1951) decoder. Its window is the output itself and it
refills 16 bits at a time from halfword-aligned input (every stream starts 4-aligned).
`hooks/inflate_asm.S` is the hand-written R3000A inner loop for literals and matches. Before every
symbol it checks the input limit and calls `in_more` when needed.

Lookup tables (`stream_inflate` in `hooks/hooks.c`, layout in the header of `inflate_asm.S`):

| Where | What |
|---|---|
| scratchpad 0x1F800000 | literal/length fast table, 256 entries (8 bits) |
| scratchpad 0x1F800200 | distance fast table, 64 entries (6 bits) |
| scratchpad 0x1F800280 / 0x1F8002F4 | length and distance base/extra-bit tables |
| 0x80033200 | code counts and code lengths (`InflateSm`) |
| 0x80033770 | literal symbols |
| 0x80031000 | second-level tables for codes longer than 8 bits |

The first 880 bytes of the scratchpad are saved to 0x80033400 before decoding and restored after,
since the game uses the scratchpad too. After every inflate the instruction cache is flushed
(`bios_flush_cache`), because the output can be code.

## Sub-frame CD scheduling

In the original, the CD queue dispatcher only runs from the VSync callback, so each command in a
read (pause, setmode, setloc, read) costs up to a frame. The patch also runs the dispatcher
whenever the main thread is waiting anyway:

- `dispatch_now` calls the dispatcher with interrupts masked, the "in callback" flag set (as the
  VSync callback does), and undoes the read watchdog increment if the call added one, so the extra
  calls never trigger the 5-second timeout.
- `cd_service` is one wait step: dispatch now, spin briefly, and run the game's per-frame service
  once per VSync as the original wait loop does.
- `wait_common` replaces both CD wait loops with that schedule. It returns immediately while an
  overlay is streaming, and decodes a pending tail-split record instead of waiting for it.
- `hook_vwait`, the frame wait, also kicks a pending streamed read, runs the dispatcher when a
  command is queued, and otherwise lets the 2 MB prefetcher start a read (`pf_poll`).
- A streamed read is only issued once the drive has nothing else queued (`stream_kick`): then the
  sector pointer reliably tracks this read. Waiting for that inside the loader would freeze the
  game, which keeps animating (fades) while the original queues its load behind the busy drive. So
  the read starts from whichever wait looks first.

The idle timer change (8 frames instead of about 3 minutes) pauses the drive soon after a load, so
the head stays near the game's data instead of reading on across the disc.

## Caches on 2 MB machines

`hooks/vcache.c`. Every cached copy carries a signature taken when it was stored and checked when
it is used. A copy that fails the check is dropped and the data is read from the disc.

**Signature.** `calc_sig` is 32-bit FNV-1a (offset basis 0x811C9DC5, prime 16777619) over every
8th word plus the last word. The same function is in `ram8/ram8.c` and `tools/hooks_build.py`
(`calc_sig`). The sampling was once 1 word in 64, which missed corruption;
`tools/test_cache_sig.py` corrupts a word that sampling never read and checks it is caught.

**Field overlay in VRAM.** While KOK.DZ streams in, the compressed stream is also copied into 16
VRAM rectangles that no map uses (104.75 sectors, list `vpool16`), with the remainder (up to 10
sectors) in RAM at 0x801CB000. When the field is entered again (after the world map or the
original menu), `vcache_load_kok` reads it back with `StoreImage` instead of the CD. It is not
saved on the way back from a battle, and battle and other modes invalidate it. While it is valid,
`hook_ClearImage` splits black `ClearImage` calls around the cache rectangles so the game does not
erase them.

**Record cache in RAM.** A 38-sector (76 KB) pool with 16 slots holds recent SUBMAP, MONSTER, ROM
and CROBGM records in the field: sectors 0..29 at 0x801BC000 (kept across world map visits) and
30..37 at 0x801A7000. Both lie above the field overlay's largest heap (0x801A5F70) as measured over
all 496 maps (comment on `dpool_ptr`).

**Next-map prefetch.** When the drive has been idle for 16 frames in the field, `pf_poll` reads
the SUBMAP and then the MONSTER record of map *m*+1 into the RAM pool.

**Battle-surviving VRAM slots.** When a battle starts, the current room's SUBMAP record (up to 18
sectors) and the dungeon music record are moved into VRAM rectangles that battle does not touch.
The battle and victory music are stored there too. After the fight they are read back from VRAM
(`vbcache_*`).

## RES_PACK

`build_res_pack` (`tools/hooks_build.py`) builds a block of at most 7 KB that is read from
`/RES.DZ` into 0x801FAB00 on the first load. That address is above the sound engine data (which
ends by 0x801FA97E) and below the hook stack at 0x801FC700. Layout (`ResPack` in `hooks/hooks.c`):

| Field | What |
|---|---|
| `magic` | `RES3` (0x52455333) |
| `off[87]` | per file-table index, offset (in words) of an embedded file, or 0xFFFF |
| `crobgm_off[109]`, `plyr_off[8]`, `rom_off[65]` | sector offsets of each record in the compressed archives |
| `map_lba[496]`, `map_sub_ns[496]`, `map_mon_ns[496]` | per map, offset and sector counts of its SUBMAP and MONSTER records |
| `data` | the embedded files, Zopfli-compressed |

The embedded files (`EMBED` in `tools/build.py`) are six small TIM images that battle, the world
map and towns read again and again: `BTL8X8`, `MISS`, `WRIT0`, `ADBC`, `AGE`, `READ0`. The
Japanese disc has none of them, so its pack holds only the tables. The slot count is fixed at 87 in
both regions (`RES_OFF_SLOTS`), so the layout and the RAM8 module are the same for both.

## RAM8: the 8 MB cache module

On emulators and FPGA cores with the 8 MB RAM expansion, the patch keeps 6 MB of cache above the
first 2 MB.

**Detection** (`ram8_boot` in `hooks/hooks.c`, run once on the first load):

1. Set the memory control register at 0x1F801060 to 0x00000B88.
2. Compare 32 words of the executable with the same offset 2 MB higher. If they all match, the
   upper addresses are a mirror of the first 2 MB: stop.
3. Write a test pattern at +2, +4 and +6 MB and check it reads back without changing the low
   copy, with a read from 0xBFC00000 after each write. (The read-only check in step 2 comes first
   because, per the source comment, it is immune to the R3000A's 4-word write buffer.)
4. Read `/RAM8.BIN` from the disc, copy it to 0x80200000, flush the instruction cache, check its
   magic `RAM8` (0x384D4152) and call its init with the archive positions.

**Module** (`ram8/`): a 16 KB module linked at 0x80200000 with a fixed jump table at the start
(`ram8/entry.S`), so the hook blob calls it through constant addresses (`r8_*` in
`hooks/hooks.c`). Layout, from the header of `ram8/ram8.c`:

| Range | Use |
|---|---|
| 0x80200000..0x80203FFF | module code, data, 256 slot headers |
| 0x80204000..0x802B8FFF | decoded KOK blobs |
| 0x802B9000..0x803CFFFF | decoded KAZ blobs |
| 0x803D0000..0x804E4FFF | decoded BTL blobs |
| 0x804E5000..0x805217FF | 121 sectors for all 108 compressed PlayStation music records (CROBGM.DZ) |
| 0x80521800..0x8055AFFF | 115 sectors for all 7 compressed character graphics records (PLYRCHR.DZ) |
| 0x8055B000..0x807FF7FF | 1353-sector ring for SUBMAP, MONSTER, ROM and SDZ records |

With RAM8 active, a streamed overlay whose decoded blobs are all cached is not read from the disc
at all: `hook_lz` copies each blob from the cache. If a cached blob fails its signature, the
overlay is read from the disc at that point. Archive records are served from the ring or the
permanent pools and saved there as they stream in. When the drive is idle, `ram8_pf_pick` chooses
further records to prefetch for the current map (field) or world map, staged at 0x801BC000 and
committed when the read ends. The 2 MB VRAM/RAM caches are not used in this mode. The title menu
shows an `8MB` badge when the module is active (`hook_title_badge`).

## NMENU: the resident pause menu

`nmenu/` is a native PS1 pause menu linked at 0x801E4000 (`nmenu/nmenu.ld`). It has the Equip,
Item (Use/Move and Organize), Tech (single, dual and triple), Config, Order and Save screens.
Pressing SELECT anywhere opens the original MENU.BIN.

**Image.** NMENU's code (`tools/prebuilt/nmenu_code.bin`, no game data) is followed by a table block
generated from the player's disc at patch time by `tools/nmenu_data.py`: item, equipment and tech
tables, item and tech names, item descriptions, portraits, element banners, the menu font, window
and icon graphics (`NmenuTables` in `nmenu/nmenu.c`, magic `NMTB`). Code and tables together must
fit 0xB800 bytes (`NMENU_MAX`, asserted in `build_nmenu`). The image is DEFLATE-compressed into
`/NMENU.DZ`.

**Entry.** The KOK and KAZ pause paths jump to `hook_nmenu_kok` / `hook_nmenu_kaz`
(`hooks/start.S`), which call `hook_nmenu`:

1. finish any CD activity (`cd_quiesce`) and, on 2 MB, drop the battle-surviving VRAM room slot;
2. `nmenu_ensure`: if the image at 0x801E4000 does not start with `NMEN` or its signature does not
   match, read `NMENU.DZ` again and inflate it;
3. call `nmenu_main` through 0x801E4004.

The town hook skips NMENU while the town is already fading out to MENU.BIN; the world map hook
only takes the Triangle pause, not the party switch.

**Return values.** 0 closes the menu and resumes the field. 1 continues into the original MENU.BIN
path (SELECT). 2 (world map only) means the party leader changed: the original pause path
runs without MENU.BIN (`hook_kaz_menu` skips the call once), and KAZ's own re-setup loads the new
leader's world-map graphics. In a town, a leader change instead writes a field exit request to the
current map at the leader's tile, which reloads the leader's sprite as the original menu's close
does.

**Inside.** NMENU draws directly through GP0. Its 8 KB texture atlas lives at VRAM (960, 384). The
game's content there is moved to four free 64x16 VRAM tiles with VRAM-to-VRAM `MoveImage` while
the menu is open and moved back on close, so no RAM is used for it. On open it recomputes every
character's derived stats (battle reuses those bytes). Sound effects go through the game's own
sound command routine (0x8003E80C). Stat formulas are in `calc_char_stats`. On close it clears the
SNES pad buffers so the button press does not reach the field.

### Native save (NMSAVE)

**How the original saves.** Save in MENU.BIN runs two overlays, both loaded over the field or
world map code:

1. MENU.BIN gathers the SNES save into SRAM slot 0 (0x80032400, SNES `$70:0000`): it sets
   0x8002E079 and 0x8002E414 to 0 (slot 0), adds 1 to the save count at 0x8002099C (kept at
   0xFFFF), and copies eight ranges in order (table at MENU.BIN 0x800DD2D4): 0x80020400 +0x5B0
   (items, characters, techs, party, config), 0x80020C23 +0x33 (names, gold), 0x8002E400 +0x10
   (play time), 0x8002E100 +0x10 (map), 0x80010000 +0x200 (story flags), 0x8002E27E +2,
   0x8002E290 +0x11, 0x80020C7C +0x1E. Slot bytes 0x834..0x9FF are not written. The checksum is
   the 65816 one (CLC, ADC of the slot words from 0x9FE down to 0), stored at 0x800343F0 with
   0xE41B at 0x800343F8 (SRAM footer, 0x80034200..0x800343FF).
2. MC_WRITE.BIN (`/GAME2/MC_WRITE.BIN`, loaded at 0x8009FC30 USA, 0x800A1F50 Japan) shows the
   slot choice, checks the card, lists files 1 to 15 (`BASLUS-01363-000NN` /
   `BISLPS-02430-000NN`; a row is a file number, not a card block) and writes the file with the
   resident libmcrd in the EXE (USA: `MemCardAccept` 0x8004BD94, `MemCardOpen` 0x8004C0A4,
   `MemCardClose` 0x8004C22C, `MemCardReadData` 0x8004C270, `MemCardWriteData` 0x8004C4D8,
   `MemCardGetDirentry` 0x8004CB7C, `MemCardSync` 0x8004CDEC, `MemCardCreateFile` 0x8004CF08,
   `MemCardFormat` 0x8004D004; Japan 0x84 bytes lower each).

The 8 KB file (builder at MC_WRITE.BIN 0x800A1A9C USA):

| Offset | Size | Content |
|---|---|---|
| 0x000 | 0x80 | `SC`, 0x11, 1, SJIS title from the format at MC_WRITE +0x62C: file number, leader name (SJIS table at +0x460), leader level (two SJIS stars at 99), play time; CLUT of the leader's face at +0x60 |
| 0x080 | 0x80 | face icon, 16x16 4bpp: VRAM (0x3C0 + id * 4, 0x80), CLUT (0x3C0, 0xE1 + id), from `/IMAI/F8_WIN.TIM` |
| 0x100 | 0x80 | summary: chapter (last threshold at +0x104 + 33 n not above story byte 0x603), era (nibble table at +0x004 by location / 2), hours, minutes, gold (u32), times saved (u16, the session counter at 0x800625E4 USA / 0x800647E8 Japan plus 1, at most 999), three party entries of 14 bytes (name, id, HP, MP, level; id 0xFF when empty), 0 at 0x34, bank at 0x35, sum32 at 0x7C |
| 0x200 + bank * 0xA00 | 0xA00 | SRAM slot image, sum32 of 0..0x9FB at 0x9FC |
| 0x1600 + bank * 0x200 | 0x200 | SRAM footer, sum32 at 0x1FC |

A new file gets bank 0; overwriting an existing one writes the other bank and flips byte 0x35.
The write order is: create and open (a new file also gets a 0x80-byte block with 1 at 0x7C written
at 0x100), SRAM image, footer, summary, header, icon, close. After a successful write MC_WRITE adds 1
to the session counter. Load is not offered in this screen. Saving is allowed on the world map and
on a field save point (0x800101CF bit 7), unless one of 0x8002E294, 0x8002E299, 0x8002E29E has bit
6 set; MENU.BIN checks the same flags (`can_save_or_shelter`).

Neither overlay can run from the field: both load over the field code. NMSAVE does both steps
itself.

**Module.** `nmenu/save.c` is linked at 0x801BC000 (`nmenu/save.ld`) and calls NMENU's drawing,
pad and sound routines by address (`--defsym` from `nmenu.elf`, `compile_nmsave_code`). Its code
(`tools/prebuilt/nmsave_code.bin`) is followed by tables from the player's disc
(`tools/nmsave_data.py`, `NmsTables`, magic `NMST`): the era and chapter tables, the SJIS name
table, the title format, the product code and the face icons from MC_WRITE.BIN and F8_WIN.TIM,
and for the USA the screen texts of MC_WRITE.BIN (re-wrapped to 28 columns for the 8x8 font).
The Japanese texts are written in kana in `nmsave_data.py`, as NMENU's font has no kanji; the
Japanese list shows the era where the original shows the chapter name. The file `/NMSAVE.BIN` is
padded to 24 KB (12 sectors) and placed right after `/NMENU.DZ` (asserted in `tools/build.py`).

**Run.** NMENU's Save icon, where saving is allowed, reads the 12 sectors at `nmenu_cfg[0] +
nmenu_cfg[1]` with `snes_read_sec` into 0x801BC000, flushes the I-cache and calls +4. The module
switches to its own stack (0x801C4000..0x801C5FFF), invalidates the RAM record cache it overwrote
(`dcache_invalidate_ram`, sectors 0..29 live at 0x801BC000; on 8 MB this is the prefetch stage,
which `cd_quiesce` has committed), keeps its buffers at 0x801C2000, and returns to NMENU's main
screen. It gathers the SNES save once per visit, when the first file is written, so leaving
without saving does not add to the save count (the original adds 1 on entering the card screen).
Not drawn: the face icons in the list (no free VRAM for them).

## Fast paths

`hooks/fast.c` replaces four CPU-heavy routines with native versions: the SNES `MVN`/`MVP` block
moves (word copies when aligned), the SNES 4bpp bitplane to PS1 tile converter (1 KB lookup table
at 0x80032E00), and the SNES LZ decompressor inside the overlays.

## Boot cards and title badge

`tools/bootcards.py` adds two screens before the game, written in bare-metal assembly that uses
no BIOS calls and no stack (`hooks/logo.S`, `hooks/card2.S`). Both live in the zero-filled part of
the grown executable, and the PS-EXE entry point is redirected to the first:

- Card 1 (0x80094000): a 1-bit 320x240 logo, held for about 2.6 s; START or X skips it after 0.5 s.
- Card 2 (stub at 0x80089800, 320x240 15-bit picture at 0x80064000; JP 0x8008A800 / 0x80065000):
  the patch notice with the seven character portraits, extracted at patch time from blob 2 of the
  player's MENU.BIN (`extract_portraits`). Only the layout is stored in the repository
  (`tools/prebuilt/card2_overlay.npz`). START or X skips it after 1 s.

Each card wipes itself from RAM before jumping on; the second jumps to the original entry point
(0x80035E98, JP 0x80035FE8). On the title menu, `hook_title_badge` draws `FAST LOAD 1.1`, plus
`8MB` when RAM8 is active.

## PS2 (POPStarter / OPL)

`on_pops` reads the COP0 PRid register: 0x00000200 under PS2 POPS, 0x00000002 on a PS1, MiSTer
and emulators. Under POPS, `hook_load` skips the streamed overlays and SDZ files, so those
whole-file loads read the uncompressed originals the table points to. Release 1.0 lists two known
issues on POPS (`release.toml`): the pause menu is the original one, and the game stutters whenever
it loads from the disc. The code does not show the cause of either.

## Music

NMENU's Config has a Music option with three settings, stored in the save data at 0x8002098F
(`CFG_MUSIC`; `music_mode_get` in `hooks/hooks.c`):

| Value | Name | Music | Reverb |
|---|---|---|---|
| 0 | SNES | the SNES sound driver and samples from `/ROM.BIN` ([snes_audio.md](snes_audio.md)) | SNES echo, set by the driver |
| 1 | DRY | the PlayStation sequencer and `CHRONO.VB` | depth 0 |
| 2 | PSX | the PlayStation sequencer and `CHRONO.VB` | the original |

**Sound commands.** The game writes a 4-byte command to 0x8002FE00 and calls the sound routine;
the patch jumps from there to `hook_snd_cmd_entry` (`hooks/start.S`). Inside the CD frame service
(`MUSIC_ST->in_svc`) the CD must not be touched, so the entry keeps up to 4 command words
(`MUSIC_ST->pend[]`, 0x800341C0) and `snd_flush` replays them in order at the next sound command
or frame wait. `snd_one` sends play commands for songs 0x01..0x50 and the driver commands
(0x80 and up) to the SNES module in SNES mode, and everything else to the game's routine.
Songs above 0x50 are not in the SNES bank: in SNES mode `snd_use_vb` loads `CHRONO.VB` and the
game's sequencer plays them, and the next SNES song loads `/SNESVB.BIN` again. Bytes 2 and 3 of a
play command are not used by the SNES loader (C7:0140): renders with any values are identical.

**Song read-ahead.** Each SNES song is a 3-sector record in `/SNESSEQ.BIN`. Read when the play
command arrives, the seek and read held the game for about 30 frames while it was setting up the
next map, and the Cathedral entry took 249 black frames against 230 in PSX mode, whose music read
runs in the background. The module (`seq_start` in `snesmod/spu_bridge.c`) now starts the read
through the game's CD queue into the field record pool (dcache kind 5) and marks it as the hooks'
read-ahead (`st.pf_active`), so `cd_quiesce` and `pf_poll` finish it and add it to the pool. Until
then the play command and the commands after it wait in `MUSIC_ST->pend[]`
(`MUSIC_ST->seq_wait`), and `snd_flush` replays them each frame. A song already in the pool starts
without the CD. Outside the field, in 8 MB mode, or with the drive busy, the record is read at
once as before. The hook addresses the module needs (`st`, `calc_sig`, `dcache_pf_begin`, the CD
queue functions) are in `hk[]` at module offset 0x5C, written per region by `tools/build.py`
(`hooks_build.with_hook_table`). `tools/test_snes_load.py`: SNES 229 black frames, PSX 230.

**Sample banks.** `/SNESVB.BIN` has the size of `CHRONO.VB` (407,584 bytes) and the same sound
effect samples. `snes_upload_vb` copies one of the two to SPU RAM 0x1010, staging through
0x801F0000, which is the module's RAM, so the module boots again from `/SNESMOD.BIN` afterwards.
When the game loads `CHRONO.VB` itself, `resolve_file_loc` reads `/SNESVB.BIN` instead in SNES mode.

**Mode changes.** Changing the option sets `CFG_MUSIC`; `hook_vwait` sees it differs from
`MUSIC_ST->applied` and calls `music_sync`, which swaps the sample bank if needed, reapplies the
reverb type and depth, and restarts the current song. While the sound driver is busy
(`SND_FLAGS` bit 0) the swap waits and `applied` is left as it was, so the next frame wait tries
again. `hook_rev_attr` replaces libspu's `_spu_setReverbAttr` in place, and the game's two calls to
the reverb depth setter go through `hook_rev_depth`. In SNES mode the module writes the echo
volume, EON, NON, PMON and the noise clock again on every tick, so libspu writes from sound
effects do not leave them changed. The shared state is at 0x800341B0 (`MUSIC_ST`).

## Bugs worth knowing

**BIOS FlushCache race (found on MiSTer).** BIOS function A0:44 `FlushCache`, at 0xBFC01920, loads
a return address into `k0` and then executes `jr k0`. If an interrupt arrives between the two, the
exception handler returns with `k0` = 0xBFC01938, and the CPU loops on that `jr` forever. The patch
flushes the cache after every inflate, so it calls FlushCache often. The symptom was a black screen
after New Game, about 1 time in 2 on the Japan build on MiSTer and about 1 in 20 on the US build.
The fix is `bios_flush_cache` in `hooks/start.S`: it clears SR.IEc, calls A0:44, and restores SR.
It keeps SR in `s0` and the return address on a 24-byte stack frame, above the 16-byte argument area the BIOS may write. Release 1.0 kept them in
`t5`/`t7`, which OpenBIOS's FlushCache (0xBFC0598C) overwrites: with OpenBIOS the game returned to
garbage and fell back to the BIOS shell (issue #2). `test_flushcache_runs_with_interrupts_off` and
`test_flushcache_keeps_no_state_in_scratch_registers` in `tests/test_unit.py` check the prebuilt
code for both regions; `tests/test_scenario_bios.py` boots both builds on OpenBIOS and the US build
on SCPH-7001.

**The US title logo and `/IMAI/MC_READ.TIM`.** With the title menu's texture file packed into
`/SDZ.DZ`, the US title came up without the CHRONO TRIGGER logo: the logo's texture never reached
VRAM and the palette rows next to it received unrelated bytes (on 8 MB MiSTer the logo was once
seen garbled). The file is no longer packed for the US build (`SINGLE_DZ` in `tools/build.py`), so
it loads as in the original game. `_check_title_badges` in `tools/regress.py` checks the logo area
on the title screen in both the 2 MB and 8 MB routes.

**The read watchdog counts dispatcher calls.** Running the CD dispatcher outside the VSync callback
would advance the 300-call read watchdog faster than once per frame and raise false timeouts.
`dispatch_now` undoes its own increment.

**The dispatcher must not run inside the CD interrupt.** It calls blocking libcd functions.
`hook_vwait` skips it while the callback flag is set.

**The world map's stack is in the scratchpad.** The inflater's tables also live in the scratchpad,
so every hook entry switches to a RAM stack when called from there. That stack is 2.25 KB and sits
directly above RES_PACK. `tools/test_v10_fixes.py` checks that a world map pause menu does not
overflow it into RES_PACK.

**Battle reuses character record bytes +0x3D..+0x40.** Any menu that shows attack, defense or max
HP must recompute them on open, as MENU.BIN does and NMENU now does.

**Cached data must be verified, not trusted.** Caches live in VRAM and RAM that the game does not
use as far as the audits show (`tools/audit.py --vram --vram496 --maps`). Every copy is still
signature-checked on use, and the check samples densely enough to catch a single changed word
(`tools/test_cache_sig.py`).
