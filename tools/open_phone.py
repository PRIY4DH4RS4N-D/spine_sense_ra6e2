import os
"""Install/update the one app and set the running viewer's private LAN address."""
from pathlib import Path
import argparse,ipaddress,json,subprocess,urllib.request
R=Path(__file__).resolve().parents[1];ADB=os.environ.get('ADB','adb')
p=argparse.ArgumentParser();p.add_argument('--install',action='store_true');args=p.parse_args()
config=json.load(urllib.request.urlopen('http://127.0.0.1:8088/config.json',timeout=3));address=ipaddress.ip_address(config['lan_ip'])
query="Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'Wi-Fi' | Where-Object { $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1 -ExpandProperty IPAddress"
current=subprocess.check_output(['powershell','-NoProfile','-Command',query],text=True).strip()
if current:address=ipaddress.ip_address(current)
if not address.is_private or address.is_loopback:raise SystemExit('Start the viewer with its actual private Wi-Fi IP first.')
if args.install:subprocess.run([ADB,'install','--no-incremental','-r','-g',str(R/'android/build/SpineSense.apk')],check=True)
url=f'http://{address}:8088/'
subprocess.run([ADB,'shell','am','start','-n','com.spinelab.wifi/.MainActivity','--es','server_url',url],check=True)
print('Phone viewer:',url)
