"""Generate the frozen 15,000-window synthetic dataset, independently of hardware."""
from pathlib import Path
import argparse,csv,gzip,hashlib,json,sys,time
import numpy as np
from .features import CHANNEL_NAMES,WINDOW_SAMPLES,SAMPLE_RATE
R=Path(__file__).resolve().parents[1]
CLASS_NAMES=['Neutral posture','Forward flexion','Backward extension','Lateral flexion','Axial rotation','Sustained non-neutral posture']
PROFILE_NAMES=['Lumbar disc disorders','Spinal curvature disorders','Degenerative spinal disorders','Spinal injury and recovery','Healthy individual']

def rotation(x,y,z):
 cx,sx=np.cos(x),np.sin(x);cy,sy=np.cos(y),np.sin(y);cz,sz=np.cos(z),np.sin(z)
 return np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])@np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]])

def make_signal(rng,base,mount,abias,gbias,anoise,gnoise,amplitude=None,held=False,held_shape=None):
 t=np.arange(WINDOW_SAMPLES)/SAMPLE_RATE;active=1.7
 w=np.where(t<active,np.sin(np.pi*t/active)**2,0)
 wd=np.where(t<active,np.pi/active*np.sin(2*np.pi*t/active),0)
 if held:w=np.ones_like(t);wd=np.zeros_like(t)
 amplitude=float(amplitude if amplitude is not None else rng.uniform(7,55 if base==1 else 38))
 f=np.zeros((len(t),3));l=f.copy();y=f.copy();fd=f.copy();ld=f.copy();yd=f.copy()
 coupling=rng.normal(0,.10) if held_shape is None else held_shape[0];scales=rng.uniform(.8,1.2,3) if held_shape is None else held_shape[1]
 if base==0:
  f[:]=rng.normal(0,.8,(1,3));l[:]=rng.normal(0,.8,(1,3))
 elif base in (1,2):
  sign=1 if base==1 else -1;f=w[:,None]*amplitude*scales*sign;fd=wd[:,None]*amplitude*scales*sign;l=f*coupling;ld=fd*coupling
 elif base==3:
  sign=rng.choice([-1,1])
  if held and held_shape is not None:sign=held_shape[2]
  l=w[:,None]*amplitude*scales*sign;ld=wd[:,None]*amplitude*scales*sign;f=l*coupling;fd=ld*coupling
 elif base==4:
  sign=rng.choice([-1,1]);y=w[:,None]*amplitude*scales*sign;yd=wd[:,None]*amplitude*scales*sign
  f[:]=rng.normal(0,1.2,(1,3));l[:]=rng.normal(0,1.2,(1,3))
 fr=np.deg2rad(f);lr=np.deg2rad(l)
 acc=np.stack([np.sin(lr),np.cos(lr)*np.cos(fr),np.cos(lr)*np.sin(fr)],axis=-1)
 gyro=np.stack([-fd+yd*np.sin(lr),-ld*np.sin(fr)+yd*np.cos(lr)*np.cos(fr),ld*np.cos(fr)+yd*np.cos(lr)*np.sin(fr)],axis=-1)
 acc=np.einsum('tsj,sjk->tsk',acc,mount)+abias+rng.normal(0,anoise,acc.shape)
 gyro=np.einsum('tsj,sjk->tsk',gyro,mount)+gbias+rng.normal(0,gnoise,gyro.shape)
 return np.concatenate([acc,gyro],axis=-1).reshape(len(t),18).astype(np.float32)

