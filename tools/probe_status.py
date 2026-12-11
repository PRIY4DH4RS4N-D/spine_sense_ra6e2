"""Open and close the known onboard probe; no target reset or motor command."""
import ctypes,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'web'))
from board import find_jlink,select_probe_without_dialogs
dll=ctypes.CDLL(str(find_jlink('JLink_x64.dll')))
dll.JLINKARM_Open.restype=ctypes.c_char_p
try:
 select_probe_without_dialogs(dll)
 error=dll.JLINKARM_Open();print('Probe open:',error.decode(errors='replace') if error else 'OK')
finally:dll.JLINKARM_Close()
