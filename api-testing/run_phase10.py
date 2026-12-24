#!/usr/bin/env python3
"""Phase 10. Reuse existing case functions against disposable local HTTP/PostgreSQL.
Never executes the historical runners' save/CLI paths. Mutates source copies only.
"""
import concurrent.futures, contextlib, datetime, difflib, getpass, hashlib, importlib.util, inspect, json, os, pathlib, re, secrets, select, shutil, socket, subprocess, sys, tempfile, time, types, urllib.request
P=pathlib.Path(__file__).resolve().parents[1]; ROOT=P.parent; SRC=ROOT/'Mobile_programming_api'; E=P/'evidence/phase10'; E.mkdir(exist_ok=True)
Q=pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip(); assert re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',Q)
CLEANUPS=[]; SOURCE_HASHES={str(f.relative_to(SRC)):hashlib.sha256(f.read_bytes()).hexdigest() for f in (SRC/'src').rglob('*.js')}
MAIN_CONTROLLER=(SRC/'src/controllers/loan.controller.js').read_text(); GUARD=MAIN_CONTROLLER[MAIN_CONTROLLER.index('    if (isHardDelete) {'):MAIN_CONTROLLER.index('    await db.query(',MAIN_CONTROLLER.index('    if (isHardDelete) {'))]

