#include "bsp_linker_info.h"
extern uint32_t __bss_start, __bss_end, __data_start, __data_end, __data_load;
static const bsp_init_zero_info_t zeros[] = {{ &__bss_start, &__bss_end, {0} }};
static const bsp_init_copy_info_t copies[] = {{ &__data_start, &__data_end, &__data_load, {0} }};
const bsp_init_info_t g_init_info = { 1, zeros, 1, copies, 0, 0 };
