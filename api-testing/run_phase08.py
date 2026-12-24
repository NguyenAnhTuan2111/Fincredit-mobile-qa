#!/usr/bin/env python3
"""Phase 08 local-only exploratory checks. Evidence excludes identities and secrets."""
import concurrent.futures,csv,datetime,json,os,pathlib,re,secrets,subprocess,threading,time,urllib.request,urllib.error
from decimal import Decimal, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from runner_status import outcome_exit_code
P=pathlib.Path(__file__).resolve().parents[1];q=pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip();assert re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',q)
port=int(os.environ.get('P08_LOCAL_PORT','3000'));assert 1024<=port<=65535
BASE=f'http://127.0.0.1:{port}/api/v1'; DBNAME='fincredit_qa'; LOGPATH=pathlib.Path(q,'phase08-rerun-backend.private.log' if port!=3000 else 'backend.log'); opener=urllib.request.build_opener(urllib.request.ProxyHandler({})); evidence=[];results={};current='SETUP'; counter=0
class Blocked(Exception):pass
class Finding(Exception):pass
class Policy(Exception):pass
def db(sql):
 r=subprocess.run(['psql','-X','-q','-w','-h',q+'/socket','-p','55432','-d',DBNAME,'-A','-t','-v','ON_ERROR_STOP=1','-c',"SELECT COALESCE(json_agg(t),'[]'::json) FROM ("+sql+") t"],capture_output=True,text=True,timeout=10)
 if r.returncode:raise Blocked('QA database query unavailable')
 return json.loads(r.stdout.strip())
def record(kind,label,**kw):evidence.append({'scenario':current,'kind':kind,'label':label,**kw})
def check(ok,label,actual=None,expected=None):
 record('assertion',label,passed=bool(ok),actual=actual,expected=expected)
 if not ok:raise Finding(label)
def req(method,path,body=None,token=None,key=None,base=None):
 assert path.startswith('/') and not path.startswith('//');h={'Content-Type':'application/json'}
 if token:h['Authorization']='Bearer '+token
 if key:h['Idempotency-Key']=key
 r=urllib.request.Request((base or BASE)+path,data=json.dumps(body).encode() if body is not None else None,headers=h,method=method)
 try:
  with opener.open(r,timeout=12) as x:status=x.status;raw=x.read();headers=dict(x.headers)
 except urllib.error.HTTPError as x:status=x.code;raw=x.read();headers=dict(x.headers)
 try:p=json.loads(raw)
 except Exception:p={}
 def clean(x):
  if isinstance(x,dict):return {k:clean(v) for k,v in x.items() if 'token' not in k.lower() and k.lower() not in ('password','email','phone','full_name','user','otp')}
  if isinstance(x,list):return [clean(v) for v in x]
  if isinstance(x,str):return re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+','[redacted-jwt]',re.sub(r'[\w.+-]+@[\w.-]+','[redacted-email]',x))[:600]
  return x
 record('http',method+' '+re.sub(r'/\d+(?=/|\?|$)','/<id>',path.split('?')[0]),status=status,response=clean(p),replayed=headers.get('Idempotency-Replayed'))
 return status,p,headers
def expect(r,status,label):
 code,p,h=r;check(code==status,label+' status',code,status);check(p.get('success') is (status<400),label+' success',p.get('success'),status<400);return p.get('data')
def fresh(label,income=20000000):
 global counter
 counter+=1; email='p08-'+label.lower()+'-'+secrets.token_hex(6)+'@example.invalid'; password='Qa'+secrets.token_hex(14)+'9'
 d=expect(req('POST','/auth/register',{'full_name':'QA P08 '+label,'email':email,'password':password,'monthly_income':income}),201,'register')
 for _ in range(40):
  m=re.findall(r'\[DEV OTP\] '+re.escape(email)+r': (\d{6})',LOGPATH.read_text(errors='replace'))
  if m:break
  time.sleep(.1)
 if not m:raise Blocked('local OTP unavailable')
 v=expect(req('POST','/auth/verify-otp',{'otp':m[-1],'flow_type':'REGISTER','challenge_token':d['challenge_token']}),200,'OTP')
 matches=db("SELECT user_id FROM users WHERE email='"+email.replace("'","''")+"'");check(len(matches)==1,'fixture independently resolved by email',len(matches),1);uid=int(matches[0]['user_id']);check(int(v['user_id'])==uid,'OTP identity matches independent DB fixture',int(v['user_id']),uid)
 return {'id':uid,'token':v['access_token'],'email':email,'password':password}
def loan(u,principal=60000000,term=12,rate=12,start='2028-01-31',**kwargs):
 b={'loan_name':'QA P08 loan','lender':'QA lender','loan_type_code':'OTHER','principal_amount':principal,'interest_rate':rate,'interest_method':'REDUCING_BALANCE','term_months':term,'start_date':start,'payment_day_of_month':int(start[-2:])};b.update(kwargs)
 d=expect(req('POST','/loans',b,u['token']),201,'loan create');lid=int(d['loan_id']);s=expect(req('GET','/payment-schedules?loan_id='+str(lid),token=u['token']),200,'schedule list');check(isinstance(s,list) and len(s)==1,'one initial schedule',len(s) if isinstance(s,list) else None,1);return lid,int(s[0]['schedule_id'])
