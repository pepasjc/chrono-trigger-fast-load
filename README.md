# Chrono Trigger Fast Load 1.1

The PlayStation pause menu opens instantly. Version 1.1 adds the Super Nintendo sound driver,
saving from the fast menu and a save converter. It fixes the OpenBIOS boot issue and the
Msg Speed and Window Color settings. [Watch the trailer](https://youtu.be/QxIGsOIM7og).

[Download Fast Load 1.1](https://github.com/pepasjc/chrono-trigger-fast-load/releases/tag/v1.1) · [Patch details](docs/patch.md) · [SNES music](docs/snes_audio.md) · [Tests](docs/testing.md)

The source directories in this repository are from 1.0. Use the release files above for 1.1.

## Hashes

Use an unmodified Redump BIN in MODE2/2352. Start from the original disc even if you used 1.0.

| File | SHA-1 |
|---|---|
| Final Fantasy Chronicles - Chrono Trigger (USA).bin | `7cc5ae691eeb92584d74db45be4d971bc6bb3366` |
| Final Fantasy Chronicles - Chrono Trigger (USA) [Fast Load v1.1].bin | `b25c6831ca68c791fa9bdd48a90050da3ed50aec` |
| Chrono Trigger (Japan).bin | `af9a47c3aaf72581c1d57eb23b52b7124e47d429` |
| Chrono Trigger (Japan) [Fast Load v1.1].bin | `7c05fb138147c0766e796dfed241398fe87cee93` |

## How to patch

- Open the [browser patcher](https://pepasjc.github.io/chrono-trigger-fast-load/) or download
  `chrono-trigger-fast-load-patcher.html` and open it in your browser. Choose your BIN and
  download the patched image and CUE. The disc stays on your computer.
- Or extract `ct-fastload-v1.1.zip`, put your BIN next to the scripts and run `apply.bat`
  on Windows or `sh apply.sh` on Linux or macOS. With xdelta3, use `ct-fastload-v1.1.xdelta`
  for USA or `ct-fastload-jp-v1.1.xdelta` for Japan. Use the matching CUE from the ZIP.

## Known issues

On PS2 with POPStarter or OPL, the original pause menu opens and the game stutters during disc reads.

## Credits

- Patch, tools and patcher: pepa. Follow me @pepasjc.
- Reverse engineering, design and testing were done by hand; AI tools were used for parts of the coding, documentation and troubleshooting.
