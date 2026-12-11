"""Visible offline demo, isolated from hardware and never a live training source."""
import asyncio,time
from pathlib import Path
import numpy as np
import joblib
from ml.features import extract_features,instant_measurements
from ml.profiles import RestrictionEngine
from v1_state import MODEL_HASH
R=Path(__file__).resolve().parents[1]
async def replay(tracker,ml,profiles,diagnostics=None):
 d=np.load(R/'data/synthetic_imu_windows.npz');sid=10;acc=d['calibration_acc'][sid];gyro=d['calibration_gyro'][sid];signals=d['signals'];classes=d['class_id'];sessions=d['session_id']
 model=joblib.load(R/'models/decision_tree.joblib');sequence=0;engine=RestrictionEngine();buffer=[];oldcommand=None
 tracker.bias=[np.array(g) for g in gyro]
 while True:
  for cls in range(6):
   indexes=np.flatnonzero((sessions==sid)&(classes==cls))[:2]
   rows=signals[indexes].reshape(-1,18)
   if cls==5:rows=np.concatenate([d['sustained_prelude'][sid],rows])
   engine.reset();buffer=[]
   for row in rows:
    raw=row.reshape(3,6).copy();raw[:,:3]*=16384;raw[:,3:]*=131;raw=np.clip(np.rint(raw),-32768,32767).astype(int)
    ms=sequence*20;sequence+=1
    tracker.ingest(dict(ms=ms,seq=sequence,online=7,fresh=7,sensors=[dict(identity=104,address=(104,105,104)[i],count=sequence,age=0,raw=raw[i].tolist()) for i in range(3)]))
    if sequence==1:tracker.bias=[np.array(g) for g in gyro]
    if tracker.neutral is None and cls==0:tracker.calibrate()
    buffer.append(row);buffer=buffer[-100:]
    if len(buffer)==100 and sequence%25==0:
     x=extract_features(np.array(buffer)[None],acc[None],gyro[None]);base=int(model.predict(x)[0]);vote=float(model.predict_proba(x).max())
     if diagnostics is not None:
      from ml_state import route
      _,_,leaf=route(x[0].tolist())
      packet='ML1,%d,%d,%d,%d,0,3,%d,0,%d,%s,'%(sequence,ms,base,base,int(vote*1000),leaf,MODEL_HASH)+','.join(format(float(v),'.9g') for v in x[0])
      diagnostics.ingest(packet)
      diagnostics.value.update(source='Host reference on synthetic replay, not MCU',compute_us=0,guard='Synthetic replay reference; hardware guards not exercised')
     ml.value=dict(movement=base,state=base,calibration=2,profile_id=profiles.data['active_profile'],configured=False,alert=False,leaf_vote=vote,window_samples=100,model_hash=MODEL_HASH)
    if ml.value:
     pid=profiles.data['active_profile'];p=profiles.data['profiles'][pid];command=profiles.command()
     if oldcommand!=command:engine.reset();oldcommand=command
     f,l,a,_,_=instant_measurements(row[None,None],acc[None],gyro[None]);values=np.stack([np.maximum(f,0),np.maximum(-f,0),np.abs(l),np.abs(a)],-1)[0,0]
     state=engine.update(pid,p,values,ml.value['movement'],ms,len(buffer)==100)
     ml.value.update(state=state,alert=engine.alert,configured=p['configured'],profile_id=pid,non_neutral_s=engine.non_neutral_s)
     ml.received=time.monotonic()
    await asyncio.sleep(.02)
