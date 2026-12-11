from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'web'))
from telemetry import parse,Tracker

def line(ms=1000,seq=1,online=7,fresh=7,counts=None,ages=None,raws=None):
    counts=counts or [seq+1]*3; ages=ages or [0]*3
    raws=raws or [[0,16384,0,0,0,0] for _ in range(3)]
    fields=['MPU3',ms,seq,online,fresh]
    for i in range(3): fields+=[104,(104,105,104)[i],counts[i],ages[i],*raws[i]]
    return ','.join(map(str,fields))

class ProtocolTests(unittest.TestCase):
    def test_exact_three_device_contract(self):
        frame=parse(line()); self.assertEqual(len(frame['sensors']),3)
        self.assertEqual([s['address'] for s in frame['sensors']],[104,105,104])
        values=line().split(','); values[16]='104'
        self.assertIsNone(parse(','.join(values)), 'MPU2 must not alias MPU1 at 0x68')

    def test_reject_malformed_or_untrusted_values(self):
        for value in (line()+',1',line().replace('MPU3','SPINE'),line(fresh=8),line(online=3,fresh=7),line(ages=[999,0,0]),line(raws=[[40000,0,0,0,0,0]]*3),'MPU3,abc'):
            with self.subTest(value=value[:50]): self.assertIsNone(parse(value))

class TrackingTests(unittest.TestCase):
    def setUp(self): self.t=Tracker(); self.now=time.monotonic()
    def feed(self,**kw): self.t.ingest(parse(line(**kw)),clock=self.now)
    def test_all_three_sample_streams_make_model(self):
        self.feed(); state=self.t.state(self.now)
        self.assertTrue(state['all_ready']); self.assertEqual(len(state['positions_cm']),29)
        self.assertEqual(state['ready'],3); self.assertFalse(state['calibrated'])

    def test_missing_sensor_never_gets_invented(self):
        self.feed(online=3,fresh=3)
        state=self.t.state(self.now); self.assertEqual(state['ready'],2)
        self.assertIsNone(state['positions_cm']); self.assertEqual(state['sensors'][2]['status'],'offline')
        with self.assertRaises(ValueError): self.t.calibrate()

    def test_cached_samples_not_fused_again_and_expire(self):
        self.feed(); initial=self.t.updated.copy()
        self.now+=.2; self.feed(ms=1200,seq=2,counts=[2,2,2],fresh=7)
        self.assertEqual(self.t.updated,initial)
        self.now+=.1; self.feed(ms=1300,seq=3,fresh=0,counts=[2]*3,ages=[300]*3)
        state=self.t.state(self.now); self.assertEqual(state['ready'],0)
        self.assertTrue(all(s['status']=='stale' for s in state['sensors']))
        self.assertIsNone(state['positions_cm'])

    def test_one_stale_sensor_disables_entire_model(self):
        self.feed(); self.now+=.3
        self.feed(ms=1300,seq=2,counts=[3,3,2],fresh=3,ages=[0,0,300])
        state=self.t.state(self.now); self.assertEqual(state['ready'],2)
        self.assertFalse(state['all_ready']); self.assertIsNone(state['positions_cm'])

    def test_calibrate_then_reboot_invalidates_neutral(self):
        self.feed(); self.t.calibrate(); self.assertTrue(self.t.state(self.now)['calibrated'])
        self.now+=.02; self.feed(ms=20,seq=0)
        self.assertFalse(self.t.state(self.now)['calibrated'])

    def test_disconnect_clears_calibration(self):
        self.feed(); self.t.calibrate()
        state=self.t.state(self.now+2.1)
        self.assertFalse(state['connected']); self.assertFalse(state['calibrated'])
        self.assertEqual(state['ready'],0)

    def test_duplicate_frame_does_not_keep_link_alive(self):
        self.feed(); self.now+=2.1
        self.feed()
        state=self.t.state(self.now); self.assertFalse(state['connected'])

    def test_independent_motion_on_each_sensor(self):
        for moving in range(3):
            tracker=Tracker()
            for seq in range(110):
                raws=[[0,16384,0,0,0,0] for _ in range(3)]
                if seq>5: raws[moving]=[0,14189,8192,0,0,0]
                tracker.ingest(parse(line(ms=1000+seq*20,seq=seq,raws=raws)),clock=self.now+seq*.02)
            state=tracker.state(self.now+109*.02)
            self.assertTrue(state['sensors'][moving]['motion_seen'])
            for i in range(3):
                if i!=moving: self.assertFalse(state['sensors'][i]['motion_seen'])

    def test_relative_neutral_positions_and_finite_geometry(self):
        self.feed(); self.t.calibrate(); state=self.t.state(self.now)
        self.assertTrue(np.isfinite(state['positions_cm']).all())
        self.assertLess(max(state['deviation_cm']),.001)

    def test_simulation_never_labels_itself_hardware(self):
        t=Tracker(simulate=True); t.ingest(parse(line()))
        self.assertEqual(t.state()['mode'],'simulation')
if __name__=='__main__': unittest.main()
