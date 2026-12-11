"""J-Link RTT telemetry with restricted V1 calibration/configuration commands.
No reset or flashing; all J-Link calls belong to the reader thread.
"""
import ctypes
import json
import os
from pathlib import Path
import threading
import queue
import time
from telemetry import parse
ROOT=Path(__file__).resolve().parent.parent

def parse_transport_line(line,return_only=False):
    if return_only:
        if not line.startswith('#BLE_WEB '):return None
        line=line[9:]
    return parse(line)

def find_jlink(filename):
    candidates=[]
    custom=os.environ.get('JLINK_DIR')
    if custom and (Path(custom)/filename).is_file(): return Path(custom)/filename
    for key in ('ProgramFiles','ProgramFiles(x86)'):
        candidates+=list((Path(os.environ.get(key,''))/'SEGGER').glob(f'JLink*/{filename}'))
    if not candidates: raise FileNotFoundError('Install SEGGER J-Link Software, or set JLINK_DIR.')
    def version(p):
        import re
        m=re.search(r'V(\d+)([a-z]*)',str(p.parent))
        return (int(m[1]),m[2]) if m else (0,'')
    return max(candidates,key=version)

def select_probe_without_dialogs(dll):
    """Never fall back to interactive selection, including on an unplugged board."""
    dll.JLINKARM_ExecCommand.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int]
    dll.JLINKARM_ExecCommand.restype=ctypes.c_int
    error=ctypes.create_string_buffer(256)
    if dll.JLINKARM_ExecCommand(b'SuppressGUI = 1',error,256)<0:
        raise ConnectionError('Cannot suppress J-Link dialogs; refusing interactive connection: '+error.value.decode(errors='replace'))
    if not hasattr(dll,'JLINKARM_EMU_SelectByUSBSN'):
        raise ConnectionError('J-Link DLL cannot select a probe explicitly; update SEGGER software.')
    dll.JLINKARM_EMU_SelectByUSBSN.argtypes=[ctypes.c_uint32]
    dll.JLINKARM_EMU_SelectByUSBSN.restype=ctypes.c_int
    serial=int(os.environ.get('JLINK_SERIAL','0'))
    if dll.JLINKARM_EMU_SelectByUSBSN(serial)<0:
        raise ConnectionError(f'J-Link probe {serial} is unavailable. Reconnect its USB cable; no selection dialog will be opened.')

