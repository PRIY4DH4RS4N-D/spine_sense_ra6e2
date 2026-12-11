"""Causal six-state test on synthetic held-out sessions; no duration oracle."""
from pathlib import Path
import json,copy
import numpy as np
from sklearn.metrics import accuracy_score,f1_score,confusion_matrix
import joblib
from .features import instant_measurements
from .profiles import RestrictionEngine,ProfileStore
R=Path(__file__).resolve().parents[1]
def main():
 archive=np.load(R/'data/synthetic_imu_windows.npz');d={k:archive[k] for k in archive.files};f=np.load(R/'data/features.npz');indexes=np.flatnonzero(d['split']==2);prediction=joblib.load(R/'models/decision_tree.joblib').predict(f['X'][indexes]);predicted=[];truth=[];first_trigger=[]
 p=copy.deepcopy(ProfileStore(R/'profiles.json').data['profiles']['P5']);p.update(configured=True,neutral_deg=12,sustained_s=10,clear_s=1.2);p['restrictions']={'5':{'enabled':True}}
 for sid in np.unique(d['session_id'][indexes]):
  engine=RestrictionEngine();ms=1000
  for i in indexes[d['session_id'][indexes]==sid]:
   cls=int(d['class_id'][i]);base=int(prediction[np.searchsorted(indexes,i)]);acc=d['calibration_acc'][sid][None];gyro=d['calibration_gyro'][sid][None]
   if cls!=5:engine.reset();ms=1000
   elif not engine.sustained and not engine.non_neutral_s:
    signals=d['sustained_prelude'][sid][None];fl,la,ax,_,_=instant_measurements(signals,acc,gyro)
    values=np.stack([np.maximum(fl,0),np.maximum(-fl,0),np.abs(la),np.abs(ax)],-1)[0]
    start=ms
    for row in values:
     state=engine.update('P5',p,row,base,ms);ms+=20
     if state==5 and len(first_trigger)<len(np.unique(d['session_id'][indexes])) and not engine.__dict__.get('noted',False):first_trigger.append((ms-20-start)/1000);engine.noted=True
   fl,la,ax,_,_=instant_measurements(d['signals'][i][None],acc,gyro);values=np.stack([np.maximum(fl,0),np.maximum(-fl,0),np.abs(la),np.abs(ax)],-1)[0]
   for row in values:state=engine.update('P5',p,row,base,ms);ms+=20
   truth.append(cls);predicted.append(state)
 result=dict(source='synthetic held-out sessions only',windows=len(truth),accuracy=accuracy_score(truth,predicted),macro_f1=f1_score(truth,predicted,average='macro'),confusion_matrix=confusion_matrix(truth,predicted,labels=range(6)).tolist(),causal_prelude=True,ground_truth_age_used_as_input=False,benchmark_settings=dict(profile='P5',neutral_deg=12,sustained_s=10,clear_s=1.2,medical_recommendation=False),trigger_times_s=first_trigger,scope='Decision Tree + temporal rule; not independent six-class ML; real-world accuracy unmeasured')
 (R/'reports/temporal_evaluation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
