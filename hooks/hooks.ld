/* Hook blob at PsyQ debug-font buffers (0x80099F30..0x8009E338)
 * plus 5 verified-dead replaced SLUS code slots (0 external callers/refs). */
MEMORY {
    FNT      (rwx) : ORIGIN = 0x80099F30, LENGTH = 0x4408
    FNTDEAD  (rwx) : ORIGIN = 0x80052314, LENGTH = 0x032C
    DEADLOAD (rwx) : ORIGIN = 0x8003B7F0, LENGTH = 0x0230
    DEADMVN  (rwx) : ORIGIN = 0x8003B40C, LENGTH = 0x0090
    DEADMVP  (rwx) : ORIGIN = 0x8003B4A4, LENGTH = 0x0090
    DEADVW   (rwx) : ORIGIN = 0x80051794, LENGTH = 0x0090
    DEADCONV (rwx) : ORIGIN = 0x800385A8, LENGTH = 0x0210
    DEAD57   (rwx) : ORIGIN = 0x80057D18, LENGTH = 0x0124
    DEAD53   (rwx) : ORIGIN = 0x800535BC, LENGTH = 0x00AC
    DEAD52   (rwx) : ORIGIN = 0x80052F24, LENGTH = 0x00A4
    DEAD47   (rwx) : ORIGIN = 0x800477C0, LENGTH = 0x00A8
    DEADW1   (rwx) : ORIGIN = 0x8003BB7C, LENGTH = 0x0040
    DEADW2   (rwx) : ORIGIN = 0x8003BB3C, LENGTH = 0x0038
    DEADREV  (rwx) : ORIGIN = 0x80048954, LENGTH = 0x04D0
}
SECTIONS
{
    .text.fntdead  : { KEEP(*(.text.fntdead))  } > FNTDEAD
    .text.deadload : { KEEP(*(.text.deadload)) } > DEADLOAD
    .text.deadmvn  : { KEEP(*(.text.deadmvn))  } > DEADMVN
    .text.deadmvp  : { KEEP(*(.text.deadmvp))  } > DEADMVP
    .text.deadvw   : { KEEP(*(.text.deadvw))   } > DEADVW
    .text.deadconv : { KEEP(*(.text.deadconv)) } > DEADCONV
    .text.dead57   : { KEEP(*(.text.dead57))   } > DEAD57
    .text.dead53   : { KEEP(*(.text.dead53))   } > DEAD53
    .text.dead52   : { KEEP(*(.text.dead52))   } > DEAD52
    .text.dead47   : { KEEP(*(.text.dead47))   } > DEAD47
    .text.deadw1   : { KEEP(*(.text.deadw1))   } > DEADW1
    .text.deadw2   : { KEEP(*(.text.deadw2))   } > DEADW2
    .text.deadrev  : { KEEP(*(.text.deadrev.entry)) KEEP(*(.text.deadrev)) } > DEADREV
    .text : { KEEP(*(.text.start)) *(.text*) } > FNT
    .rodata : { *(.rodata*) } > FNT
    .data : { *(.data*) *(.sdata*) } > FNT
    __bss_start = .;
    .bss : { *(.sbss*) *(.bss*) *(COMMON) } > FNT
    __bss_end = .;
    . = ALIGN(4);
    __blob_end = .;
    load_log = 0x800341E0;
    /DISCARD/ : { *(.comment) *(.MIPS.*) *(.reginfo) *(.pdr) *(.gnu.*) }
}
