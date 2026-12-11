/* SpineSense V1: offline-trained model; operational samples never train it.
 * 100 synchronized samples, upper/middle/lower order. Alerts disabled on boot.
 */
#include "v1.h"
#include "spine_core.h"
#include "spine_fixtures.h"
#include "hal_data.h"
#include "SEGGER_RTT.h"
#include "ble_uart.h"
#include "servo_alert.h"
#include "relay_alert.h"
#include "ml_guard.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static float window[100][18],mean[18],m2[18];
static spine_reference_t reference;
static spine_restriction_t config={.profile_id=5,.neutral_deg=12,.sustained_s=10,.clear_s=1.2f,.sensor_mask=7};
static spine_alert_state_t alerts;
static unsigned filled,cal_samples,cal_state=1,steps;
static int movement=-1,state=-1;
static float vote;
static uint32_t last_sample,last_emit,inference_cycles,cal_wait=1000;
static unsigned selftest;
static ml_guard_t guard;
static float diagnostic_features[SPINE_FEATURE_COUNT];
static unsigned inference_seq,quality_flags;
static int raw_movement=-1;
static void emit_ml(uint32_t ms){
 char out[720];int leaf=-1;unsigned node=0;
 if(raw_movement>=0)for(unsigned depth=0;depth<SPINE_MODEL_NODES;depth++){
  const spine_tree_node_t *n=&spine_tree[node];
  if(n->feature<0){leaf=(int)node;break;}
  int next=diagnostic_features[n->feature]<=n->threshold?n->left:n->right;
  if(next<0||next>=SPINE_MODEL_NODES)break;
  node=(unsigned)next;
 }
 int n=snprintf(out,sizeof(out),"ML1,%u,%lu,%d,%d,%u,%u,%u,%lu,%d,%s",inference_seq,(unsigned long)ms,raw_movement,movement,quality_flags,guard.streak,(unsigned)(vote*1000),(unsigned long)inference_cycles,leaf,SPINE_MODEL_HASH);
 /* Exact float32 bits avoid nano-printf's optional floating-point formatter. */
 for(unsigned i=0;i<SPINE_FEATURE_COUNT;i++){uint32_t bits;memcpy(&bits,&diagnostic_features[i],sizeof(bits));n+=snprintf(out+n,sizeof(out)-(size_t)n,",0x%08lx",(unsigned long)bits);}
 out[n++]='\n';SEGGER_RTT_Write(0,out,(unsigned)n);
}
static void emit(uint32_t ms){
 char out[220];
 int n=snprintf(out,sizeof(out),"V1,%lu,%d,%d,%u,%u,%u,%u,%u,%u,%lu,%u,%u,%s,%lu\n",
 (unsigned long)ms,movement,state,cal_state,config.profile_id,config.configured,alerts.alert,alerts.alert_class,
 (unsigned)(vote*1000),(unsigned long)(alerts.non_neutral_s*1000),filled,selftest,SPINE_MODEL_HASH,(unsigned long)inference_cycles);
 SEGGER_RTT_Write(0,out,(unsigned)n);ble_uart_queue(out,(unsigned)n);
 SEGGER_RTT_WriteString(0,"MAP1,2,0,1,2\n");
 servo_alert_report();
 relay_alert_report();
}
void v1_init(void){
 spine_alert_reset(&alerts);
 ml_guard_reset(&guard);
 relay_alert_init();
 servo_alert_init();
 for(unsigned i=0;i<10;i++)if(spine_predict(spine_test_features[i]).class_id==spine_test_labels[i])selftest++;
 R_IOPORT_PinCfg(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_12,IOPORT_CFG_PORT_DIRECTION_OUTPUT|IOPORT_CFG_PORT_OUTPUT_LOW);
 SEGGER_RTT_printf(0,"#V1_SELFTEST %u/10 model=%s synthetic_fixtures_only=1\n",selftest,SPINE_MODEL_HASH);
}
void v1_command(char *cmd){
 if(servo_alert_command(cmd))return;
 if(!strncmp(cmd,"V1REF,",6)){
  spine_reference_t next;servo_alert_stop();
  if(!spine_reference_parse(cmd+6,&next)){SEGGER_RTT_WriteString(0,"#V1REF_REJECTED invalid_reference\n");return;}
  reference=next;cal_state=2;filled=steps=0;movement=state=-1;vote=0;
  ml_guard_reset(&guard);spine_alert_reset(&alerts);
  SEGGER_RTT_WriteString(0,"#V1REF_APPLIED instant_pose_reference existing_measured_gyro_offsets\n");return;
 }
 if(!strcmp(cmd,"V1CAL")||!strncmp(cmd,"V1CFG,",6))servo_alert_stop();
 if(strcmp(cmd,"V1CAL")==0){cal_state=1;cal_wait=last_sample+1000;cal_samples=filled=steps=0;movement=state=-1;ml_guard_reset(&guard);memset(mean,0,sizeof(mean));memset(m2,0,sizeof(m2));spine_alert_reset(&alerts);SEGGER_RTT_WriteString(0,"#V1CAL settle_1_second_then_150_stationary_samples\n");return;}
 if(strncmp(cmd,"V1CFG,",6)!=0)return;
 char original[320];snprintf(original,sizeof(original),"%s",cmd);
 float v[16];unsigned n=0;char *token=strtok(cmd+6,",");
 while(token&&n<16){char *end;float x=strtof(token,&end);if(*end||!isfinite(x))break;v[n++]=x;token=strtok(NULL,",");}
 bool ok=n==16&&!token;
 if(ok){for(unsigned i=0;i<5;i++)if(v[i]!=floorf(v[i]))ok=false;
  ok=ok&&v[0]>=1&&v[0]<=5&&v[1]>=0&&v[1]<=1&&v[2]>=0&&v[2]<=1&&v[3]>=0&&v[3]<=62&&((unsigned)v[3]&1)==0&&v[4]>=1&&v[4]<=7;
  ok=ok&&v[5]>=2&&v[5]<=60&&v[6]>=1&&v[6]<=300&&v[7]>=.2f&&v[7]<=10;
  for(unsigned c=0;c<4;c++)ok=ok&&v[8+c*2]>=2&&v[8+c*2]<=150&&v[9+c*2]>=.2f&&v[9+c*2]<=300;
  ok=ok&&(!v[1]||v[0]==5||v[2]==1);
 }
 if(!ok){SEGGER_RTT_WriteString(0,"#V1CFG_REJECTED invalid_configuration\n");return;}
 config.profile_id=(uint8_t)v[0];config.configured=(uint8_t)v[1];config.clinician_confirmed=(uint8_t)v[2];config.enabled_mask=(uint8_t)v[3];config.sensor_mask=(uint8_t)v[4];
 config.neutral_deg=v[5];config.sustained_s=v[6];config.clear_s=v[7];
 for(unsigned c=1;c<=4;c++){config.limit_deg[c]=v[6+c*2];config.duration_s[c]=v[7+c*2];}
 spine_alert_reset(&alerts);char ack[360];int len=snprintf(ack,sizeof(ack),"#V1CFG_APPLIED %s\n",original);SEGGER_RTT_Write(0,ack,(unsigned)len);ble_uart_queue(ack,(unsigned)len);
}
void v1_poll(void){
 static char cmd[320];static unsigned used;char ch;
 while(SEGGER_RTT_Read(0,&ch,1)==1){if(ch=='\n'){cmd[used]=0;v1_command(cmd);used=0;}else if(ch!='\r'){if(used<sizeof(cmd)-1)cmd[used++]=ch;else used=0;}}
}
void v1_sample(const int16_t input[3][6],uint32_t ms,bool fresh){
 float raw[18];
 bool gap=last_sample&&(uint32_t)(ms-last_sample)>60;last_sample=ms;
 if(!fresh||gap){filled=0;movement=state=-1;ml_guard_reset(&guard);spine_alert_reset(&alerts);if(cal_state==1){cal_samples=0;memset(mean,0,sizeof(mean));memset(m2,0,sizeof(m2));}goto report;}
 /* Role swap only: physical MPU1 is upper, MPU2 middle, MPU3 lower. */
 spine_from_physical(input,raw);
 if(cal_state==1){
  if((int32_t)(ms-cal_wait)<0)goto report;
  cal_samples++;
  for(unsigned j=0;j<18;j++){float d=raw[j]-mean[j];mean[j]+=d/cal_samples;m2[j]+=d*(raw[j]-mean[j]);}
  if(cal_samples>=150){bool ok=true;
   for(unsigned s=0;s<3;s++){float norm=0,as=0,gs=0;for(unsigned j=0;j<6;j++){unsigned k=s*6+j;float sd=sqrtf(m2[k]/149);if(j<3)as=fmaxf(as,sd);else gs=fmaxf(gs,sd);if(sd>(j<3?.012f:.25f)||(j>=3&&fabsf(mean[k])>20))ok=false;if(j<3)norm+=mean[k]*mean[k];}
    if(norm<.64f||norm>1.44f)ok=false;
    SEGGER_RTT_printf(0,"#V1CAL_REGION %u max_acc_sd_milli_g=%u max_gyro_sd_milli_dps=%u gravity_milli_g=%u\n",s+1,(unsigned)(as*1000),(unsigned)(gs*1000),(unsigned)(sqrtf(norm)*1000));
   }
   cal_state=ok?2:3;filled=0;
   if(ok)for(unsigned s=0;s<3;s++)for(unsigned j=0;j<3;j++){reference.acc[s][j]=mean[s*6+j];reference.gyro[s][j]=mean[s*6+j+3];}
   SEGGER_RTT_printf(0,"#V1CAL %s n=150\n",ok?"ACCEPTED":"REJECTED_MOVEMENT_OR_INVALID_GRAVITY");
  }
  goto report;
 }
 if(cal_state!=2)goto report;
 if(filled==100){memmove(window,window+1,99*18*sizeof(float));filled=99;}memcpy(window[filled++],raw,sizeof(raw));
 if(filled==100&&++steps%25==0){
  uint32_t start=DWT->CYCCNT;quality_flags=ml_window_quality(window);
  spine_prediction_t p={-1,0,false};memset(diagnostic_features,0,sizeof(diagnostic_features));
  if(!quality_flags){spine_features(window,&reference,diagnostic_features);p=spine_predict(diagnostic_features);}
  raw_movement=p.class_id;vote=p.vote;movement=ml_guard_update(&guard,p,quality_flags);
  inference_cycles=DWT->CYCCNT-start;inference_seq++;emit_ml(ms);
 }
 spine_angles_t angles[3];spine_instant(raw,&reference,angles);state=spine_alert_update(&alerts,&config,angles,movement,ms,filled==100&&movement>=0);
report:
 relay_alert_update(fresh&&!gap&&cal_state==2&&filled==100&&movement>=0&&config.configured&&(config.profile_id==5||config.clinician_confirmed)&&(config.enabled_mask&(1u<<5)),(uint32_t)(alerts.non_neutral_s*1000.f),(uint32_t)(config.sustained_s*1000.f));
 servo_alert_update(fresh&&!gap&&cal_state==2&&filled==100&&movement>=0&&config.configured&&(config.profile_id==5||config.clinician_confirmed),alerts.alert);
 R_IOPORT_PinWrite(&g_ioport_ctrl,BSP_IO_PORT_01_PIN_12,alerts.alert?BSP_IO_LEVEL_HIGH:BSP_IO_LEVEL_LOW);
 if((uint32_t)(ms-last_emit)>=200){last_emit=ms;emit(ms);}
}