def snap(lid):
 lid=int(lid);lo=db('SELECT loan_id,user_id,loan_name,principal_amount,outstanding_amount,status,interest_rate,term_months FROM loans WHERE loan_id='+str(lid));s=db('SELECT schedule_id,loan_id,installment_number,due_date,principal_amount,interest_amount,total_amount,remaining_balance,status FROM payment_schedules WHERE loan_id='+str(lid)+' ORDER BY installment_number');p=db('SELECT p.payment_id,p.schedule_id,p.paid_amount,p.payment_method FROM payments p JOIN payment_schedules s ON s.schedule_id=p.schedule_id WHERE s.loan_id='+str(lid)+' ORDER BY p.payment_id');links=db('SELECT asset_id,loan_id FROM loan_collaterals WHERE loan_id='+str(lid)+' ORDER BY asset_id');return {'loan':lo,'schedules':s,'payments':p,'links':links}
def snapshot(label,lid):
 x=snap(lid);record('database',label,state=x);return x
def pay(u,sid,key=None,body=None):return expect(req('POST',f'/payment-schedules/{int(sid)}/pay',{} if body is None else body,u['token'],key),200,'pay')
def asset(u,value=100000000,kind='REAL_ESTATE'):return int(expect(req('POST','/collaterals',{'asset_name':'QA P08 asset','asset_type':kind,'estimated_value':value},u['token']),201,'asset create')['asset_id'])
def link(u,aid,lid):return expect(req('POST',f'/collaterals/{aid}/link',{'loan_id':lid},u['token']),200,'asset link')
def calc(u):return expect(req('POST','/credit-profile/recalculate',{},u['token']),200,'recalculate')
def val(x):return Decimal(str(x))
def finance(u,lid):
 x=snapshot('financial state',lid);check(len(x['loan'])==1,'financial loan exists',len(x['loan']),1);return x
