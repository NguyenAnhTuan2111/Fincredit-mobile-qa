#!/usr/bin/env python3
"""Create isolated synthetic Phase 06 fixtures and test the API/DB portions of E2Es.
No Android actions. All accounts/loans are newly created and left in QA DB.
Credentials are stored under the private QA directory; output is sanitized.
"""
import datetime,json,os,pathlib,re,secrets,subprocess,time,urllib.request,urllib.error
from decimal import Decimal
P=pathlib.Path(__file__).resolve().parents[1];qa=pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip()
if not re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',qa):raise SystemExit('Unexpected QA path')
os.umask(0o077);priv=pathlib.Path(qa);opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));BASE='http://127.0.0.1:3000/api/v1';requests=[];checks=[];fixtures={};flows={}
def chk(ok,label,actual=None,expected=None):
 checks.append({'check':label,'pass':bool(ok),'actual':actual,'expected':expected})
 if not ok:raise AssertionError(label)
def req(method,path,body=None,token=None):
 assert path.startswith('/') and not path.startswith('//')
 h={'Content-Type':'application/json'}
 if token:h['Authorization']='Bearer '+token
 request=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers=h,method=method)
 try:
  with opener.open(request,timeout=8) as r:status=r.status;raw=r.read()
 except urllib.error.HTTPError as e:status=e.code;raw=e.read()
 try:payload=json.loads(raw)
 except Exception:payload={}
 requests.append({'method':method,'path':re.sub(r'/\d+(?=/|\?|$)','/<id>',path.split('?')[0]),'status':status})
 return status,payload
def expect(response,status,name):
 code,p=response;chk(code==status,name+' HTTP',code,status);chk(p.get('success') is (status<400),name+' success',p.get('success'),status<400);return p.get('data')
def db(sql):
 proc=subprocess.run(['psql','-X','-q','-w','-h',qa+'/socket','-p','55432','-d','fincredit_qa','-A','-t','-v','ON_ERROR_STOP=1','-c',"SELECT COALESCE(json_agg(t),'[]'::json) FROM ("+sql+") t"],capture_output=True,text=True,timeout=8)
 if proc.returncode:raise RuntimeError('QA DB query failed')
 return json.loads(proc.stdout.strip())
def new_user(label):
 email='phase06-'+label.lower()+'-'+secrets.token_hex(6)+'@example.invalid';password='Qa'+secrets.token_hex(14)+'9'
 d=expect(req('POST','/auth/register',{'full_name':'QA Mobile '+label,'email':email,'password':password,'monthly_income':20000000}),201,'register '+label)
 for _ in range(30):
  matches=re.findall(r'\[DEV OTP\] '+re.escape(email)+r': (\d{6})',(priv/'backend.log').read_text(errors='replace'))
  if matches:break
  time.sleep(.1)
 if not matches:raise RuntimeError('Local OTP unavailable')
 v=expect(req('POST','/auth/verify-otp',{'otp':matches[-1],'flow_type':'REGISTER','challenge_token':d['challenge_token']}),200,'verify '+label);chk(v.get('verified') is True,'OTP verified '+label)
 login=expect(req('POST','/auth/login',{'identifier':email,'password':password}),200,'login '+label);chk(bool(login.get('access_token')),'access token issued '+label)
 user={'email':email,'password':password,'user_id':int(login['user_id'])};fixtures[label]=user;(priv/'phase06-fixtures.json').write_text(json.dumps(fixtures,indent=2));return {'id':user['user_id'],'token':login['access_token']}
def new_loan(user,label):
 body={'loan_name':'QA Phase06 '+label,'lender':'QA lender','loan_type_code':'OTHER','principal_amount':60000000,'interest_rate':12,'interest_method':'REDUCING_BALANCE','term_months':12,'start_date':'2027-01-31','payment_day_of_month':31}
 l=expect(req('POST','/loans',body,user['token']),201,'create loan '+label);lid=int(l['loan_id']);s=expect(req('GET','/payment-schedules?loan_id='+str(lid),token=user['token']),200,'get schedule '+label);chk(isinstance(s,list) and len(s)==1,'one initial schedule '+label,len(s) if isinstance(s,list) else None,1);sid=int(s[0]['schedule_id'])
 fixtures[label].update({'loan_id':lid,'schedule_id':sid});(priv/'phase06-fixtures.json').write_text(json.dumps(fixtures,indent=2));return lid,sid
