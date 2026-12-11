import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'web'))
from board import parse_transport_line
def frame():return ','.join(map(str,['MPU3',1000,5,7,7,*sum(([104,[104,105,104][i],6,0,0,16384,0,0,0,0] for i in range(3)),[])]))
class BluetoothSourceTests(unittest.TestCase):
 def test_direct_usb_cannot_pass_as_bluetooth(self):
  self.assertIsNone(parse_transport_line(frame(),True))
  self.assertIsNotNone(parse_transport_line(frame(),False))
 def test_only_valid_phone_return_records_are_accepted(self):
  self.assertIsNotNone(parse_transport_line('#BLE_WEB '+frame(),True))
  self.assertIsNone(parse_transport_line('#BLE_WEB MPU3,1,2',True))
  self.assertIsNone(parse_transport_line('#BLE_RX ACK,5,6',True))
if __name__=='__main__':unittest.main()
