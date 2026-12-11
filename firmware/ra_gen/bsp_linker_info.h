#ifndef MPU3_BSP_LINKER_INFO_H
#define MPU3_BSP_LINKER_INFO_H
#include <stdint.h>
typedef struct { uint32_t copy_64:8, external:8, source_type:8, destination_type:8; } bsp_init_type_t;
typedef struct { uint32_t *p_base, *p_limit; bsp_init_type_t type; } bsp_init_zero_info_t;
typedef struct { uint32_t *p_base, *p_limit, *p_load; bsp_init_type_t type; } bsp_init_copy_info_t;
typedef struct { uint32_t *p_base, *p_limit; } bsp_init_nocache_info_t;
typedef struct {
    uint32_t zero_count; const bsp_init_zero_info_t *p_zero_list;
    uint32_t copy_count; const bsp_init_copy_info_t *p_copy_list;
    uint32_t nocache_count; const bsp_init_nocache_info_t *p_nocache_list;
} bsp_init_info_t;
extern const bsp_init_info_t g_init_info;
#endif