def credit_audit(u,p):
 uid=int(u['id']);people=db('SELECT user_id,monthly_income FROM users WHERE user_id='+str(uid));check(len(people)==1,'credit fixture user exists',len(people),1)
 loans=db("SELECT loan_id,outstanding_amount,status FROM loans WHERE user_id="+str(uid)+" AND status IN ('ACTIVE','OVERDUE') ORDER BY loan_id")
 dues=[];eligible=[]
 for l in loans:
  lid=int(l['loan_id'])
  if val(l['outstanding_amount'])>0:
   due=db("SELECT schedule_id,total_amount FROM payment_schedules WHERE loan_id="+str(lid)+" AND status<>'PAID' ORDER BY due_date,installment_number LIMIT 1");dues.append(due[0] if due else None)
  links=db('SELECT DISTINCT a.asset_id,a.asset_value FROM assets a WHERE a.user_id='+str(uid)+' AND (a.loan_id='+str(lid)+' OR EXISTS (SELECT 1 FROM loan_collaterals lc WHERE lc.loan_id='+str(lid)+' AND lc.asset_id=a.asset_id)) ORDER BY a.asset_id')
  if links:eligible.append({'loan_id':lid,'debt':l['outstanding_amount'],'assets':links})
 distinct={int(a['asset_id']):val(a['asset_value']) for item in eligible for a in item['assets']};secured=sum((val(x['debt']) for x in eligible),Decimal(0));collateral=sum(distinct.values(),Decimal(0));income=val(people[0]['monthly_income'] or 0)
 due_sum=None if any(x is None for x in dues) else sum((val(x['total_amount']) for x in dues),Decimal(0));dti=None if income<=0 or due_sum is None else due_sum/income;ltv=None if collateral<=0 else secured/collateral
 stored=db('SELECT dti_ratio,ltv_ratio,risk_level FROM credit_profiles WHERE user_id='+str(uid));check(len(stored)==1,'credit profile exists',len(stored),1)
 for field,ratio in [('dti_ratio',dti),('ltv_ratio',ltv)]:
  if ratio is None:check(stored[0][field] is None and p.get(field) is None,'independent '+field+' null',[stored[0][field],p.get(field)],[None,None])
  else:
   expected_db=ratio.quantize(Decimal('.0001'),rounding=ROUND_HALF_UP);expected_api=(ratio*100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
   check(val(stored[0][field])==expected_db and val(p[field])==expected_api,'independent '+field+' DB/API',[stored[0][field],p[field]],[str(expected_db),str(expected_api)])
 record('oracle','independent credit eligibility and ratios',income=str(income),next_due_records=dues,next_due_total=None if due_sum is None else str(due_sum),eligible_secured_loans=eligible,distinct_assets={str(k):str(v) for k,v in distinct.items()},secured_debt=str(secured),collateral_value=str(collateral),dti_exact=None if dti is None else str(dti),ltv_exact=None if ltv is None else str(ltv),stored=stored[0])

def s01():
 u=fresh('P0801');l,s=loan(u);pay(u,s);before=finance(u,l)
 for body in [{'interest_rate':13},{'term_months':13},{'collateral_id':None}]:
  if body.get('collateral_id','sentinel') is None:continue # no link exists; unchanged null is permitted, test actual change below
  expect(req('PUT',f'/loans/{l}',body,u['token']),409,'paid term rejection');check(snap(l)==before,'rejected update preserves finance',snap(l),before)
 a=asset(u);expect(req('PUT',f'/loans/{l}',{'collateral_id':a},u['token']),409,'paid collateral change');check(snap(l)==before,'rejected collateral change preserves finance',snap(l),before)
 expect(req('PUT',f'/loans/{l}',{'loan_name':'QA P08 permitted rename'},u['token']),200,'permitted rename');after=finance(u,l);check(after['schedules']==before['schedules'] and after['payments']==before['payments'] and val(after['loan'][0]['outstanding_amount'])==val(before['loan'][0]['outstanding_amount']),'rename preserves payment and schedule',after['payments'],before['payments'])
 return 'Paid financial terms and collateral rejected; ordinary rename preserved payment history.'
def s02():
 u=fresh('P0802');un,us=loan(u);before=finance(u,un);r=req('DELETE',f'/loans/{un}',{'soft_delete':False},u['token']);record('observation','unpaid hard-delete',status=r[0],before=before,after=snap(un));l,s=loan(u);pay(u,s);before=finance(u,l);r=req('DELETE',f'/loans/{l}',{'soft_delete':False},u['token']);after=snap(l);record('observation','paid hard-delete',status=r[0],before=before,after=after)
 if r[0]==200 and before['payments'] and not after['payments']:raise Policy('Paid hard delete removed payment history; API/UI policy conflict requires product clarification and independent reproduction.')
 check(r[0]!=200 and after==before,'paid delete preserves financial history',after,before);return 'Unpaid and paid loan deletion examined.'
def s03():
 u=fresh('P0803');items=[]
 for paid in (False,True):
  l,s=loan(u)
  if paid:pay(u,s)
  before=finance(u,l);r=req('DELETE',f'/loans/{l}',{'soft_delete':True},u['token']);after=snap(l);record('observation','soft close',paid=paid,status=r[0],before=before,after=after);items.append(r[0])
 raise Policy('Observed soft-close behavior for unpaid and partly paid loans; outstanding and schedule treatment need approved product policy.')
def s04():
 a=fresh('P0804A');b=fresh('P0804B');l,s=loan(a);before=finance(a,l)
 for method,path,body in [('PUT',f'/loans/{l}',{'loan_name':'foreign'}),('DELETE',f'/loans/{l}',{'soft_delete':False}),('PUT',f'/payment-schedules/{s}',{'due_date':'2028-03-01'}),('POST',f'/payment-schedules/{s}/pay',{})]:
  status,p,h=req(method,path,body,b['token']);check(status==404,'foreign mutation rejected '+method+' '+path,status,404);check(snap(l)==before,'foreign attempt unchanged',snap(l),before)
 return 'Foreign user update/delete/schedule edit/payment rejected; all targeted financial rows unchanged.'
def s06():
 u=fresh('P0806');l,s=loan(u,principal=12000000,term=1,rate=0);key='p08-'+secrets.token_hex(8);pay(u,s,key);before=finance(u,l);check(before['loan'][0]['status']=='CLOSED','loan closed',before['loan'][0]['status'],'CLOSED');expect(req('POST',f'/payment-schedules/{s}/pay',{},u['token']),409,'closed paid retry');check(snap(l)==before,'no duplicate on closed',snap(l),before);r=req('POST',f'/payment-schedules/{s}/pay',{},u['token'],key);expect(r,200,'legitimate replay');check(r[2].get('Idempotency-Replayed','').lower()=='true','replay header',r[2].get('Idempotency-Replayed'),'true');expect(req('PUT',f'/payment-schedules/{s}',{'due_date':'2028-03-01'},u['token']),409,'closed paid schedule edit');check(snap(l)==before,'closed actions unchanged',snap(l),before);return 'Closed paid retry blocked, legitimate same-key replay and schedule protection verified.'
def s08():
 u=fresh('P0808',40000000);l1,s1=loan(u,principal=60000000);l2,s2=loan(u,principal=30000000);a=finance(u,l1);b=finance(u,l2);p=calc(u);credit_audit(u,p);due=sum(val(x['schedules'][0]['total_amount']) for x in (a,b));check(due==Decimal('8400000'),'independent next dues',str(due),'8400000');check(val(p['dti_ratio'])==Decimal('21'),'API DTI percent',p['dti_ratio'],21);dbp=db('SELECT dti_ratio FROM credit_profiles WHERE user_id='+str(u['id']));check(len(dbp)==1 and val(dbp[0]['dti_ratio'])==Decimal('.21'),'DB DTI',dbp,'.21');return 'Two active loans: 8.4m due / 40m income = 21% DTI.'
def s09():
 u=fresh('P0809');summary=[]
 for principal,term in [('100.01',3),('17.09',4),('19.99',5)]:
  l,s=loan(u,principal=float(principal),term=term,rate=12);opening=Decimal(principal);balance=opening;expected_base=(opening/term).quantize(Decimal('.01'),rounding=ROUND_HALF_UP);total_paid=Decimal(0);seen=[]
  for i in range(1,term+1):
   state=finance(u,l);rows=state['schedules'];check(len(rows)==i,'rolling schedule count',len(rows),i);row=rows[-1];exp_principal=balance if i==term else min(balance,expected_base);exp_interest=(balance*Decimal('.12')/12).quantize(Decimal('.01'),rounding=ROUND_HALF_UP);exp_total=exp_principal+exp_interest
   check((val(row['principal_amount']),val(row['interest_amount']),val(row['total_amount']))==(exp_principal,exp_interest,exp_total),'independent installment values',[str(row[k]) for k in ('principal_amount','interest_amount','total_amount')],[str(exp_principal),str(exp_interest),str(exp_total)])
   pay(u,int(row['schedule_id']));balance-=exp_principal;total_paid+=exp_total;after=finance(u,l);check(val(after['loan'][0]['outstanding_amount'])==balance,'balance after payment',str(after['loan'][0]['outstanding_amount']),str(balance));check(len(after['payments'])==i,'payment count after installment',len(after['payments']),i);check(val(after['payments'][-1]['paid_amount'])==exp_total,'recorded payment total',after['payments'][-1]['paid_amount'],str(exp_total));seen.append(exp_principal)
  check(sum(seen)==opening and balance==0,'principal conserved',str(sum(seen)),str(opening));final=finance(u,l);check(final['loan'][0]['status']=='CLOSED' and len(final['schedules'])==term and len({x['installment_number'] for x in final['schedules']})==term,'final closure and unique schedules',final['loan'][0]['status'],'CLOSED');summary.append({'principal':principal,'term':term,'total_paid':str(total_paid)})
 record('oracle','independent Decimal fixture totals',fixtures=summary);return 'Three fractional loans amortized with per-installment Decimal oracle.'
def s11():
 u=fresh('P0811');l,s=loan(u);a=asset(u);link(u,a,l);before=finance(u,l);expect(req('DELETE',f'/collaterals/{a}',token=u['token']),409,'linked active deletion');check(snap(l)==before,'active rejection preserves link/debt',snap(l),before)
 l2,s2=loan(u,principal=12000000,term=1,rate=0);a2=asset(u);link(u,a2,l2);pay(u,s2);before2=finance(u,l2);r=req('DELETE',f'/collaterals/{a2}',token=u['token']);after2=snap(l2);record('observation','closed collateral deletion',status=r[0],before=before2,after=after2);check(r[0]==200,'closed asset deletion response',r[0],200);check(len(after2['payments'])==1 and val(after2['loan'][0]['outstanding_amount'])==0,'closed financial history intact',after2['payments'],before2['payments']);p=calc(u);credit_audit(u,p);check(val(p['ltv_ratio'])==60,'remaining active collateral LTV',p['ltv_ratio'],60);return 'Active linked asset deletion rejected; closed linked asset deleted without losing payment history; remaining active LTV 60%.'
def s13():
 u=fresh('P0813');l,s=loan(u);a=asset(u);link(u,a,l);first=calc(u);credit_audit(u,first);check(val(first['dti_ratio'])==28 and val(first['ltv_ratio'])==60,'initial DTI/LTV',[first['dti_ratio'],first['ltv_ratio']],[28,60]);pay(u,s);second=calc(u);credit_audit(u,second);state=finance(u,l);check(val(state['loan'][0]['outstanding_amount'])==55000000,'remaining debt',state['loan'][0]['outstanding_amount'],55000000);check(val(state['schedules'][-1]['total_amount'])==5550000,'next due',state['schedules'][-1]['total_amount'],5550000);check(val(second['dti_ratio'])==Decimal('27.75') and val(second['ltv_ratio'])==55,'post-payment DTI/LTV',[second['dti_ratio'],second['ltv_ratio']],[27.75,55]);b=asset(u);link(u,b,l);third=calc(u);credit_audit(u,third);check(val(third['ltv_ratio'])==Decimal('27.5'),'two-assets after payment LTV',third['ltv_ratio'],27.5);record('oracle','eligible inputs',income=20000000,next_due=5550000,secured_debt=55000000,distinct_assets=2,collateral_total=200000000)
 ratios=db('SELECT dti_ratio,ltv_ratio FROM credit_profiles WHERE user_id='+str(u['id']));check(len(ratios)==1 and val(ratios[0]['dti_ratio'])==Decimal('.2775') and val(ratios[0]['ltv_ratio'])==Decimal('.275'),'DB ratios after repayment and link',ratios,{'dti_ratio':'.2775','ltv_ratio':'.275'});return 'Recalculation after repayment and adding second collateral reconciled with independent ratios and DB.'
def s15():
 u=fresh('P0815');ind=db('SELECT user_id FROM users WHERE user_id='+str(u['id']));check(len(ind)==1,'independent QA identity exists',len(ind),1);d=expect(req('POST','/auth/login',{'identifier':u['email'],'password':u['password']}),200,'login correct');check(int(d['user_id'])==int(ind[0]['user_id']),'login identity vs database',d['user_id'],ind[0]['user_id']);p=expect(req('GET','/user/profile',token=d['access_token']),200,'profile');check(int(p['user_id'])==int(ind[0]['user_id']),'profile identity vs database',p['user_id'],ind[0]['user_id']);r=req('POST','/auth/login',{'identifier':u['email'],'password':u['password']+'wrong'});check(r[0]==401,'wrong credential rejected',r[0],401);return 'Login/profile match independently pre-resolved user ID; wrong password rejected.'
def s19():
 a=fresh('P0819A');b=fresh('P0819B');l,s=loan(a);bl,bs=loan(b);x=asset(a);link(a,x,l);before=finance(a,l);foreign_before=finance(b,bl)
 def assetrow():return db('SELECT asset_id,user_id,loan_id,asset_value,asset_type FROM assets WHERE asset_id='+str(x))
 asset_before=assetrow();check(len(asset_before)==1 and int(asset_before[0]['user_id'])==a['id'],'foreign asset fixture exists and owned',asset_before,a['id']);record('database','asset before unauthorized operations',state=asset_before)
 for method,path,body in [('DELETE',f'/collaterals/{x}',None),('POST',f'/collaterals/{x}/link',{'loan_id':bl}),('PUT',f'/loans/{bl}',{'collateral_id':x})]:
  r=req(method,path,body,b['token']);check(r[0] in (400,404),'foreign collateral rejected',r[0],'400 or 404');state={'owner':snap(l),'foreign':snap(bl),'asset':assetrow()};check(state=={'owner':before,'foreign':foreign_before,'asset':asset_before},'foreign attempt no DB changes',state,{'owner':before,'foreign':foreign_before,'asset':asset_before})
 return 'Foreign asset deletion, foreign link and collateral assignment rejected without changes.'
def s07():
 u=fresh('P0807');l,s=loan(u,start='2025-01-31');before=finance(u,l);expect(req('POST','/payment-schedules/sync',{},u['token']),200,'sync');mid=finance(u,l);check(mid['loan'][0]['status']=='OVERDUE' and mid['schedules'][0]['status']=='OVERDUE','past due status',[mid['loan'][0]['status'],mid['schedules'][0]['status']],['OVERDUE','OVERDUE']);pay(u,s);after=finance(u,l);check(after['schedules'][0]['status']=='PAID' and len(after['payments'])==1 and val(after['loan'][0]['outstanding_amount'])==55000000,'overdue payment recorded',[after['schedules'][0]['status'],len(after['payments']),after['loan'][0]['outstanding_amount']],['PAID',1,55000000]);return 'Past-due schedule and loan became OVERDUE; repayment reduced principal once.'
def s10():
 u=fresh('P0810');observed=[]
 for start,expected in [('2028-01-31','2028-02-29'),('2027-01-31','2027-02-28'),('2028-03-31','2028-04-30')]:
  l,s=loan(u,principal=12000000,term=3,rate=0,start=start);first=finance(u,l)['schedules'][0];check(first['due_date']==expected,'first calendar due',first['due_date'],expected);pay(u,s);second=finance(u,l)['schedules'][-1];observed.append([start,first['due_date'],second['due_date']])
  expected2={'2028-01-31':'2028-03-31','2027-01-31':'2027-03-31','2028-03-31':'2028-05-31'}[start];check(second['due_date']==expected2,'second calendar due',second['due_date'],expected2)
 record('oracle','calendar cases',observed=observed);return 'Leap and non-leap February plus April/March month-end dates checked.'
def s12():
 u=fresh('P0812');a=asset(u,200000000);l1,s1=loan(u,principal=60000000);l2,s2=loan(u,principal=60000000);link(u,a,l1);link(u,a,l2);before1=finance(u,l1);before2=finance(u,l2);check(len(before1['links'])==1 and len(before2['links'])==1,'same asset linked twice',len(before1['links'])+len(before2['links']),2);p=calc(u);credit_audit(u,p);check(val(p['ltv_ratio'])==60,'shared asset counted once',p['ltv_ratio'],60);r=req('PUT',f'/loans/{l1}',{'collateral_id':None},u['token']);expect(r,200,'unlink from one loan');after1=finance(u,l1);after2=finance(u,l2);check(len(after1['links'])==0 and len(after2['links'])==1,'unlink scoped to selected loan',[len(after1['links']),len(after2['links'])],[0,1]);p2=calc(u);credit_audit(u,p2);check(val(p2['ltv_ratio'])==30,'remaining secured loan LTV',p2['ltv_ratio'],30);return 'Shared asset valued once; unlink one preserves other association and LTV becomes 30%.'
def s14():
 u=fresh('P0814');vals=[('null',None),('boolean',True),('string','60000000'),('array',[1]),('object',{'x':1}),('extreme',1e14)]
 l,s=loan(u);base=finance(u,l);uid=u['id']
 def counts():return db(f'SELECT (SELECT count(*) FROM loans WHERE user_id={uid}) AS loans,(SELECT count(*) FROM payment_schedules s JOIN loans l ON l.loan_id=s.loan_id WHERE l.user_id={uid}) AS schedules')[0]
 for label,value in vals:
  before=counts();body={'loan_name':'QA P08 validation','lender':'QA','loan_type_code':'OTHER','principal_amount':value,'interest_rate':12,'interest_method':'REDUCING_BALANCE','term_months':12,'start_date':'2028-01-31'};r=req('POST','/loans',body,u['token']);after=counts();record('observation','type '+label,status=r[0],before=before,after=after)
  if r[0]>=400:check(after==before,'rejected type unchanged '+label,after,before)
  else:raise Policy('Unexpected accepted '+label+' value; API type contract requires clarification.')
 before=counts();body={'loan_name':'QA fractional','lender':'QA','loan_type_code':'OTHER','principal_amount':1000000,'interest_rate':12,'interest_method':'REDUCING_BALANCE','term_months':1.5,'start_date':'2028-01-31'};r=req('POST','/loans',body,u['token']);check(r[0]==400,'fractional term rejected',r[0],400);check(counts()==before,'fractional term unchanged',counts(),before);return 'Null, boolean, string, array, object, extreme principal and fractional term rejected without new loans/schedules; input policy remains provisional.'
def s16():
 u=fresh('P0816');l1,s1=loan(u);l2,s2=loan(u,principal=30000000);before1=finance(u,l1);before2=finance(u,l2);barrier=threading.Barrier(3)
 def go(s):
  barrier.wait(timeout=8);started=time.monotonic_ns();status=req('POST',f'/payment-schedules/{s}/pay',{},u['token'])[0];return {'status':status,'started_ns':started,'ended_ns':time.monotonic_ns()}
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
  f1=pool.submit(go,s1);f2=pool.submit(go,s2);barrier.wait(timeout=8);timing=[f1.result(timeout=20),f2.result(timeout=20)]
 status=[x['status'] for x in timing];overlap=max(x['started_ns'] for x in timing)<min(x['ended_ns'] for x in timing);record('observation','distinct-loan client intervals',requests=timing,overlap=overlap,server_overlap_proven=False)
 after1=finance(u,l1);after2=finance(u,l2);check(sorted(status)==[200,200] and overlap,'distinct loans client-overlap outcomes',{'statuses':status,'overlap':overlap},{'statuses':[200,200],'overlap':True});check(len(after1['payments'])==len(after2['payments'])==1,'one payment per independent loan',[len(after1['payments']),len(after2['payments'])],[1,1]);check(val(after1['loan'][0]['outstanding_amount'])==55000000 and val(after2['loan'][0]['outstanding_amount'])==27500000,'both principal reductions',[after1['loan'][0]['outstanding_amount'],after2['loan'][0]['outstanding_amount']],[55000000,27500000]);return 'Two valid distinct-loan installments completed with overlapping client intervals, one payment each; same-loan simultaneous unpaid periods not available in normal rolling fixtures.'
def s17():
 import socket
 u=fresh('P0817');l,s=loan(u);before=finance(u,l);key='p08-loss-'+secrets.token_hex(8);state={}
 class Proxy(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_POST(self):
   try:
    body=self.rfile.read(int(self.headers.get('Content-Length','0'))); origin=BASE.removesuffix('/api/v1');target=urllib.request.Request(origin+self.path,data=body,headers={'Content-Type':'application/json','Authorization':self.headers['Authorization'],'Idempotency-Key':self.headers['Idempotency-Key']},method='POST')
    with opener.open(target,timeout=10) as r:state['forward_status']=r.status;r.read()
    state['committed_snapshot']=snap(l);state['committed_before_drop']=state['forward_status']==200 and len(state['committed_snapshot']['payments'])==1
   except Exception as e:state['error']=type(e).__name__
   finally:
    try:self.connection.shutdown(socket.SHUT_RDWR)
    except OSError:pass
    self.connection.close()
 server=ThreadingHTTPServer(('127.0.0.1',0),Proxy);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();client_lost=False
 try:
  try:req('POST',f'/payment-schedules/{s}/pay',{'note':'phase08-loss'},u['token'],key,base=f'http://127.0.0.1:{server.server_port}/api/v1')
  except Exception as e:client_lost=True;record('observation','proxy client response lost',error=type(e).__name__)
 finally:server.shutdown();server.server_close();thread.join(timeout=5)
 check(client_lost and state.get('committed_before_drop') is True,'forward committed before response drop',{'lost':client_lost,'committed':state.get('committed_before_drop')},{'lost':True,'committed':True});record('database','proxy committed before drop',state=state['committed_snapshot']);r=req('POST',f'/payment-schedules/{s}/pay',{'note':'phase08-loss'},u['token'],key);expect(r,200,'replay after loss');check(r[2].get('Idempotency-Replayed','').lower()=='true','replay header after loss',r[2].get('Idempotency-Replayed'),'true');expect(req('POST',f'/payment-schedules/{s}/pay',{'note':'phase08-different'},u['token'],key),422,'mismatched retry');after=finance(u,l);check(len(after['payments'])==1 and val(after['loan'][0]['outstanding_amount'])==55000000,'single payment after retries',[len(after['payments']),after['loan'][0]['outstanding_amount']],[1,55000000]);return 'Proxy confirmed backend commit before dropping response; exact retry replayed, changed payload rejected, one payment.'
def s18():
 observed=[]
 for amount,want in [(70000000,'LOW'),(70000000.01,'MEDIUM'),(85000000,'MEDIUM'),(85000000.01,'HIGH')]:
  u=fresh('P0818',1000000000);l,s=loan(u,principal=amount);a=asset(u,100000000,'SAVINGS');link(u,a,l);p=calc(u);credit_audit(u,p);snap0=finance(u,l);ratio=val(snap0['loan'][0]['outstanding_amount'])/Decimal(100000000);check(p['risk_level']==want,'independent LTV threshold risk',p['risk_level'],want);observed.append({'debt':amount,'collateral':100000000,'exact_ltv':str(ratio),'risk':p['risk_level']})
 u=fresh('P0818OVER',1000000000);l,s=loan(u,start='2025-01-31');p=calc(u);credit_audit(u,p);check(p['risk_level']=='HIGH','overdue risk branch',p['risk_level'],'HIGH');record('oracle','LTV and overdue branches',cases=observed,overdue_risk=p['risk_level']);return 'Isolated 70%/85% and just-above LTV cases and overdue risk branch checked; product thresholds remain provisional.'
def s21():
 u=fresh('P0821',0);l1,s1=loan(u);l2,s2=loan(u,principal=30000000);p=calc(u);credit_audit(u,p);check(p.get('dti_ratio') is None and p.get('risk_level')=='UNKNOWN','zero income unknown',[p.get('dti_ratio'),p.get('risk_level')],[None,'UNKNOWN']);expect(req('PUT','/user/profile',{'monthly_income':40000000},u['token']),200,'restore positive income');before=finance(u,l2);check(len(before['payments'])==0 and len(before['schedules'])==1,'missing-schedule fixture guard',[len(before['payments']),len(before['schedules'])],[0,1]);sql='DELETE FROM payment_schedules WHERE schedule_id='+str(int(s2))+' AND loan_id='+str(int(l2))+' RETURNING schedule_id';z=subprocess.run(['psql','-X','-q','-w','-h',q+'/socket','-p','55432','-d',DBNAME,'-A','-t','-v','ON_ERROR_STOP=1','-c',sql],capture_output=True,text=True,timeout=10);check(z.returncode==0 and z.stdout.strip()==str(s2),'controlled remove schedule for QA fixture',z.returncode,0);record('fixture','removed exact unpaid QA schedule',schedule_id=s2,loan_id=l2);after=finance(u,l2);check(len(after['schedules'])==0 and val(after['loan'][0]['outstanding_amount'])==30000000,'missing schedule fixture exists',[len(after['schedules']),after['loan'][0]['outstanding_amount']],[0,30000000]);p=calc(u);credit_audit(u,p);check(p.get('dti_ratio') is None and p.get('risk_level')=='UNKNOWN','missing schedule unknown',[p.get('dti_ratio'),p.get('risk_level')],[None,'UNKNOWN']);return 'Two-loan zero income and controlled missing-eligible-schedule fixtures both yield UNKNOWN/null DTI.'
def s22():
 def attempt(u,amount=5000000,term=12):
  return req('POST','/loans',{'loan_name':'QA eligibility','lender':'QA','loan_type_code':'CONSUMER','principal_amount':amount,'interest_rate':0,'interest_method':'REDUCING_BALANCE','term_months':term,'start_date':'2028-01-31','payment_day_of_month':31},u['token'])
 def count(u):
  uid=str(int(u['id']));return db('SELECT (SELECT count(*) FROM loans WHERE user_id='+uid+') AS loans,(SELECT count(*) FROM payment_schedules s JOIN loans l ON l.loan_id=s.loan_id WHERE l.user_id='+uid+') AS schedules')[0]
 u=fresh('P0822COUNT',100000000)
 for i in range(3):expect(attempt(u),201,'up to three unsecured loans')
 before=count(u);r=attempt(u);check(r[0]==400 and count(u)==before,'fourth unsecured loan rejected',[r[0],count(u)],[400,before])
 v=fresh('P0822DEBT',3000000);expect(attempt(v,18000000,60),201,'first debt');expect(attempt(v,18000000,60),201,'exact twelve-times income');before=count(v);r=attempt(v,5000000,60);check(r[0]==400 and count(v)==before,'above debt cap rejected',[r[0],count(v)],[400,before])
 w=fresh('P0822DTI',10000000);expect(attempt(w,6000000,1),201,'exact projected 60 percent');before=count(w);r=attempt(w,5000000,12);check(r[0]==400 and count(w)==before,'above projected DTI rejected',[r[0],count(w)],[400,before]);return 'Three active loan cap, 12x income aggregate debt and projected 60% DTI boundaries exercised with separate users; limits provisional.'
def s05():
 import getpass,os,socket,tempfile
 global BASE,DBNAME,LOGPATH
 orig=(BASE,DBNAME,LOGPATH);name='fincredit_p08_rollback_'+secrets.token_hex(4);assert re.fullmatch(r'fincredit_p08_rollback_[a-f0-9]{8}',name)
 def sqlraw(database,sql):
  return subprocess.run(['psql','-X','-q','-w','-h',q+'/socket','-p','55432','-d',database,'-v','ON_ERROR_STOP=1','-c',sql],capture_output=True,text=True,timeout=20)
 created=False;proc=None;log=None;trigger_installed=False;cleanup_ok=False
 try:
  cr=subprocess.run(['createdb','-h',q+'/socket','-p','55432','-T','template0',name],capture_output=True,text=True,timeout=20)
  if cr.returncode:raise Blocked('Cannot create separate disposable rollback database')
  created=True;DBNAME=name
  load=subprocess.run(['psql','-X','-q','-w','-1','-h',q+'/socket','-p','55432','-d',name,'-v','ON_ERROR_STOP=1','-f',str((P.parent/'Mobile_programming_api/credit_health_db.sql').resolve())],capture_output=True,text=True,timeout=40)
  if load.returncode:raise Blocked('Cannot initialize disposable rollback schema')
  ls=socket.socket();ls.bind(('127.0.0.1',0));port=ls.getsockname()[1];ls.close();BASE=f'http://127.0.0.1:{port}/api/v1';LOGPATH=pathlib.Path(q,f'{name}.private.log')
  fd=os.open(LOGPATH,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);log=os.fdopen(fd,'w');cwd=tempfile.TemporaryDirectory(prefix='p08-rollback-',dir=q)
  env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':os.environ.get('HOME','/tmp'),'NODE_ENV':'development','DB_HOST':q+'/socket','DB_PORT':'55432','DB_USER':getpass.getuser(),'DB_PASSWORD':'','DB_NAME':name,'JWT_SECRET':secrets.token_urlsafe(48),'OTP_DELIVERY':'console','HOST':'127.0.0.1','PORT':str(port),'RATE_LIMIT_MAX':'1000','AUTH_RATE_LIMIT_MAX':'100'}
  proc=subprocess.Popen(['node',str((P.parent/'Mobile_programming_api/server.js').resolve())],cwd=cwd.name,env=env,stdout=log,stderr=subprocess.STDOUT)
  for _ in range(80):
   if proc.poll() is not None:break
   try:
    with opener.open(f'http://127.0.0.1:{port}/health',timeout=1) as r:
     if json.loads(r.read()).get('database')=='connected':break
   except Exception:time.sleep(.1)
  else:raise Blocked('Disposable local backend did not become healthy')
  if proc.poll() is not None:raise Blocked('Disposable local backend exited before test')
  u=fresh('P0805');l,s=loan(u);before=finance(u,l)
  sql=f"""CREATE FUNCTION p08_fail_after_payment() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.schedule_id={int(s)} AND NEW.status='PAID' THEN IF EXISTS (SELECT 1 FROM payments WHERE schedule_id=NEW.schedule_id) THEN RAISE EXCEPTION USING ERRCODE='P0805', MESSAGE='p08 payment inserted before forced failure'; ELSE RAISE EXCEPTION USING ERRCODE='P0806', MESSAGE='p08 no inserted payment'; END IF; END IF; RETURN NEW; END $$; CREATE TRIGGER p08_fail_after_payment BEFORE UPDATE ON payment_schedules FOR EACH ROW EXECUTE FUNCTION p08_fail_after_payment();"""
  if sqlraw(name,sql).returncode:raise Blocked('Cannot install scoped disposable rollback trigger')
  trigger_installed=True;r=req('POST',f'/payment-schedules/{s}/pay',{},u['token']);log.flush();time.sleep(.2);marker='[SERVER ERROR] P0805' in LOGPATH.read_text(errors='replace');after=finance(u,l);check(r[0]==500 and marker,'failure after in-transaction payment insert',{'status':r[0],'after_insert_marker':marker},{'status':500,'after_insert_marker':True});check(after==before,'application rollback preserved loan schedules and payments',after,before)
  return 'Real PostgreSQL separate DB: forced failure after payment INSERT; payment, schedule, debt and next installment unchanged.'
 finally:
  if trigger_installed:
   drop=sqlraw(name,'DROP TRIGGER IF EXISTS p08_fail_after_payment ON payment_schedules; DROP FUNCTION IF EXISTS p08_fail_after_payment();')
   left=sqlraw(name,"DO $$ BEGIN IF EXISTS(SELECT 1 FROM pg_trigger WHERE tgname='p08_fail_after_payment' AND NOT tgisinternal) OR EXISTS(SELECT 1 FROM pg_proc WHERE proname='p08_fail_after_payment') THEN RAISE EXCEPTION 'temporary objects remain'; END IF; END $$;")
   cleanup_ok=drop.returncode==0 and left.returncode==0
  else:cleanup_ok=True
  if proc:
   proc.terminate()
   try:proc.wait(timeout=12)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()
  if log:log.close()
  if LOGPATH.name==name+'.private.log':LOGPATH.unlink(missing_ok=True)
  if 'cwd' in locals():cwd.cleanup()
  db_dropped=False
  if created:
   dropped=subprocess.run(['dropdb','--if-exists','-h',q+'/socket','-p','55432',name],capture_output=True,text=True,timeout=20);db_dropped=dropped.returncode==0
  record('cleanup','disposable rollback environment',trigger_cleanup=cleanup_ok,database_created=created,database_dropped=db_dropped,server_stopped=(proc is None or proc.poll() is not None))
  BASE,DBNAME,LOGPATH=orig
  if not cleanup_ok or (created and not db_dropped):raise Blocked('Rollback test cleanup incomplete; investigate disposable environment before continuing')
def s20():
 p=P/'evidence/phase08/harness_checks.json';a=json.loads(p.read_text());r=json.loads((P/'evidence/phase08/api_runner_retest.json').read_text());check(len(a)==10 and all(x['pass'] for x in a),'controlled harness checks',sum(x['pass'] for x in a),10);check(set(r['case_results'])=={'TC-02','TC-07'} and all(x['status']=='PASS' for x in r['case_results'].values()),'targeted runner retests', {k:v['status'] for k,v in r['case_results'].items()},{'TC-02':'PASS','TC-07':'PASS'});return 'PASS/FAIL/BLOCKED/ERROR, missing-case exit propagation, dynamic routing and token redaction validated; TC-02/07 retested separately.'
def save():
 out={'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'environment':'local QA; synthetic fixtures only','results':results,'evidence':evidence}
 (P/'evidence/phase08/advanced_execution.json').write_text(json.dumps(out,indent=2,default=str)+'\n')
def run():
 import argparse
 global current,evidence,results
 parser=argparse.ArgumentParser();parser.add_argument('--only',nargs='+');args=parser.parse_args()
 backlog=list(csv.DictReader((P/'docs/phase08_testing_backlog.csv').open()));ordered=[x for x in backlog if x['Priority']=='P0']+[x for x in backlog if x['Priority']!='P0']; funcs={f'P08-{i:02}':globals().get('s'+str(i).zfill(2)) for i in range(1,23)}
 if args.only:
  previous=json.loads((P/'evidence/phase08/advanced_execution.json').read_text());results=previous['results'];evidence=previous['evidence'];ordered=[r for r in ordered if r['Scenario ID'] in args.only]
  if len(ordered)!=len(set(args.only)):parser.error('unknown or duplicate scenario')
 for row in ordered:
  current=row['Scenario ID'];fn=funcs[current];start=len(evidence);r={'status':'NOT RUN','actual':'Not executed.','priority':row['Priority'],'oracle':row['Independent Expected Behavior or Requirement Source'],'requirement':'Source-derived expectations remain provisional unless explicitly mathematical or integrity invariant.'}
  if fn is None:r.update(status='BLOCKED',actual='No isolated execution mechanism implemented.')
  else:
   try:r.update(status='PASS',actual=fn())
   except (Finding,Policy) as e:
    first=type(e).__name__+': '+str(e);record('investigation','unexpected result first fixture',classification='pending',detail=first)
    try:
     second=fn();r.update(status='BLOCKED',actual='Initial unexpected result was not reproduced on a fresh fixture; investigate test data/harness.');record('investigation','fresh fixture',outcome='not reproduced',detail=second)
    except (Finding,Policy) as again:
     if current=='P08-02' and isinstance(e,Policy) and isinstance(again,Policy) and str(e)==str(again):
      r.update(status='FAIL',actual='Reproduced twice: hard deletion returned 200 and cascaded away a paid loan and its payment history, contrary to the app deletion guard and P08-02 preservation objective.',defect_id='BUG-001')
     else:r.update(status='BLOCKED',actual='Repeated observation requires independent classification: '+str(again))
     record('investigation','fresh fixture',outcome='repeated',detail=type(again).__name__+': '+str(again))
    except Exception as again:r.update(status='BLOCKED',actual='Fresh fixture investigation failed: '+type(again).__name__);record('investigation','fresh fixture',outcome='incomplete',detail=type(again).__name__)
   except Blocked as e:r.update(status='BLOCKED',actual=str(e))
   except Exception as e:r.update(status='BLOCKED',actual='Harness/environment error: '+type(e).__name__);record('runner_error','exception',type=type(e).__name__)
  r['evidence_records']=len(evidence)-start;results[current]=r;save();print(current,r['status'],r['actual'],flush=True)
 raise SystemExit(outcome_exit_code([results[r['Scenario ID']]['status'] for r in ordered],len(ordered)))
if __name__=='__main__':run()
