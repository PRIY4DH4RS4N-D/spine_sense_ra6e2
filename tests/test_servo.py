import os
import unittest,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'web'))
from servo_state import parse_servo,ServoState,validate_bench_monitoring
class ServoTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.exe=R/'verification/servo_native.exe';subprocess.run([os.environ.get('CC','gcc'),'-std=c11','-Wall','-Wextra','-O2','-I'+str(R/'embedded'),str(R/'embedded/servo_policy.c'),str(R/'embedded/servo_runner.c'),'-o',str(cls.exe)],check=True)
 def run_steps(self,rows):return [list(map(int,line.split())) for line in subprocess.check_output([str(self.exe)],input=('\n'.join(rows)+'\n').encode()).decode().splitlines()]
 def test_off_at_boot_and_arm_requires_eligible(self):
  rows=self.run_steps(['N 1','A 0','N 1']);self.assertTrue(all(r[1:4]==[0,0,0] for r in rows))
 def test_bench_burst_is_bounded_and_no_repetition(self):
  rows=self.run_steps(['T 0']+['M 0','K 0','N 1']*520)
  self.assertEqual({r[3] for r in rows},{0,1300,1500,1700});self.assertEqual(rows[-1][1:4],[0,0,0]);self.assertEqual(rows[-1][4:6],[1,1])
  ticks=[r for r in rows if r[2]>0];self.assertEqual(max(r[0] for r in ticks),499)
  self.assertTrue(all(r[3]==1500 for r in ticks if r[0]<10 or r[0]>=490))
  changes=sum(a[3]!=b[3] for a,b in zip(ticks,ticks[1:]));self.assertEqual(changes,97)
 def test_stalled_main_loop_aborts_even_if_lease_exists(self):
  rows=self.run_steps(['T 0','N 6']);self.assertEqual(rows[-1][2:4],[0,0]);self.assertEqual(rows[-1][-1],5)
 def test_stop_mid_burst(self):
  rows=self.run_steps(['T 0','M 0','N 3','S 0']);self.assertEqual(rows[-1][1:4],[0,0,0]);self.assertEqual(rows[-1][6],1)
 def test_lease_expiry_and_sensor_fault(self):
  rows=self.run_steps(['M 1','A 0']+['M 1','N 1']*102);self.assertEqual(rows[-1][1],0);self.assertEqual(rows[-1][-1],2)
  rows=self.run_steps(['M 1','A 0','M 0','N 1']);self.assertEqual(rows[-1][-1],3)
 def test_one_cue_per_latched_alert(self):
  rows=self.run_steps(['M 1','A 0']+['M 3','K 0','N 1']*1700);self.assertEqual(rows[-1][4],1)
 def test_existing_alert_does_not_move_on_arm(self):
  rows=self.run_steps(['M 3','A 0']+['M 3','K 0','N 1']*80);self.assertEqual(rows[-1][4],0)
 def test_alert_clearing_stops_rocking_early(self):
  rows=self.run_steps(['M 1','A 0']+['M 3','K 0','N 1']*50+['M 1','N 1']);self.assertEqual(rows[-1][1:4],[1,0,0])
 def test_bench_test_needs_heartbeat_too(self):
  rows=self.run_steps(['T 0']+['M 0','N 1']*102);self.assertEqual(rows[-1][2:4],[0,0]);self.assertEqual(rows[-1][-1],2)
 def test_visible_check_is_separate_bounded_and_returns_to_center(self):
  rows=self.run_steps(['V 0']+['M 0','K 0','N 1']*510)
  self.assertEqual({r[3] for r in rows},{0,1400,1500,1600});self.assertEqual(rows[-1][1:4],[0,0,0])
  samples=[r for r in rows if r[0]==499];self.assertTrue(samples);self.assertEqual(samples[-1][3],1500)
 def test_armed_pulse_must_stay_inside_new_profile(self):
  self.assertIsNotNone(parse_servo('SV1,12,1,2,1700,0,0,0,0,500,31250,1562500,2499'))
  self.assertIsNone(parse_servo('SV1,12,1,2,1800,0,0,0,0,500,31250,1562500,2812'))
 def test_profile_proof_required_and_checked(self):
  s=ServoState();s.ingest('SV1,12,0,0,0,0,0,0,0,0,31250,1562500,2344');self.assertFalse(s.public()['profile_verified'])
  s.ingest('SVP1,5,1300,1700,5000,10000');self.assertTrue(s.public()['profile_verified'])
  s.ingest('SVP1,3,1400,1600,4000,10000');self.assertFalse(s.public()['profile_verified'])
  s.ingest('SVP1,2,1500,1550,4000,10000');self.assertFalse(s.public()['profile_verified'])
 def test_new_episode_respects_cooldown(self):
  rows=self.run_steps(['M 1','A 0']+['M 3','K 0','N 1']*60+['M 1','N 1']+['M 3','K 0','N 1']*100);self.assertEqual(rows[-1][4],1)
 def test_telemetry_validation(self):
  line='SV1,12,0,0,0,0,0,0,0,0,31250,1562500,2344';self.assertEqual(parse_servo(line)['nominal_frequency_hz'],50)
  self.assertIsNone(parse_servo('SV1,12,0,2,2400,0,0,0,0,0,31250,1562500,3750'));self.assertFalse(ServoState().public()['fresh'])
 def test_bench_monitoring_cannot_use_patient_or_other_rules(self):
  p={'active_profile':'P5','profiles':{'P5':{'configured':True,'restrictions':{'5':{'enabled':True}}}}}
  self.assertTrue(validate_bench_monitoring(p))
  p['active_profile']='P4'
  with self.assertRaises(ValueError):validate_bench_monitoring(p)
  p['active_profile']='P5';p['profiles']['P5']['restrictions']['1']={'enabled':True}
  with self.assertRaises(ValueError):validate_bench_monitoring(p)
  p['profiles']['P5']['restrictions'].pop('1');p['profiles']['P5']['configured']=False
  with self.assertRaises(ValueError):validate_bench_monitoring(p)
if __name__=='__main__':unittest.main()
