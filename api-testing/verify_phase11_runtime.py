#!/usr/bin/env python3
"""Restart only the identified existing local QA backend and check the loaded fix.
Requires the original private QA setup. Does not run a suite or print secrets.
"""
import hashlib,importlib.util,json,os,pathlib,re,signal,subprocess,time,urllib.request
P=pathlib.Path(__file__).resolve().parents[1];ROOT=P.parent;Q=pathlib.Path(pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip());assert re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',str(Q))
assert Q.stat().st_uid==os.getuid()
pidfile=Q/'backend.pid';oldpid=int(pidfile.read_text());procpath=pathlib.Path('/proc')/str(oldpid);app=ROOT/'Mobile_programming_api';assert pathlib.Path(os.readlink(procpath/'cwd'))==app
assert (procpath/'cmdline').read_bytes().split(b'\0')[:2]==[b'node',b'server.js']
initial=dict(part.split(b'=',1) for part in (procpath/'environ').read_bytes().split(b'\0') if b'=' in part);initial={k.decode():v.decode() for k,v in initial.items()}
config={}
for line in (app/'.env').read_text().splitlines():
 line=line.strip()
 if line and not line.startswith('#') and '=' in line:
  key,value=line.split('=',1);config[key.strip()]=value.strip().strip('\x22\x27')
combined={**config,**initial}
assert combined.get('HOST')=='127.0.0.1' and combined.get('PORT')=='3000' and combined.get('DB_NAME')=='fincredit_qa' and combined.get('DB_HOST')==str(Q/'socket') and combined.get('NODE_ENV')=='development' and combined.get('OTP_DELIVERY')=='console'
assert not any(v for k,v in combined.items() if any(x in k for x in ['R2_','SMTP_','FIREBASE_','PROVIDER_']))
listeners=subprocess.run(['ss','-ltnp','sport = :3000'],capture_output=True,text=True,check=True).stdout;assert f'pid={oldpid},' in listeners and '127.0.0.1:3000' in listeners
source=app/'src/controllers/loan.controller.js';assert 'if (payment) fail(409' in source.read_text();digest=hashlib.sha256(source.read_bytes()).hexdigest()
# Preserve the existing initial process environment and dotenv configuration.
os.kill(oldpid,signal.SIGTERM)
for _ in range(100):
 listeners=subprocess.run(['ss','-ltnp','sport = :3000'],capture_output=True,text=True,check=True).stdout
 if f'pid={oldpid},' not in listeners:break
 time.sleep(.1)
else:raise RuntimeError('Identified QA backend did not release its listener; nothing else restarted')
fd=os.open(Q/'backend.log',os.O_WRONLY|os.O_APPEND|os.O_CREAT,0o600)
with os.fdopen(fd,'a') as log:
 child=subprocess.Popen(['node','server.js'],cwd=app,env=initial,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
pidfile.write_text(str(child.pid)+'\n');os.chmod(pidfile,0o600)
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
for _ in range(100):
 if child.poll() is not None:raise RuntimeError('Restarted QA backend exited; inspect private local log')
 try:
  with opener.open('http://127.0.0.1:3000/health',timeout=1) as r:health=json.load(r)
  if health=={'success':True,'database':'connected'}:break
 except Exception:pass
 time.sleep(.1)
else:raise RuntimeError('Restarted QA backend did not become healthy')
listeners=subprocess.run(['ss','-ltnp','sport = :3000'],capture_output=True,text=True,check=True).stdout;assert f'pid={child.pid},' in listeners
spec=importlib.util.spec_from_file_location('phase11_existing_helpers',P/'api-testing/run_phase08.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a);a.current='PHASE11-RUNTIME-CONFIRMATION'
u=a.fresh('P11RUNTIME');lid,sid=a.loan(u);a.pay(u,sid);before=a.snapshot('before runtime hard-delete rejection',lid)
a.check(len(before['payments'])==1 and a.val(before['loan'][0]['outstanding_amount'])==55000000,'runtime fixture paid exactly once')
a.expect(a.req('DELETE',f'/loans/{lid}',{'soft_delete':False},u['token']),409,'corrected port-3000 runtime rejects paid hard delete');after=a.snapshot('after runtime hard-delete rejection',lid);a.check(after==before,'runtime rejection preserves loan schedules payments and links',after,before)
a.expect(a.req('POST','/auth/logout',{},u['token']),200,'close targeted runtime QA session')
tables=a.db("SELECT count(*) AS table_count FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'")[0]['table_count'];assert tables==21
out={'kind':'targeted runtime confirmation, not additional unique test cases or suite rerun','identified_backend_only_restarted':True,'old_and_new_pids_differ':oldpid!=child.pid,'listener_owner_verified':True,'loopback_and_existing_qa_config_verified':True,'external_provider_config_absent':True,'database_health':health,'public_table_count':tables,'controller_sha256':digest,'runtime_history_guard_status':409,'financial_state_preserved':after==before,'targeted_session_logged_out':True,'evidence':a.evidence}
(P/'evidence/phase11/runtime_verification.json').write_text(json.dumps(out,indent=2)+'\n');print('Identified QA backend restarted; health connected; tables 21; targeted paid hard-delete 409; history preserved.')
