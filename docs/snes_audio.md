# SNES music on the PS1

The Music setting SNES plays the SNES soundtrack with the SNES sound driver, from data on the
player's own disc. It is in the patch from 1.1. This file holds the study that led to it and
how the engine is built; the runtime hooks are in [patch.md](patch.md#music).

## What the disc carries

`/ROM.BIN` on both discs holds the SNES sound bank. `tools/snesaudio/snesref.py compare`
runs the SNES sound driver on blargg's APU emulator with each song, once from the cart
(Chrono Trigger (USA), CRC32 2D206BF7) and once from `/ROM.BIN`:

| Result | Songs (US and JP give the same) |
|---|---|
| same audio, byte for byte | 78 |
| same DSP register writes, timing shifted by 11 to 14 SPC clocks | 0x14, 0x4D |
| not on the disc | 0x51, 0x52 |

0x14 and 0x4D shift because the 65816 loader's upload loop takes another path when the song
data crosses a ROM bank, and on the disc they sit at other addresses.

Layout (SNES addresses, bank C7 = file 0x070000). On the disc everything from C7:2500 on sits
0x92 bytes lower, and TOSE adjusted every pointer to match:

| Address | Contents |
|---|---|
| C7:0000 | 65816 sound code: jump table (0038 boot, 0140 command) |
| C7:0010 | 6 upload blocks: driver 0x1BEF bytes to ARAM 0200, tables to 2F00, 4700, 1E00, 1F80, 1F00 |
| C7:0AEA | sample pointer table, 62 x 24-bit |
| C7:0D18 | song pointer table, 83 x 24-bit on the cart, 81 on the disc |
| C7:0E11 | per-song sample list, 16 words per song |
| C7:1871 | per-song instrument settings, 36 bytes per song, sent to ARAM F120 |

Command protocol: write the command to WRAM 00:1E00..1E03 and call C7:0140. `10 nn FF FF`
plays song nn. The loader keeps a sample cache in 1E20..1E7F and only uploads samples the
new song needs.

## What the songs use (DSP register survey, songs 0x01..0x50)

- Envelopes: ADSR on every voice. GAIN is written once at init (0xA0).
- Echo: 77 songs. Delay (EDL) 5 in 80 songs (80 ms), feedback 60 to 100, echo volume 10 to 70.
  FIR is pass-through (7F 00 ..) except two low-pass sets.
- Pitch modulation: 17 songs. Noise: 8 songs.
- The PS1 SPU has ADSR, pitch modulation, noise and a programmable reverb, and its gaussian
  interpolation uses the same table as the SNES DSP.

## Driver load

The driver spends its idle time in a loop at ARAM 0299 (port check at 0B96, timer wait on
FD). Outside that loop it runs 100,000 to 160,000 SPC700 instructions per second (0x01:
100k, 0x45: 118k, 0x46: 160k).

## The engine (1.1)

| Part | File | What it does |
|---|---|---|
| SPC700 interpreter | `snesmod/spc_core.S` | runs the SNES driver unmodified, stepped on timer 0 ticks, idle loop skipped |
| AOT blocks | `tools/snesaudio/aot_mips.py` | at patch time, translates the driver's hot SPC700 blocks to MIPS and traps them in the interpreter |
| DSP to SPU bridge | `snesmod/spu_bridge.c` | turns DSP register writes into SPU voice writes: KON/KOF, pitch x 32000/44100, volumes, ADSR, NON, PMON, EON; echo becomes SPU reverb |
| Samples | `tools/snesaudio/pack.py` | decodes BRR from `/ROM.BIN`, re-encodes as PS1 ADPCM, unrolls loops to a common 16/28-sample boundary, and writes them over the BGM spans of a copy of `CHRONO.VB` (the 28 sound effect samples stay) |

The patcher writes three files: `/SNESMOD.BIN` (module code, AOT blocks, driver ARAM image and
sample table), `/SNESSEQ.BIN` (81 songs, 3 sectors each) and `/SNESVB.BIN` (407,584 bytes, the
size of `CHRONO.VB`). No SNES driver byte is in the patch or the prebuilt module; the unit test
`test_snesmod_prebuilt_structure_and_zero_game_data` checks that.

RAM used:

| Range | Contents |
|---|---|
| 0x801F0000..0x801F32FF | ARAM 0000..32FF |
| 0x801F3300..0x801F5FFF | module code and AOT blocks (0x2D00 bytes) |
| 0x80030800..0x80030CFF | ARAM F100..F5FF |
| 0x80031900 | ARAM saved across battles |
| 0x80031E00 | module BSS (0x1E0 bytes) |

Songs 0x51 and 0x52, missing from the disc bank, play the PS1 version. Switching Music between
SNES and the other settings uploads the other sample set to SPU RAM and restarts the current
song.

## How it was planned

1. Run the SNES driver unmodified in an SPC700 interpreter on the PS1, stepping it when
   timer 0 ticks and skipping the idle loop. At roughly 35 CPU cycles per SPC700
   instruction that is 4 to 6 million cycles per second, 12 to 17 % of the PS1 CPU. This
   has to be measured against the game's own load, battles first.
2. Do not emulate the DSP mixer. Translate DSP register writes to SPU voices: KON/KOF,
   pitch x 32000/44100, volumes, ADSR to the PS1 envelope, NON, PMON, EON.
3. Samples: decode BRR at patch time from the player's `/ROM.BIN`, re-encode as PS1 ADPCM
   (`pepa.systems.ps1.spuadpcm`). BRR loops start on 16-sample blocks and PS1 loops on
   28-sample blocks, so loops are unrolled until both line up.
4. Echo: SPU reverb set up as one delay line with feedback (80 ms). This is the part that
   will not match the SNES exactly.
5. Open questions: free main RAM for the driver's ARAM (about 18 KB is code and song data;
   samples live only in SPU RAM), free SPU RAM next to `CHRONO.VB` (407 KB), and what to play
   for 0x51 and 0x52.

The 65816 loader runs only on song changes; on the PS1 it can be replaced by direct writes
into the emulated ARAM once its effect is known (the harness can dump ARAM: `ram:FILE`).
