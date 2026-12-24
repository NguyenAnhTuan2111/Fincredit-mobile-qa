#!/usr/bin/env python3
"""Local-only Phase 05 API fixture creation, direct credit checks and race trials.
Creates new synthetic users and loan/payment records. No cleanup. Never prints credentials.
"""
import concurrent.futures,datetime,json,os,pathlib,re,secrets,subprocess,sys,threading,time,urllib.request,urllib.error
from decimal import Decimal
P=pathlib.Path(__file__).resolve().parents[1];q=pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip()
sys.path.insert(0,str(P/'api-testing'))
from runner_status import outcome_exit_code
if not re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',q):raise SystemExit('Unexpected QA directory')
log=pathlib.Path(q)/'backend.log'; base='http://127.0.0.1:3000/api/v1';opener=urllib.request.build_opener(urllib.request.ProxyHandler({})); http=0; lock=threading.Lock(); assertions=[]
def ck(condition,name,actual=None,expected=None):
 assertions.append({'name':name,'pass':bool(condition),'actual':actual,'expected':expected})
 if not condition:raise AssertionError(name+': '+str(actual)+' expected '+str(expected))
def req(method,path,body=None,token=None,key=None):
 global http
 with lock:http+=1
 h={'Content-Type':'application/json'}
 if token:h['Authorization']='Bearer '+token
 if key:h['Idempotency-Key']=key
 r=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=h,method=method)
 start=datetime.datetime.now(datetime.timezone.utc).isoformat();start_ns=time.monotonic_ns()
 try:
  with opener.open(r,timeout=10) as o: code=o.status; raw=o.read();hdr={k.lower():v for k,v in o.headers.items()}
 except urllib.error.HTTPError as e: code=e.code;raw=e.read();hdr={k.lower():v for k,v in e.headers.items()}
 end_ns=time.monotonic_ns(); end=datetime.datetime.now(datetime.timezone.utc).isoformat()
 try: data=json.loads(raw)
 except Exception:data={}
 return {'status':code,'data':data,'header_replayed':hdr.get('idempotency-replayed'),'start_utc':start,'end_utc':end,'start_ns':start_ns,'end_ns':end_ns}
def expect(r,status,label):
 ck(r['status']==status,label+' HTTP',r['status'],status);ck(r['data'].get('success') is (status<400),label+' success flag',r['data'].get('success'),status<400);return r['data'].get('data')
def db(sql):
 a=subprocess.run(['psql','-X','-q','-w','-h',q+'/socket','-p','55432','-d','fincredit_qa','-A','-t','-v','ON_ERROR_STOP=1','-c',"SELECT COALESCE(json_agg(t),'[]'::json) FROM ("+sql+") t"],capture_output=True,text=True,timeout=8)
 if a.returncode:raise RuntimeError('Database query failed')
 return json.loads(a.stdout.strip())
def fresh(label):
 email='phase05-'+label.lower()+'-'+secrets.token_hex(6)+'@example.invalid';password=secrets.token_urlsafe(18)
 d=expect(req('POST','/auth/register',{'full_name':'QA Synthetic P05 '+label,'email':email,'password':password,'monthly_income':20000000}),201,'register')
 for i in range(40):
  match=re.findall(r'\[DEV OTP\] '+re.escape(email)+r': (\d{6})',log.read_text(errors='replace'))
  if match:break
  time.sleep(.1)
 if not match:raise RuntimeError('Local OTP not found')
 v=expect(req('POST','/auth/verify-otp',{'otp':match[-1],'flow_type':'REGISTER','challenge_token':d['challenge_token']}),200,'OTP verification')
 ck(v.get('verified') is True,'OTP verified')
 return {'token':v['access_token'],'id':int(v['user_id'])}
