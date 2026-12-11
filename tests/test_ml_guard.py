import os
import subprocess,unittest,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'web'))
from ml_state import MLState,MODEL,route
class GuardTests(unittest.TestCase):
 def test_native_guards_and_stability(self):
  p=R/'verification/ml_guard_test.c';exe=p.with_suffix('.exe')
  p.write_text('''#include "ml_guard.h"
#include <math.h>
int main(void){ml_guard_t g;ml_guard_reset(&g);spine_prediction_t p={1,1,1};
if(ml_guard_update(&g,p,0)!=-1||ml_guard_update(&g,p,0)!=-1||ml_guard_update(&g,p,0)!=1)return 1;
p.class_id=2;if(ml_guard_update(&g,p,0)!=1||ml_guard_update(&g,p,0)!=1||ml_guard_update(&g,p,0)!=2)return 2;
if(ml_guard_update(&g,p,ML_ACCEL_CLIP)!=-1)return 3;p.vote=.59f;if(ml_guard_update(&g,p,0)!=-1)return 4;
float x[100][18]={0};for(int t=0;t<100;t++)for(int s=0;s<3;s++)x[t][s*6+1]=1;
if(ml_window_quality(x))return 5;x[0][0]=2;if(!(ml_window_quality(x)&ML_ACCEL_CLIP))return 6;
x[0][0]=0;x[0][3]=250;if(!(ml_window_quality(x)&ML_GYRO_CLIP))return 7;
x[0][3]=NAN;if(!(ml_window_quality(x)&ML_BAD_NUMBER))return 8;x[0][3]=0;x[0][1]=0;if(!(ml_window_quality(x)&ML_FREEFALL))return 9;
return 0;}''')
  subprocess.run([os.environ.get('CC','gcc'),'-std=c11','-Wall','-Wextra','-I'+str(R/'embedded'),str(p),str(R/'embedded/ml_guard.c'),'-lm','-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
 def test_actual_packet_route_and_model_identity(self):
  features=[0.]*27;path,cls,leaf=route(features)
  line='ML1,1,2000,%d,%d,0,3,1000,200000,%d,%s,'%(cls,cls,leaf,MODEL['sha256'][:16])+','.join(map(str,features))
  s=MLState();s.ingest(line);self.assertTrue(s.public(True)['route_matches_export']);self.assertEqual(s.value['path'],path)
  bad=MLState();bad.ingest(line.replace(MODEL['sha256'][:16],'0'*16));self.assertFalse(bad.public(True)['fresh'])
  self.assertFalse(s.public(False)['fresh'])
  packet=line.split(',')[:11]+['0x00000000']*27
  exact=MLState();exact.ingest(','.join(packet));self.assertTrue(exact.value['route_matches_export']);self.assertEqual(exact.value['features'],features)
