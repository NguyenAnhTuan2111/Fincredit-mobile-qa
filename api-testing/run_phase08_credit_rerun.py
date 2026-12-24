#!/usr/bin/env python3
"""Run targeted local QA rechecks via a temporary loopback backend; no external services."""
import getpass,json,os,pathlib,re,secrets,socket,subprocess,sys,tempfile,time,urllib.request
P=pathlib.Path(__file__).resolve().parents[1];q=pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip()
if not re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',q):raise SystemExit('Unexpected QA directory')
s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
logpath=pathlib.Path(q,'phase08-rerun-backend.private.log');fd=os.open(logpath,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);log=os.fdopen(fd,'w')
env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':os.environ.get('HOME','/tmp'),'NODE_ENV':'development','DB_HOST':q+'/socket','DB_PORT':'55432','DB_USER':getpass.getuser(),'DB_PASSWORD':'','DB_NAME':'fincredit_qa','JWT_SECRET':secrets.token_urlsafe(48),'OTP_DELIVERY':'console','HOST':'127.0.0.1','PORT':str(port),'RATE_LIMIT_MAX':'1000','AUTH_RATE_LIMIT_MAX':'100'}
proc=None
try:
 with tempfile.TemporaryDirectory(prefix='p08-rerun-',dir=q) as temp:
  proc=subprocess.Popen(['node',str((P.parent/'Mobile_programming_api/server.js').resolve())],cwd=temp,env=env,stdout=log,stderr=subprocess.STDOUT)
  opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
  for _ in range(100):
   if proc.poll() is not None:raise RuntimeError('Local QA backend exited')
   try:
    with opener.open(f'http://127.0.0.1:{port}/health',timeout=1) as r:
     if json.loads(r.read()).get('database')=='connected':break
   except Exception:time.sleep(.1)
  else:raise RuntimeError('Local QA backend did not become ready')
  runner_env={'PATH':env['PATH'],'HOME':env['HOME'],'P08_LOCAL_PORT':str(port)}
  selected=sys.argv[1:] or ['P08-08','P08-11','P08-12','P08-13','P08-16','P08-18','P08-21','P08-22']
  result=subprocess.run([sys.executable,str(P/'api-testing/run_phase08.py'),'--only',*selected],cwd=str(P.parent),env=runner_env,timeout=240)
  if result.returncode:raise RuntimeError('Targeted runner failed')
finally:
 if proc:
  proc.terminate()
  try:proc.wait(timeout=12)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
 log.close()
 logpath.unlink(missing_ok=True)
 print('Temporary loopback backend stopped:',proc is None or proc.poll() is not None,flush=True)
