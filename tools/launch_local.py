"""Launch the USB dashboard locally, without phone or Wi-Fi requirements."""
import json,subprocess,sys,urllib.request,webbrowser
from pathlib import Path
R=Path(__file__).resolve().parents[1]
url='http://127.0.0.1:8088/'
try:
 info=json.load(urllib.request.urlopen(url+'config.json',timeout=1))
except OSError:info={}
if info.get('project')=='SpineSense' and info.get('websocket_port')==8773 and info.get('source')=='usb-rtt':
 print('Live USB dashboard is already running: '+url);webbrowser.open(url)
elif info:raise SystemExit('Port 8088 is serving another source. Close that viewer before starting the live USB dashboard.')
else:
 print('Board USB -> laptop dashboard: '+url,flush=True)
 raise SystemExit(subprocess.call([sys.executable,str(R/'web/server.py'),'--lan-ip','127.0.0.1','--source','usb-rtt','--open'],cwd=R))
