"""Additional synthetic robustness probes, not model selection or clinical data."""
from pathlib import Path
import json
import numpy as np
import joblib
from sklearn.metrics import accuracy_score,f1_score
from .features import extract_features
R=Path(__file__).resolve().parents[1]
def main():
 d=np.load(R/'data/synthetic_imu_windows.npz');ix=np.flatnonzero(d['split']==2);x=d['signals'][ix];sid=d['session_id'][ix];ca=d['calibration_acc'][sid];cg=d['calibration_gyro'][sid];y=d['movement_class_id'][ix];rng=np.random.default_rng(917)
 models={n:joblib.load(R/'models'/f) for n,f in [('Decision Tree','decision_tree.joblib'),('Random Forest','random_forest.joblib')]};results={}
 for name,acc_noise,gyro_noise,bias in [('extra_noise',.06,1.,0),('unmodelled_acceleration_and_offset',.18,2.,.12)]:
  altered=x.reshape(-1,100,3,6).copy();altered[...,:3]+=rng.normal(0,acc_noise,altered[...,:3].shape)+rng.normal(0,bias,(len(x),1,3,3));altered[...,3:]+=rng.normal(0,gyro_noise,altered[...,3:].shape)
  features=extract_features(altered.reshape(-1,100,18),ca,cg);results[name]=dict(extra_acc_noise_g=acc_noise,extra_gyro_noise_dps=gyro_noise,unmodelled_acc_offset_std_g=bias,models={n:dict(accuracy=accuracy_score(y,m.predict(features)),macro_f1=f1_score(y,m.predict(features),average='macro')) for n,m in models.items()})
 output=dict(windows=len(ix),source='synthetic perturbations of held-out sessions only',not_used_for_model_selection=True,not_real_world_validation=True,probes=results);(R/'reports/synthetic_stress.json').write_text(json.dumps(output,indent=2));print(json.dumps(output,indent=2))
if __name__=='__main__':main()
