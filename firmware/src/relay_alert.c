/* D5/P409 -> user-confirmed 3.3-V-compatible, active-LOW relay module IN.
 * Relay VCC 5 V. Motor load uses separate regulated 2.5-3.3 V, NO contact.
 * Uses physical-alert arming/lease/watchdog. No burst timeout while deviated.
 */
#include "hal_data.h"
#include "relay_alert.h"
#include "relay_policy.h"
#include "SEGGER_RTT.h"
#include <stdio.h>
static volatile bool initialized,valid,on,last_armed;
static volatile uint32_t deviation_ms,trigger_ms;
static unsigned cycles;
static void set_output(bool active){
 if(initialized&&active!=on){
  fsp_err_t e=R_IOPORT_PinWrite(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_09,active?BSP_IO_LEVEL_LOW:BSP_IO_LEVEL_HIGH);
  if(e==FSP_SUCCESS){on=active;if(active)cycles++;}
  else {initialized=false;on=false;}
 }
}
void relay_alert_init(void){
 initialized=R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_09,IOPORT_CFG_PORT_DIRECTION_OUTPUT|IOPORT_CFG_PORT_OUTPUT_HIGH)==FSP_SUCCESS;
 valid=on=last_armed=false;deviation_ms=0;trigger_ms=10000;
 SEGGER_RTT_printf(0,"#RELAY_INIT ready=%u D5_P409 active_LOW off_at_boot continuous_until_neutral=1\n",initialized);
}
void relay_alert_update(bool fresh,uint32_t elapsed,uint32_t threshold){
 FSP_CRITICAL_SECTION_DEFINE;FSP_CRITICAL_SECTION_ENTER;
 valid=fresh;deviation_ms=elapsed;trigger_ms=threshold;
 if(!fresh||!elapsed)set_output(false);
 FSP_CRITICAL_SECTION_EXIT;
}
void relay_alert_tick(bool armed){last_armed=armed;set_output(relay_should_run(armed,initialized&&valid,deviation_ms,trigger_ms));}
void relay_alert_stop(void){valid=false;last_armed=false;set_output(false);}
void relay_alert_report(void){
 FSP_CRITICAL_SECTION_DEFINE;FSP_CRITICAL_SECTION_ENTER;
 bool a=last_armed,r=initialized,v=on;uint32_t d=deviation_ms,t=trigger_ms;unsigned c=cycles;
 bsp_io_level_t level=BSP_IO_LEVEL_HIGH;fsp_err_t e=initialized?R_IOPORT_PinRead(&g_ioport_ctrl,BSP_IO_PORT_04_PIN_09,&level):FSP_ERR_NOT_OPEN;
 FSP_CRITICAL_SECTION_EXIT;
 char out[100];int n=snprintf(out,sizeof(out),"RV1,%u,%u,%u,%u,%lu,%lu,%u\n",r,a,v,e==FSP_SUCCESS?(unsigned)level:2u,(unsigned long)d,(unsigned long)t,c);
 SEGGER_RTT_Write(0,out,(unsigned)n);
}
