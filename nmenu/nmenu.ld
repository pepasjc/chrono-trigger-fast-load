ENTRY(_start)
SECTIONS {
    . = 0x801E4000;
    .text : {
        *(.text.entry)
        *(.text .text.*)
    }
    .rodata : ALIGN(4) {
        *(.rodata .rodata.*)
    }
    .data : ALIGN(4) {
        *(.data .data.*)
    }
    .bss : ALIGN(4) {
        __nmenu_bss_start = .;
        *(.bss .bss.* COMMON)
        . = ALIGN(4);
        __nmenu_bss_end = .;
    }
    . = ALIGN(4);
    __nmenu_tables = .;
    __nmenu_end = .;
    /DISCARD/ : {
        *(.comment) *(.pdr) *(.reginfo) *(.MIPS.abiflags)
        *(.gnu.attributes) *(.eh_frame) *(.note*)
    }
}
