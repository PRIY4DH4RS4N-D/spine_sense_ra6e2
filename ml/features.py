"""Shared, calibration-relative IMU features. Channel order is upper/middle/lower."""
import numpy as np
SENSOR_NAMES=('upper','middle','lower')
CHANNEL_NAMES=tuple(f'{s}_{kind}_{axis}' for s in SENSOR_NAMES for kind in ('acc','gyro') for axis in 'xyz')
PER_SENSOR=('flex_mean_deg','forward_peak_deg','extension_peak_deg','lateral_peak_deg','axial_rate_rms_dps','transverse_rate_rms_dps','acc_norm_std_g','flex_std_deg','lateral_std_deg')
FEATURE_NAMES=tuple(f'{s}_{f}' for s in SENSOR_NAMES for f in PER_SENSOR)
WINDOW_SAMPLES=100;SAMPLE_RATE=50

def reference_rotation(acc):
 a=np.asarray(acc,dtype=np.float32);a=a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-8)
 shape=a.shape[:-1];r=np.broadcast_to(np.eye(3,dtype=np.float32),shape+(3,3)).copy()
 v=np.cross(a,np.array([0,1,0],dtype=np.float32));k=np.zeros_like(r)
 k[...,0,1]=-v[...,2];k[...,0,2]=v[...,1];k[...,1,0]=v[...,2];k[...,1,2]=-v[...,0];k[...,2,0]=-v[...,1];k[...,2,1]=v[...,0]
 r+=k+np.matmul(k,k)/np.maximum(1+a[...,1,None,None],1e-7)
 opposite=a[...,1]<-.9999
 r[opposite]=np.diag([1,-1,-1]).astype(np.float32)
 return r

def instant_measurements(signals,calibration_acc,calibration_gyro):
 x=np.asarray(signals,dtype=np.float32)
 if x.ndim==2:x=x[None,...]
 x=x.reshape(x.shape[0],x.shape[1],3,6)
 acc=x[...,:3];gyro=x[...,3:]-np.asarray(calibration_gyro,dtype=np.float32)[:,None,:,:]
 r=reference_rotation(calibration_acc)
 aligned=np.einsum('nsij,ntsj->ntsi',r,acc,optimize=True)
 flex=np.rad2deg(np.arctan2(aligned[...,2],aligned[...,1]))
 lateral=np.rad2deg(np.arctan2(aligned[...,0],np.hypot(aligned[...,1],aligned[...,2])))
 norm=np.linalg.norm(acc,axis=-1)
 axial=np.sum(gyro*acc/np.maximum(norm[...,None],1e-8),axis=-1)
 transverse=np.sqrt(np.maximum(0,np.sum(gyro*gyro,axis=-1)-axial*axial))
 return flex,lateral,axial,transverse,norm

def extract_features(signals,calibration_acc,calibration_gyro):
 flex,lat,axial,transverse,norm=instant_measurements(signals,calibration_acc,calibration_gyro)
 f=np.stack([flex.mean(1),np.maximum(flex,0).max(1),np.maximum(-flex,0).max(1),np.abs(lat).max(1),np.sqrt(np.mean(axial*axial,1)),np.sqrt(np.mean(transverse*transverse,1)),norm.std(1),flex.std(1),lat.std(1)],axis=-1)
 return f.reshape(f.shape[0],-1).astype(np.float32)
