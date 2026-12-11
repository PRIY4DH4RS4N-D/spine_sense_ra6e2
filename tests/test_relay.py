import os
import unittest,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'web'))
from relay_state import RelayState
class RelayTests(unittest.TestCase):
 def test_servo_only_arm_cannot_enable_coin_motor(self):
  source=R/'verification/relay_selection_native.c';exe=source.with_suffix('.exe')
  source.write_text('#include "servo_policy.h"\n#include "relay_policy.h"\nint main(void){servo_policy_t s;servo_policy_init(&s);if(!servo_policy_arm_outputs(&s,1,0,0))return 1;if(relay_should_run(s.armed&&s.relay_enabled,1,20000,10000))return 2;if(!servo_policy_arm_outputs(&s,1,0,1))return 3;if(!relay_should_run(s.armed&&s.relay_enabled,1,20000,10000))return 4;servo_policy_stop(&s,1);if(s.relay_enabled)return 5;return 0;}')
  subprocess.run([os.environ.get('CC','gcc'),'-Wall','-Wextra','-I'+str(R/'embedded'),str(source),str(R/'embedded/servo_policy.c'),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
 def test_native_continuous_envelope_and_release(self):
  source=R/'verification/relay_native_test.c';exe=source.with_suffix('.exe')
  source.write_text('#include "relay_policy.h"\nint main(void){for(unsigned t=0;t<10000;t+=20)if(relay_should_run(1,1,t,10000))return 1;for(unsigned t=10000;t<300000;t+=20)if(!relay_should_run(1,1,t,10000))return 2;if(relay_should_run(1,1,0,10000))return 3;if(relay_should_run(0,1,20000,10000))return 4;if(relay_should_run(1,0,20000,10000))return 5;return 0;}')
  subprocess.run([os.environ.get('CC','gcc'),'-Wall','-Wextra','-I'+str(R/'embedded'),str(source),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
 def test_telemetry_cannot_report_on_before_threshold_or_without_arm(self):
  for line in ('RV1,1,1,1,0,9999,10000,1','RV1,1,0,1,0,20000,10000,1','RV1,1,1,1,0,-1,10000,1'):
   r=RelayState();r.ingest(line);self.assertFalse(r.public()['fresh'])
 def test_telemetry_preserves_continuous_on_and_stale_is_unknown(self):
  r=RelayState();r.ingest('RV1,1,1,1,0,60000,10000,1');self.assertTrue(r.public()['on']);self.assertTrue(r.public()['continuous_until_neutral']);r.received=0;self.assertFalse(r.public()['fresh'])
 def test_release_telemetry_off(self):
  r=RelayState();r.ingest('RV1,1,1,0,1,0,10000,1');self.assertFalse(r.public()['on']);self.assertEqual(r.public()['pin_level'],1)
