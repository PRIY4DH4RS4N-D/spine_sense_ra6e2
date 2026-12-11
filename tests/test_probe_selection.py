import os,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'web'))
from board import select_probe_without_dialogs
class Call:
 def __init__(self,log,label,result):self.log=log;self.label=label;self.result=result
 def __call__(self,*args):self.log.append((self.label,args[0]));return self.result
class ProbeSelectionTests(unittest.TestCase):
 def fake(self,suppress=0,select=0):
  class DLL:pass
  d=DLL();d.log=[];d.JLINKARM_ExecCommand=Call(d.log,'suppress',suppress);d.JLINKARM_EMU_SelectByUSBSN=Call(d.log,'select',select);return d
 def test_gui_disabled_before_explicit_serial_selection(self):
  d=self.fake()
  with patch.dict(os.environ,{'JLINK_SERIAL':'123456789'}):select_probe_without_dialogs(d)
  self.assertEqual(d.log,[('suppress',b'SuppressGUI = 1'),('select',123456789)])
 def test_no_selection_when_gui_suppression_fails(self):
  d=self.fake(suppress=-1)
  with self.assertRaises(ConnectionError):select_probe_without_dialogs(d)
  self.assertEqual(len(d.log),1)
 def test_failed_probe_selection_cannot_fall_through_to_open(self):
  d=self.fake(select=-1)
  with self.assertRaises(ConnectionError):select_probe_without_dialogs(d)
if __name__=='__main__':unittest.main()
