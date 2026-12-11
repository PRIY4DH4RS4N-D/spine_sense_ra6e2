"""Strict three-device telemetry, new-sample fusion, and visible health states."""
import math
import time
import json
from pathlib import Path
from collections import deque
import numpy as np
from fusion import MahonyFilter, quat_conj, quat_mult, quat_slerp, quat_to_rotmat, extract_spine_angles_deg, decompose_swing_twist_y, _SEGMENT_WEIGHTS

ADDRESSES=(0x68,0x69,0x68)
IDS=(0x68,0x70,0x71,0x73)
from sensor_roles import SITES,MODEL_ORDER,SPINE_ORDER
def parse(line):
    parts=line.strip().split(',')
    if len(parts)!=35 or parts[0]!='MPU3': return None
    try: values=[int(v) for v in parts[1:]]
    except ValueError: return None
    ms,seq,online,fresh=values[:4]
    if not (0<=ms<=0xffffffff and 0<=seq<=0xffffffff and 0<=online<=7 and 0<=fresh<=7 and fresh & ~online==0): return None
    sensors=[]
    for i in range(3):
        identity,address,count,age,*raw=values[4+i*10:14+i*10]
        if address!=ADDRESSES[i] or not (0<=count<=0xffffffff and 0<=age<=0xffffffff): return None
        if online & (1<<i) and identity not in IDS: return None
        if fresh & (1<<i) and (not count or age>250): return None
        if any(v < -32768 or v > 32767 for v in raw): return None
        sensors.append(dict(identity=identity,address=address,count=count,age=age,raw=raw))
    return dict(ms=ms,seq=seq,online=online,fresh=fresh,sensors=sensors)

