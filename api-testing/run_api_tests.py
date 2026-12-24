#!/usr/bin/env python3
"""Local-only FINCREDIT HTTP/real-PostgreSQL QA run; outputs sanitized evidence.
Requires private Phase 02 fixture file and the local PostgreSQL socket recorded in
/tmp/fincredit-phase02-location. Creates synthetic QA users and financial records.
Never target a production service; no credentials or tokens are written to evidence.
"""
import argparse,csv,datetime,json,os,pathlib,re,secrets,subprocess,sys,time,urllib.request,urllib.error
from decimal import Decimal
from urllib.parse import urlsplit
from runner_status import outcome_exit_code
P=pathlib.Path(__file__).resolve().parents[1]
BASE='http://127.0.0.1:3000/api/v1'
qa_dir=pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip()
assert re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',qa_dir), 'Unexpected QA directory'
priv=pathlib.Path(qa_dir); fixtures=json.loads((priv/'fixtures.json').read_text())
http_count=0; checks=[]; cases={}; current='SETUP'; requests=[]
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
class Failure(Exception):pass
class Blocked(Exception):pass
def check(ok,label,actual=None,expected=None):
 checks.append({'case':current,'assertion':label,'pass':bool(ok),'actual':actual,'expected':expected})
 if not ok: raise Failure(label+'; actual='+str(actual)+'; expected='+str(expected))
def req(method,path,body=None,token=None,key=None):
 global http_count
 assert path.startswith('/') and not path.startswith('//')
 headers={'Content-Type':'application/json'}
 if token: headers['Authorization']='Bearer '+token
 if key: headers['Idempotency-Key']=key
 request=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
 http_count+=1
 try:
  with opener.open(request,timeout=8) as r: status=r.status; raw=r.read(); h=dict(r.headers)
 except urllib.error.HTTPError as e: status=e.code;raw=e.read();h=dict(e.headers)
 except Exception as e: raise Blocked('HTTP connection unavailable: '+type(e).__name__)
 try: data=json.loads(raw)
 except Exception: data={}
 requests.append({'case':current,'method':method,'path':re.sub(r'/\d+(?=/|\?|$)','/<id>',path.split('?')[0]),'status':status})
 return status,data,h
def expect(response,status,label):
 code,body,h=response; check(code==status,label+' status',code,status);check(body.get('success') is (status<400),label+' success flag',body.get('success'),status<400);return body.get('data'),h
def db(sql):
 # SQL strings are static except for IDs validated with int(); no user content interpolated.
 q="SELECT COALESCE(json_agg(t),'[]'::json) FROM ("+sql+") t"
 r=subprocess.run(['psql','-X','-q','-w','-h',qa_dir+'/socket','-p','55432','-d','fincredit_qa','-A','-t','-v','ON_ERROR_STOP=1','-c',q],capture_output=True,text=True,timeout=6)
 if r.returncode: raise Blocked('PostgreSQL verification query failed')
 return json.loads(r.stdout.strip())
def num(v):return Decimal(str(v))
def eqnum(v,e,label):check(num(v)==Decimal(str(e)),label,str(v),str(e))
def case(name,fn):
 global current
 current=name; start=len(checks); start_http=http_count
 try: fn(); status='PASS'; details='All specified assertions and variants passed.'
 except Failure as e: status='FAIL'; details=str(e)
 except Blocked as e: status='BLOCKED';details=str(e)
 except Exception as e: status='ERROR'; details='Runner error: '+type(e).__name__
 cases[name]={'status':status,'actual':details,'assertions':len(checks)-start,'requests':http_count-start_http}
 print(name,status,details,flush=True)
def login(f):
 d,_=expect(req('POST','/auth/login',{'identifier':f['email'],'password':f['password']}),200,'login')
 check(isinstance(d,dict) and bool(d.get('access_token')),'login access token present')
 return d['access_token'],int(d['user_id'])
