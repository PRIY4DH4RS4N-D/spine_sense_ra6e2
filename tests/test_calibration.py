from pathlib import Path
import sys,time,unittest,math
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'web'))
from telemetry import Tracker,parse
from fusion import quat_mult,quat_from_y_angle
from test_telemetry import line

class CalibrationTests(unittest.TestCase):
 def test_neutral_display_is_straight_and_keeps_true_bending(self):
  qs=[np.array([1.,0,0,0]) for _ in range(3)]
  p=Tracker.kinematics(qs)
  self.assertLess(float(np.abs(p[:,[0,2]]).max()),1e-9)
  self.assertAlmostEqual(float(p[-1,1]),.42)
  a=math.radians(20)/2;qs[2]=np.array([math.cos(a),math.sin(a),0,0])
  self.assertGreater(float(np.abs(Tracker.kinematics(qs)[:,2]).max()),.01)
 def test_calibration_precheck_waits_for_motion_to_settle(self):
  t=Tracker();now=time.monotonic()
  for seq in range(1,120):t.ingest(parse(line(ms=1000+20*seq,seq=seq)),clock=now+.02*seq)
  self.assertTrue(t.calibration_ready())
  for seq in range(120,150):
   raw=[[0,16384,0,0,0,0] for _ in range(3)];raw[1][3]=2000 if seq%2 else -2000
   t.ingest(parse(line(ms=1000+20*seq,seq=seq,raws=raw)),clock=now+.02*seq)
  self.assertFalse(t.calibration_ready())
 def test_short_bus_dropout_hides_model_without_losing_reference(self):
  t=Tracker();now=time.monotonic();t.ingest(parse(line()),clock=now);t.calibrate()
  t.ingest(parse(line(ms=1300,seq=2,online=3,fresh=3)),clock=now+.3)
  self.assertFalse(t.state(now+.3)['all_ready']);self.assertIsNone(t.state(now+.3)['positions_cm'])
  t.ingest(parse(line(ms=1320,seq=3)),clock=now+.32)
  self.assertTrue(t.state(now+.32)['all_ready']);self.assertTrue(t.state(now+.32)['calibrated'])
 def test_unknown_world_heading_does_not_bend_a_tilted_sensor(self):
  t=Tracker();now=time.monotonic();t.ingest(parse(line()),clock=now)
  a=math.radians(55)/2;q=np.array([math.cos(a),math.sin(a),0,0])
  t.neutral=[q.copy() for _ in range(3)]
  for yaw in np.linspace(0,2.8,50):
   for f in t.filters:f.q=quat_mult(quat_from_y_angle(yaw),q)
   s=t.state(now)
   self.assertLess(max(s['deviation_cm']),.01)

 def test_stable_offsets_above_old_two_degree_gate_are_measured(self):
  t=Tracker();now=time.monotonic();t.ingest(parse(line()),clock=now);t.start_calibration()
  raw=[[0,16384,0,-380,155,-123],[0,16384,0,-601,-358,-144],[0,16384,0,-334,54,-270]]
  for seq in range(1,202):t.ingest(parse(line(ms=1000+20*seq,seq=seq,raws=raw)),clock=now+.02*seq)
  self.assertEqual(t.calibration_status['state'],'complete')
  self.assertAlmostEqual(t.bias[2][0],-334/131)
  for seq in range(202,1702):t.ingest(parse(line(ms=1000+20*seq,seq=seq,raws=raw)),clock=now+.02*seq)
  state=t.state(now+.02*1701);self.assertTrue(state['calibrated']);self.assertLess(max(state['deviation_cm']),.01)

 def test_moving_calibration_does_not_replace_existing_offsets(self):
  t=Tracker();now=time.monotonic();t.ingest(parse(line()),clock=now);t.start_calibration()
  for seq in range(1,202):
   raw=[[0,16384,0,0,0,0] for _ in range(3)];raw[2][3]=2000 if seq%2 else -2000
   t.ingest(parse(line(ms=1000+20*seq,seq=seq,raws=raw)),clock=now+.02*seq)
  self.assertEqual(t.calibration_status['state'],'failed');self.assertIsNone(t.profile)
  self.assertIn('MPU3: gyro variation',t.calibration_status['message'])
  self.assertFalse(t.calibration_status['sensors'][2]['accepted'])

 def test_real_tilt_still_moves_after_calibration(self):
  t=Tracker();now=time.monotonic();t.ingest(parse(line()),clock=now);t.calibrate()
  for seq in range(1,101):
   raw=[[0,16384,0,0,0,0] for _ in range(3)];raw[2]=[0,14189,8192,0,0,0]
   t.ingest(parse(line(ms=1000+20*seq,seq=seq,raws=raw)),clock=now+.02*seq)
  self.assertGreater(max(t.state(now+2)['deviation_cm']),2)