class BoardReader(threading.Thread):
    def __init__(self,publish,status,return_only=False,raw_publish=None,auxiliary=None):
        super().__init__(daemon=True,name='RA6E2-RTT')
        self.publish=publish; self.status=status; self.stopped=threading.Event()
        self.return_only=return_only
        self.raw_publish=raw_publish
        self.auxiliary=auxiliary;self.commands=queue.Queue(maxsize=10)
    def send_command(self,command):
        if not (command=='V1CAL' or command.startswith(('V1CFG,','V1REF,')) or command in ('V1SERVO,ARM','V1SERVO,ARM_ONLY','V1SERVO,STOP','V1SERVO,TEST','V1SERVO,CHECK','V1SERVO,KEEP')) or len(command)>310 or '\n' in command or '\r' in command:raise ValueError('Invalid V1 command')
        if command=='V1SERVO,STOP':
            while not self.commands.empty():
                try:self.commands.get_nowait()
                except queue.Empty:break
        try:self.commands.put_nowait((command+'\n').encode('ascii'))
        except queue.Full:raise ValueError('Board command queue is busy; wait for the USB connection and retry.') from None
    def run(self):
        while not self.stopped.is_set():
            dll=None; opened=False
            try:
                manifest=json.loads((ROOT/'firmware/build/build.json').read_text())
                dll=ctypes.CDLL(str(find_jlink('JLink_x64.dll')))
                dll.JLINKARM_Open.restype=ctypes.c_char_p
                dll.JLINKARM_ExecCommand.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int]
                dll.JLINKARM_ExecCommand.restype=ctypes.c_int
                dll.JLINKARM_TIF_Select.argtypes=[ctypes.c_int]; dll.JLINKARM_TIF_Select.restype=ctypes.c_int
                dll.JLINKARM_SetSpeed.argtypes=[ctypes.c_uint]
                dll.JLINKARM_Connect.restype=ctypes.c_int
                dll.JLINK_RTTERMINAL_Control.argtypes=[ctypes.c_uint,ctypes.c_void_p]
                dll.JLINK_RTTERMINAL_Control.restype=ctypes.c_int
                dll.JLINK_RTTERMINAL_Read.argtypes=[ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint]
                dll.JLINK_RTTERMINAL_Read.restype=ctypes.c_int
                dll.JLINK_RTTERMINAL_Write.argtypes=[ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint]
                dll.JLINK_RTTERMINAL_Write.restype=ctypes.c_int
                dll.JLINKARM_IsConnected.restype=ctypes.c_int
                # Select the known onboard USB probe explicitly; do not inherit
                # a debugger's remembered interface when reconnecting.
                select_probe_without_dialogs(dll)
                error=dll.JLINKARM_Open()
                if error: raise ConnectionError(error.decode(errors='replace'))
                opened=True; buf=ctypes.create_string_buffer(256)
                for cmd in (f'device = {manifest["device"]}',f'SetRTTAddr = {manifest["rtt_address"]}'):
                    if dll.JLINKARM_ExecCommand(cmd.encode(),buf,256)<0: raise ConnectionError(buf.value.decode(errors='replace'))
                dll.JLINKARM_TIF_Select(1); dll.JLINKARM_SetSpeed(4000)
                if dll.JLINKARM_Connect()<0: raise ConnectionError('Board not detected. Connect the onboard J-Link USB port.')
                if dll.JLINK_RTTERMINAL_Control(0,None)<0: raise ConnectionError('RTT initialization failed.')
                pending=''; buf=ctypes.create_string_buffer(4096); last_valid=time.monotonic(); last_activity=last_valid
                self.status('Probe connected; waiting for MPU3_V1 firmware')
                while not self.stopped.is_set():
                    if not self.commands.empty():
                        command=self.commands.get_nowait();written=dll.JLINK_RTTERMINAL_Write(0,command,len(command))
                        if written!=len(command):raise ConnectionError('Configuration command was not fully written; retry after reconnect')
                    count=dll.JLINK_RTTERMINAL_Read(0,buf,4096)
                    if count<0 or dll.JLINKARM_IsConnected()==0: raise ConnectionError('Board disconnected; reconnecting automatically')
                    if count:
                        last_activity=time.monotonic()
                        pending+=buf.raw[:count].decode('ascii',errors='ignore')
                        while '\n' in pending:
                            line,pending=pending.split('\n',1)
                            if self.auxiliary:self.auxiliary(line.strip())
                            if self.raw_publish:
                                direct=parse(line)
                                if direct is not None:self.raw_publish(direct)
                            frame=parse_transport_line(line,self.return_only)
                            if frame is not None: self.publish(frame); last_valid=time.monotonic()
                            elif line.startswith('#'): print('[Firmware]',line,flush=True)
                        pending=pending[-8192:]
                    if self.return_only and time.monotonic()-last_activity>5: raise ConnectionError('Board telemetry paused; reconnecting automatically')
                    if not self.return_only and time.monotonic()-last_valid>5: raise ConnectionError('No new-project telemetry. Flash spine3mpu.hex; close other J-Link sessions.')
                    if self.return_only and time.monotonic()-last_valid>5 and self.status:
                        self.status('Board running; waiting for verified phone Bluetooth return data')
                        last_valid=time.monotonic()
                    self.stopped.wait(.005)
            except Exception as exc:
                # Never replay an old arm/test/keepalive after a USB outage.
                while not self.commands.empty():
                    try:self.commands.get_nowait()
                    except queue.Empty:break
                self.status(str(exc))
            finally:
                if dll is not None:
                    try:
                        if opened:dll.JLINK_RTTERMINAL_Control(1,None)
                    except Exception:pass
                    # Open can fail after partially acquiring the USB device.
                    # Always release that handle before the next reconnect.
                    try:dll.JLINKARM_Close()
                    except Exception:pass
            self.stopped.wait(2)
    def stop(self): self.stopped.set()