def fresh(label,income=20000000):
 email='phase04-'+label.lower()+'-'+secrets.token_hex(6)+'@example.invalid'; password=secrets.token_urlsafe(18)
 d,_=expect(req('POST','/auth/register',{'full_name':'QA Synthetic '+label,'email':email,'password':password,'monthly_income':income}),201,'synthetic registration')
 check(isinstance(d,dict) and bool(d.get('challenge_token')),'registration challenge present')
 for _ in range(30):
  lines=(priv/'backend.log').read_text(errors='replace')
  found=re.findall(r'\[DEV OTP\] '+re.escape(email)+r': (\d{6})',lines)
  if found:break
  time.sleep(.1)
 if not found: raise Blocked('Local OTP delivery unavailable')
 verified,_=expect(req('POST','/auth/verify-otp',{'otp':found[-1],'flow_type':'REGISTER','challenge_token':d['challenge_token']}),200,'synthetic OTP')
 check(verified.get('verified') is True,'OTP verified')
 return {'email':email,'password':password,'token':verified['access_token'],'id':int(verified['user_id'])}
def loan_body(**kwargs):
 b={'loan_name':'QA L1','lender':'QA lender','loan_type_code':'OTHER','principal_amount':60000000,'interest_rate':12,'interest_method':'REDUCING_BALANCE','term_months':12,'start_date':'2027-01-31','payment_day_of_month':31};b.update(kwargs);return b
def create_loan(token,body=None):
 d,_=expect(req('POST','/loans',body or loan_body(),token),201,'create loan')
 check(isinstance(d,dict) and str(d.get('loan_id','')).isdigit(),'created loan ID');return int(d['loan_id'])
def schedules(token,lid):
 d,_=expect(req('GET','/payment-schedules?loan_id='+str(int(lid)),token=token),200,'schedules')
 check(isinstance(d,list),'schedules array');return d
def loan_db(lid):
 r=db('SELECT loan_id,user_id,principal_amount,outstanding_amount,status FROM loans WHERE loan_id='+str(int(lid)));check(len(r)==1,'loan DB row count',len(r),1);return r[0]
def sched_db(lid):return db('SELECT schedule_id,installment_number,due_date,principal_amount,interest_amount,total_amount,remaining_balance,status FROM payment_schedules WHERE loan_id='+str(int(lid))+' ORDER BY installment_number')
def payment_db(sid):return db('SELECT paid_amount,payment_method FROM payments WHERE schedule_id='+str(int(sid)))
def asset(token,name='QA property',value=100000000):
 d,_=expect(req('POST','/collaterals',{'asset_name':name,'asset_type':'REAL_ESTATE','estimated_value':value},token),201,'create asset');return int(d['asset_id'])
def link(token,aid,lid,status=200):return expect(req('POST',f'/collaterals/{int(aid)}/link',{'loan_id':int(lid)},token),status,'link asset')
def recalc(token):
 d,_=expect(req('POST','/credit-profile/recalculate',{},token),200,'credit recalc'); return d
def profile(token):
 d,_=expect(req('GET','/credit-profile',token=token),200,'credit profile'); return d
def owned_assets(aid,lid):return db('SELECT lc.loan_id,lc.asset_id,l.user_id AS loan_owner,a.user_id AS asset_owner FROM loan_collaterals lc JOIN loans l ON l.loan_id=lc.loan_id JOIN assets a ON a.asset_id=lc.asset_id WHERE lc.asset_id='+str(int(aid))+' AND lc.loan_id='+str(int(lid)))
def create_fin(label='FIN'):
 u=fresh(label); l=create_loan(u['token']);s=schedules(u['token'],l);check(len(s)==1,'initial schedule count',len(s),1);return u,l,int(s[0]['schedule_id'])
# Explicitly guard the oracle date; stale financial cases are not silently adapted.
if datetime.date.today()>=datetime.date(2027,2,28):raise SystemExit('Fixture date is stale; review independent oracles before running.')
ctx={}
def t01():
 for size,expected in [(7,400),(73,400),(8,201)]:
  email='phase04-length-'+secrets.token_hex(5)+'@example.invalid'
  d,_=expect(req('POST','/auth/register',{'full_name':'QA Length','email':email,'password':'x'*size}),expected,'password '+str(size))
  if expected==201:check(bool(d.get('challenge_token')),'valid password challenge')
