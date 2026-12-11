#include "hal_data.h"
void mpu3_entry(void);
void hal_entry(void) { mpu3_entry(); }
void R_BSP_WarmStart(bsp_warm_start_event_t event) {
    if (BSP_WARM_START_RESET == event) {
#if BSP_FEATURE_FLASH_LP_VERSION != 0
        R_FACI_LP->DFLCTL = 1U;
#endif
    }
    if (BSP_WARM_START_POST_C == event) R_IOPORT_Open(&g_ioport_ctrl, g_ioport.p_cfg);
}
/* The inherited, unopened ICU instance has no application role. */
void external_irq_callback(external_irq_callback_args_t *args) { (void)args; }