def save(name,data): (E/name).write_text(json.dumps(data,indent=2,default=str)+'\n')
def load_advanced():
 spec=importlib.util.spec_from_file_location('phase10_advanced',P/'api-testing/run_phase08.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
A=load_advanced()

def sql(database,statement):
 r=subprocess.run(['psql','-X','-q','-w','-h',Q+'/socket','-p','55432','-d',database,'-A','-t','-v','ON_ERROR_STOP=1','-c',statement],capture_output=True,text=True,timeout=20)
 if r.returncode:raise RuntimeError('QA SQL command failed')
 return r.stdout.strip()

@contextlib.contextmanager
def environment(label,source=SRC):
 name='fincredit_p10_'+secrets.token_hex(5);proc=None;log=None;created=False
 with tempfile.TemporaryDirectory(prefix='phase10-',dir=Q) as td:
  folder=pathlib.Path(td);logpath=folder/'backend.log'
  try:
   subprocess.run(['createdb','-h',Q+'/socket','-p','55432','-T','template0',name],check=True,capture_output=True,timeout=20);created=True
   r=subprocess.run(['psql','-X','-q','-w','-1','-h',Q+'/socket','-p','55432','-d',name,'-v','ON_ERROR_STOP=1','-f',str(SRC/'credit_health_db.sql')],capture_output=True,timeout=40)
   if r.returncode:raise RuntimeError('Disposable schema initialization failed')
   with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
   env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':os.environ.get('HOME','/tmp'),'NODE_ENV':'development','HOST':'127.0.0.1','PORT':str(port),'DB_HOST':Q+'/socket','DB_PORT':'55432','DB_USER':getpass.getuser(),'DB_PASSWORD':'','DB_NAME':name,'JWT_SECRET':secrets.token_urlsafe(48),'OTP_DELIVERY':'console','RATE_LIMIT_MAX':'100000','AUTH_RATE_LIMIT_MAX':'100000','PGAPPNAME':'phase10_'+label}
   fd=os.open(logpath,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);log=os.fdopen(fd,'w')
   proc=subprocess.Popen(['node',str(source/'server.js')],cwd=folder,env=env,stdout=log,stderr=subprocess.STDOUT)
   opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
   for _ in range(100):
    if proc.poll() is not None:raise RuntimeError('Disposable backend exited')
    try:
     with opener.open(f'http://127.0.0.1:{port}/health',timeout=1) as r:
      if json.load(r).get('database')=='connected':break
    except Exception:time.sleep(.1)
   else:raise RuntimeError('Disposable backend unhealthy')
   A.BASE=f'http://127.0.0.1:{port}/api/v1';A.DBNAME=name;A.LOGPATH=logpath;A.evidence=[];A.current='SETUP'
   yield {'name':name,'folder':folder,'app':'phase10_'+label,'port':port}
  finally:
   if proc:
    proc.terminate()
    try:proc.wait(timeout=12)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
   if log:log.close()
   dropped=False
   if created:
    drop=subprocess.run(['dropdb','--if-exists','-h',Q+'/socket','-p','55432',name],capture_output=True,timeout=20);dropped=drop.returncode==0
   state={'label':label,'server_stopped':proc is None or proc.poll() is not None,'database_created':created,'database_dropped':dropped if created else True}
   CLEANUPS.append(state);save('cleanup.json',CLEANUPS)
   if not state['server_stopped'] or not state['database_dropped']:raise RuntimeError('Disposable environment cleanup failed')

def functional_module(ctx):
 path=P/'api-testing/run_api_tests.py';source=path.read_text();marker='# Run priorities in risk order; the optional selection supports targeted retests.';assert source.count(marker)==1
 f=types.ModuleType('phase10_functional');f.__file__=str(path);exec(compile(source.split(marker)[0],str(path),'exec'),f.__dict__)
 f.BASE=A.BASE;f.db=A.db;f.priv=ctx['folder'];f.fixtures={key:A.fresh('P10'+key) for key in ('A','B')};return f

def run_functional(ctx,selected):
 f=functional_module(ctx)
 for case in selected:f.case(case,getattr(f,'t'+case[-2:]))
 out={'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'case_results':f.cases,'assertions':f.checks,'requests':f.requests,'http_requests':f.http_count,'assertions_failed':sum(not x['pass'] for x in f.checks),'setup_evidence':A.evidence.copy()}
 return out

def run_advanced(sid,fn):
 A.current=sid;start=len(A.evidence)
 try:actual=fn();status='PASS'
 except A.Finding as exc:status='FAIL';actual=str(exc)
 except A.Blocked as exc:status='BLOCKED';actual=str(exc)
 except Exception as exc:status='ERROR';actual=type(exc).__name__
 return {'id':sid,'status':status,'actual':actual,'evidence':A.evidence[start:]}

def qa_snapshot(lid):
 state={}
 for key,query in {
  'loans':f'SELECT * FROM loans WHERE loan_id={int(lid)}',
  'schedules':f'SELECT * FROM payment_schedules WHERE loan_id={int(lid)} ORDER BY schedule_id',
  'payments':f'SELECT p.* FROM payments p JOIN payment_schedules s USING(schedule_id) WHERE s.loan_id={int(lid)} ORDER BY payment_id',
  'links':f'SELECT * FROM loan_collaterals WHERE loan_id={int(lid)} ORDER BY asset_id'
 }.items():state[key]=A.db(query)
 A.record('database','independent full financial snapshot',loan_id=int(lid),state=state);return state

def paid_delete(partial=True):
 u=A.fresh('P10RETESTPART' if partial else 'P10RETESTFULL');lid,sid=A.loan(u,term=12 if partial else 1);A.pay(u,sid);before=qa_snapshot(lid)
 A.check(len(before['payments'])==1,'retest has exactly one recorded payment',len(before['payments']),1)
 A.check(before['loans'][0]['status']==('ACTIVE' if partial else 'CLOSED'),'retest payment lifecycle',before['loans'][0]['status'],'ACTIVE' if partial else 'CLOSED')
 A.expect(A.req('DELETE',f'/loans/{lid}',{'soft_delete':False},u['token']),409,'paid hard deletion rejected')
 after=qa_snapshot(lid);A.check(after==before,'all loan schedule payment link fields preserved',after,before)
 if partial:
  nexts=[s for s in after['schedules'] if s['status']!='PAID'];A.check(len(nexts)==1,'one next unpaid installment',len(nexts),1);A.pay(u,int(nexts[0]['schedule_id']));final=qa_snapshot(lid)
  A.check(len(final['payments'])==2 and A.val(final['loans'][0]['outstanding_amount'])==50000000,'repayment after rejected deletion works',{'payments':len(final['payments']),'outstanding':final['loans'][0]['outstanding_amount']},{'payments':2,'outstanding':50000000})
 return 'HTTP 409; exact before/after financial snapshots unchanged'+('; subsequent repayment successful.' if partial else '; fully repaid CLOSED loan history preserved.')

def unpaid_delete():
 u=A.fresh('P10UNPAID');lid,sid=A.loan(u);before=qa_snapshot(lid);A.check(not before['payments'],'unpaid fixture has no payment',len(before['payments']),0)
 A.expect(A.req('DELETE',f'/loans/{lid}',{'soft_delete':False},u['token']),200,'unpaid hard deletion allowed');after=qa_snapshot(lid);A.check(all(not values for values in after.values()),'unpaid loan schedules and links removed',after,{'loans':[],'schedules':[],'payments':[],'links':[]});return 'Unpaid loan hard deletion 200; no loan/schedule/payment/link remains.'

def foreign_delete():
 owner=A.fresh('P10OWNER');foreign=A.fresh('P10FOREIGN');lid,sid=A.loan(owner);A.pay(owner,sid);before=qa_snapshot(lid)
 A.expect(A.req('DELETE',f'/loans/{lid}',{'soft_delete':False},foreign['token']),404,'foreign paid delete rejected')
 A.check(qa_snapshot(lid)==before,'foreign deletion leaves full financial snapshot unchanged');return 'Foreign paid-loan deletion 404; no financial change.'

def overlap(ctx,first):
 u=A.fresh('P10RACE'+first);lid,sid=A.loan(u)
 cmd=['psql','-X','-q','-w','-h',Q+'/socket','-p','55432','-d',ctx['name'],'-A','-t','-v','ON_ERROR_STOP=1']
 holder=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1)
 executor=concurrent.futures.ThreadPoolExecutor(max_workers=2);futures={}
 def waiters():return A.db("SELECT pid,wait_event_type,wait_event,query FROM pg_stat_activity WHERE datname=current_database() AND application_name='"+ctx['app']+"' AND state='active' AND wait_event_type='Lock' AND query LIKE 'SELECT%FROM loans%FOR UPDATE%'")
 def wait_count(n):
  for _ in range(100):
   w=waiters()
   if len(w)>=n:return w
   time.sleep(.025)
  raise A.Blocked('Could not prove server-side loan lock overlap')
 try:
  holder.stdin.write(f'BEGIN; DO $$ BEGIN PERFORM loan_id FROM loans WHERE loan_id={lid} FOR UPDATE; END $$;\n\\echo LOCKED\n');holder.stdin.flush()
  deadline=time.monotonic()+5
  while time.monotonic()<deadline:
   ready,_,_=select.select([holder.stdout],[],[],.5)
   if ready and holder.stdout.readline().strip()=='LOCKED':break
  else:raise A.Blocked('Could not acquire test coordinator lock')
  def request(which):
   if which=='pay':return A.req('POST',f'/payment-schedules/{sid}/pay',{},u['token'])
   return A.req('DELETE',f'/loans/{lid}',{'soft_delete':False},u['token'])
  second='delete' if first=='pay' else 'pay';futures[first]=executor.submit(request,first);one=wait_count(1);futures[second]=executor.submit(request,second);two=wait_count(2)
  A.record('concurrency','both backend transactions blocked on loan lock before coordinator release',first_enqueued=first,first_waiters=one,both_waiters=two,server_overlap_proven=True)
  holder.communicate('COMMIT;\n',timeout=5)
  responses={k:f.result(timeout=15)[0] for k,f in futures.items()};A.record('concurrency','actual HTTP outcomes',statuses=responses)
  state=qa_snapshot(lid)
  if responses['pay']==200:
   A.check(responses['delete']==409,'successful payment prevents hard deletion',responses,{'pay':200,'delete':409})
   A.check(len(state['loans'])==1 and len(state['payments'])==1 and A.val(state['loans'][0]['outstanding_amount'])==55000000,'committed payment history survives concurrent deletion',state,{'loan_count':1,'payment_count':1,'outstanding':55000000})
  else:
   A.check(responses=={'delete':200,'pay':404},'delete-first rejects payment rather than erasing a successful one',responses,{'delete':200,'pay':404})
   A.check(all(not values for values in state.values()),'delete-first leaves no financial records and no successful payment',state,{'loans':[],'schedules':[],'payments':[],'links':[]})
  return 'Proven server lock overlap; '+json.dumps(responses,sort_keys=True)+'; final PostgreSQL state reconciled.'
 finally:
  if holder.poll() is None:
   try:holder.communicate('ROLLBACK;\n',timeout=5)
   except Exception:holder.kill();holder.wait()
  executor.shutdown(wait=True,cancel_futures=True)

def regression():
 with environment('regression') as ctx:
  selected=['TC-'+str(n).zfill(2) for n in [2,3,4,5,6,16,17,18,19,20,21,22,12,13,14,15,23,24,25,26,1,7,8,9,10,11]]
  functional=run_functional(ctx,selected);save('functional_regression.json',functional)
  A.evidence=[];retests=[]
  for rid,fn in [('BUG001-PARTIAL',paid_delete),('BUG001-FULL',lambda:paid_delete(False)),('BUG001-UNPAID',unpaid_delete),('BUG001-FOREIGN',foreign_delete),('BUG001-RACE-PAY-FIRST',lambda:overlap(ctx,'pay')),('BUG001-RACE-DELETE-FIRST',lambda:overlap(ctx,'delete'))]:
   result=run_advanced(rid,fn);retests.append(result);print(rid,result['status'],flush=True);save('bug001_qa_retest.json',retests)
  advanced=[]
  for sid,fn in [('P08-01',A.s01),('P08-02',lambda:paid_delete()+' '+unpaid_delete()),('P08-04',A.s04),('P08-05',A.s05),('P08-06',A.s06),('P08-13',A.s13)]:
   result=run_advanced(sid,fn);advanced.append(result);print(sid,result['status'],flush=True);save('advanced_regression.json',advanced)
  advanced.append({'id':'P08-03','status':'BLOCKED','actual':'Not rerun: approved soft-close policy is still unavailable. Historical characterization preserved.','evidence':[]});save('advanced_regression.json',advanced)
 return functional,retests,advanced

MUTATIONS=[
 ('MUT-01','src/controllers/schedule.controller.js','outstanding_amount=GREATEST(0,outstanding_amount-$1)','outstanding_amount=GREATEST(0,outstanding_amount-$1*2)',['TC-18']),
 ('MUT-02','src/services/loan.service.js',"export async function ownedLoan(userId, loanId, db)",None,['TC-02','TC-04']),
 ('MUT-03','src/services/credit.service.js','SELECT sum(a.asset_value) FROM assets a WHERE a.user_id=$1 AND EXISTS','SELECT sum(DISTINCT a.asset_value) FROM assets a WHERE a.user_id=$1 AND EXISTS',['TC-15']),
 ('MUT-04','src/services/credit.service.js','dti > 0.35','dti >= 0.35',['TC-26']),
 ('MUT-05','src/controllers/loan.controller.js',GUARD,'',['P08-02'])
]

def mutate(source,mid,relative,old,new):
 path=source/relative;s=path.read_text()
 if mid=='MUT-02':
  # Only remove the ownedLoan detail lookup's owner filter; leave SQL syntactically valid.
  match=re.search(r'export async function ownedLoan\([^\n]+\)\s*\{.*?\n\}',s,re.S)
  if not match:raise RuntimeError('Ownership mutation anchor not found')
  before=match.group();after=before.replace('WHERE loan_id=$1 AND user_id=$2','WHERE loan_id=$1').replace('[id(loanId), userId]','[id(loanId)]')
  if before==after:raise RuntimeError('Ownership mutation did not change lookup')
  s=s[:match.start()]+after+s[match.end():]
 else:
  if s.count(old)!=1:raise RuntimeError('Mutation must match exactly one source site: '+mid)
  s=s.replace(old,new,1)
 path.write_text(s)
 return ''.join(difflib.unified_diff((SRC/relative).read_text().splitlines(True),s.splitlines(True),fromfile='clean/'+relative,tofile=mid+'/'+relative))

def mutation_group(ctx,selected):
 if selected==['P08-02']:
  # Existing P08-02 history-preservation case, reusing its original assertions.
  source=inspect.getsource(A.s02)
  diagnostic=" if r[0]==200 and before['payments'] and not after['payments']:raise Policy('Paid hard delete removed payment history; API/UI policy conflict requires product clarification and independent reproduction.')"
  assertion=" check(not (r[0]==200 and before['payments'] and not after['payments']),'paid hard delete preserves existing payment records',{'http':r[0],'payment_count':len(after['payments'])},{'http':409,'payment_count':1})"
  assert source.count(diagnostic)==1
  namespace={};exec(compile(source.replace(diagnostic,assertion),'<P08-02 clarified preservation assertion>','exec'),A.__dict__,namespace)
  result=run_advanced('P08-02',namespace['s02']);result['evidence']=A.evidence.copy();return {'case_results':{'P08-02':{'status':result['status'],'actual':result['actual']}},'assertions':[e for e in result['evidence'] if e.get('kind')=='assertion'],'evidence':result['evidence']}
 return run_functional(ctx,selected)

def mutation_evaluation():
 results=[]
 with tempfile.TemporaryDirectory(prefix='p10-source-',dir=Q) as temp:
  copy=pathlib.Path(temp)
  shutil.copytree(SRC/'src',copy/'src');shutil.copy2(SRC/'server.js',copy/'server.js');shutil.copy2(SRC/'package.json',copy/'package.json');(copy/'node_modules').symlink_to(SRC/'node_modules',target_is_directory=True)
  for mid,relative,old,new,selected in MUTATIONS:
   row={'id':mid,'selected_cases':selected,'status':'NOT RUN'};clean=(copy/relative).read_bytes()
   try:
    with environment(mid.lower()+'_baseline',copy) as ctx:baseline=mutation_group(ctx,selected)
    row['baseline']=baseline;baseline_ok=all(r['status']=='PASS' for r in baseline['case_results'].values())
    if not baseline_ok:row.update(status='INVALID',reason='Clean selected test group failed before mutation');continue
    diff=mutate(copy,mid,relative,old,new);(E/(mid.lower()+'.diff')).write_text(diff)
    with environment(mid.lower()+'_mutant',copy) as ctx:mutant=mutation_group(ctx,selected)
    row['mutant']=mutant;failed=[a for a in mutant['assertions'] if a.get('pass',a.get('passed')) is False]
    statuses=[r['status'] for r in mutant['case_results'].values()]
    if 'ERROR' in statuses or 'BLOCKED' in statuses:row.update(status='INVALID',reason='Setup or environment failed; not a business kill')
    elif failed and 'FAIL' in statuses:row.update(status='KILLED',detecting_assertion=failed[0])
    elif all(s=='PASS' for s in statuses):row.update(status='SURVIVED',reason='Selected existing assertions did not detect this mutation')
    else:row.update(status='INVALID',reason='No specific failed business assertion captured')
   except Exception as exc:row.update(status='INVALID',reason=type(exc).__name__+': '+str(exc))
   finally:
    (copy/relative).write_bytes(clean)
    row['copy_restored']=all(hashlib.sha256((copy/k).read_bytes()).hexdigest()==v for k,v in SOURCE_HASHES.items())
    if row.get('baseline'):
     try:
      with environment(mid.lower()+'_restored',copy) as ctx:restored=mutation_group(ctx,selected)
      row['restored_baseline']=restored;row['restored_baseline_pass']=all(r['status']=='PASS' for r in restored['case_results'].values())
     except Exception as exc:row['restored_baseline_pass']=False;row['restoration_error']=type(exc).__name__
    results.append(row);save('mutation_execution.json',results);print(mid,row['status'],flush=True)
  assert all(hashlib.sha256((copy/k).read_bytes()).hexdigest()==v for k,v in SOURCE_HASHES.items()),'source copy not clean at end'
 return results

def main():
 save('source_hashes.json',SOURCE_HASHES)
 functional,retests,advanced=regression();mutants=mutation_evaluation()
 unchanged=all(hashlib.sha256((SRC/k).read_bytes()).hexdigest()==v for k,v in SOURCE_HASHES.items());save('main_source_integrity.json',{'all_application_source_unchanged_during_experiments':unchanged,'source_files':len(SOURCE_HASHES)})
 failures=not unchanged or any(r['status']!='PASS' for r in functional['case_results'].values()) or any(r['status']!='PASS' for r in retests) or any(r['status']!='PASS' for r in advanced if r['id']!='P08-03') or any(r['status']!='KILLED' or not r.get('restored_baseline_pass') or not r.get('copy_restored') for r in mutants)
 print('PHASE10 execution complete; unexpected failures:',bool(failures),flush=True)
 return int(failures)
if __name__=='__main__':
 try:sys.exit(main())
 except Exception as exc:save('runner_error.json',{'type':type(exc).__name__,'message':str(exc)});raise
