
g8_x86_64-O2.o:	file format elf64-x86-64

RELOCATION RECORDS FOR [.text.vu_drop]:
OFFSET           TYPE                     VALUE
0000000000000008 R_X86_64_PC32            .data.rel.ro-0x4

RELOCATION RECORDS FOR [.text.glue_releaser]:
OFFSET           TYPE                     VALUE
000000000000000a R_X86_64_PC32            .data.rel.ro+0xc

RELOCATION RECORDS FOR [.data.rel.ro]:
OFFSET           TYPE                     VALUE
0000000000000000 R_X86_64_64              .text.vu_drop_a
0000000000000008 R_X86_64_64              .text.vu_drop_b
0000000000000010 R_X86_64_64              free
0000000000000018 R_X86_64_64              .text.keep
0000000000000020 R_X86_64_64              .text.keep
0000000000000028 R_X86_64_64              free

RELOCATION RECORDS FOR [.eh_frame]:
OFFSET           TYPE                     VALUE
0000000000000020 R_X86_64_PC32            .text.vu_drop
0000000000000034 R_X86_64_PC32            .text.glue_releaser
0000000000000048 R_X86_64_PC32            .text.keep
000000000000005c R_X86_64_PC32            .text.vu_drop_a
0000000000000070 R_X86_64_PC32            .text.vu_drop_b
