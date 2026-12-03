### What this patch does

This patch dramatically reduces PlayStation 1 loading times across **Chrono Trigger** for both **USA (`SLUS-01363`)** (*Final Fantasy Chronicles*) and **Japan (`SLPS-02430`)**:

- **Instant Pause Menu**: Opens instantly (0 black frames) instead of 5.5s using a resident native PS1 menu built from your own disc's original graphics, fonts (English or Japanese), and tables (press **SELECT** or choose **SAVE** at a Save Point / World Map to open the original Memory Card menu).
- **2.5x–3x Faster Battles, Maps & World Map**: Hot overlays, maps, music banks, and sprites are DEFLATE-compressed, stream-decompressed by a hand-tuned MIPS R3000A inflater, and laid out tightly next to the map table to minimize CD-ROM seeks.

### One disc for every platform

- **Real PS1 (2 MB RAM)** — CD-R, PSIO, XStation, and stock emulators.
- **8 MB RAM Emulators & FPGA** — automatically detects 8 MB RAM (DuckStation / SwanStation / MiSTer) and activates a 6 MB RAM mega-cache for near-instant transitions.
- **PS2 POPStarter (OPL)** — boots and plays, but with known issues in 1.0: the pause menu is the original one (not the instant menu), and the game stutters whenever it loads from the disc (opening a dialog, changing rooms). Use a PS1, MiSTer or an emulator for the full patch.

### What you need

A clean Redump `.bin` (`MODE2/2352`) dump of either supported release (auto-detected):

- **USA — Final Fantasy Chronicles - Chrono Trigger (`SLUS-01363`)**
  - Size: **547,470,336 bytes**
  - SHA-1: `7cc5ae691eeb92584d74db45be4d971bc6bb3366`
- **Japan — Chrono Trigger (`SLPS-02430`)**
  - Size: **610,367,520 bytes**
  - SHA-1: `af9a47c3aaf72581c1d57eb23b52b7124e47d429`

### Privacy & legal

Everything runs locally inside your browser. Your disc image is never uploaded, and this page contains **zero copyrighted game assets** — all sprites, portraits, fonts, and tables are extracted directly from your own disc at build time.

Source code & full documentation: [github.com/pepasjc/chrono-trigger-fast-load](https://github.com/pepasjc/chrono-trigger-fast-load)
