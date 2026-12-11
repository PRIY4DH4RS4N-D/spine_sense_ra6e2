ENTRY(Reset_Handler)
MEMORY {
 FLASH (rx) : ORIGIN = 0x00000000, LENGTH = 256K
 RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 40K
 OFS0 (r) : ORIGIN = 0x0100A100, LENGTH = 4
 OFS1 (r) : ORIGIN = 0x0100A200, LENGTH = 4
}
SECTIONS {
 .vectors : { KEEP(*(.fixed_vectors)) KEEP(*(.application_vectors)) } >FLASH
 .text : { *(.text*) *(.rodata*) KEEP(*(.init)) KEEP(*(.fini)) . = ALIGN(4);
   __init_array_start = .; KEEP(*(SORT(.init_array.*))) KEEP(*(.init_array)) __init_array_end = .;
 } >FLASH
 .ARM.extab : { *(.ARM.extab*) } >FLASH
 .ARM.exidx : { __exidx_start = .; *(.ARM.exidx*) __exidx_end = .; } >FLASH
 .dtc (NOLOAD) : ALIGN(1024) { *(.fsp_dtc_vector_table) } >RAM
 .data : ALIGN(4) { __data_start = .; *(.data*) *(.ram_from_flash*) *(.ram_code_from_flash*) . = ALIGN(4); __data_end = .; } >RAM AT>FLASH
 __data_load = LOADADDR(.data);
 .noinit (NOLOAD) : ALIGN(8) { *(.bss.g_main_stack) *(.bss.g_heap) *(.ram_noinit*) *(.noinit*) } >RAM
 .bss (NOLOAD) : ALIGN(8) { __bss_start = .; *(.bss*) *(COMMON) . = ALIGN(8); __bss_end = .; } >RAM
 .ofs0 : { KEEP(*(.option_setting_ofs0)) } >OFS0
 .ofs1 : { KEEP(*(.option_setting_ofs1_sec)) } >OFS1
 /DISCARD/ : { *(.note*) *(.comment*) }
}
ASSERT(__bss_end <= ORIGIN(RAM) + LENGTH(RAM), "RAM overflow")
