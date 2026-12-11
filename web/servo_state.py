"""Servo telemetry reports commands/registers; it cannot measure shaft or force."""
import time

def validate_bench_monitoring(profiles):
 """A timed off-body check is restricted to the P5 sustained-deviation plan."""
 if profiles.get('active_profile')!='P5':raise ValueError('Off-body trigger check uses P5 only')
 p=profiles.get('profiles',{}).get('P5',{})
 if not p.get('configured') or not p.get('restrictions',{}).get('5',{}).get('enabled'):raise ValueError('Enable the sustained non-neutral monitoring rule first')
 if any(r.get('enabled') for c,r in p.get('restrictions',{}).items() if c!='5'):raise ValueError('Off-body trigger check requires only the sustained rule')
 return True
def parse_servo(line):
 p=line.strip().split(',')
 if len(p)!=13 or p[0]!='SV1':return None
 try:v=[int(x) for x in p[1:]]
 except ValueError:return None
 tick,armed,phase,pulse,cues,tests,aborts,reason,lease,period,clock,compare=v
 if not(all(0<=x<=0xffffffff for x in v) and armed in (0,1) and phase in (0,1,2,3) and pulse in (0,1300,1400,1500,1550,1600,1700) and (phase==0)==(pulse==0) and reason<=5 and 0<=lease<=2000 and 1<=period<=65536 and clock>0 and compare<=period):return None
 if armed and pulse not in (0,1300,1500,1700):return None
 return dict(tick=tick,armed=bool(armed),phase=phase,commanded_pulse_us=pulse,cues=cues,tests=tests,aborts=aborts,stop_reason=reason,lease_ms=lease,period_counts=period,clock_hz=clock,compare_counts=compare,nominal_frequency_hz=clock/period,shaft_motion_verified=False)
class ServoState:
 def __init__(self):self.value=None;self.received=0;self.monitor={};self.profile={};self.profile_received=0
 def ingest(self,line):
  if line.startswith('SVP1,'):
   try:
    p=[int(x) for x in line.split(',')[1:]]
    if len(p)==5 and all(0<=x<=100000 for x in p):self.profile=dict(pattern_id=p[0],stroke_low_us=p[1],stroke_high_us=p[2],rocking_hz=p[3]/1000,max_burst_s=p[4]/1000,profile_matches=p==[5,1300,1700,5000,10000]);self.profile_received=time.monotonic()
   except ValueError:pass
  if line.startswith('SVM1,'):
   try:
    p=[int(x) for x in line.split(',')[1:]]
    if len(p) in (4,5) and all(0<=x<=0xffffffff for x in p):self.monitor=dict(pin_high_observations=p[0],pin_low_observations=p[1],observed_pulse_us_min=p[2]/200,observed_pulse_us_max=p[3]/200,pin_pulse_width_changes=p[4] if len(p)==5 else None,measurement='GPIO pad readback at timer interrupts; not an oscilloscope or shaft measurement')
   except ValueError:pass
  v=parse_servo(line)
  if v is not None:self.value=v;self.received=time.monotonic()
 def public(self):
  value=dict(self.value or {});value.update(self.monitor);value.update(self.profile);value['fresh']=self.value is not None and time.monotonic()-self.received<.6
  value['profile_verified']=bool(value['fresh'] and self.profile.get('profile_matches') and time.monotonic()-self.profile_received<.6)
  if not value['fresh']:value.update(armed=False,phase=0,commanded_pulse_us=0)
  return value
