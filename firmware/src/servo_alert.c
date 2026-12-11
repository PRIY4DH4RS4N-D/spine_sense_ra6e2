/* SG90 positional servo: D6/P113/GTIOC2A. External 4.8-5 V supply, common GND.
 * Never connect its power to a GPIO or 3V3. Detach horn before first test.
 * Wide preset: 10-second maximum burst, 5 Hz, 1300/1700 us; neutral 1500 us.
 * Off-body CHECK uses the same endpoints at 1 Hz for visual inspection.
 * These are position commands, not a force limit or physical power cutoff.
 * Build: cd /d C:\SpineSenseV1 && build_firmware.bat
 * Flash with servo power OFF: flash_board.bat. Start: start_viewer.bat
 */
#include "hal_data.h"
#include "r_gpt.h"
#include "servo_policy.h"
#include "servo_alert.h"
#include "relay_alert.h"
#include "SEGGER_RTT.h"
#include "ble_uart.h"
#include <stdio.h>
#include <string.h>
static servo_policy_t policy;
static gpt_instance_ctrl_t timer;
static volatile bool eligible,alert;
static bool ready,pin_active;static uint32_t clock_hz,period;static timer_cfg_t cfg;
static volatile uint32_t high_edges,low_edges,high_cycle,min_width=UINT32_MAX,max_width,width_changes;static volatile bool high_seen,last_wide;
static void output(void){
 if(!policy.pulse_us){if(pin_active){R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_13,IOPORT_CFG_PORT_DIRECTION_OUTPUT|IOPORT_CFG_PORT_OUTPUT_LOW);pin_active=false;}return;}
 uint32_t count=(uint32_t)(((uint64_t)clock_hz*policy.pulse_us+500000)/1000000);
 R_GPT_DutyCycleSet(&timer,count,GPT_IO_PIN_GTIOCA);
 if(!pin_active){R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_13,IOPORT_CFG_PERIPHERAL_PIN|IOPORT_PERIPHERAL_GPT1);pin_active=true;}
}
static void callback(timer_callback_args_t *args){
 if(args->event==TIMER_EVENT_CYCLE_END){servo_policy_tick(&policy,eligible,alert);relay_alert_tick(policy.armed&&policy.relay_enabled);output();if(pin_active){bsp_io_level_t level;R_IOPORT_PinRead(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_13,&level);if(level==BSP_IO_LEVEL_HIGH){high_edges++;high_cycle=DWT->CYCCNT;high_seen=true;}}else high_seen=false;}
 else if(args->event==TIMER_EVENT_CAPTURE_A&&pin_active&&high_seen){bsp_io_level_t level;R_IOPORT_PinRead(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_13,&level);if(level==BSP_IO_LEVEL_LOW){uint32_t width=DWT->CYCCNT-high_cycle;low_edges++;if(width<min_width)min_width=width;if(width>max_width)max_width=width;bool wide=width>(SystemCoreClock/1000000u)*1525u;if(wide!=last_wide){width_changes++;last_wide=wide;}}high_seen=false;}
}
/* Every unused IRQ must be INVALID, never C's default zero (SCI0 owns IRQ0). */
static const gpt_extended_cfg_t extend={.gtioca={.output_enabled=true,.stop_level=GPT_PIN_LEVEL_LOW},.gtiocb={.output_enabled=false,.stop_level=GPT_PIN_LEVEL_LOW},.capture_a_irq=(IRQn_Type)9,.capture_b_irq=FSP_INVALID_VECTOR,.capture_a_ipl=10,.capture_b_ipl=BSP_IRQ_DISABLED,.compare_match_c_irq=FSP_INVALID_VECTOR,.compare_match_d_irq=FSP_INVALID_VECTOR,.compare_match_e_irq=FSP_INVALID_VECTOR,.compare_match_f_irq=FSP_INVALID_VECTOR,.compare_match_c_ipl=BSP_IRQ_DISABLED,.compare_match_d_ipl=BSP_IRQ_DISABLED,.compare_match_e_ipl=BSP_IRQ_DISABLED,.compare_match_f_ipl=BSP_IRQ_DISABLED};
void servo_alert_init(void){
 servo_policy_init(&policy);R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_13,IOPORT_CFG_PORT_DIRECTION_OUTPUT|IOPORT_CFG_PORT_OUTPUT_LOW);
 clock_hz=R_FSP_SystemClockHzGet(FSP_PRIV_CLOCK_PCLKD)/64;period=clock_hz/50;
 cfg=(timer_cfg_t){.mode=TIMER_MODE_PWM,.period_counts=period,.duty_cycle_counts=clock_hz*1500/1000000,.source_div=TIMER_SOURCE_DIV_64,.channel=2,.p_callback=callback,.p_extend=&extend,.cycle_end_ipl=10,.cycle_end_irq=(IRQn_Type)8};
 fsp_err_t e=R_GPT_Open(&timer,&cfg);if(e==FSP_SUCCESS)e=R_GPT_Start(&timer);ready=e==FSP_SUCCESS;
 SEGGER_RTT_printf(0,"#SERVO_INIT ready=%u pin=D6_P113 GPT2 period=%u clock_hz=%u output_disabled=1\n",ready,period,clock_hz);
}
void servo_alert_update(bool valid,bool active){FSP_CRITICAL_SECTION_DEFINE;FSP_CRITICAL_SECTION_ENTER;eligible=valid;alert=active;policy.last_main=policy.tick;FSP_CRITICAL_SECTION_EXIT;}
void servo_alert_stop(void){FSP_CRITICAL_SECTION_DEFINE;FSP_CRITICAL_SECTION_ENTER;servo_policy_stop(&policy,1);relay_alert_stop();output();FSP_CRITICAL_SECTION_EXIT;}
bool servo_alert_command(const char *cmd){
 if(strncmp(cmd,"V1SERVO,",8))return false;
 bool accepted=false;FSP_CRITICAL_SECTION_DEFINE;FSP_CRITICAL_SECTION_ENTER;
 if(!strcmp(cmd,"V1SERVO,STOP")){servo_policy_stop(&policy,1);relay_alert_stop();output();accepted=true;}
 else if(ready&&!strcmp(cmd,"V1SERVO,ARM"))accepted=servo_policy_arm(&policy,eligible,alert);
 else if(ready&&!strcmp(cmd,"V1SERVO,ARM_ONLY"))accepted=servo_policy_arm_outputs(&policy,eligible,alert,false);
 else if(ready&&!strcmp(cmd,"V1SERVO,KEEP")&&(policy.armed||policy.testing)){policy.lease=policy.tick;accepted=true;}
 else if(ready&&!strcmp(cmd,"V1SERVO,TEST"))accepted=servo_policy_test(&policy);
 else if(ready&&!strcmp(cmd,"V1SERVO,CHECK"))accepted=servo_policy_visible_test(&policy);
 FSP_CRITICAL_SECTION_EXIT;
 if(strcmp(cmd,"V1SERVO,KEEP"))SEGGER_RTT_printf(0,"#SERVO_COMMAND accepted=%u %s\n",accepted,cmd);
 return true;
}
void servo_alert_report(void){
 servo_policy_t s;FSP_CRITICAL_SECTION_DEFINE;FSP_CRITICAL_SECTION_ENTER;s=policy;FSP_CRITICAL_SECTION_EXIT;
 unsigned remaining=s.armed&&((uint32_t)(s.tick-s.lease)<=100)?(100-(uint32_t)(s.tick-s.lease))*20:0;
 char out[220];int n=snprintf(out,sizeof(out),"SV1,%lu,%u,%u,%u,%lu,%lu,%lu,%u,%u,%lu,%lu,%lu\n",(unsigned long)s.tick,s.armed,s.phase,s.pulse_us,(unsigned long)s.cues,(unsigned long)s.tests,(unsigned long)s.aborts,s.reason,remaining,(unsigned long)period,(unsigned long)clock_hz,(unsigned long)(ready?R_GPT2->GTCCR[0]:0));
 SEGGER_RTT_Write(0,out,(unsigned)n);ble_uart_queue(out,(unsigned)n);
 n=snprintf(out,sizeof(out),"SVM1,%lu,%lu,%lu,%lu,%lu\n",(unsigned long)high_edges,(unsigned long)low_edges,(unsigned long)(min_width==UINT32_MAX?0:min_width),(unsigned long)max_width,(unsigned long)width_changes);SEGGER_RTT_Write(0,out,(unsigned)n);
 n=snprintf(out,sizeof(out),"SVP1,%u,%u,%u,%u,10000\n",SERVO_PROFILE_ID,SERVO_LOW_US,SERVO_HIGH_US,SERVO_DIRECTION_CHANGES_PER_SECOND*500u);SEGGER_RTT_Write(0,out,(unsigned)n);
}