def snapshot(lid,sid):
 r=db('SELECT l.user_id,l.outstanding_amount,l.status,s.principal_amount,s.interest_amount,s.total_amount,s.status AS schedule_status,(SELECT count(*) FROM payments p WHERE p.schedule_id=s.schedule_id) AS payment_count,(SELECT count(*) FROM payment_schedules z WHERE z.loan_id=l.loan_id) AS schedule_count FROM loans l JOIN payment_schedules s ON s.loan_id=l.loan_id WHERE l.loan_id='+str(int(lid))+' AND s.schedule_id='+str(int(sid)))
 chk(len(r)==1,'unique financial snapshot',len(r),1);return r[0]
def asset(user,name):
 d=expect(req('POST','/collaterals',{'asset_name':name,'asset_type':'REAL_ESTATE','estimated_value':100000000},user['token']),201,'create asset');return int(d['asset_id'])
def link(user,aid,lid,expected=200):return expect(req('POST',f'/collaterals/{aid}/link',{'loan_id':lid},user['token']),expected,'link collateral')
def run():
 if datetime.date.today()>=datetime.date(2027,2,28):raise RuntimeError('Fixture calendar stale; recompute independent expectations')
 smoke=new_user('SMOKE');sl,ss=new_loan(smoke,'SMOKE');sm=snapshot(sl,ss);chk(sm['user_id']==smoke['id'] and Decimal(str(sm['outstanding_amount']))==60000000,'smoke baseline ownership and debt')
 ready=new_user('REPAYREADY');rl,rs=new_loan(ready,'REPAYREADY');baseline=snapshot(rl,rs);chk(baseline['payment_count']==0 and baseline['schedule_status']=='PENDING','unpaid mobile repayment fixture');chk(Decimal(str(baseline['total_amount']))==5600000,'mobile repayment oracle',baseline['total_amount'],5600000)
 # E2E-01 API+DB only; mobile execution is explicitly not attempted.
 u=new_user('E2E01');l,s=new_loan(u,'E2E01');before=snapshot(l,s);chk(before['payment_count']==0 and Decimal(str(before['total_amount']))==5600000,'E2E01 before');p=expect(req('POST',f'/payment-schedules/{s}/pay',{},u['token']),200,'E2E01 manual payment');chk(p.get('status')=='PAID','E2E01 API paid')
 loan=expect(req('GET',f'/loans/{l}',token=u['token']),200,'E2E01 read loan');sched=expect(req('GET','/payment-schedules?loan_id='+str(l),token=u['token']),200,'E2E01 read schedules');after=snapshot(l,s);chk(Decimal(str(loan['remaining_principal']))==55000000 and Decimal(str(after['outstanding_amount']))==55000000,'E2E01 balance');chk(after['payment_count']==1 and after['schedule_status']=='PAID' and len(sched)==2,'E2E01 DB payment and rolling schedule');nextrow=next(x for x in sched if x['installment_number']==2);chk(Decimal(str(nextrow['total_amount']))==5550000,'E2E01 next installment',nextrow['total_amount'],5550000)
 flows['E2E-01']={'api':'PASS','database':'PASS','mobile':'NOT RUN','before':before,'after':after,'next_total':nextrow['total_amount']}
 # E2E-02: two independent identities, foreign ID rejection and ownership.
 a=new_user('ISOLATIONA');al,ass=new_loan(a,'ISOLATIONA');b=new_user('ISOLATIONB');bl,bss=new_loan(b,'ISOLATIONB');aid=asset(a,'QA Phase06 isolation asset');link(a,aid,al);own=expect(req('GET',f'/loans/{al}',token=a['token']),200,'E2E02 owner GET');chk(str(own['loan_id'])==str(al),'E2E02 owner retrieves own loan');d=expect(req('GET',f'/loans/{al}',token=b['token']),404,'E2E02 cross-user GET');chk(d is None,'E2E02 no foreign data');link(b,aid,bl,404)
 pairs=db('SELECT l.user_id AS loan_owner,a.user_id AS asset_owner FROM loan_collaterals lc JOIN loans l ON l.loan_id=lc.loan_id JOIN assets a ON a.asset_id=lc.asset_id WHERE lc.asset_id='+str(aid));chk(len(pairs)==1 and int(pairs[0]['loan_owner'])==a['id']==int(pairs[0]['asset_owner']),'E2E02 ownership link');foreign=db('SELECT count(*) AS n FROM loan_collaterals WHERE asset_id='+str(aid)+' AND loan_id='+str(bl));chk(foreign[0]['n']==0,'E2E02 rejected foreign link')
 flows['E2E-02']={'api':'PASS','database':'PASS','mobile':'NOT RUN','foreign_get_status':404,'foreign_link_status':404,'correct_owner_link_count':len(pairs),'foreign_link_count':foreign[0]['n']}
 # E2E-03: independent data; compute expected from 5.6m/20m and 60m/value.
 u=new_user('CREDIT');l,s=new_loan(u,'CREDIT');x=asset(u,'QA Phase06 credit asset one');link(u,x,l);one=expect(req('POST','/credit-profile/recalculate',{},u['token']),200,'E2E03 first credit');chk(Decimal(str(one['dti_ratio']))==28 and Decimal(str(one['ltv_ratio']))==60,'E2E03 first DTI/LTV'); first=db('SELECT dti_ratio,ltv_ratio FROM credit_profiles WHERE user_id='+str(u['id']))[0];chk(Decimal(str(first['dti_ratio']))==Decimal('.28') and Decimal(str(first['ltv_ratio']))==Decimal('.60'),'E2E03 first DB DTI/LTV')
 y=asset(u,'QA Phase06 credit asset two');chk(x!=y,'E2E03 distinct asset ids');link(u,y,l);two=expect(req('POST','/credit-profile/recalculate',{},u['token']),200,'E2E03 second credit');chk(Decimal(str(two['dti_ratio']))==28 and Decimal(str(two['ltv_ratio']))==30,'E2E03 second DTI/LTV');r=db('SELECT p.dti_ratio,p.ltv_ratio,(SELECT COUNT(DISTINCT lc.asset_id) FROM loan_collaterals lc WHERE lc.loan_id='+str(l)+') AS asset_count,(SELECT COALESCE(SUM(a.asset_value),0) FROM assets a JOIN loan_collaterals lc ON lc.asset_id=a.asset_id WHERE lc.loan_id='+str(l)+') AS collateral_value FROM credit_profiles p WHERE p.user_id='+str(u['id']))[0];chk(Decimal(str(r['dti_ratio']))==Decimal('.28') and Decimal(str(r['ltv_ratio']))==Decimal('.30') and r['asset_count']==2 and Decimal(str(r['collateral_value']))==200000000,'E2E03 DB ratios and assets')
 flows['E2E-03']={'api':'PASS','database':'PASS','mobile':'NOT RUN','first_ltv_percent':60,'second_ltv_percent':30,'dti_percent':28,'db':r}
 return {'smoke_fixture_ready':True,'unpaid_repayment_fixture_ready':True,'repayment_baseline':baseline,'independent_synthetic_users':len(fixtures)}
err=None;state={}
try:state=run()
except Exception as e:err={'type':type(e).__name__,'message':str(e)[:180]}
out={'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'state':state,'flows':flows,'http_requests':len(requests),'requests':requests,'assertions':checks,'assertions_passed':sum(c['pass'] for c in checks),'assertions_failed':sum(not c['pass'] for c in checks),'error':err}
(P/'evidence/phase06/api_db_subset_sanitized.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'fixture_count':len(fixtures),'api_db_flows':{k:v['api']+'/'+v['database'] for k,v in flows.items()},'http_requests':len(requests),'assertions':len(checks),'failed':out['assertions_failed'],'error':err},indent=2))
if err:raise SystemExit(1)