class Tracker:
    def __init__(self,simulate=False,sample_timeout_ms=250,calibration_path=None):
        self.simulate=simulate
        self.sample_timeout_ms=sample_timeout_ms
        self.calibration_path=Path(calibration_path) if calibration_path else None
        self.profile=None
        if self.calibration_path and self.calibration_path.exists() and not simulate:
            try:
                candidate=json.loads(self.calibration_path.read_text())
                if candidate.get('accepted') and len(candidate['sensors'])==3 and all(len(s['gyro_bias_dps'])==3 and np.isfinite(s['gyro_bias_dps']).all() and max(abs(np.array(s['gyro_bias_dps'])))<20 for s in candidate['sensors']):self.profile=candidate
            except (ValueError,KeyError,TypeError):pass
        self.restore_pose=bool(self.profile)
        self.calibration_status={'state':'idle','progress':0,'message':'Use the calibration guide to set your neutral position.'}
        self.calibration_rows=None
        self.frame=None; self.received=0; self.message='Waiting for board telemetry'
        self.reset()

    def reset(self):
        self.filters=[MahonyFilter(ki=0.0) for _ in range(3)]
        self.counts=[None]*3; self.sample_ms=[None]*3
        self.updated=[0.0]*3; self.neutral=None; self.motion_base=[None]*3
        self.motion_peak=[0.0]*3; self.bias=[np.array(s['gyro_bias_dps'],dtype=float) for s in self.profile['sensors']] if self.profile else [np.zeros(3) for _ in range(3)]
        self.still_seconds=[0.0]*3
        self.history=[deque(maxlen=150) for _ in range(3)]
        self.quiet=[False]*3

    def ingest(self,frame,clock=None):
        clock=time.monotonic() if clock is None else clock
        if self.frame is not None:
            # Counter wrap is valid; a backwards jump in both counters is a reboot.
            reboot=(frame['ms']<self.frame['ms'] and self.frame['ms']-frame['ms']<0x80000000)
            if frame['seq']==self.frame['seq'] and not reboot: return False
            if reboot or clock-self.received>2:
                self.restore_pose=False;self.calibration_rows=None;self.reset()
        previous_online=self.frame['online'] if self.frame else 0
        if frame['online']!=previous_online:
            if self.profile and any(frame['online']&(1<<i) and s['identity']!=self.profile['sensors'][i]['identity'] for i,s in enumerate(frame['sensors'])):
                self.neutral=None;self.profile=None;self.bias=[np.zeros(3) for _ in range(3)]
            for i in range(3):
                if bool(frame['online'] & (1<<i))!=bool(previous_online & (1<<i)):
                    self.filters[i].reset(); self.counts[i]=None; self.sample_ms[i]=None
                    self.updated[i]=0; self.motion_base[i]=None; self.motion_peak[i]=0
                    if not self.profile:self.bias[i][:]=0
                    self.still_seconds[i]=0
        for i,s in enumerate(frame['sensors']):
            # Never integrate a cached burst, even if the transmitter repeats it.
            if not frame['fresh'] & (1<<i) or self.counts[i]==s['count']: continue
            sample_ms=(frame['ms']-s['age']) & 0xffffffff
            gap=0.02 if self.sample_ms[i] is None else ((sample_ms-self.sample_ms[i]) & 0xffffffff)/1000
            if gap>max(.25,self.sample_timeout_ms/1000*1.5):
                self.filters[i].reset(); self.motion_base[i]=None; self.motion_peak[i]=0
            dt=max(.001,min(.15,gap))
            self.counts[i]=s['count']; self.sample_ms[i]=sample_ms; self.updated[i]=clock-s['age']/1000
            accel=np.array(s['raw'][:3],dtype=float)/16384
            gyro=np.array(s['raw'][3:],dtype=float)/131
            self.history[i].append(np.r_[accel,gyro])
            h=np.array(self.history[i])
            still=len(h)>=40 and max(h[:,:3].std(axis=0))<.012 and max(h[:,3:].std(axis=0))<.18 and np.linalg.norm(gyro-self.bias[i])<1.0
            self.quiet[i]=bool(still)
            self.still_seconds[i]=self.still_seconds[i]+dt if still else 0
            if self.profile and self.still_seconds[i]>1.5:self.bias[i]+=(h[:,3:].mean(axis=0)-self.bias[i])*(1-math.exp(-dt/30))
            q=self.filters[i].update(accel,np.deg2rad(gyro-self.bias[i]),dt)
            if self.motion_base[i] is None and self.filters[i].initialized: self.motion_base[i]=q.copy()
            if self.motion_base[i] is not None:
                angle=math.degrees(2*math.acos(float(np.clip(abs(np.dot(q,self.motion_base[i])),0,1))))
                self.motion_peak[i]=max(self.motion_peak[i],angle)
        if self.profile and self.restore_pose and frame['online']==7 and frame['fresh']==7:
            matching=all(s['identity']==p['identity'] and s['address']==p['address'] for s,p in zip(frame['sensors'],self.profile['sensors']))
            poses=self.profile.get('neutral_accel_g',[p['accel_mean_g'] for p in self.profile['sensors']])
            close=all(np.linalg.norm(np.array(s['raw'][:3])/16384-np.array(p))<.04 for s,p in zip(frame['sensors'],poses))
            if matching and close:
                self.neutral=[]
                for f,p in zip(self.filters,poses):
                    reference=MahonyFilter(ki=0);reference.init_from_accel(np.array(p));self.neutral.append(reference.q.copy())
                self.calibration_status={'state':'complete','progress':1,'message':'Measured gyro offsets applied; saved still pose restored.'}
            elif not matching:
                self.profile=None;self.bias=[np.zeros(3) for _ in range(3)]
            self.restore_pose=False
        self.frame=frame; self.received=clock; self.message='Receiving board telemetry'
        self._collect_calibration(frame,clock)
        return True

    def state(self,clock=None):
        now=time.monotonic() if clock is None else clock
        connected=self.frame is not None and now-self.received<2
        result=[]
        for i in range(3):
            s=self.frame['sensors'][i] if self.frame else None
            online=connected and bool(self.frame['online'] & (1<<i))
            age=(now-self.updated[i])*1000 if self.updated[i] else None
            receiving=online and age is not None and age<=self.sample_timeout_ms
            q=self.filters[i].q
            relative=quat_mult(q,quat_conj(self.neutral[i])) if self.neutral is not None else q
            relative=decompose_swing_twist_y(relative)[0]
            angles=extract_spine_angles_deg(relative)
            result.append(dict(name=f'MPU{i+1}',site=SITES[i],address=f'0x{ADDRESSES[i]:02X}',
                bus='SCI0 A' if i<2 else 'SCI0 B',identity=f'0x{s["identity"]:02X}' if s and s['identity'] else None,
                status='receiving' if receiving else ('stale' if online else 'offline'),
                samples=s['count'] if s else 0,age_ms=round(age) if connected and age is not None else None,
                accel_g=[round(v/16384,3) for v in s['raw'][:3]] if s and receiving else None,
                gyro_dps=[round(v/131,2) for v in s['raw'][3:]] if s and receiving else None,
                angles_deg=[round(v,1) for v in angles] if receiving else None,
                gyro_bias_dps=self.bias[i].round(4).tolist(),gyro_corrected_dps=(np.array(s['raw'][3:])/131-self.bias[i]).round(3).tolist() if s and receiving else None,
                stationary=self.quiet[i],bias_calibrated=bool(self.profile),
                motion_peak_deg=round(self.motion_peak[i],1),motion_seen=receiving and self.motion_peak[i]>=5))
        all_ready=all(s['status']=='receiving' for s in result) and all(f.initialized for f in self.filters)
        # Hide stale geometry immediately. A brief individual bus interruption
        # does not change the mounting reference; a full disconnect/reboot does.
        if not connected: self.neutral=None
        positions=None; deviations=None
        if all_ready:
            qs=[f.q.copy() for f in self.filters]
            if self.neutral is not None:
                qs=[quat_mult(q,quat_conj(n)) for n,q in zip(self.neutral,qs)]
            # Six-axis yaw has no absolute heading reference: use swing for display.
            qs=[decompose_swing_twist_y(q)[0] for q in qs]
            positions=self.kinematics([qs[i] for i in SPINE_ORDER])
            neutral=self.kinematics([np.array([1.,0,0,0])]*3)
            deviations=np.linalg.norm(positions-neutral,axis=1)*100
            positions=(positions*100).round(3).tolist(); deviations=deviations.round(2).tolist()
        return dict(mode='simulation' if self.simulate else 'hardware',connected=connected,
            message=self.message if not self.simulate else 'Simulation data',
            frame=self.frame['seq'] if self.frame else None,ready=sum(s['status']=='receiving' for s in result),
            all_ready=all_ready,calibrated=self.neutral is not None,sensors=result,
            positions_cm=positions,deviation_cm=deviations,calibration=self.calibration_status,heading_observable=False)

    @staticmethod
    def kinematics(qs):
        points=[np.zeros(3)]
        for j,length in enumerate(_SEGMENT_WEIGHTS*.42):
            mid=j+.5
            if mid<=4: q=qs[0]
            elif mid<=14: q=quat_slerp(qs[0],qs[1],(mid-4)/10)
            elif mid<=21: q=quat_slerp(qs[1],qs[2],(mid-14)/7)
            else: q=qs[2]
            # A zero-reference centerline: accepted neutral is visibly straight.
            # This display baseline does not assert a person's anatomical shape.
            tangent=np.array([0.,1.,0.])
            points.append(points[-1]+quat_to_rotmat(q)@tangent*length)
        return np.array(points)

    def calibrate(self):
        if not self.state()['all_ready']: raise ValueError('All three MPUs must be receiving fresh data before calibration.')
        self.neutral=[f.q.copy() for f in self.filters]

    def recenter(self):
        if not self.state()['all_ready']:raise ValueError('All three sensors need fresh readings to set the reference.')
        accel=[np.array(s['raw'][:3],dtype=float)/16384 for s in self.frame['sensors']]
        if any(not .2<float(np.linalg.norm(a))<2.5 for a in accel):raise ValueError('Sensor acceleration is unavailable; try again with fresh readings.')
        self.calibration_rows=None;self.restore_pose=False
        for f,a in zip(self.filters,accel):f.reset();f.init_from_accel(a)
        self.calibrate();self.reset_motion();self.reference_accel=accel
        self.reference_counter=getattr(self,'reference_counter',0)+1
        self.calibration_status={'state':'complete','kind':'reference','reference_version':self.reference_counter,'progress':1,'message':'Current position set as straight. Existing gyro offsets are unchanged.'}
        if self.profile:
            self.profile['neutral_accel_g']=[a.tolist() for a in accel]
            if self.calibration_path:self.calibration_path.write_text(json.dumps(self.profile,indent=2))

    def reference_command(self):
        if not self.profile:return None
        values=[]
        for i in MODEL_ORDER:
            values.extend(int(round(v*1000)) for v in self.reference_accel[i])
            values.extend(int(round(v*1000)) for v in self.bias[i])
        return 'V1REF,'+','.join(map(str,values))

    def reset_motion(self):
        self.motion_base=[f.q.copy() if f.initialized else None for f in self.filters]
        self.motion_peak=[0.0]*3

    def start_calibration(self):
        if not self.state()['all_ready']:raise ValueError('All three MPUs need fresh readings. Check the connection first.')
        self.calibration_rows=[[] for _ in range(3)];self.calibration_counts=[None]*3;self.calibration_started=time.monotonic()+1
        self.calibration_status={'state':'collecting','progress':0,'message':'Settling for 1 second, then measuring 3 seconds. Keep all sensors still.'}

    def calibration_ready(self):
        if not self.state()['all_ready']:return False
        for h in self.history:
            if len(h)<100:return False
            a=np.array(h)[-100:]
            if (max(a[:,:3].std(axis=0))>=.012 or max(a[:,3:].std(axis=0))>=.25
                or not .8<float(np.linalg.norm(a[:,:3].mean(axis=0)))<1.2
                or max(abs(a[:,3:].mean(axis=0)))>=20):return False
        return True

    def _collect_calibration(self,frame,clock):
        if self.calibration_rows is None:return
        if clock<self.calibration_started:return
        if clock-self.calibration_started>15:
            self.calibration_rows=None;self.calibration_status={'state':'failed','progress':0,'message':'Not enough fresh samples. Check every sensor connection and try again.'};return
        for i,s in enumerate(frame['sensors']):
            if frame['fresh']&(1<<i) and s['count']!=self.calibration_counts[i]:
                self.calibration_rows[i].append(s['raw']);self.calibration_counts[i]=s['count']
        n=min(map(len,self.calibration_rows));self.calibration_status['progress']=min(1,n/150)
        if n<150:return
        sensors=[]
        for i,rows in enumerate(self.calibration_rows):
            a=np.array(rows,dtype=float);acc=a[:,:3]/16384;gyro=a[:,3:]/131
            mean=gyro.mean(axis=0);std=gyro.std(axis=0);amean=acc.mean(axis=0);astd=acc.std(axis=0)
            accepted=bool(max(std)<.25 and max(astd)<.012 and .75<np.linalg.norm(amean)<1.25 and max(abs(mean))<20)
            sensors.append(dict(sensor=f'MPU{i+1}',identity=frame['sensors'][i]['identity'],address=ADDRESSES[i],samples=len(rows),gyro_bias_dps=mean.tolist(),gyro_std_dps=std.tolist(),accel_mean_g=amean.tolist(),accel_std_g=astd.tolist(),accepted=accepted))
        self.calibration_rows=None
        if not all(s['accepted'] for s in sensors):
            failures=[]
            for s in sensors:
                if s['accepted']:continue
                gs=max(s['gyro_std_dps']);ac=max(s['accel_std_g']);gravity=float(np.linalg.norm(s['accel_mean_g']))
                reasons=[]
                if gs>=.25:reasons.append(f'gyro variation {gs:.3f} deg/s (limit <0.250)')
                if ac>=.012:reasons.append(f'acceleration variation {ac:.4f} g (limit <0.0120)')
                if not .75<gravity<1.25:reasons.append(f'gravity magnitude {gravity:.3f} g outside 0.75-1.25')
                if max(abs(np.array(s['gyro_bias_dps'])))>=20:reasons.append('gyro offset outside calibration range')
                failures.append(s['sensor']+': '+', '.join(reasons))
            self.calibration_status={'state':'failed','progress':0,'message':'Stillness/quality check rejected. '+'; '.join(failures)+'. Previous offsets were not replaced.','sensors':sensors};return
        self.profile={'schema':1,'accepted':True,'measured_unix':time.time(),'sensors':sensors}
        self.neutral=[]
        for i,s in enumerate(sensors):
            self.bias[i]=np.array(s['gyro_bias_dps']);self.filters[i].reset();self.filters[i].init_from_accel(np.array(s['accel_mean_g']));self.neutral.append(self.filters[i].q.copy())
        self.reset_motion();self.calibration_status={'state':'complete','progress':1,'message':'All three gyro offsets and the neutral pose are calibrated.'}
        if self.calibration_path:self.calibration_path.write_text(json.dumps(self.profile,indent=2))