def create_fin(label):
 u=fresh(label);b={'loan_name':'QA P05 loan '+label,'lender':'QA lender','loan_type_code':'OTHER','principal_amount':60000000,'interest_rate':12,'interest_method':'REDUCING_BALANCE','term_months':12,'start_date':'2027-01-31','payment_day_of_month':31}
 d=expect(req('POST','/loans',b,u['token']),201,'create loan');lid=int(d['loan_id']);s=expect(req('GET','/payment-schedules?loan_id='+str(lid),token=u['token']),200,'schedule list');ck(isinstance(s,list) and len(s)==1,'one initial schedule',len(s),1)
 return u,lid,int(s[0]['schedule_id'])
def snapshot(lid,sid):
 rows=db('SELECT l.principal_amount,l.outstanding_amount,l.status AS loan_status,s.schedule_id,s.principal_amount AS due_principal,s.total_amount AS due_total,s.status AS schedule_status,(SELECT count(*) FROM payments p WHERE p.schedule_id=s.schedule_id) AS payments,(SELECT count(*) FROM payment_schedules x WHERE x.loan_id=l.loan_id) AS schedules,(SELECT count(*) FROM (SELECT installment_number FROM payment_schedules x WHERE x.loan_id=l.loan_id GROUP BY installment_number HAVING count(*)>1) dupe) AS duplicate_groups FROM loans l JOIN payment_schedules s ON s.loan_id=l.loan_id WHERE l.loan_id='+str(int(lid))+' AND s.schedule_id='+str(int(sid)))
 if len(rows)!=1:raise RuntimeError('Fixture snapshot not unique')
 return rows[0]
def money(x):return Decimal(str(x))
def race(label,mode):
 u,lid,sid=create_fin(label);before=snapshot(lid,sid); ck(money(before['outstanding_amount'])==60000000 and before['payments']==0 and before['schedules']==1 and before['schedule_status']=='PENDING',label+' baseline')
 barrier=threading.Barrier(3);key='p05-'+secrets.token_hex(16)
 def invoke(i):
  barrier.wait(timeout=10);return req('POST',f'/payment-schedules/{sid}/pay',{'note':'phase05-concurrency'},u['token'],None if mode=='none' else key if mode=='same' else key+str(i))
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  futures=[pool.submit(invoke,i) for i in range(2)];barrier.wait(timeout=10);r=[f.result(timeout=15) for f in futures]
 statuses=sorted(x['status'] for x in r); retry=None
 if mode in ['none','different']:
  ck(statuses==[200,409],label+' statuses',statuses,[200,409])
 else:
  ck(statuses in ([200,200],[200,409]),label+' statuses',statuses,'[200,200] or [200,409]')
  if statuses==[200,200]:ck(sum(x['header_replayed']=='true' for x in r)==1,label+' replay header')
  if statuses==[200,409]:
   retry=req('POST',f'/payment-schedules/{sid}/pay',{'note':'phase05-concurrency'},u['token'],key);ck(retry['status']==200 and retry['header_replayed']=='true',label+' post-conflict replay',{'status':retry['status'],'replay':retry['header_replayed']},{'status':200,'replay':'true'})
 after=snapshot(lid,sid)
 ck(after['payments']==1,label+' single payment',after['payments'],1);ck(money(after['outstanding_amount'])==55000000,label+' one principal reduction',after['outstanding_amount'],55000000);ck(after['schedule_status']=='PAID',label+' schedule paid',after['schedule_status'],'PAID');ck(after['schedules']==2 and after['duplicate_groups']==0,label+' next schedule uniqueness',{'schedules':after['schedules'],'duplicates':after['duplicate_groups']},{'schedules':2,'duplicates':0})
 overlap=max(x['start_ns'] for x in r)<min(x['end_ns'] for x in r)
 sanitized=[{k:x[k] for k in ['status','header_replayed','start_utc','end_utc']} for x in r]
 return {'scenario':label,'fixture':{'loan_id':lid,'schedule_id':sid},'before':before,'after':after,'responses':sanitized,'client_intervals_overlap':overlap,'server_execution_overlap_proven':False,'subsequent_retry':None if retry is None else {'status':retry['status'],'header_replayed':retry['header_replayed']},'status':'PASS'}