def t02():
 expected={}
 for label in ('A','B'):
  email=fixtures[label]['email'].replace("'", "''")
  rows=db("SELECT user_id FROM users WHERE email='"+email+"'")
  check(len(rows)==1,'independent fixture '+label+' exists uniquely',len(rows),1)
  expected[label]=int(rows[0]['user_id'])
 a,aid=login(fixtures['A']); b,bid=login(fixtures['B']);ctx.update(A=a,B=b,aid=aid,bid=bid)
 check(aid==expected['A'],'A login matches independently resolved fixture',aid,expected['A']);check(bid==expected['B'],'B login matches independently resolved fixture',bid,expected['B']);check(aid!=bid,'A and B independent identities',aid!=bid,True)
 p,_=expect(req('GET','/user/profile',token=a),200,'A profile');check(int(p['user_id'])==expected['A'],'profile matches independent A fixture',int(p['user_id']),expected['A'])
def t03():
 for token in [None,'invalid-test-token']:
  d,_=expect(req('GET','/user/profile',token=token),401,'unauthenticated profile');check(d is None,'rejected profile has no data')
def t04():
 if 'A' not in ctx:raise Blocked('A/B login case did not complete')
 l=create_loan(ctx['A']);before=loan_db(l);d,_=expect(req('GET',f'/loans/{l}',token=ctx['B']),404,'cross-user loan');check(d is None,'cross-user response has no financial data');own,_=expect(req('GET',f'/loans/{l}',token=ctx['A']),200,'own loan');check(str(own['loan_id'])==str(l),'A retrieves own loan');check(loan_db(l)==before,'foreign GET leaves loan unchanged')
def t05():
 if 'A' not in ctx:raise Blocked('A login case did not complete')
 target=ctx['A'];sessions,_=expect(req('GET','/auth/sessions',token=target),200,'list sessions'); cur=[int(s['id']) for s in sessions if s.get('is_current')];check(len(cur)==1,'identify current session',len(cur),1)
 other,uid=login(fixtures['A']);check(uid==ctx['aid'],'independent session belongs to A');expect(req('DELETE',f'/auth/sessions/{cur[0]}',token=other),200,'revoke target');expect(req('GET','/user/profile',token=target),401,'revoked session');d,_=expect(req('GET','/user/profile',token=other),200,'independent session remains valid');check(int(d['user_id'])==uid,'other session identity');ctx['A']=other
def t06():
 u,l,s=create_fin('ROLL');ctx.update(roll=u,rollloan=l,rollsid=s)
 row=loan_db(l);check(int(row['user_id'])==u['id'],'loan ownership');eqnum(row['outstanding_amount'],60000000,'initial outstanding');q=sched_db(l);check(len(q)==1,'only one initial schedule',len(q),1)
 for field,value in [('principal_amount',5000000),('interest_amount',600000),('total_amount',5600000),('remaining_balance',55000000)]:eqnum(q[0][field],value,'first '+field)
 check(q[0]['due_date']=='2027-02-28','first end-month date',q[0]['due_date'],'2027-02-28')
def t07():
 u=fresh('PRINCIPAL');uid=str(int(u['id']))
 check(len(db('SELECT user_id FROM users WHERE user_id='+uid))==1,'principal fixture exists',True,True)
 def counts():return db('SELECT (SELECT count(*) FROM loans WHERE user_id='+uid+') AS loans,(SELECT count(*) FROM payment_schedules s JOIN loans l ON l.loan_id=s.loan_id WHERE l.user_id='+uid+') AS schedules')[0]
 before=counts()
 for value in [0,-1,0.009]:
  expect(req('POST','/loans',loan_body(principal_amount=value),u['token']),400,'invalid principal');after=counts();check(after==before,'invalid principal loan and schedule non-mutation',after,before)
 data,_=expect(req('POST','/loans',loan_body(principal_amount=0.01,interest_rate=0,term_months=1),u['token']),201,'minimum principal');lid=int(data['loan_id']);created=loan_db(lid);eqnum(created['principal_amount'],'0.01','minimum principal stored');check(len(sched_db(lid))==1,'minimum principal schedule exists',len(sched_db(lid)),1)
def t08():
 u=fresh('TERM')
 for value,status in [(0,400),(1,201),(600,201),(601,400)]:
  before=len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])));expect(req('POST','/loans',loan_body(term_months=value),u['token']),status,'term '+str(value));after=len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])));check(after-before==(1 if status==201 else 0),'term mutation count',after-before,1 if status==201 else 0)
