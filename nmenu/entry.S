    .section .text.entry, "ax"
    .set noreorder
    .globl _start
_start:
    .word 0x4E4D454E        /* magic: "NMEN" */
    j     nmenu_main
    nop
