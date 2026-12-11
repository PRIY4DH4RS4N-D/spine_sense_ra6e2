import os
"""Compile and execute the generated C on every synthetic window."""
from pathlib import Path
import json,struct,subprocess,hashlib
import joblib,numpy as np
R=Path(__file__).resolve().parents[1]
def main():
 exe=R/'verification/spine_native.exe';cc=os.environ.get('CC','gcc')
 subprocess.run([cc,'-std=c11','-O2','-Wall','-Wextra','-I',str(R/'embedded'),str(R/'embedded/spine_core.c'),str(R/'embedded/native_runner.c'),'-lm','-o',str(exe)],check=True)
 f=np.load(R/'data/features.npz');X=f['X'];model=joblib.load(R/'models/decision_tree.joblib');expected=model.predict(X)
 dtype=np.dtype([('label','<i4'),('vote','<f4'),('features','<f4',(27,))])
 binary=subprocess.check_output([str(exe)],input=struct.pack('<I',len(X))+X.astype('<f4').tobytes())
 exact=np.frombuffer(binary,dtype=dtype);tree_parity=int(np.sum(exact['label']==expected))
 d=np.load(R/'data/synthetic_imu_windows.npz');sid=d['session_id']
 rows=np.empty(len(X),dtype=np.dtype([('reference','<f4',(18,)),('signals','<f4',(100,18))]))
 rows['reference']=np.concatenate([d['calibration_acc'][sid].reshape(-1,9),d['calibration_gyro'][sid].reshape(-1,9)],axis=1);rows['signals']=d['signals']
 binary=subprocess.check_output([str(exe),'--raw'],input=struct.pack('<I',len(X))+rows.tobytes())
 raw=np.frombuffer(binary,dtype=dtype);error=np.abs(raw['features']-X)
 result={'synthetic_windows':len(X),'exported_tree_predictions_equal':tree_parity,'tree_parity_fraction':tree_parity/len(X),'C_features_to_C_tree_predictions_equal':int(np.sum(raw['label']==expected)),'feature_absolute_error_max':float(error.max()),'feature_error_by_name':{name:float(error[:,i].max()) for i,name in enumerate(json.loads((R/'models/decision_tree.json').read_text())['feature_names'])},'compiler':subprocess.check_output([cc,'--version'],text=True).splitlines()[0],'target':'native Windows x86 offline parity; not a measured RA6E2 inference latency'}
 result['passed']=tree_parity==len(X) and result['C_features_to_C_tree_predictions_equal']>=len(X)*.999 and result['feature_absolute_error_max']<.05
 result['source_sha256']={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [R/'embedded/spine_core.c',R/'embedded/spine_model.h']}
 (R/'verification/c_parity.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
 if not result['passed']:raise SystemExit('C parity requires correction before deployment')
if __name__=='__main__':main()
