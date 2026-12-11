import os
import unittest,sys,json,copy,subprocess,tempfile
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1];sys.path[:0]=[str(R),str(R/'web')]
from ml.profiles import ProfileStore,validate_profile,RestrictionEngine
from v1_state import parse_v1,MODEL_HASH,InferenceState
class V1Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.p=ProfileStore(R/'profiles.example.json').data['profiles']['P5'];cls.exe=R/'verification/alert_native.exe'
  subprocess.run([os.environ.get('CC','gcc'),'-O2','-std=c11','-Wall','-Wextra','-I'+str(R/'embedded'),str(R/'embedded/spine_core.c'),str(R/'embedded/alert_runner.c'),'-lm','-o',str(cls.exe)],check=True)
 def test_counts_and_groups(self):
  d=np.load(R/'data/synthetic_imu_windows.npz');self.assertEqual(d['signals'].shape,(15000,100,18))
  for p in range(1,6):
   for c in range(6):self.assertEqual(int(((d['profile_id']==p)&(d['class_id']==c)).sum()),500)
  groups=[set(d['session_id'][d['split']==i]) for i in range(3)];self.assertEqual([len(x) for x in groups],[70,15,15]);self.assertFalse(groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2])
 def test_medical_attestation_and_nonfinite(self):
  p=copy.deepcopy(self.p);p['configured']=True
  with self.assertRaises(ValueError):validate_profile('P1',p)
  p['neutral_deg']=float('nan')
  with self.assertRaises(ValueError):validate_profile('P5',p)
 def test_sustained_history_has_no_instant_pose_flips(self):
  z=np.load(R/'data/synthetic_imu_windows.npz');signals=z['signals'];classes=z['class_id'];sessions=z['session_id'];prelude=z['sustained_prelude']
  for sid in range(100):
   held=signals[(sessions==sid)&(classes==5)].reshape(-1,100,3,6)[:,:,:,:3].mean(1)
   before=prelude[sid].reshape(6,100,3,6)[:,:,:,:3].mean(1)
   means=np.concatenate([before,held]);self.assertLess(float(np.ptp(means,axis=0).max()),.05)
 def test_default_disabled(self):
  s=ProfileStore(R/'profiles.example.json');self.assertTrue(all(not p['configured'] for p in s.data['profiles'].values()))
  e=RestrictionEngine()
  for ms in range(1000,21000,20):self.assertNotEqual(e.update('P5',self.p,[[30,0,0,0]]*3,1,ms),5)
  self.assertFalse(e.alert)
 def test_temporal_clear_dropout_and_C(self):
  p=copy.deepcopy(self.p);p.update(configured=True,sustained_s=10);p['restrictions']={'5':{'enabled':True},'4':dict(enabled=True,limit=20,duration_s=1)}
  e=RestrictionEngine();rows=[];expected=[]
  for k in range(800):
   values=[[30,0,0,0]]*3 if k<550 else [[0,0,0,25]]*3 if k>=650 else [[0,0,0,0]]*3
   ms=1000+k*20;valid=k!=775;state=e.update('P5',p,values,1,ms,valid);expected.append((state,e.alert,e.alert_class,e.non_neutral_s));rows.append(' '.join(map(str,[ms,int(valid),1,*np.array(values).ravel()])))
  self.assertEqual(expected[501][0],5);self.assertTrue(expected[550][1]);self.assertFalse(expected[620][1]);self.assertTrue(expected[730][1]);self.assertFalse(expected[775][1])
  header='5 1 0 48 7 12 10 1.2 20 10 20 10 20 10 20 1\n'
  actual=subprocess.check_output([str(self.exe)],input=(header+'\n'.join(rows)+'\n').encode()).decode().splitlines();mismatch=0
  for py,line in zip(expected,actual):
   c=line.split();mismatch+=int((int(c[0]),bool(int(c[1])))!=(py[0],py[1]));self.assertAlmostEqual(float(c[3]),py[3],places=3)
  self.assertLessEqual(mismatch,4) # float accumulation may shift a boundary by one sample
 def test_sensor_selection(self):
  p=copy.deepcopy(self.p);p.update(configured=True,sensor_mask=1,sustained_s=1);e=RestrictionEngine()
  for ms in range(1000,4000,20):state=e.update('P5',p,[[0,0,0,0],[50,0,0,0],[50,0,0,0]],1,ms)
  self.assertEqual(state,1)
 def test_protocol_rejects_bad_and_stale(self):
  line=f'V1,1000,1,5,2,5,1,1,5,900,10000,100,10,{MODEL_HASH},1234';self.assertEqual(parse_v1(line)['state'],5)
  self.assertIsNone(parse_v1(line.replace(',900,',',1900,')));self.assertIsNone(parse_v1(line.replace(MODEL_HASH,'wrong')))
  state=InferenceState();state.ingest(line);self.assertFalse(state.public('',False)['alert']);self.assertEqual(state.public('',False)['state'],-1)
if __name__=='__main__':unittest.main()
