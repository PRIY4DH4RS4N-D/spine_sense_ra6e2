"""Explicit user configuration. No disease diagnosis or medical default alerts."""
from pathlib import Path
import copy,json,math
PROFILE_NAMES={'P1':'Lumbar disc disorders','P2':'Spinal curvature disorders','P3':'Degenerative spinal disorders','P4':'Spinal injury and recovery','P5':'Healthy individual'}
CLASS_NAMES=['Neutral posture','Forward flexion','Backward extension','Lateral flexion','Axial rotation','Sustained non-neutral posture']
def number(value,low,high,name):
 if isinstance(value,bool):raise ValueError(name+' must be numeric')
 try:value=float(value)
 except (TypeError,ValueError):raise ValueError(name+' must be numeric')
 if not math.isfinite(value) or not low<=value<=high:raise ValueError(name+' is outside the supported range')
 return value
def validate_profile(pid,data):
 if pid not in PROFILE_NAMES:raise ValueError('Choose one of P1-P5')
 if not isinstance(data,dict):raise ValueError('Profile must be an object')
 p={'name':PROFILE_NAMES[pid],'configured':data.get('configured') is True,'clinician_confirmed':data.get('clinician_confirmed') is True}
 for key,low,high in [('neutral_deg',2,60),('sustained_s',1,300),('clear_s',.2,10)]:p[key]=number(data.get(key),low,high,key)
 mask=data.get('sensor_mask',7)
 if isinstance(mask,bool) or not isinstance(mask,int) or not 1<=mask<=7:raise ValueError('Choose at least one sensor region')
 p['sensor_mask']=mask;p['restrictions']={}
 restrictions=data.get('restrictions',{})
 if not isinstance(restrictions,dict):raise ValueError('Invalid restriction map')
 for cls,r in restrictions.items():
  if cls not in ('1','2','3','4','5') or not isinstance(r,dict):raise ValueError('Invalid restriction class')
  item={'enabled':r.get('enabled') is True}
  if cls!='5':item.update(limit=number(r.get('limit'),2,150,'limit'),duration_s=number(r.get('duration_s'),.2,300,'duration_s'))
  p['restrictions'][cls]=item
 if p['configured'] and pid!='P5' and not p['clinician_confirmed']:raise ValueError('P1-P4 require confirmation of clinician-provided settings before alerts can be enabled')
 return p
class ProfileStore:
 def __init__(self,path):
  self.path=Path(path);self.data=json.loads(self.path.read_text())
  self.data['profiles']={p:validate_profile(p,self.data['profiles'][p]) for p in PROFILE_NAMES}
  if self.data['active_profile'] not in PROFILE_NAMES:raise ValueError('Invalid active profile')
 def public(self):return copy.deepcopy(self.data)
 def update(self,pid,values):
  profile=validate_profile(pid,values);self.data['profiles'][pid]=profile;self.data['active_profile']=pid
  temporary=self.path.with_suffix('.tmp');temporary.write_text(json.dumps(self.data,indent=2));temporary.replace(self.path);return self.command()
 def command(self):
  pid=self.data['active_profile'];p=self.data['profiles'][pid];mask=sum(1<<int(c) for c,r in p['restrictions'].items() if r['enabled'])
  fields=['V1CFG',pid[1:],int(p['configured']),int(p['clinician_confirmed']),mask,p['sensor_mask'],p['neutral_deg'],p['sustained_s'],p['clear_s']]
  for c in range(1,5):r=p['restrictions'].get(str(c),{});fields.extend([r.get('limit',20),r.get('duration_s',10)])
  return ','.join(str(x) for x in fields)
 def select(self,pid):
  if pid not in PROFILE_NAMES:raise ValueError('Choose one of P1-P5')
  p=copy.deepcopy(self.data['profiles'][pid])
  if not p['configured']:p['sensor_mask']={'P1':4,'P2':3,'P3':7,'P4':7,'P5':7}[pid]
  return self.update(pid,p)

class RestrictionEngine:
 """Python reference for embedded state-machine parity and offline evaluation."""
 def __init__(self):self.reset()
 def reset(self):self.last_ms=None;self.non_neutral_s=0.;self.clear_elapsed_s=0.;self.sustained=False;self.alert=False;self.alert_class=None;self.restricted_s=[0.]*5
 def update(self,pid,p,values,movement,ms,valid=True):
  dt=0 if self.last_ms is None else ((int(ms)-self.last_ms)&0xffffffff)/1000;self.last_ms=int(ms)
  if not valid or dt>.25 or not p['configured'] or pid!='P5' and not p['clinician_confirmed']:
   self.reset();self.last_ms=int(ms);return movement if valid else -1
  selected=[v for i,v in enumerate(values) if p['sensor_mask']&(1<<i)]
  maxima=[0]+[max(v[c-1] for v in selected) for c in range(1,5)]
  deviated=max(maxima[1:4])>p['neutral_deg'];self.non_neutral_s=self.non_neutral_s+dt if deviated else 0
  if self.non_neutral_s>=p['sustained_s']:self.sustained=True
  self.clear_elapsed_s=0 if deviated else self.clear_elapsed_s+dt
  if self.clear_elapsed_s>=p['clear_s']:self.sustained=False;self.alert=False;self.alert_class=None
  for cls in range(1,5):
   r=p['restrictions'].get(str(cls),{});excess=r.get('enabled',False) and maxima[cls]>r.get('limit',0)
   self.restricted_s[cls]=self.restricted_s[cls]+dt if excess else 0
   if excess and self.restricted_s[cls]>=r['duration_s']:self.alert=True;self.alert_class=cls
  if self.sustained and p['restrictions'].get('5',{}).get('enabled',False):self.alert=True;self.alert_class=5
  return 5 if self.sustained else movement
