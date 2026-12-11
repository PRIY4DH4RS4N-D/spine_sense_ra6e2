"""SpineSense V1 local viewer. Live inference comes only from embedded C.
USB mode: RA6E2 -> laptop -> hotspot -> phone. DA16600 mode has NO USB fallback.
Replay uses the synthetic dataset only and is visibly labelled.
"""
import argparse,asyncio,json,sys,threading,time,webbrowser,shutil,socket
from urllib.parse import urlparse
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
ROOT=Path(__file__).resolve().parent;R=ROOT.parent;sys.path.insert(0,str(R))
from board import BoardReader
from telemetry import Tracker,parse
from v1_state import InferenceState,MODEL_HASH
from servo_state import ServoState,validate_bench_monitoring
from ml.profiles import ProfileStore,CLASS_NAMES
from relay_state import RelayState
from ml_state import MLState
from sensor_roles import RoleProof

async def main(args):
 state_dir=Path(args.state_dir) if args.state_dir else R;state_dir.mkdir(parents=True,exist_ok=True)
 tracker=Tracker(args.replay,calibration_path=R/'verification/replay_calibration.json' if args.replay else state_dir/'calibration.json',sample_timeout_ms=350 if args.source=='da16600' else 250)
 profile_path=state_dir/'profiles.json'
 if not profile_path.exists():shutil.copyfile(R/'profiles.json',profile_path)
 if args.replay:
  profile_path=R/'verification/replay_profiles.json';shutil.copyfile(R/'profiles.json',profile_path)
 profiles=ProfileStore(profile_path);ml=InferenceState();servo=ServoState();relay=RelayState();diagnostics=MLState();servo_owner=None;servo_keep=0;servo_pending=0;servo_bench_until=0;peers=set();loop=asyncio.get_running_loop();reader=None;network_writer=None;configured_at=0;shutdown_event=asyncio.Event()
 def status(msg):print('[Board]',msg,flush=True);loop.call_soon_threadsafe(setattr,tracker,'message',msg)
 auto_calibrate=not bool(tracker.profile)
 role_proof=RoleProof()
 def ingest(frame):
  nonlocal auto_calibrate
  tracker.ingest(frame)
  if auto_calibrate and tracker.state()['all_ready'] and not args.replay:
   auto_calibrate=False;tracker.neutral=None;tracker.restore_pose=False;tracker.start_calibration();send('V1CAL')
 def aux(line):
  nonlocal auto_calibrate
  ml.ingest(line)
  servo.ingest(line)
  relay.ingest(line)
  diagnostics.ingest(line)
  role_proof.ingest(line)
  if line.startswith('#V1_SELFTEST'):auto_calibrate=True
 def send(command):
  if args.replay:return
  if reader:reader.send_command(command)
  elif network_writer and not network_writer.is_closing():network_writer.write((command+'\n').encode())
 def on_aux(line):loop.call_soon_threadsafe(aux,line)
 def on_frame(frame):loop.call_soon_threadsafe(ingest,frame)
 class Handler(SimpleHTTPRequestHandler):
  def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT),**kw)
  def do_GET(self):
   if self.path.split('?')[0]=='/config.json':
    data=json.dumps(dict(project='SpineSense',version=3,lan_ip=args.lan_ip,websocket_port=args.ws_port,source='synthetic-replay' if args.replay else args.source)).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(data)
   elif self.path.split('?')[0].endswith(('.py','.pyc')):self.send_error(404)
   else:super().do_GET()
  def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
  def do_POST(self):
   if self.path!='/control/stop' or self.client_address[0]!='127.0.0.1' or self.headers.get('X-Spine-Local-Control')!='shutdown':self.send_error(403);return
   self.send_response(200);self.end_headers();self.wfile.write(b'Shutting down viewer and releasing J-Link');loop.call_soon_threadsafe(shutdown_event.set)
  def log_message(self,*args):pass
 http=ThreadingHTTPServer(('0.0.0.0',args.port),Handler);threading.Thread(target=http.serve_forever,daemon=True).start()
 calibration_job=None
 published={}
 async def calibrate_when_still():
  tracker.calibration_status={'state':'waiting','progress':0,'message':'Waiting for steady sensors. Your current still pose will become the straight display reference.'}
  start=time.monotonic();steady=None
  while time.monotonic()-start<20:
   now=time.monotonic();steady=(steady or now) if tracker.calibration_ready() else None
   if steady and now-steady>=.5:
    tracker.start_calibration();send('V1CAL');return
   await asyncio.sleep(.05)
  tracker.calibration_status={'state':'failed','progress':0,'message':'Sensors did not settle within 20 seconds. Keep all three fixed and try again. Previous offsets were not replaced.'}
 async def client(ws):
  nonlocal calibration_job
  nonlocal servo_owner,servo_keep,servo_pending,servo_bench_until
  origin=urlparse(ws.request.headers.get('Origin',''))
  addresses={args.lan_ip,'localhost','127.0.0.1'}|{x[4][0] for x in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET)}
  if origin.scheme!='http' or origin.hostname not in addresses or origin.port!=args.port:await ws.close(1008,'Use this laptop viewer origin');return
  peers.add(ws)
  try:
   async for message in ws:
    try:
     request=json.loads(message);action=request.get('action')
     if action=='calibrate':
      if calibration_job and not calibration_job.done():calibration_job.cancel()
      send('V1SERVO,STOP');servo_owner=None;tracker.recenter()
      reference_command=tracker.reference_command()
      if reference_command:send(reference_command)
      instant=dict(published);instant.update(tracker.state());instant['reference_zero_snapshot']=True
      await ws.send(json.dumps(instant,allow_nan=False))
     elif action=='gyro_calibrate':
      if not tracker.state()['all_ready']:raise ValueError('All three sensors need fresh readings before calibration.')
      if calibration_job and not calibration_job.done() or tracker.calibration_status['state']=='collecting':raise ValueError('Calibration is already running; keep all sensors still.')
      send('V1SERVO,STOP');servo_owner=None;calibration_job=asyncio.create_task(calibrate_when_still())
     elif action=='reset_motion':tracker.reset_motion()
     elif action=='select_profile':
      previous=profiles.command()
      command=profiles.select(request.get('profile_id'))
      if command==previous:continue
      send('V1SERVO,STOP');servo_owner=None
      ml.ack=None;send(command)
     elif action=='profile':
      send('V1SERVO,STOP');servo_owner=None
      command=profiles.update(request.get('profile_id'),request.get('values'));ml.ack=None;send(command)
     elif action in ('servo_stop','servo_test','servo_visible_test','servo_arm','servo_arm_bench','servo_keepalive'):
      if action=='servo_stop':send('V1SERVO,STOP');servo_owner=None
      elif args.replay:raise ValueError('Servo actuation is unavailable in synthetic replay')
      elif action=='servo_keepalive':
       if servo_owner is ws and time.monotonic()-servo_keep>.35:send('V1SERVO,KEEP');servo_keep=time.monotonic()
      else:
       if request.get('positional_confirmed') is not True:raise ValueError('Confirm a positional SG90; continuous-rotation versions are unsupported')
       if not servo.public()['fresh']:raise ValueError('No fresh servo-controller telemetry from the board')
       if action in ('servo_test','servo_visible_test'):
        if request.get('bench_confirmed') is not True:raise ValueError('Confirm the unloaded, off-body bench setup')
        if servo.public().get('armed') or servo.public().get('phase'):raise ValueError('Stop physical alerts before a bench test')
        if servo_owner is not None and servo_owner is not ws:raise ValueError('Servo is controlled by another viewer')
        servo_owner=ws;servo_keep=time.monotonic();servo_pending=time.monotonic()+1.5;servo_bench_until=0;send('V1SERVO,CHECK' if action=='servo_visible_test' else 'V1SERVO,TEST')
       else:
        v=ml.public(profiles.command(),tracker.state()['all_ready'])
        if not servo.public().get('profile_verified'):raise ValueError('The board must report the updated Wide motion profile before arming')
        if action=='servo_arm_bench':
         if request.get('bench_confirmed') is not True:raise ValueError('Confirm the unloaded, off-body setup before the automatic trigger check')
         validate_bench_monitoring(profiles.public())
        elif request.get('mechanism_confirmed') is not True:raise ValueError('Confirm that the padded mechanism and travel limits were checked')
        if not role_proof.public()['firmware_verified']:raise ValueError('Flash the role-swapped firmware before enabling physical alerts.')
        if not tracker.profile:raise ValueError('Measure gyro offsets once in Settings before enabling physical alerts.')
        if not(v['fresh'] and v.get('calibration')==2 and v.get('configured') and v.get('config_applied')):raise ValueError('Calibrate and apply an enabled monitoring plan before arming')
        if servo_owner is not None and servo_owner is not ws:raise ValueError('Physical alerts are controlled by another viewer')
        servo_owner=ws;servo_keep=time.monotonic();servo_pending=time.monotonic()+1.5;servo_bench_until=time.monotonic()+90 if action=='servo_arm_bench' else 0;send('V1SERVO,ARM' if request.get('relay_enabled') is True else 'V1SERVO,ARM_ONLY')
     else:raise ValueError('Unknown action')
    except (ValueError,TypeError,AttributeError,KeyError) as exc:await ws.send(json.dumps(dict(error=str(exc))))
  except ConnectionClosed:pass
  finally:
   peers.discard(ws)
   if servo_owner is ws:send('V1SERVO,STOP');servo_owner=None
 async def network(conn,writer):
  nonlocal network_writer
  if network_writer is not None:writer.close();return
  network_writer=writer;tracker.message='DA16600 TCP peer connected; waiting for valid packets';ml.ack=None
  try:
   while data:=await asyncio.wait_for(conn.readline(),5):
    if len(data)>1024:break
    line=data.decode('ascii',errors='strict').strip();frame=parse(line)
    if frame:tracker.ingest(frame)
    else:aux(line)
  except (ValueError,UnicodeError,asyncio.TimeoutError,ConnectionError):pass
  finally:network_writer=None;writer.close();await writer.wait_closed()
 task=None;tcp=None
 try:
  async with serve(client,'0.0.0.0',args.ws_port,max_size=4096):
   if args.replay:
    from replay import replay
    task=asyncio.create_task(replay(tracker,ml,profiles,diagnostics))
   elif args.source=='usb-rtt':reader=BoardReader(on_frame,status,auxiliary=on_aux);reader.start()
   else:tcp=await asyncio.start_server(network,'0.0.0.0',args.ingest_port,limit=1024)
   print(f'SpineSense V1 | http://{args.lan_ip}:{args.port} | '+('SYNTHETIC REPLAY' if args.replay else args.source),flush=True)
   if args.open:webbrowser.open(f'http://{args.lan_ip}:{args.port}')
   while not shutdown_event.is_set():
    if servo_owner is not None and servo_bench_until and time.monotonic()>=servo_bench_until:
     send('V1SERVO,STOP');servo_owner=None;servo_bench_until=0
    if servo_owner is not None and time.monotonic()>servo_pending:
     sv=servo.public()
     if not sv['fresh'] or not sv.get('armed') and not sv.get('phase'):servo_owner=None
    state=tracker.state();command=profiles.command();mapping=role_proof.public(args.replay);inference=ml.public(command,state['all_ready'] and (args.replay or mapping['firmware_verified']))
    if not args.replay and inference['fresh'] and ml.value and not inference['config_applied'] and time.monotonic()-configured_at>3:
     try:send(command)
     except ValueError as exc:status(str(exc))
     configured_at=time.monotonic()
    if args.replay:inference.update(inference_source='Host reference · synthetic replay',config_applied=True)
    inference['alert']=bool(inference.get('alert') and inference.get('config_applied') and inference['fresh'])
    servo_view=servo.public();servo_view['off_body_check_remaining_s']=max(0,round(servo_bench_until-time.monotonic(),1)) if servo_owner is not None and servo_bench_until else 0
    state.update(ml=diagnostics.public(state['all_ready']),relay=relay.public(),servo=servo_view,v1=inference,profiles=profiles.public(),class_names=CLASS_NAMES,model_hash=MODEL_HASH,synthetic=args.replay,transport='synthetic-replay' if args.replay else 'da16600-tcp' if args.source=='da16600' else 'wifi-laptop-bridge',board_input='Synthetic dataset' if args.replay else 'DA16600 TCP' if args.source=='da16600' else 'USB RTT',direct_wireless_verified=False)
    state['role_mapping']=mapping
    if not args.replay and not mapping['firmware_verified']:state['ml']['fresh']=False
    published=state
    payload=json.dumps(state,allow_nan=False)
    for peer in list(peers):
     try:await asyncio.wait_for(peer.send(payload),.5)
     except Exception:peers.discard(peer)
    await asyncio.sleep(.05)
 finally:
  if not args.replay:send('V1SERVO,STOP');await asyncio.sleep(.06)
  if task:task.cancel()
  if reader:reader.stop();await asyncio.to_thread(reader.join,3)
  if tcp:tcp.close();await tcp.wait_closed()
  http.shutdown();http.server_close()

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--lan-ip',default='127.0.0.1');p.add_argument('--replay',action='store_true');p.add_argument('--open',action='store_true');p.add_argument('--source',choices=['usb-rtt','da16600'],default='usb-rtt');p.add_argument('--port',type=int,default=8088);p.add_argument('--ws-port',type=int,default=8773);p.add_argument('--ingest-port',type=int,default=5060);p.add_argument('--state-dir')
 try:asyncio.run(main(p.parse_args()))
 except KeyboardInterrupt:pass
