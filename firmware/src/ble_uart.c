/* DA16600 stock-AT Wi-Fi adapter. Historical filename retained for FSP build.
 * Radio operation UNVERIFIED: the attached module needs UART0 recovery.
 * This code never writes module firmware, boot indexes, OTP, or flash.
 */
#include "hal_data.h"
#include "r_sci_uart.h"
#include "SEGGER_RTT.h"
#include "ble_uart.h"
#include "v1.h"
#include "network_config.h"
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
static sci_uart_instance_ctrl_t uart;static baud_setting_t baud;
static volatile bool tx_busy;static volatile unsigned head,tail;
static char rx[1024],tx[650];static unsigned used,offset;static bool opened;
static unsigned stage;static uint32_t deadline,last_cycle;static uint64_t ticks;
static unsigned cid=1;
static uint32_t milliseconds(void){uint32_t c=DWT->CYCCNT;ticks+=(uint32_t)(c-last_cycle);last_cycle=c;return (uint32_t)(ticks/(SystemCoreClock/1000));}
static void callback(uart_callback_args_t *a){if(a->event==UART_EVENT_TX_COMPLETE)tx_busy=false;if(a->event==UART_EVENT_RX_CHAR){unsigned n=(head+1)%sizeof(rx);if(n!=tail){rx[head]=(char)a->data;head=n;}}}
static const sci_uart_extended_cfg_t extend={.clock=SCI_UART_CLOCK_INT,.rx_edge_start=SCI_UART_START_BIT_FALLING_EDGE,.noise_cancel=SCI_UART_NOISE_CANCELLATION_DISABLE,.p_baud_setting=&baud,.rx_fifo_trigger=SCI_UART_RX_FIFO_TRIGGER_MAX,.flow_control=SCI_UART_FLOW_CONTROL_RTS,.flow_control_pin=(bsp_io_port_pin_t)0xffff,.rs485_setting={.enable=SCI_UART_RS485_DISABLE}};
static const uart_cfg_t cfg={.channel=9,.data_bits=UART_DATA_BITS_8,.parity=UART_PARITY_OFF,.stop_bits=UART_STOP_BITS_1,.p_callback=callback,.p_context=0,.p_extend=&extend,.p_transfer_tx=0,.p_transfer_rx=0,.rxi_ipl=12,.txi_ipl=12,.tei_ipl=12,.eri_ipl=12,.rxi_irq=VECTOR_NUMBER_SCI9_RXI,.txi_irq=VECTOR_NUMBER_SCI9_TXI,.tei_irq=VECTOR_NUMBER_SCI9_TEI,.eri_irq=VECTOR_NUMBER_SCI9_ERI};
static void queue(const char *s){used=(unsigned)strlen(s);memcpy(tx,s,used);offset=0;}
void ble_uart_init(void){fsp_err_t r=R_SCI_UART_BaudCalculate(115200,true,5000,&baud);if(r==FSP_SUCCESS)r=R_SCI_UART_Open(&uart,&cfg);opened=r==FSP_SUCCESS;SEGGER_RTT_WriteString(0,"#WIFI prepared_stock_AT_path radio_unverified\n");deadline=milliseconds()+2000;}
bool ble_uart_queue(const char *s,unsigned n){
 if(!opened||stage!=6||used||tx_busy||n>480)return false;
 int k=snprintf(tx,sizeof(tx),"\033S%u%u,0,0,",cid,n);memcpy(tx+k,s,n);used=(unsigned)k+n;offset=0;return true;
}
void ble_uart_poll(void){
 uint32_t now=milliseconds();static char line[512];static unsigned count;
 while(tail!=head){char ch=rx[tail];tail=(tail+1)%sizeof(rx);
  if(ch=='\n'||ch=='\r'){if(!count)continue;line[count]=0;count=0;
   if(!strcmp(line,"OK")&&stage==1){stage=2;deadline=now+15000;char cmd[180];snprintf(cmd,sizeof(cmd),"AT+WFJAPA=%s,%s\r\n",SPINE_WIFI_SSID,SPINE_WIFI_PASSWORD);if(!used)queue(cmd);}
   if(!strncmp(line,"+WFJAP:1",8)){stage=4;deadline=now+1000;}
   if(!strncmp(line,"+TRTC:",6)){unsigned value=(unsigned)strtoul(line+6,0,10);if(value<10){cid=value;stage=6;SEGGER_RTT_WriteString(0,"#WIFI TCP_CLIENT_EVENT received verify_server_packets\n");}}
   if(!strncmp(line,"+TRDTC:",7)){char *command=strstr(line,"V1CFG,");if(!command)command=strstr(line,"V1CAL");if(!command)command=strstr(line,"V1SERVO,");if(command)v1_command(command);}
   if(!strncmp(line,"ERROR",5)||!strncmp(line,"+TRXTC:",7)||!strncmp(line,"+WFJAP:0",8)){stage=0;deadline=now+10000;}
  }else if(count<sizeof(line)-1&&ch>=32&&ch<127)line[count++]=ch;else count=0;
 }
 if(!opened)return;
 if(used&&!tx_busy){unsigned n=used-offset;if(n>32)n=32;tx_busy=true;if(R_SCI_UART_Write(&uart,(uint8_t*)tx+offset,n)==FSP_SUCCESS){offset+=n;if(offset==used)used=offset=0;}else tx_busy=false;return;}
 if(used||tx_busy)return;
 if(stage==4&&(int32_t)(now-deadline)>=0){char cmd[100];snprintf(cmd,sizeof(cmd),"AT+TRTC=%s,%u\r\n",SPINE_WIFI_HOST,SPINE_WIFI_PORT);queue(cmd);stage=5;deadline=now+10000;}
 else if(stage!=6&&(int32_t)(now-deadline)>=0){queue("AT\r\n");stage=1;deadline=now+10000;}
}
