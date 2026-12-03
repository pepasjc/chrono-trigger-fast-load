# Chrono Trigger (PlayStation, SLUS-01363) Fast Load

Load-time patch for Chrono Trigger (USA, Final Fantasy Chronicles): resident native pause menu
(NMENU, 0 black frames), streamed DEFLATE overlays and archives, VRAM/RAM caches, an 8 MB RAM
cache on emulators/FPGA with the expansion, and a browser patcher (web/).

## Toolkit

Shared tools come from the `pepa` package (pepa-tools, `C:/projects/pepa-tools`), pinned to a
release tag in pyproject.toml (uv.lock holds the exact commit). To change pepa
for this project: `uv run pepa pin --dev`, edit pepa-tools, tag it, then
`uv run pepa pin --tag vX.Y.Z` and rebuild to confirm the output. Before writing a new tool, check whether pepa
has it (`uv run pepa list`). Read first:
- `C:/projects/pepa-tools/docs/lessons.md` (rules learnt across all projects)
- `C:/projects/pepa-tools/docs/systems/ps1.md` (system gotchas)
- `C:/projects/pepa-tools/docs/testing.md` (automatic test layers)

A tool that turns out generic belongs in pepa-tools (with a provenance line), not here.

## Layout

- `disc/` original Redump dump `Final Fantasy Chronicles - Chrono Trigger (USA).bin/.cue` (never committed) · `build/` output
  (`chrono_fastload.bin/.cue`, `web/index.html`) · `work/` scratch, test memory cards
  (`mister_v03.mcd`, `card.mcd`) · `release/` patches (`release.toml`)
- `hooks/` resident hook blob (C/asm at 0x80099F30) · `nmenu/` native pause menu (0x801E4000)
  · `ram8/` 8 MB RAM cache module
- `tools/` this game's tools; `tools/paths.py` holds every path; `tools/build.py` the build,
  shared with the web patcher (`tools/web_plugin.py`)
- `tools/prebuilt/` compiled hooks/nmenu/ram8/boot cards: the build and the web patcher need
  no compiler. After changing `hooks/`, `nmenu/` or `ram8/`: `uv run python tools/build_prebuilt.py`
  (the unit test `test_prebuilt_binaries_match_sources` fails until you do)
- `tests/` automatic tests in three layers (unit / build / scenario); `tests/expected.json`
  holds the recorded goldens. Scenario tests run the emulator routes in `tools/regress.py`,
  `tools/audit.py`, `tools/prerelease_check.py` and `tools/test_v10_fixes.py`

## Testing (mandatory)

Automatic tests are iterated BEFORE the user is asked to test anything
(`C:/projects/pepa-tools/docs/testing.md`):

- Before calling work done or asking the user to play-test, `uv run pepa check` must pass.
  Quote its verdict table in the reply. A layer that SKIPs (no dump, no core/BIOS) is
  reported as such with its reason, never presented as passed; fix it with `pepa doctor`.
- A bug fix starts with a test that reproduces the bug and fails (a scenario test when the
  bug is seen in-game); then the fix; then the test passes.
- Every new feature or tool gets a test.
- Goldens change only on purpose: check the new output, then `pepa check --update-goldens`,
  and say in the reply which goldens changed and why. A changed build SHA-1 also needs
  `EXPECTED_SHA1` in `tools/web_plugin.py` updated and the web page rebuilt
  (`uv run python -m pepa.web.make web/web.toml`).
- Hand the user only what no automatic test can cover, and say exactly what to look at.

## Hardware (MiSTer)

- MiSTer at `MISTER_HOST` in `local_paths.json` (the global pepa config's address may not be
  the right machine). Push the CHD with `pepa.hw.mister.push`; `tools/mister_test.py`
  runs the Cathedral/NMENU/battle route on the PSX_Debug core (`psx_dbg`).
- `tools/map_sweep.py`: every map (0x000..0x1F7) via the field exit request, emulator baseline
  (`emu`) and MiSTer (`mister [--ram8]`, overnight: `work/overnight_sweep.cmd`), then
  `report --tag ... --baseline emu`. Detector hits count only against the emulator baseline.
  Every run maxes the party first (level 99, all techs). Truth table: `orig` (the unpatched
  disc on Beetle), then `compare --ref orig --tags emu,mister_2mb,...` (side-by-side sheet of
  maps that differ or were not reached). A map left unreached in the chain: re-run it alone
  (`--maps`, `SWEEP_TIMEOUT=1500`) before calling it a difference.
- `tools/title_soak.py ref` / `mister [--ram8] --n N`: cold-load to the title menu N times and
  compare the logo (user saw it garbled once on 8 MB, 2026-12-02; not reproduced on cold loads).
- `tools/map_savecard.py --from-sweep TAG`: memory cards (14 saves each, block 1 = Cathedral)
  with one save per failed map, party maxed (level 99, all techs) so story fights are won, for checking by hand; MiSTer gets them as extra game entries
  (`... [Map Check N]` folder + `.sav` of the same name).

## Battles

- `tools/battle_sweep.py`: Diablos fight (Cathedral 0x82) per party trio with every tech learned,
  MP/HP refilled each turn, enemies at 30000 HP until each character went through its tech list
  (single, dual, triple) and battle items; then enemies to 1 HP and the party finishes them.
  `--parties cover` (7 trios) / `all` (35). Battle stat blocks: 0x80023E30 + 0x80*n (+0 HP,
  +2 max HP, +4 MP; 0..2 party, 3..10 enemies). The battle remembers each character's last
  command: actions start with up, up.

## Gotchas

- NMENU image (code + disc tables) must fit 0xB800 bytes; the hook blob ends by 0x8009E338.
  Both builds assert; check the free bytes the build logs.
- SwanStation can fault while its process exits: the 8 MB routes report through a result
  file (`REGRESS_RESULT`), not the exit code.
- Field RAM: exit request WRAM 0x8002E112..117 (map, x, y, 0, 0x80); leader tile
  0x8002F803 / 0x8002F883; party 0x80020980.

## Rules

- Never commit game data: images, extracted files, dumps, savestates, memory cards, screenshots.
- Machine paths: `~/.pepa/config.json`, overrides in git-ignored `local_paths.json`
  (`CT_DEPLOY_BIN`: the copy deployed for hardware tests). Never in code.
- One change per play-test; tag before experiments.
- Commits: no AI attribution.
