"""Emergency software Stop only. Disconnect external power for a power cutoff."""
import asyncio,json,time
from websockets.asyncio.client import connect
async def main():
 async with connect('ws://127.0.0.1:8773',origin='http://127.0.0.1:8088',open_timeout=3) as ws:
  await ws.send(json.dumps({'action':'servo_stop'}));start=time.monotonic()
  while time.monotonic()-start<4:
   s=json.loads(await ws.recv());v=s.get('servo',{})
   if v.get('fresh') and not v.get('armed') and v.get('phase')==0 and v.get('commanded_pulse_us')==0:
    print(json.dumps({'stop_acknowledged':True,'servo':v,'physical_power_cut':False}));return
  raise SystemExit('No fresh Stop acknowledgement. Disconnect external servo power.')
if __name__=='__main__':asyncio.run(main())