def t09():
 u=fresh('INTEREST')
 for rate,lender,status in [(-.01,True,400),(0,True,201),(100,True,201),(100.01,True,400),(20,False,201),(20.01,False,400)]:
  b=loan_body(interest_rate=rate)
  if not lender:b.pop('lender')
  before=len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])));expect(req('POST','/loans',b,u['token']),status,'interest boundary');after=len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])));check(after-before==(1 if status==201 else 0),'interest mutation count',after-before,1 if status==201 else 0)
def t10():
 u=fresh('BALANCE')
 for amount,status in [(-1,400),(0,201),(60000001,400)]:
  before=len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])));expect(req('POST','/loans',loan_body(remaining_principal=amount),u['token']),status,'remaining principal');after=len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])));check(after-before==(1 if status==201 else 0),'remaining principal mutation',after-before,1 if status==201 else 0)
 l=create_loan(u['token']);before=loan_db(l);expect(req('PUT',f'/loans/{l}',{'remaining_principal':1},u['token']),409,'direct balance edit');check(loan_db(l)==before,'rejected balance edit unchanged')
def t11():
 u=fresh('ELIGIBILITY',2999999);b=loan_body(loan_type_code='CONSUMER',principal_amount=5000000,interest_rate=0)
 before=len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])));expect(req('POST','/loans',b,u['token']),400,'income below minimum');check(len(db('SELECT loan_id FROM loans WHERE user_id='+str(u['id'])))==before,'eligibility rejection non-mutation')
 expect(req('PUT','/user/profile',{'monthly_income':3000000},u['token']),200,'set minimum income');d,_=expect(req('POST','/loans',b,u['token']),201,'income minimum accepted');check(bool(d.get('loan_id')),'eligible loan ID')
def t12():
 u,l,s=create_fin('COLLATERAL');a=asset(u['token']);link(u['token'],a,l);r=owned_assets(a,l);check(len(r)==1,'asset link count',len(r),1);check(int(r[0]['loan_owner'])==u['id']==int(r[0]['asset_owner']),'asset/loan same owner');ctx.update(asset_user=u,asset_loan=l,asset_id=a)
def t13():
 if 'asset_user' not in ctx:raise Blocked('Owned asset fixture unavailable')
 l=create_loan(ctx['B']);before=owned_assets(ctx['asset_id'],l);d,_=link(ctx['B'],ctx['asset_id'],l,404);check(d is None,'cross-user asset response has no data');check(owned_assets(ctx['asset_id'],l)==before==[],'foreign asset link absent')
def t14():
 for suffix,extra,status in [('CAPEXACT',20000000,200),('CAPOVER',20000000.01,400)]:
  u,l,s=create_fin(suffix);a=asset(u['token']);link(u['token'],a,l);l2=create_loan(u['token'],loan_body(principal_amount=extra));before=owned_assets(a,l2);link(u['token'],a,l2,status);after=owned_assets(a,l2);check(len(after)==(1 if status==200 else 0),'collateral cap association',len(after),1 if status==200 else 0)
def t15():
 u,l,s=create_fin('EQUAL');a=asset(u['token'],'QA asset one');b=asset(u['token'],'QA asset two');check(a!=b,'equal-value assets distinct');link(u['token'],a,l);recalc(u['token']);p=profile(u['token']);eqnum(p['ltv_ratio'],60,'one-asset API LTV percent');link(u['token'],b,l);recalc(u['token']);p=profile(u['token']);eqnum(p['ltv_ratio'],30,'two-asset API LTV percent')
 x=db('SELECT COUNT(DISTINCT a.asset_id) AS n,COALESCE(SUM(a.asset_value),0) AS value FROM assets a JOIN loan_collaterals lc ON lc.asset_id=a.asset_id WHERE lc.loan_id='+str(l));check(int(x[0]['n'])==2,'distinct asset ids',x[0]['n'],2);eqnum(x[0]['value'],200000000,'two assets summed');r=db('SELECT ltv_ratio FROM credit_profiles WHERE user_id='+str(u['id']));eqnum(r[0]['ltv_ratio'],'.3','DB LTV fraction')
