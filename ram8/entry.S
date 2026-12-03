# Fixed jump table at 0x80200000 for the 8 MB RAM Mega-Cache module.
    .set noreorder
    .section .text.entry
    .globl _start
_start:
    .word   0x384D4152              # +0x00: magic "RAM8"
    j       ram8_init               # +0x04: void ram8_init(const u32 *arc_lba)
    nop
    j       ram8_ovl_ready          # +0x0C: int  ram8_ovl_ready(int idx, u32 nblob)
    nop
    j       ram8_ovl_save           # +0x14: void ram8_ovl_save(int idx, int k, const u8 *src, u32 len)
    nop
    j       ram8_ovl_load           # +0x1C: int  ram8_ovl_load(int idx, int k, u8 *dst, u32 len)
    nop
    j       ram8_arc_load           # +0x24: int  ram8_arc_load(int kind, u32 off, u8 *dst, u32 ns)
    nop
    j       ram8_arc_save_begin     # +0x2C: void ram8_arc_save_begin(int kind, u32 off, const u8 *src, u32 ns)
    nop
    j       ram8_arc_save_upto      # +0x34: void ram8_arc_save_upto(const u8 *ready_ptr)
    nop
    j       ram8_pf_pick            # +0x3C: int  ram8_pf_pick(int mode, u32 cur_map, u32 *out)
    nop
    j       ram8_pf_commit          # +0x44: void ram8_pf_commit(int kind, u32 off, const u8 *stage, u32 ns)
    nop
