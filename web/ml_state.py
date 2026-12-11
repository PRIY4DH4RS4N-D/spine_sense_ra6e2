"""Actual MCU diagnostic packets, checked against the exported model route."""
import json,math,time,struct
from pathlib import Path
MODEL=json.loads((Path(__file__).resolve().parents[1]/'models/decision_tree.json').read_text())
def f32(v):return struct.unpack('f',struct.pack('f',v))[0]
def route(features):
 path=[];index=0
 for _ in range(len(MODEL['nodes'])):
  path.append(index);feature,left,right,threshold,cls,vote=MODEL['nodes'][index]
  if feature<0:return path,cls,index
  index=left if features[feature]<=f32(threshold) else right
 raise ValueError('Invalid tree route')
class MLState:
 def __init__(self):self.value={};self.received=0
 def ingest(self,line):
  p=line.strip().split(',')
  if len(p)!=38 or p[0]!='ML1' or p[10]!=MODEL['sha256'][:16]:return
  try:
   seq,ms,raw,stable,quality,streak,vote,cycles,leaf=map(int,p[1:10]);features=[struct.unpack('>f',int(x,16).to_bytes(4,'big'))[0] if x.startswith('0x') and len(x)==10 else float(x) for x in p[11:]]
   if not(0<=seq<=0xffffffff and 0<=ms<=0xffffffff and -1<=raw<=4 and -1<=stable<=4 and 0<=quality<=15 and 0<=streak<=3 and 0<=vote<=1000 and 0<=cycles<=0xffffffff and -1<=leaf<len(MODEL['nodes'])):return
   if not all(math.isfinite(x) for x in features):return
   path,cls,expected=route(features) if raw>=0 else ([],None,-1)
   matched=raw<0 or (cls==raw and expected==leaf)
   self.value=dict(sequence=seq,ms=ms,raw_class=raw,stable_class=stable,quality_flags=quality,streak=streak,leaf_vote=vote/1000,cycles=cycles,compute_us=cycles/200,leaf=leaf,path=path,features=features,route_matches_export=matched,model_hash=p[10],source='RA6E2 ML1 diagnostic packet',guard='3 agreeing predictions; clear after 4 disagreements; vote >= 0.60; finite / clip / freefall checks');self.received=time.monotonic()
  except (ValueError,OverflowError,struct.error):return
 def public(self,available):
  d=dict(self.value);d['fresh']=bool(d and available and time.monotonic()-self.received<1.2);return d