def credit_direct():
 u,lid,sid=create_fin('CREDIT');token=u['token'];out=[]
 expect(req('POST','/credit-profile/recalculate',{},token),200,'recalculate initial')
 def capture(label,income,score,risk):
  row=db('SELECT u.monthly_income,p.dti_ratio,p.ltv_ratio,p.credit_score,p.risk_level,(SELECT total_amount FROM payment_schedules WHERE loan_id='+str(lid)+" AND status<>'PAID' ORDER BY due_date,installment_number LIMIT 1) AS next_due FROM users u JOIN credit_profiles p ON p.user_id=u.user_id WHERE u.user_id="+str(u['id']))
  ck(len(row)==1,label+' direct DB profile exists');v=row[0];ck(money(v['monthly_income'])==income,label+' DB income',v['monthly_income'],income);ck(money(v['next_due'])==5600000,label+' independent due',v['next_due'],5600000)
  ck(v['credit_score']==score if score is not None else v['credit_score'] is None,label+' score',v['credit_score'],score) if score!='any' else None
  ck(v['risk_level']==risk,label+' risk',v['risk_level'],risk)
  if income==0:ck(v['dti_ratio'] is None,label+' DTI null',v['dti_ratio'],None)
  else:
   exact=Decimal(5600000)/Decimal(income);ck(money(v['dti_ratio'])==exact.quantize(Decimal('.0001')),label+' stored DTI',v['dti_ratio'],str(exact.quantize(Decimal('.0001'))))
  out.append({'scenario':label,'monthly_income':v['monthly_income'],'next_due':v['next_due'],'dti_ratio':v['dti_ratio'],'credit_score':v['credit_score'],'risk_level':v['risk_level'],'ltv_ratio':v['ltv_ratio']})
 capture('score',20000000,794,'LOW')
 for label,income,score,risk in [('missing-income',0,None,'UNKNOWN'),('exact-035',16000000,'any','LOW'),('above-035',15999999,'any','MEDIUM'),('exact-050',11200000,'any','MEDIUM'),('above-050',11199999,'any','HIGH')]:
  expect(req('PUT','/user/profile',{'monthly_income':income},token),200,'set income');expect(req('POST','/credit-profile/recalculate',{},token),200,'recalculate');capture(label,income,score,risk)
 return {'fixture':{'user_id':u['id'],'loan_id':lid},'snapshots':out,'status':'PASS'}
if datetime.date.today()>=datetime.date(2027,2,28):raise SystemExit('Fixture date stale; recalculate oracle before use')
trials=[];errors=[]
for label,mode in [('CON-01','none'),('CON-01-REPEAT','none'),('CON-02','same'),('CON-03','different')]:
 try:r=race(label,mode);trials.append(r);print(label,'PASS',flush=True)
 except Exception as e:errors.append({'scenario':label,'error':type(e).__name__+': '+str(e)});print(label,'ERROR',type(e).__name__,flush=True)
try:credit=credit_direct();print('DB-08 direct score/risk PASS',flush=True)
except Exception as e:credit={'status':'ERROR','error':type(e).__name__+': '+str(e)};print('DB-08 direct score/risk ERROR',type(e).__name__,flush=True)
output={'http_requests':http,'assertions':assertions,'trials':trials,'credit_direct':credit,'errors':errors}
(P/'evidence/phase08/concurrency_retest.json').write_text(json.dumps(output,indent=2)+'\n')
print('HTTP',http,'assertions',len(assertions),'passed',sum(x['pass'] for x in assertions),'failed',sum(not x['pass'] for x in assertions),'errors',len(errors),flush=True)
statuses=[x['status'] for x in trials]+[credit.get('status','ERROR')]+(['ERROR'] if errors or not all(x['pass'] for x in assertions) else [])
raise SystemExit(outcome_exit_code(statuses,5))
