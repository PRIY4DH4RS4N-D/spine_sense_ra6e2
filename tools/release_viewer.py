"""Ask this local viewer to release J-Link cleanly, without touching firmware."""
import urllib.request,time
try:
 r=urllib.request.Request('http://127.0.0.1:8088/control/stop',data=b'',headers={'X-Spine-Local-Control':'shutdown'},method='POST');urllib.request.urlopen(r,timeout=3).close()
except OSError as e:raise SystemExit(str(e))
for _ in range(50):
 try:urllib.request.urlopen('http://127.0.0.1:8088/config.json',timeout=.2).close()
 except OSError:print('Viewer stopped; probe handle released.');break
 time.sleep(.1)
else:raise SystemExit('Viewer did not finish shutting down.')
