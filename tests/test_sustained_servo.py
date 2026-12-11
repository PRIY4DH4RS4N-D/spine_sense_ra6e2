import os
"""Native firmware-engine boundary test; never actuates physical hardware."""
import subprocess,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[1]
class SustainedServoTest(unittest.TestCase):
 def test_ten_seconds_then_repeated_strokes_and_clear(self):
  source=R/'verification/sustained_servo_native.c';exe=source.with_suffix('.exe')
  source.write_text('''#include "spine_core.h"
#include "servo_policy.h"
int main(void){
 spine_restriction_t c={.profile_id=5,.configured=1,.enabled_mask=32,.neutral_deg=12,.sustained_s=10,.clear_s=1.2f,.sensor_mask=7};
 spine_alert_state_t a;spine_alert_reset(&a);servo_policy_t s;servo_policy_init(&s);
 spine_angles_t values[3]={{0}};if(!servo_policy_arm(&s,1,0))return 1;
 int first=-1,low=0,high=0;
 for(int i=0;i<580;i++){
  values[0].forward=20;spine_alert_update(&a,&c,values,1,1000+i*20,1);
  s.last_main=s.tick;s.lease=s.tick;servo_policy_tick(&s,1,a.alert);
  if(s.cues&&first<0)first=i;
  if(i<500&&(a.alert||s.phase||s.cues))return 2;
  low|=s.pulse_us==SERVO_LOW_US;high|=s.pulse_us==SERVO_HIGH_US;
 }
 if(first<500||first>502||!low||!high||s.cues!=1)return 3;
 for(int i=580;i<650;i++){
  values[0].forward=0;spine_alert_update(&a,&c,values,0,1000+i*20,1);
  s.last_main=s.tick;s.lease=s.tick;servo_policy_tick(&s,1,a.alert);
 }
 if(a.alert||s.phase||s.pulse_us)return 4;
 return 0;
}''')
  subprocess.run([os.environ.get('CC','gcc'),'-std=c11','-O2','-Wall','-Wextra','-I'+str(R/'embedded'),str(source),str(R/'embedded/spine_core.c'),str(R/'embedded/servo_policy.c'),'-lm','-o',str(exe)],check=True)
  subprocess.run([str(exe)],check=True)
