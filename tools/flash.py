"""Flash only this project's verified build. Run after connecting the board.

CMD: cd /d <repository> && flash_board.bat
This replaces the firmware running on the connected RA6E2.
"""
from pathlib import Path
import hashlib
import os
from datetime import datetime,timezone
import json
import subprocess
import sys
import time,urllib.request
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'web'))
from board import find_jlink
def main():
    # Release the probe through the reader's normal DLL close path. Killing a
    # process while it owns USB can leave the J-Link protocol out of sync.
    try:
        info=json.load(urllib.request.urlopen('http://127.0.0.1:8088/config.json',timeout=1))
    except (OSError,ValueError):info={}
    if info.get('project')=='SpineSense':
        try:
            request=urllib.request.Request('http://127.0.0.1:8088/control/stop',data=b'',headers={'X-Spine-Local-Control':'shutdown'},method='POST')
            urllib.request.urlopen(request,timeout=3).close()
        except OSError:raise SystemExit('Close the running viewer cleanly before flashing, then rerun this command.')
        for _ in range(40):
            try:urllib.request.urlopen('http://127.0.0.1:8088/config.json',timeout=.2).close()
            except OSError:break
            time.sleep(.1)
        else:raise SystemExit('Viewer has not released its port yet; wait for it to close before flashing.')
        time.sleep(.25)
    build=ROOT/'firmware/build'; manifest=json.loads((build/'build.json').read_text())
    image=build/'spine3mpu.hex'
    if hashlib.sha256(image.read_bytes()).hexdigest()!=manifest['hex_sha256']:
        raise SystemExit('HEX does not match the build manifest. Run build_firmware.bat first.')
    script=build/'flash.jlink'
    script.write_text(f'ExitOnError 1\nr\nh\nloadfile "{image}"\nr\ng\nq\n')
    print('Flashing standalone 3-MPU firmware. Close other viewers, debuggers and J-Link sessions first.',flush=True)
    result=subprocess.run([str(find_jlink('JLink.exe')),'-USB',os.environ.get('JLINK_SERIAL','0'),'-NoGui','1','-Device',manifest['device'],'-If','SWD','-Speed','4000','-AutoConnect','1','-ExitOnError','1','-CommanderScript',str(script)],capture_output=True,text=True)
    log=result.stdout+result.stderr
    (build/'last_flash.log').write_text(log,encoding='utf-8'); print(log)
    if result.returncode or 'Failed' in log or 'Error while' in log:
        raise SystemExit('Flashing failed. See firmware/build/last_flash.log. Check J-Link USB and power.')
    if 'O.K.' not in log: raise SystemExit('Could not confirm flash completion. Inspect firmware/build/last_flash.log.')
    (build/'last_flash.json').write_text(json.dumps({'flashed_utc':datetime.now(timezone.utc).isoformat(),'hex_sha256':manifest['hex_sha256'],'device':manifest['device'],'jlink_exit_code':result.returncode,'log':'last_flash.log'},indent=2))
    print('Flash command completed. Run start_viewer.bat and check the three sensor cards.')
if __name__=='__main__': main()