def generate(export_csv=True):
 out=R/'data';out.mkdir(exist_ok=True);rng=np.random.default_rng(42)
 total=15000;signals=np.empty((total,WINDOW_SAMPLES,18),dtype=np.float32)
 ca=np.empty((100,3,3),np.float32);cg=ca.copy();prelude=np.empty((100,600,18),np.float32)
 classes=np.empty(total,np.uint8);baseclasses=classes.copy();profiles=classes.copy();sessions=np.empty(total,np.int16);splits=classes.copy();timestamps=np.empty(total,np.float64)
 ages=np.zeros(total,np.float32);metadata=[];index=0
 for profile in range(5):
  shuffled=np.random.default_rng(170+profile).permutation(20);assignment={int(s):(0 if k<14 else 1 if k<17 else 2) for k,s in enumerate(shuffled)}
  for session in range(20):
   sid=profile*20+session;mount=np.array([rotation(*np.deg2rad(rng.uniform(-8,8,3))) for _ in range(3)])
   abias=rng.normal(0,.007,(3,3));gbias=rng.uniform(-5,5,(3,3));anoise=rng.uniform(.002,.018);gnoise=rng.uniform(.025,.15)
   ca[sid]=np.array([0,1,0])@mount+abias+rng.normal(0,anoise/np.sqrt(150),(3,3));cg[sid]=gbias+rng.normal(0,gnoise/np.sqrt(150),(3,3))
   held_base=1+sid%3;held_amplitude=rng.uniform(22,34)
   held_shape=(rng.normal(0,.1),rng.uniform(.8,1.2,3),1 if sid%2 else -1)
   for j in range(6):prelude[sid,j*100:(j+1)*100]=make_signal(rng,held_base,mount,abias,gbias,anoise,gnoise,held_amplitude,True,held_shape)
   for cls in range(6):
    for window in range(25):
     base=held_base if cls==5 else cls
     signals[index]=make_signal(rng,base,mount,abias,gbias,anoise,gnoise,held_amplitude if cls==5 else None,cls==5,held_shape if cls==5 else None)
     classes[index]=cls;baseclasses[index]=base;profiles[index]=profile+1;sessions[index]=sid;splits[index]=assignment[session]
     timestamps[index]=1767225600+sid*10000+cls*50+window*2+(12 if cls==5 else 0)
     ages[index]=12+window*2 if cls==5 else 0
     metadata.append([f'W{index:05d}',f'P{profile+1}-S{session:02d}',timestamps[index],f'P{profile+1}',cls,base,['train','validation','test'][splits[index]],ages[index]])
     index+=1
   print('Generated session',sid+1,'/100',flush=True) if sid%10==9 else None
 np.savez_compressed(out/'synthetic_imu_windows.npz',signals=signals,calibration_acc=ca,calibration_gyro=cg,sustained_prelude=prelude,class_id=classes,movement_class_id=baseclasses,profile_id=profiles,session_id=sessions,split=splits,timestamp=timestamps,non_neutral_age_s=ages)
 with (out/'windows.csv').open('w',newline='',encoding='utf-8') as f:
  writer=csv.writer(f);writer.writerow(['window_id','session_id','timestamp','profile_id','class_id','movement_class_id','split','non_neutral_age_s',*[x+'_mean' for x in CHANNEL_NAMES]])
  writer.writerows([*m,*np.round(signals[i].mean(axis=0),6).tolist()] for i,m in enumerate(metadata))
 if export_csv:
  with gzip.open(out/'raw_channels.csv.gz','wt',newline='',encoding='utf-8',compresslevel=4) as f:
   writer=csv.writer(f);writer.writerow(['timestamp','profile_id','class_id',*CHANNEL_NAMES,'window_id','session_id','sample_index'])
   for i,m in enumerate(metadata):
    writer.writerows([f'{timestamps[i]+j/50:.2f}',m[3],int(classes[i]),*[f'{v:.6f}' for v in signals[i,j]],m[0],m[1],j] for j in range(WINDOW_SAMPLES))
    if i%3000==0:print('CSV windows',i,'/15000',flush=True)
 manifest={'type':'synthetic','seed':42,'windows':15000,'samples_per_window':100,'sample_rate_hz':50,'raw_samples':1500000,'channels':list(CHANNEL_NAMES),'profile_names':PROFILE_NAMES,'class_names':CLASS_NAMES,'windows_per_profile_per_class':500,'session_count':100,'split_sessions':{'train':70,'validation':15,'test':15},'split_windows':{'train':10500,'validation':2250,'test':2250},'profile_is_not_a_model_feature':True,'live_training_data_used':False,'limitations':['No clinical labels or patient recordings. Profiles do not alter synthetic kinematics.','Class 5 has a separate underlying movement label; it is a temporal state.','Axial rotation is dynamic short-window angular motion. Held yaw is not observable from gravity.','Mounting assumes consistent anatomical axes with simulated mounting errors up to 8 degrees.','Raw acceleration is in g; gyro is in degrees/second. Timestamps are simulated.']}
 manifest['files']={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.iterdir() if p.is_file() and p.name!='manifest.json'}
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2));print('Dataset complete.',flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--skip-csv',action='store_true');a=p.parse_args();generate(not a.skip_csv)
