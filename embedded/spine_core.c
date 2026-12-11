#include "spine_core.h"
#include <math.h>
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#define DEG (57.29577951308232f)
void spine_from_physical(const int16_t input[3][6],float model_channels[18]){
 /* Same physical connections: MPU1 upper, MPU2 middle, MPU3 lower. */
 for(unsigned s=0;s<3;s++)for(unsigned j=0;j<6;j++)model_channels[s*6+j]=input[s][j]/(j<3?16384.f:131.f);
}
/* Instant pose reference, reusing previously measured gyro offsets. mg / mdps. */
bool spine_reference_parse(const char *payload,spine_reference_t *reference){
 spine_reference_t next;const char *p=payload;
 for(unsigned s=0;s<3;s++){
  float norm=0;
  for(unsigned j=0;j<6;j++){
   char *end;errno=0;long v=strtol(p,&end,10);
   if(end==p||errno==ERANGE||v<(j<3?-2500:-19999)||v>(j<3?2500:19999))return false;
   if(s==2&&j==5){if(*end)return false;}else if(*end!=',')return false;
   float value=(float)v*.001f;
   if(j<3){next.acc[s][j]=value;norm+=value*value;}else next.gyro[s][j-3]=value;
   p=end+(*end==',');
  }
  if(norm<.04f||norm>6.25f)return false;
 }
 *reference=next;return true;
}
static void rotation(const float a[3],float r[3][3]){
 float n=sqrtf(a[0]*a[0]+a[1]*a[1]+a[2]*a[2]);
 float x=a[0]/fmaxf(n,1.e-8f),y=a[1]/fmaxf(n,1.e-8f),z=a[2]/fmaxf(n,1.e-8f);
 memset(r,0,9*sizeof(float));r[0][0]=r[1][1]=r[2][2]=1;
 if(y<-.9999f){r[1][1]=r[2][2]=-1;return;}
 float k[3][3]={{0,-x,0},{x,0,z},{0,-z,0}},den=fmaxf(1+y,1.e-7f);
 for(unsigned i=0;i<3;i++)for(unsigned j=0;j<3;j++){float sum=0;for(unsigned h=0;h<3;h++)sum+=k[i][h]*k[h][j];r[i][j]+=k[i][j]+sum/den;}
}
static void measure(const float *raw,const float *bias,const float r[3][3],float *flex,float *lat,float *axial,float *trans,float *norm){
 float aligned[3]={0},gyro[3],total=0,dot=0;
 *norm=sqrtf(raw[0]*raw[0]+raw[1]*raw[1]+raw[2]*raw[2]);
 for(unsigned i=0;i<3;i++){
  for(unsigned j=0;j<3;j++)aligned[i]+=r[i][j]*raw[j];
  gyro[i]=raw[i+3]-bias[i];total+=gyro[i]*gyro[i];dot+=gyro[i]*raw[i]/fmaxf(*norm,1.e-8f);
 }
 *flex=atan2f(aligned[2],aligned[1])*DEG;
 *lat=atan2f(aligned[0],hypotf(aligned[1],aligned[2]))*DEG;
 *axial=dot;*trans=sqrtf(fmaxf(0,total-dot*dot));
}
void spine_features(const float signal[SPINE_WINDOW][18],const spine_reference_t *ref,float features[SPINE_FEATURE_COUNT]){
 for(unsigned sensor=0;sensor<3;sensor++){
  float r[3][3];rotation(ref->acc[sensor],r);
  float flex_sum=0,flex_sq=0,lat_sum=0,lat_sq=0,norm_sum=0,norm_sq=0,forward=0,extension=0,lateral=0,axial_sq=0,trans_sq=0;
  for(unsigned t=0;t<SPINE_WINDOW;t++){
   float f,l,a,tr,n;measure(signal[t]+sensor*6,ref->gyro[sensor],r,&f,&l,&a,&tr,&n);
   flex_sum+=f;flex_sq+=f*f;lat_sum+=l;lat_sq+=l*l;norm_sum+=n;norm_sq+=n*n;
   forward=fmaxf(forward,f);extension=fmaxf(extension,-f);lateral=fmaxf(lateral,fabsf(l));axial_sq+=a*a;trans_sq+=tr*tr;
  }
  float *o=features+sensor*9,inv=1.f/SPINE_WINDOW;
  o[0]=flex_sum*inv;o[1]=forward;o[2]=extension;o[3]=lateral;o[4]=sqrtf(axial_sq*inv);o[5]=sqrtf(trans_sq*inv);
  o[6]=sqrtf(fmaxf(0,norm_sq*inv-(norm_sum*inv)*(norm_sum*inv)));
  o[7]=sqrtf(fmaxf(0,flex_sq*inv-o[0]*o[0]));o[8]=sqrtf(fmaxf(0,lat_sq*inv-(lat_sum*inv)*(lat_sum*inv)));
 }
}
void spine_instant(const float raw[18],const spine_reference_t *ref,spine_angles_t values[3]){
 for(unsigned s=0;s<3;s++){
  float r[3][3],f,l,a,tr,n;rotation(ref->acc[s],r);measure(raw+s*6,ref->gyro[s],r,&f,&l,&a,&tr,&n);
  values[s].forward=fmaxf(0,f);values[s].extension=fmaxf(0,-f);values[s].lateral=fabsf(l);
  /* Gravity-projected angular speed in deg/s; not an absolute yaw angle. */
  values[s].axial_rate=fabsf(a);
 }
}
spine_prediction_t spine_predict(const float features[SPINE_FEATURE_COUNT]){
 spine_prediction_t p={-1,0,false};
 for(unsigned i=0;i<SPINE_FEATURE_COUNT;i++)if(!isfinite(features[i]))return p;
 unsigned index=0;
 for(unsigned step=0;step<SPINE_MODEL_NODES;step++){
  const spine_tree_node_t *n=&spine_tree[index];
  if(n->feature<0){p.class_id=n->class_id;p.vote=n->vote;p.valid=true;return p;}
  int next=features[n->feature]<=n->threshold?n->left:n->right;
  if(next<0||next>=SPINE_MODEL_NODES)return p;
  index=(unsigned)next;
 }
 return p;
}
void spine_alert_reset(spine_alert_state_t *state){memset(state,0,sizeof(*state));state->alert_class=255;}
int spine_alert_update(spine_alert_state_t *state,const spine_restriction_t *cfg,const spine_angles_t a[3],int movement,uint32_t ms,bool valid){
 float dt=state->last_ms?(uint32_t)(ms-state->last_ms)/1000.f:0;state->last_ms=ms;
 if(!valid||dt>.25f||!cfg->configured||cfg->profile_id<1||cfg->profile_id>5||(cfg->profile_id!=5&&!cfg->clinician_confirmed)){
  spine_alert_reset(state);state->last_ms=ms;return valid?movement:-1;
 }
 float maxv[5]={0};
 for(unsigned s=0;s<3;s++)if(cfg->sensor_mask&(1u<<s)){
  maxv[1]=fmaxf(maxv[1],a[s].forward);maxv[2]=fmaxf(maxv[2],a[s].extension);maxv[3]=fmaxf(maxv[3],a[s].lateral);maxv[4]=fmaxf(maxv[4],a[s].axial_rate);
 }
 bool deviated=fmaxf(fmaxf(maxv[1],maxv[2]),maxv[3])>cfg->neutral_deg;
 state->non_neutral_s=deviated?state->non_neutral_s+dt:0;
 if(state->non_neutral_s>=cfg->sustained_s)state->sustained=1;
 state->clear_elapsed_s=deviated?0:state->clear_elapsed_s+dt;
 if(state->clear_elapsed_s>=cfg->clear_s){state->sustained=0;state->alert=0;state->alert_class=255;}
 for(unsigned c=1;c<=4;c++){
  bool excess=(cfg->enabled_mask&(1u<<c))&&maxv[c]>cfg->limit_deg[c];
  state->restricted_s[c]=excess?state->restricted_s[c]+dt:0;
  if(excess&&state->restricted_s[c]>=cfg->duration_s[c]){state->alert=1;state->alert_class=(uint8_t)c;}
 }
 if(state->sustained&&(cfg->enabled_mask&(1u<<5))){state->alert=1;state->alert_class=5;}
 return state->sustained?5:movement;
}