def t16():
 if 'rollloan' not in ctx:raise Blocked('L1 fixture unavailable')
 q=sched_db(ctx['rollloan']);check(len(q)==1,'baseline schedule exists',len(q),1)
 for k,v in [('principal_amount',5000000),('interest_amount',600000),('total_amount',5600000),('remaining_balance',55000000)]:eqnum(q[0][k],v,'L1 '+k)
 u=fresh('ROUNDING');l=create_loan(u['token'],loan_body(principal_amount=100.01,term_months=3));q=sched_db(l)
 for k,v in [('principal_amount','33.34'),('interest_amount','1.00'),('total_amount','34.34'),('remaining_balance','66.67')]:eqnum(q[0][k],v,'fractional first '+k)
 for i in range(2):
  q=sched_db(l);expect(req('POST',f"/payment-schedules/{q[-1]['schedule_id']}/pay",{},u['token']),200,'fractional pay')
 q=sched_db(l);check(len(q)==3,'three rolling installments after two payments',len(q),3);eqnum(q[-1]['principal_amount'],'33.33','fractional final principal')
def t17():
 u,l,s=create_fin('MONTHEND');q=sched_db(l);check(q[0]['due_date']=='2027-02-28','February day cap',q[0]['due_date'],'2027-02-28');expect(req('POST',f'/payment-schedules/{s}/pay',{},u['token']),200,'pay first installment');q=sched_db(l);check(len(q)==2,'second schedule generated',len(q),2);check(q[1]['due_date']=='2027-03-31','March day preserved',q[1]['due_date'],'2027-03-31')
def t18():
 u,l,s=create_fin('PAYMENT');before=loan_db(l);eqnum(before['outstanding_amount'],60000000,'before payment');d,_=expect(req('POST',f'/payment-schedules/{s}/pay',{},u['token']),200,'manual payment');check(d['status']=='PAID','paid response status',d['status'],'PAID');payments=payment_db(s);check(len(payments)==1,'one payment',len(payments),1);eqnum(payments[0]['paid_amount'],5600000,'payment equals total');check(payments[0]['payment_method']=='MANUAL','manual payment method');eqnum(loan_db(l)['outstanding_amount'],55000000,'post-payment balance');q=sched_db(l);check(len(q)==2,'rolling schedule count',len(q),2);check(q[0]['status']=='PAID','DB schedule PAID');
 for k,v in [('principal_amount',5000000),('interest_amount',550000),('total_amount',5550000)]:eqnum(q[1][k],v,'next '+k)
 dup=db('SELECT installment_number,COUNT(*) AS n FROM payment_schedules WHERE loan_id='+str(l)+' GROUP BY installment_number HAVING COUNT(*)>1');check(dup==[],'no duplicate installment number')
def t19():
 u,l,s=create_fin('DUPLICATE');expect(req('POST',f'/payment-schedules/{s}/pay',{},u['token']),200,'first pay');before=loan_db(l);expect(req('POST',f'/payment-schedules/{s}/pay',{},u['token']),409,'repeat paid');check(len(payment_db(s))==1,'duplicate payment absent');check(loan_db(l)==before,'duplicate balance unchanged')
def t20():
 u,l,s=create_fin('REPLAY');key='qa-replay-'+secrets.token_hex(12);body={'note':'qa-replay'};d,_=expect(req('POST',f'/payment-schedules/{s}/pay',body,u['token'],key),200,'initial keyed pay');before=loan_db(l);again,h=expect(req('POST',f'/payment-schedules/{s}/pay',body,u['token'],key),200,'keyed replay');check(str(h.get('Idempotency-Replayed','')).lower()=='true','replay response header',h.get('Idempotency-Replayed'),'true');check(again==d,'replayed response body identical');check(len(payment_db(s))==1,'replay payment count');check(loan_db(l)==before,'replay balance unchanged')
def t21():
 u,l,s=create_fin('KEYMISMATCH');key='qa-mismatch-'+secrets.token_hex(12);expect(req('POST',f'/payment-schedules/{s}/pay',{'note':'qa-one'},u['token'],key),200,'initial keyed pay');before=loan_db(l);expect(req('POST',f'/payment-schedules/{s}/pay',{'note':'qa-two'},u['token'],key),422,'key mismatch');check(len(payment_db(s))==1,'mismatch payment count');check(loan_db(l)==before,'mismatch balance unchanged')
