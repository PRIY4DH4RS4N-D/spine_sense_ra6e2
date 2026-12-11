"""Relay commands and pad level; vibration itself requires human observation."""
import time
class RelayState:
 def __init__(self):self.value={};self.received=0
 def ingest(self,line):
  if not line.startswith('RV1,'):return
  try:v=[int(x) for x in line.strip().split(',')[1:]]
  except ValueError:return
  if len(v)!=7:return
  ready,armed,on,pin,elapsed,trigger,cycles=v
  if ready not in (0,1) or armed not in (0,1) or on not in (0,1) or pin not in (0,1,2) or not(0<=elapsed<=0xffffffff and 1000<=trigger<=300000 and 0<=cycles<=0xffffffff):return
  if on and (not ready or not armed or elapsed<trigger):return
  self.value=dict(ready=bool(ready),armed=bool(armed),on=bool(on),pin_level=pin,non_neutral_ms=elapsed,trigger_ms=trigger,activations=cycles,active_low=True,continuous_until_neutral=True,vibration_physically_verified=False);self.received=time.monotonic()
 def public(self):
  v=dict(self.value);v['fresh']=bool(v and time.monotonic()-self.received<.6)
  return v
