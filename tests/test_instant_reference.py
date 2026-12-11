import os
"""Instant re-zero is independent of stationary gyro-offset measurement."""
import math,subprocess,sys,time,unittest
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R/'web'),str(R/'tests')]
from telemetry import Tracker,parse
from test_telemetry import line
from board import BoardReader
class InstantReferenceTests(unittest.TestCase):
 def test_full_command_queue_reports_busy_and_stop_has_priority(self):
  reader=BoardReader(lambda f:None,lambda m:None)
  for _ in range(10):reader.send_command('V1SERVO,KEEP')
  with self.assertRaisesRegex(ValueError,'queue is busy'):reader.send_command('V1CAL')
  reader.send_command('V1SERVO,STOP')
  self.assertEqual(reader.commands.qsize(),1)
  self.assertEqual(reader.commands.get_nowait(),b'V1SERVO,STOP\n')
 def test_reference_command_reaches_the_reader_queue(self):
  reader=BoardReader(lambda f:None,lambda m:None)
  cmd='V1REF,'+','.join(['0','1000','0','0','0','0']*3)
  reader.send_command(cmd);self.assertEqual(reader.commands.get_nowait(),(cmd+'\n').encode())
  with self.assertRaises(ValueError):reader.send_command(cmd+'\nV1SERVO,ARM')
 def test_arbitrary_poses_zero_immediately_without_changing_bias(self):
  t=Tracker();now=time.monotonic()
  poses=[[[0,0,16384],[16384,0,0],[0,-16384,0]],[[8192,8192,11585],[-8192,11585,8192],[0,16384,0]]]
  for seq,pose in enumerate(poses,1):
   t.ingest(parse(line(ms=1000+seq*20,seq=seq,raws=[a+[300,-200,100] for a in pose])),clock=now+.02*seq)
   t.bias=[np.array([1.,2.,3.]) for _ in range(3)]
   t.recenter();s=t.state(now+.02*seq)
   self.assertEqual(s['calibration']['kind'],'reference')
   self.assertLess(max(s['deviation_cm']),.001)
   self.assertLess(max(abs(v) for x in s['sensors'] for v in x['angles_deg']),.001)
   for b in t.bias:np.testing.assert_array_equal(b,[1.,2.,3.])
 def test_mcu_reference_parser_and_zero_angles(self):
  p=R/'verification/instant_reference_native.c';exe=p.with_suffix('.exe')
  p.write_text('''#include "spine_core.h"
#include <math.h>
int main(void){spine_reference_t r;
if(!spine_reference_parse("1000,0,0,100,-200,300,0,-1000,0,100,-200,300,0,0,1000,100,-200,300",&r))return 1;
float raw[18]={1,0,0,.1f,-.2f,.3f,0,-1,0,.1f,-.2f,.3f,0,0,1,.1f,-.2f,.3f};spine_angles_t a[3];spine_instant(raw,&r,a);
for(int i=0;i<3;i++)if(a[i].forward>.001f||a[i].extension>.001f||a[i].lateral>.001f||a[i].axial_rate>.001f)return 2;
if(spine_reference_parse("0,0,0,0,0,0,0,1000,0,0,0,0,0,1000,0,0,0,0",&r))return 3;
if(spine_reference_parse("1000,0,0,20000,0,0,0,1000,0,0,0,0,0,1000,0,0,0,0",&r))return 4;
if(spine_reference_parse("1000,0,0,0,0,0",&r))return 5;return 0;}''')
  subprocess.run([os.environ.get('CC','gcc'),'-std=c11','-O2','-I'+str(R/'embedded'),str(p),str(R/'embedded/spine_core.c'),'-lm','-o',str(exe)],check=True)
  subprocess.run([str(exe)],check=True)
