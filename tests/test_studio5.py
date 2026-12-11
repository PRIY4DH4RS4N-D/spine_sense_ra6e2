import os
import copy,json,math,subprocess,sys,tempfile,time,unittest
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R),str(R/'web'),str(R/'tests')]
from telemetry import Tracker,parse
from sensor_roles import MODEL_ORDER,SPINE_ORDER,SITES
from sensor_roles import RoleProof
from ml.profiles import ProfileStore
from test_telemetry import line
class Studio5Tests(unittest.TestCase):
 def test_mapping_requires_fresh_firmware_proof(self):
  r=RoleProof();self.assertFalse(r.public()['firmware_verified']);r.ingest('MAP1,1,2,1,0');self.assertFalse(r.public()['firmware_verified']);r.ingest('MAP1,2,0,1,2');self.assertTrue(r.public()['firmware_verified']);self.assertFalse(r.public(True)['firmware_verified']);r.received=time.monotonic()-2;self.assertFalse(r.public()['firmware_verified'])
 def test_mpu1_is_upper_mpu3_is_lower_and_addresses_do_not_change(self):
  self.assertEqual(MODEL_ORDER,(0,1,2));self.assertEqual(SPINE_ORDER,(2,1,0));self.assertIn('upper',SITES[0]);self.assertIn('lower',SITES[2])
  t=Tracker();now=time.monotonic();t.ingest(parse(line()),clock=now);t.calibrate()
  angle=math.radians(25)/2;q=np.array([math.cos(angle),math.sin(angle),0,0]);t.filters[0].q=q
  upper=np.array(t.state(now)['positions_cm']);self.assertLess(float(np.abs(upper[:15,2]).max()),.001);self.assertGreater(abs(upper[-1,2]),1)
  t.filters[0].q=np.array([1.,0,0,0]);t.filters[2].q=q;lower=np.array(t.state(now)['positions_cm']);self.assertGreater(abs(lower[4,2]),1)
  self.assertEqual([s['address'] for s in t.state(now)['sensors']],['0x68','0x69','0x68'])
 def test_profile_selection_uses_focus_without_enabling_medical_alerts(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'profiles.json';p.write_bytes((R/'profiles.example.json').read_bytes());s=ProfileStore(p)
   for pid,mask in [('P1',4),('P2',3),('P3',7),('P4',7),('P5',7)]:
    s.select(pid);self.assertEqual(s.data['active_profile'],pid);self.assertEqual(s.data['profiles'][pid]['sensor_mask'],mask);self.assertFalse(s.data['profiles'][pid]['configured'])
   before=copy.deepcopy(s.data['profiles']['P1']);before.update(configured=True,clinician_confirmed=True,sensor_mask=5);s.update('P1',before);s.select('P1');self.assertEqual(s.data['profiles']['P1']['sensor_mask'],5)
 def test_native_role_mapping_and_unstable_label_expiry(self):
  p=R/'verification/studio5_native.c';exe=p.with_suffix('.exe')
  p.write_text('''#include "spine_core.h"
#include "ml_guard.h"
#include <math.h>
int main(void){int16_t raw[3][6]={{16384,0,0,131,0,0},{0,16384,0,0,262,0},{0,0,16384,0,0,393}};float x[18];spine_from_physical(raw,x);
if(x[0]!=1||x[3]!=1||x[7]!=1||x[10]!=2||x[14]!=1||x[17]!=3)return 1;
ml_guard_t g;ml_guard_reset(&g);spine_prediction_t p={0,1,1};for(int i=0;i<3;i++)ml_guard_update(&g,p,0);if(g.stable!=0)return 2;
for(int i=0;i<4;i++){p.class_id=i%2?2:1;ml_guard_update(&g,p,0);}if(g.stable!=-1)return 3;
p.class_id=3;for(int i=0;i<3;i++)ml_guard_update(&g,p,0);if(g.stable!=3)return 4;return 0;}''')
  subprocess.run([os.environ.get('CC','gcc'),'-O2','-std=c11','-I'+str(R/'embedded'),str(p),str(R/'embedded/spine_core.c'),str(R/'embedded/ml_guard.c'),'-lm','-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
