#include "servo_policy.h"
#include <string.h>
void servo_policy_init(servo_policy_t *s){memset(s,0,sizeof(*s));}
void servo_policy_stop(servo_policy_t *s,unsigned reason){if(s->phase)s->aborts++;s->armed=0;s->relay_enabled=0;s->phase=0;s->testing=0;s->pulse_us=0;s->consumed=1;s->reason=(uint8_t)reason;}
static void start(servo_policy_t *s){s->phase=1;s->started=s->tick;s->last_cue=s->tick;s->has_cued=1;s->consumed=1;s->cues++;s->pulse_us=1500;s->reason=0;}
bool servo_policy_arm_outputs(servo_policy_t *s,bool eligible,bool alert,bool relay_enabled){if(!eligible||(uint32_t)(s->tick-s->last_main)>5||s->phase)return false;s->armed=1;s->relay_enabled=relay_enabled;s->lease=s->tick;s->consumed=alert;s->reason=0;return true;}
bool servo_policy_arm(servo_policy_t *s,bool eligible,bool alert){return servo_policy_arm_outputs(s,eligible,alert,true);}
bool servo_policy_test(servo_policy_t *s){if(s->armed||s->phase||(uint32_t)(s->tick-s->last_main)>5)return false;s->testing=1;s->lease=s->tick;s->tests++;start(s);return true;}
bool servo_policy_visible_test(servo_policy_t *s){if(!servo_policy_test(s))return false;s->testing=2;return true;}
void servo_policy_tick(servo_policy_t *s,bool eligible,bool alert){
 s->tick++;
 if((s->armed||s->phase)&&(uint32_t)(s->tick-s->last_main)>5){servo_policy_stop(s,5);return;}
 if(s->armed&&!eligible){servo_policy_stop(s,3);return;}
 if((s->armed||s->testing)&&(uint32_t)(s->tick-s->lease)>100){servo_policy_stop(s,2);return;}
 /* Once a configured alert clears, stop its motion without requiring Stop. */
 if(s->armed&&!alert&&s->phase&&!s->testing){s->phase=0;s->pulse_us=0;}
 if(!alert)s->consumed=0;
 if(s->armed&&alert&&!s->consumed&&!s->phase&&(!s->has_cued||(uint32_t)(s->tick-s->last_cue)>=1500))start(s);
 if(s->phase){
  uint32_t elapsed=s->tick-s->started;
  if(elapsed>=SERVO_BURST_TICKS){s->phase=0;s->pulse_us=0;s->testing=0;}
  else if(s->testing==2){
   if(elapsed<50u){s->phase=1;s->pulse_us=1500;}
   else if(elapsed>=450u){s->phase=3;s->pulse_us=1500;}
   else{s->phase=(((elapsed-50u)/25u)&1u)?2:1;s->pulse_us=s->phase==2?1600:1400;}
  }
  else{
   if(elapsed<SERVO_SETTLE_TICKS){s->phase=1;s->pulse_us=SERVO_NEUTRAL_US;}
   else if(elapsed>=SERVO_BURST_TICKS-SERVO_SETTLE_TICKS){s->phase=3;s->pulse_us=SERVO_NEUTRAL_US;}
   else{s->phase=(((elapsed-SERVO_SETTLE_TICKS)*SERVO_DIRECTION_CHANGES_PER_SECOND/50u)&1u)?2:1;s->pulse_us=s->phase==2?SERVO_HIGH_US:SERVO_LOW_US;}
  }
 }
}
