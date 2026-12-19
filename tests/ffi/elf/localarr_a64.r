
g10_aarch64-O0.o:	file format elf64-littleaarch64

RELOCATION RECORDS FOR [.text.vu_kind_name]:
OFFSET           TYPE                     VALUE
000000000000000c R_AARCH64_ADR_PREL_PG_HI21 .data.rel.ro
0000000000000010 R_AARCH64_ADD_ABS_LO12_NC .data.rel.ro

RELOCATION RECORDS FOR [.text.glue_clear]:
OFFSET           TYPE                     VALUE
0000000000000014 R_AARCH64_ADR_PREL_PG_HI21 .data.rel.ro+0x18
0000000000000018 R_AARCH64_ADD_ABS_LO12_NC .data.rel.ro+0x18

RELOCATION RECORDS FOR [.data.rel.ro]:
OFFSET           TYPE                     VALUE
0000000000000000 R_AARCH64_ABS64          .rodata.str1.1
0000000000000008 R_AARCH64_ABS64          .rodata.str1.1+0x4
0000000000000010 R_AARCH64_ABS64          .rodata.str1.1+0x8
0000000000000018 R_AARCH64_ABS64          free
0000000000000020 R_AARCH64_ABS64          .text.no_release
0000000000000028 R_AARCH64_ABS64          free
0000000000000030 R_AARCH64_ABS64          .text.no_release

RELOCATION RECORDS FOR [.eh_frame]:
OFFSET           TYPE                     VALUE
000000000000001c R_AARCH64_PREL32         .text.vu_kind_name
0000000000000034 R_AARCH64_PREL32         .text.glue_clear
000000000000005c R_AARCH64_PREL32         .text.no_release