def t22():
 u=fresh('FINAL');l=create_loan(u['token'],loan_body(principal_amount=12000000,interest_rate=0,term_months=1));s=int(schedules(u['token'],l)[0]['schedule_id']);expect(req('POST',f'/payment-schedules/{s}/pay',{},u['token']),200,'pay final');q=sched_db(l);r=loan_db(l);check(len(q)==1 and q[0]['status']=='PAID','one final paid schedule');eqnum(r['outstanding_amount'],0,'closed outstanding');check(r['status']=='CLOSED','loan status closed',r['status'],'CLOSED');check(len(payment_db(s))==1,'final single payment')
def t23():
 u,l,s=create_fin('DTI');recalc(u['token']);p=profile(u['token']);eqnum(p['dti_ratio'],28,'API DTI percent');r=db('SELECT dti_ratio FROM credit_profiles WHERE user_id='+str(u['id']));eqnum(r[0]['dti_ratio'],'.28','DB DTI fraction');eqnum(sched_db(l)[0]['total_amount'],5600000,'independent DTI numerator');eqnum(db('SELECT monthly_income FROM users WHERE user_id='+str(u['id']))[0]['monthly_income'],20000000,'independent DTI denominator')
def t24():
 u,l,s=create_fin('LTV');a=asset(u['token']);link(u['token'],a,l);recalc(u['token']);p=profile(u['token']);eqnum(p['ltv_ratio'],60,'API LTV percent');r=db('SELECT ltv_ratio FROM credit_profiles WHERE user_id='+str(u['id']));eqnum(r[0]['ltv_ratio'],'.6','DB LTV fraction');eqnum(loan_db(l)['outstanding_amount'],60000000,'LTV secured numerator');x=db('SELECT asset_value FROM assets WHERE asset_id='+str(a));eqnum(x[0]['asset_value'],100000000,'LTV collateral denominator')
def t25():
 u,l,s=create_fin('SCORE');recalc(u['token']);p=profile(u['token']);eqnum(p['credit_score'],794,'independent credit score');check(300<=p['credit_score']<=850,'score within bounds');expect(req('PUT','/user/profile',{'monthly_income':0},u['token']),200,'zero income');recalc(u['token']);p=profile(u['token']);check(p['credit_score'] is None,'unknown score is null');check(p['risk_level']=='UNKNOWN','unknown risk',p['risk_level'],'UNKNOWN')
def t26():
 u,l,s=create_fin('THRESHOLD')
 for income,risk in [(16000000,'LOW'),(15999999,'MEDIUM'),(11200000,'MEDIUM'),(11199999,'HIGH')]:
  expect(req('PUT','/user/profile',{'monthly_income':income},u['token']),200,'set income');recalc(u['token']);p=profile(u['token']);check(p['risk_level']==risk,'DTI threshold risk',p['risk_level'],risk)
# Run priorities in risk order; the optional selection supports targeted retests.
parser=argparse.ArgumentParser();parser.add_argument('--cases',nargs='+',choices=[f'TC-{n:02}' for n in range(1,27)])
selected=parser.parse_args().cases or [f'TC-{n:02}' for n in [2,3,4,5,6,16,17,18,19,20,21,22,12,13,14,15,23,24,25,26,1,7,8,9,10,11]]
if len(set(selected))!=len(selected):parser.error('duplicate case IDs')
for name in selected:case(name,globals()['t'+name[-2:]])
summary={'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'execution_tool':'Python urllib + psql; real local PostgreSQL','postman_executed':False,'http_requests':http_count,'assertions':len(checks),'assertions_passed':sum(x['pass'] for x in checks),'assertions_failed':sum(not x['pass'] for x in checks),'case_results':cases,'checks':checks,'requests':requests}
(P/'evidence/phase08/api_runner_retest.json').write_text(json.dumps(summary,indent=2)+'\n')
print('SUMMARY',json.dumps({'http_requests':http_count,'assertions':len(checks),'assertions_passed':summary['assertions_passed'],'assertions_failed':summary['assertions_failed'],'statuses':{s:sum(v['status']==s for v in cases.values()) for s in ['PASS','FAIL','BLOCKED','ERROR','NOT RUN']}}),flush=True)
raise SystemExit(outcome_exit_code([v['status'] for v in cases.values()],len(selected)))
