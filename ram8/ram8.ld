/* 8 MB RAM Mega-Cache module linked at 0x80200000..0x80203FFF (16 KB).
 * Loaded once at boot ONLY when hardware 8 MB RAM is auto-detected. */
MEMORY { RAM8 (rwx) : ORIGIN = 0x80200000, LENGTH = 0x4000 }
SECTIONS
{
    .text : { KEEP(*(.text.entry)) *(.text*) } > RAM8
    .rodata : { *(.rodata*) } > RAM8
    .data : { *(.data*) *(.sdata*) } > RAM8
    __bss_start = .;
    .bss : { *(.sbss*) *(.bss*) *(COMMON) } > RAM8
    __bss_end = .;
    /DISCARD/ : { *(.comment) *(.MIPS.*) *(.reginfo) *(.pdr) *(.gnu.*) }
}
