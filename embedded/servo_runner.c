#include "servo_policy.h"
#include <stdio.h>
int main(void){servo_policy_t s;servo_policy_init(&s);int e=0,a=0;char op;unsigned n;
 while(scanf(" %c %u",&op,&n)==2){
  if(op=='M'){e=n&1;a=(n>>1)&1;s.last_main=s.tick;}
  else if(op=='A')servo_policy_arm(&s,e,a);
  else if(op=='K')s.lease=s.tick;
  else if(op=='T')servo_policy_test(&s);
  else if(op=='V')servo_policy_visible_test(&s);
  else if(op=='S')servo_policy_stop(&s,1);
  else if(op=='N')for(unsigned i=0;i<n;i++)servo_policy_tick(&s,e,a);
  printf("%u %u %u %u %u %u %u %u\n",s.tick,s.armed,s.phase,s.pulse_us,s.cues,s.tests,s.aborts,s.reason);
 }return 0;}
