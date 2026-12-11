#include "spine_core.h"
#include <stdio.h>
int main(void){
 spine_restriction_t c={0};unsigned pid,configured,confirmed,mask,regions;
 if(scanf("%u%u%u%u%u%f%f%f",&pid,&configured,&confirmed,&mask,&regions,&c.neutral_deg,&c.sustained_s,&c.clear_s)!=8)return 2;
 c.profile_id=pid;c.configured=configured;c.clinician_confirmed=confirmed;c.enabled_mask=mask;c.sensor_mask=regions;
 for(unsigned i=1;i<5;i++)if(scanf("%f%f",&c.limit_deg[i],&c.duration_s[i])!=2)return 3;
 spine_alert_state_t s;spine_alert_reset(&s);unsigned ms,valid;int movement;spine_angles_t a[3];
 while(scanf("%u%u%d",&ms,&valid,&movement)==3){for(unsigned i=0;i<3;i++)if(scanf("%f%f%f%f",&a[i].forward,&a[i].extension,&a[i].lateral,&a[i].axial_rate)!=4)return 4;int state=spine_alert_update(&s,&c,a,movement,ms,valid);printf("%d %u %u %.6f\n",state,s.alert,s.alert_class,s.non_neutral_s);}
 return 0;
}
