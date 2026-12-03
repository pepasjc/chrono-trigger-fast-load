# Entry stubs placed first in the hook blob.
    .set noreorder
    .section .text.start
    .globl boot_clear
    .globl hook_load_entry

# Called from the exe's entry (0x80035ec0) after the original BSS loop,
# which now stops at 0x80099F30. Zero what lies past the hook blob up to the
# original BSS end 0x8009FC30. Link register is $t1; only $t0/$t2 touched,
# $v0 is live in the caller.
boot_clear:
    la      $t0, __blob_end
1:  sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
#ifdef REGION_JP
    lui     $t2, 0x800A
    addiu   $t2, $t2, 0x1F50          # 0x800A1F50
#else
    lui     $t2, 0x800A
    addiu   $t2, $t2, -0x3D0          # 0x8009FC30
#endif
    sltu    $t2, $t0, $t2
    bnez    $t2, 1b
    nop
    # the blob's own .bss
    la      $t0, __bss_start
    la      $t2, __bss_end
2:  sltu    $t3, $t0, $t2
    beqz    $t3, 3f
    nop
    sw      $zero, 0($t0)
    b       2b
    addiu   $t0, $t0, 4
    # verified-zero scratch regions: 0x80031000..0x80031900 (lsub/dslots/vbslots) & 0x80032E00..0x800341E0 (LUT/InflateSm/spad/tail)
    # strictly disjoint from 0x80032400..0x80032DFF (SNES WRAM2 save-shadow: inventory/chars/names/gold)!
3:  lui     $t0, 0x8003
    ori     $t0, $t0, 0x1000
    lui     $t2, 0x8003
    ori     $t2, $t2, 0x1900
4:  sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    sltu    $t3, $t0, $t2
    bnez    $t3, 4b
    nop
    lui     $t0, 0x8003
    ori     $t0, $t0, 0x2E00
    lui     $t2, 0x8003
    ori     $t2, $t2, 0x41E0
5:  sw      $zero, 0($t0)
    addiu   $t0, $t0, 4
    sltu    $t3, $t0, $t2
    bnez    $t3, 5b
    nop
    lui     $t0, 0x801F
    ori     $t0, $t0, 0xAB00
    sw      $zero, 0($t0)
    lui     $t0, 0x801E
    ori     $t0, $t0, 0x4000
    sw      $zero, 0($t0)
    jr      $t1
    nop

# Stack-safe entry stubs: if caller's $sp is inside PS1 Scratchpad (0x1F80xxxx,
# e.g. KAZ), switch to a 2.25 KB Main RAM stack (0x801FC700..0x801FCFE0) so
# hooks and Scratchpad-backed inflate never touch or overflow the caller's stack.
    .globl hook_lz_entry
    .globl hook_wait_entry
    .globl hook_wait2_entry

hook_load_entry:
    la      $t3, hook_load
spad_check:
    srl     $t0, $sp, 16
    addiu   $t0, $t0, -0x1F80
    beqz    $t0, call_on_ram_stack
    nop
    jr      $t3
    nop
call_on_ram_stack:
    lw      $t1, 0x10($sp)
    move    $t2, $sp
    lui     $sp, 0x801F
    ori     $sp, $sp, 0xCFE0
    sw      $t2, 0x18($sp)
    sw      $ra, 0x1C($sp)
    jalr    $t3
    sw      $t1, 0x10($sp)
    lw      $ra, 0x1C($sp)
    lw      $sp, 0x18($sp)
    jr      $ra
    nop

hook_lz_entry:
    la      $t3, hook_lz
    b       spad_check
    nop

hook_wait_entry:
    la      $t3, hook_wait
    b       spad_check
    nop

hook_wait2_entry:
    la      $t3, hook_wait2
    b       spad_check
    nop

# The original LZ16 decompressor past its first two instructions.
    .globl lz_orig
lz_orig:
    move    $a3, $a0
#ifdef REGION_JP
    j       0x80046fe8
#else
    j       0x8004704c
#endif
    move    $a2, $a1

    .globl orig_LoadImage
orig_LoadImage:
#ifdef REGION_JP
    j       0x80054238
#else
    j       0x8005337c
#endif
    nop

    .globl orig_MoveImage
orig_MoveImage:
#ifdef REGION_JP
    j       0x800542f8
