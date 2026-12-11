"""Strict embedded-inference protocol; no host inference on hardware telemetry."""
import time
from pathlib import Path
import json
R=Path(__file__).resolve().parents[1]
MODEL_HASH=json.loads((R/'models/decision_tree.json').read_text())['sha256'][:16]

def parse_v1(line):
 p=line.strip().split(',')
 if len(p)!=15 or p[0]!='V1' or p[13]!=MODEL_HASH:return None
 try:v=[int(x) for x in p[1:13]];cycles=int(p[14])
 except ValueError:return None
 ms,base,state,cal,profile,configured,alert,alert_class,vote,age,filled,selftest=v
 if not(0<=ms<=0xffffffff and -1<=base<=4 and -1<=state<=5 and cal in (1,2,3) and 1<=profile<=5 and configured in (0,1) and alert in (0,1) and alert_class in (1,2,3,4,5,255) and 0<=vote<=1000 and 0<=age<=0xffffffff and 0<=filled<=100 and 0<=selftest<=10 and 0<=cycles<=0xffffffff):return None
 return dict(ms=ms,movement=base,state=state,calibration=cal,profile_id=f'P{profile}',configured=bool(configured),alert=bool(alert),alert_class=alert_class,leaf_vote=vote/1000,non_neutral_s=age/1000,window_samples=filled,selftest=selftest,model_hash=p[13],feature_and_tree_cycles=cycles,inference_source='RA6E2 embedded C')

class InferenceState:
 def __init__(self):self.value=None;self.received=0;self.ack=None;self.message='Waiting for embedded V1 firmware'
 def ingest(self,line):
  v=parse_v1(line)
  if v is not None:
   if self.value and v['ms']<self.value['ms'] and self.value['ms']-v['ms']<0x80000000:self.ack=None
   self.value=v;self.received=time.monotonic()
  elif line.startswith('#V1CFG_APPLIED '):self.ack=line.split(' ',1)[1]
  elif line.startswith('#V1'):
   self.message=line
   if line.startswith('#V1_SELFTEST'):self.ack=None
 def public(self,command,connected):
  fresh=connected and time.monotonic()-self.received<.6
  value=dict(self.value or {});value.update(fresh=fresh,config_applied=self.ack==command,message=self.message,synthetic_training_only=True)
  if not fresh:value.update(movement=-1,state=-1,alert=False)
  return value
