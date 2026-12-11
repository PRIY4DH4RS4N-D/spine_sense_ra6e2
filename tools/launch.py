"""Start the hotspot viewer using the current Wi-Fi address."""
from pathlib import Path
import subprocess,sys,json,urllib.request,webbrowser
R=Path(__file__).resolve().parent.parent
command="Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -eq 'Wi-Fi' -and $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1 -ExpandProperty IPAddress"
ip=subprocess.check_output(['powershell','-NoProfile','-Command',command],text=True).strip()
if not ip:raise SystemExit('Connect the laptop to your local Wi-Fi first.')
print('Phone address: http://'+ip+':8088/',flush=True)
print('Data path: board USB -> laptop -> Wi-Fi -> phone. Keep this window open.',flush=True)
try:
    existing=json.load(urllib.request.urlopen('http://127.0.0.1:8088/config.json',timeout=1))
    if existing.get('project')=='SpineSense' and existing.get('version')==3 and existing.get('websocket_port')==8773:
        print('SpineSense is already running. Opening the viewer.',flush=True)
        webbrowser.open('http://'+ip+':8088/');raise SystemExit(0)
except (OSError,ValueError):pass
raise SystemExit(subprocess.call([sys.executable,str(R/'web/server.py'),'--lan-ip',ip,'--open'],cwd=R))
