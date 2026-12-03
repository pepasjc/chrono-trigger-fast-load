/* Second boot card (fan-patch disclaimer + artwork) for Chrono Trigger (SLUS-01363) - tools/bootcards.py.
 *
 * Entered from Card 1's wipe routine: GPU is 320x240 NTSC 15-bit, display on at (0,0), VRAM fill
 * to black issued, timer 1 mode = 0. Bare metal: no BIOS call, no stack, only t0-t9 / at touched.
 *
 *   1. Wait GPU idle+ready, upload 320x240 15-bit picture (IMG_AT) to VRAM (0,256) while screen
 *      shows black (0,0), then flip display start to (0,256) tear-free.
 *   2. Hold HOLD_FRAMES frames of LINES h-blanks; from SKIP_AFTER onward, poll Pad 1 via bare-metal
 *      SIO so START or X ends the hold early (tested on Beetle PSX, SwanStation, and real PS1/MiSTer).
 *   3. Fill VRAM black, restore display start (0,0), timer 1 mode 0, JOY_CTRL 0.
 *   4. Copy wipe routine to 0x801ff000, zero IMG_AT..card2_end, and jump to SLUS original pc0 (ENTRY).
 */
        .set noreorder
        .set noat
        .section .card2, "ax"
        .globl card2_start
card2_start:
        lui     $t0, 0x1f80
        lui     $t1, 0x1400
1:      lw      $t9, 0x1814($t0)                /* GPUSTAT bits 26 + 28: idle and ready */
        nop
        and     $t9, $t9, $t1
        bne     $t9, $t1, 1b
        nop
        lui     $t1, 0xa000                     /* GP0(A0): CPU -> VRAM, (0,256), 320 x 240 */
        sw      $t1, 0x1810($t0)
        lui     $t1, 256
        sw      $t1, 0x1810($t0)
        lui     $t1, 240
        ori     $t1, $t1, 320
        sw      $t1, 0x1810($t0)
        li      $t2, IMG_AT
        li      $t3, IMG_AT + IMG_WORDS * 4
2:      lw      $t4, 0($t2)                     /* one word = two pixels */
        addiu   $t2, $t2, 4
        nop
        nop
        nop
        nop
        sw      $t4, 0x1810($t0)
        bne     $t2, $t3, 2b
        nop
3:      lw      $t9, 0x1814($t0)                /* transfer complete: ready for command */
        nop
        srl     $t9, $t9, 28
        andi    $t9, $t9, 1
        beqz    $t9, 3b
        nop
        lui     $t1, 0x0504                     /* GP1(05): display start (0,256) */
        sw      $t1, 0x1814($t0)

        move    $t8, $zero                      /* frames shown */
4:      ori     $t1, $zero, 0x0100              /* timer 1: clock = h-blank, reset count */
        sw      $t1, 0x1114($t0)
        addiu   $t8, $t8, 1
        sltiu   $t9, $t8, SKIP_AFTER
        bnez    $t9, 9f
        nop
        /* pad 1: 01 42 00 00 00; t5 = byte index, t6 = byte 3, t7 = byte 4 */
        ori     $t1, $zero, 0x000d              /* JOY_MODE: baud factor 1, 8 bits */
        sh      $t1, 0x1048($t0)
        ori     $t1, $zero, 0x0088              /* JOY_BAUD: 250 kHz */
        sh      $t1, 0x104e($t0)
        ori     $t1, $zero, 0x0013              /* JOY_CTRL: TX enable, /JOY1 low, ack */
        sh      $t1, 0x104a($t0)
        ori     $t9, $zero, 0x0400
6:      addiu   $t9, $t9, -1
        bnez    $t9, 6b
        nop
        ori     $t6, $zero, 0xff
        ori     $t7, $zero, 0xff
        move    $t5, $zero
7:      ori     $t4, $zero, 16
70:     lhu     $t9, 0x1044($t0)                /* drain RX FIFO */
        addiu   $t4, $t4, -1
        andi    $t9, $t9, 2
        beqz    $t9, 71f
        nop
        lbu     $t9, 0x1040($t0)
        bnez    $t4, 70b
        nop