#else
    j       0x8005343c
#endif
    nop

    .globl orig_StoreImage
orig_StoreImage:
#ifdef REGION_JP
    j       0x800567b4
#else
    j       0x800558d8
#endif
    nop

    .globl orig_ClearImage
orig_ClearImage:
    addiu   $sp, $sp, -0x28
#ifdef REGION_JP
    j       0x80054118
#else
    j       0x8005325c
#endif
    sw      $s3, 0x1c($sp)

# BIOS FlushCache (A0:44) with interrupts off. The BIOS routine loads k0 and then does
# `jr k0`; an interrupt in that window returns with k0 = 0xBFC01938 and the CPU loops on
# that jr forever (seen on MiSTer: New Game stalled ~1 in 2 on the Japan build).
# The A0 dispatcher (RAM 0x5C4) uses t0/t1 and FlushCache (0xBFC01920..0xBFC01A58) t0-t4, at,
# k0: SR and the return address stay in t5/t7 across the call (the blob has no room for a frame).
    .globl bios_flush_cache
bios_flush_cache:
    mfc0    $t5, $12
    move    $t7, $ra
    li      $t6, -2
    and     $t6, $t5, $t6
    mtc0    $t6, $12                # SR.IEc = 0
    li      $t2, 0xA0
    jalr    $t2
    li      $t1, 0x44
    mtc0    $t5, $12                # SR as the caller had it
    jr      $t7
    nop

# Resident Native Pause Menu (NMENU) entry stubs for KOK0 (Towns) & KAZ0 (World Map).
# Uses spad_check so KAZ0 Scratchpad stack switches safely to Main RAM stack.
hook_nmenu_entry:
    la      $t3, hook_nmenu
    b       spad_check
    nop

    .globl hook_nmenu_kok
hook_nmenu_kok:
    lui     $v0, 0x8003
    lbu     $v0, -0x1bf9($v0)       # 0x8002E407: non-zero if mid-fadeout to MENU.BIN
    nop
    bnez    $v0, 2f
    nop
    jal     hook_nmenu_entry
    move    $a0, $zero
    beqz    $v0, 1f
    nop
2:  lui     $a1, 0x8002
    ori     $a1, $a1, 0xe119
#ifdef REGION_JP
    j       0x800c69f0
    lbu     $a0, 0($a1)
1:  j       0x800c6aac
#else
    j       0x800c4a18
    lbu     $a0, 0($a1)
1:  j       0x800c4ad4
#endif
    nop

    .globl hook_nmenu_kaz
hook_nmenu_kaz:
    lui     $v0, 0x8003
    lbu     $v0, -0x1d84($v0)       # 0x8002E27C: 5 = Triangle Pause, else Party Switch
    addiu   $v1, $zero, 5
    bne     $v0, $v1, 2f
    nop
    jal     hook_nmenu_entry
    addiu   $a0, $zero, 1
    beqz    $v0, 1f
    addiu   $t0, $v0, -2
    bnez    $t0, 2f                 # 1: original MENU.BIN
    nop
    la      $t0, kaz_skip_menu      # 2: leader changed - the original pause path
    addiu   $t1, $zero, 1           #    without MENU.BIN reloads the leader graphics
    sb      $t1, 0($t0)
2:  lui     $s0, 0x1f80
    ori     $s0, $s0, 0x3d0
#ifdef REGION_JP
    j       0x800b1c1c
    nop
1:  j       0x800b21b8
#else
    j       0x800b0060
    nop
1:  j       0x800b0664
#endif
    nop

# KAZ MENU.BIN + KAZ reload call jumps here (build.py patch).
# After NMENU changed the leader on the world map, skip MENU.BIN once: KAZ's own
# re-setup after the call then loads the new leader's graphics, as after the menu.
    .section .text.dead52, "ax"
    .globl hook_kaz_menu
hook_kaz_menu:
    la      $t0, kaz_skip_menu
    lbu     $t1, 0($t0)
    nop
    beqz    $t1, 1f
    nop
    jr      $ra
    sb      $zero, 0($t0)
#ifdef REGION_JP
1:  j       0x80039cf8
#else
1:  j       0x80039d5c
#endif
    nop

    .section .bss
    .globl kaz_skip_menu
kaz_skip_menu:
    .space  4