71:     lbu     $t9, 0x1040($t0)                /* extra read for Beetle/Mednafen */
        ori     $t1, $zero, 0x01
        beqz    $t5, 72f
        nop
        ori     $t1, $zero, 0x42
        ori     $t9, $zero, 1
        beq     $t5, $t9, 72f
        nop
        move    $t1, $zero
72:     ori     $t9, $zero, 0x0400              /* wait TX ready */
73:     lhu     $t4, 0x1044($t0)
        addiu   $t9, $t9, -1
        andi    $t4, $t4, 1
        bnez    $t4, 74f
        nop
        bnez    $t9, 73b
        nop
74:     sw      $t1, 0x1040($t0)
        ori     $t9, $zero, 0x1000              /* wait RX ready */
        ori     $t3, $zero, 0xff
75:     lhu     $t4, 0x1044($t0)
        addiu   $t9, $t9, -1
        andi    $t4, $t4, 2
        bnez    $t4, 76f
        nop
        bnez    $t9, 75b
        nop
        b       77f
        nop
76:     lbu     $t3, 0x1040($t0)
77:
        ori     $t9, $zero, 3
        bne     $t5, $t9, 78f
        nop
        move    $t6, $t3
78:     ori     $t9, $zero, 4
        bne     $t5, $t9, 79f
        nop
        move    $t7, $t3
79:     ori     $t9, $zero, 0x0400              /* pad ack delay */
791:    addiu   $t9, $t9, -1
        bnez    $t9, 791b
        nop
        addiu   $t5, $t5, 1
        sltiu   $t9, $t5, 5
        bnez    $t9, 7b
        nop
        sh      $zero, 0x104a($t0)              /* deselect */
        andi    $t6, $t6, 0x08                  /* START pressed (active low) */
        beqz    $t6, 10f
        nop
        andi    $t7, $t7, 0x40                  /* X pressed (active low) */
        beqz    $t7, 10f
        nop
9:      lhu     $t9, 0x1110($t0)
        nop
        sltiu   $t9, $t9, LINES
        bnez    $t9, 9b
        nop
        sltiu   $t9, $t8, HOLD_FRAMES
        bnez    $t9, 4b
        nop

10:     lui     $t1, 0x1400
101:    lw      $t9, 0x1814($t0)                /* wait idle and ready */
        nop
        and     $t9, $t9, $t1
        bne     $t9, $t1, 101b
        nop
        lui     $t1, 0x0200                     /* GP0(02): fill black, (0,0) 1008 x 511 */
        sw      $t1, 0x1810($t0)
        sw      $zero, 0x1810($t0)
        lui     $t1, 0x01ff
        ori     $t1, $t1, 0x03f0
        sw      $t1, 0x1810($t0)
        lui     $t1, 0x0500                     /* GP1(05): display start (0,0) */
        sw      $t1, 0x1814($t0)
        sw      $zero, 0x1114($t0)              /* timer 1 mode 0 */
        sh      $zero, 0x104a($t0)              /* pad port deselected */
        /* wipe routine runs uncached from 0xa01ff000 (immune to stale R3000 I-cache) */
        la      $t2, wipe
        la      $t3, wipe_end
        lui     $t4, 0xa01f
        ori     $t4, $t4, 0xf000
        move    $t5, $t4
11:     lw      $t6, 0($t2)
        addiu   $t2, $t2, 4
        sw      $t6, 0($t4)
        bne     $t2, $t3, 11b
        addiu   $t4, $t4, 4
        li      $t2, IMG_AT
        la      $t3, card2_end
        la      $t7, ENTRY
        jr      $t5
        nop
wipe:   sw      $zero, 0($t2)                   /* position independent */
        addiu   $t2, $t2, 4
        bne     $t2, $t3, wipe
        nop
        jr      $t7
        nop
wipe_end:
        .balign 4
card2_end:
