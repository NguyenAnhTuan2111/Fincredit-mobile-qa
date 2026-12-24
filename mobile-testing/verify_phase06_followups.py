#!/usr/bin/env python3
"""Supplement first run with A owner access and fresh direct DB snapshots at both LTV states."""
import datetime,json,os,pathlib,re,secrets,subprocess,time,urllib.request,urllib.error
from decimal import Decimal
P=pathlib.Path(__file__).resolve().parents[1];qa=pathlib.Path('/tmp/fincredit-phase02-location').read_text().strip()
if not re.fullmatch(r'/tmp/fincredit-qa-[A-Za-z0-9]+',qa):raise SystemExit('Invalid QA directory')
os.umask(0o077);private=pathlib.Path(qa);file=private/'phase06-fixtures.json';fixtures=json.loads(file.read_text());opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));checks=[];requests=[]
def ck(ok,label,actual=None):
 checks.append({'check':label,'pass':bool(ok),'actual':actual})
 if not ok:raise AssertionError(label)
def req(method,path,body=None,token=None):
 h={'Content-Type':'application/json'}
 if token:h['Authorization']='Bearer '+token
 r=urllib.request.Request('http://127.0.0.1:3000/api/v1'+path,data=json.dumps(body).encode() if body is not None else None,headers=h,method=method)
 try:
  with opener.open(r,timeout=8) as z:status=z.status;data=json.load(z)
 except urllib.error.HTTPError as e:status=e.code;data=json.load(e)
 requests.append({'method':method,'path':re.sub(r'/\d+(?=/|\?|$)','/<id>',path.split('?')[0]),'status':status});return status,data
def ok(res,status,label):
 code,d=res;ck(code==status,label+' status',code);ck(d.get('success') is (status<400),label+' success',d.get('success'));return d.get('data')
def db(sql):
 p=subprocess.run(['psql','-X','-q','-w','-h',qa+'/socket','-p','55432','-d','fincredit_qa','-At','-v','ON_ERROR_STOP=1','-c',"SELECT COALESCE(json_agg(t),'[]'::json) FROM ("+sql+") t"],capture_output=True,text=True,timeout=8)
 if p.returncode:raise RuntimeError('DB read failed')
 return json.loads(p.stdout.strip())
def main():
 a=fixtures['ISOLATIONA'];session=ok(req('POST','/auth/login',{'identifier':a['email'],'password':a['password']}),200,'owner login');loan=ok(req('GET',f"/loans/{int(a['loan_id'])}",token=session['access_token']),200,'owner loan');ck(str(loan['loan_id'])==str(a['loan_id']),'owner loan identity')
 email='phase06-creditdirect-'+secrets.token_hex(6)+'@example.invalid';pwd='Qa'+secrets.token_hex(14)+'9';d=ok(req('POST','/auth/register',{'full_name':'QA Mobile CREDITDIRECT','email':email,'password':pwd,'monthly_income':20000000}),201,'credit registration')
 for _ in range(30):
  matches=re.findall(r'\[DEV OTP\] '+re.escape(email)+r': (\d{6})',(private/'backend.log').read_text(errors='replace'))
  if matches:break
  time.sleep(.1)
 if not matches:raise RuntimeError('OTP unavailable')
 v=ok(req('POST','/auth/verify-otp',{'otp':matches[-1],'flow_type':'REGISTER','challenge_token':d['challenge_token']}),200,'credit verification');token=v['access_token'];uid=int(v['user_id']);fixtures['CREDITDIRECT']={'email':email,'password':pwd,'user_id':uid};file.write_text(json.dumps(fixtures,indent=2))
 b={'loan_name':'QA Phase06 CREDITDIRECT','lender':'QA lender','loan_type_code':'OTHER','principal_amount':60000000,'interest_rate':12,'interest_method':'REDUCING_BALANCE','term_months':12,'start_date':'2027-01-31','payment_day_of_month':31}
 loan=ok(req('POST','/loans',b,token),201,'credit loan');lid=int(loan['loan_id']);snap=[];ids=[]
 for i in [1,2]:
  a=ok(req('POST','/collaterals',{'asset_name':'QA direct asset '+str(i),'asset_type':'REAL_ESTATE','estimated_value':100000000},token),201,'credit asset');aid=int(a['asset_id']);ids.append(aid);ok(req('POST',f'/collaterals/{aid}/link',{'loan_id':lid},token),200,'credit asset link');api=ok(req('POST','/credit-profile/recalculate',{},token),200,'credit recalc');expected=60 if i==1 else 30;ck(Decimal(str(api['ltv_ratio']))==expected and Decimal(str(api['dti_ratio']))==28,'credit API ratio '+str(i))
  row=db('SELECT p.dti_ratio,p.ltv_ratio,(SELECT COUNT(DISTINCT lc.asset_id) FROM loan_collaterals lc WHERE lc.loan_id='+str(lid)+') AS n,(SELECT SUM(a.asset_value) FROM assets a JOIN loan_collaterals lc ON lc.asset_id=a.asset_id WHERE lc.loan_id='+str(lid)+') AS total FROM credit_profiles p WHERE p.user_id='+str(uid))[0]
  ck(Decimal(str(row['dti_ratio']))==Decimal('.28') and Decimal(str(row['ltv_ratio']))==Decimal(expected)/100 and row['n']==i and Decimal(str(row['total']))==100000000*i,'credit DB ratio '+str(i));snap.append(row)
 ck(ids[0]!=ids[1],'assets distinct');return {'owner_get':'PASS','credit_first_and_second_db':'PASS','credit_snapshots':snap}
err=None;result={}
try:result=main()
except Exception as e:err={'type':type(e).__name__,'message':str(e)[:140]}
out={'timestamp_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'result':result,'http_requests':len(requests),'requests':requests,'assertions':checks,'failed':sum(not c['pass'] for c in checks),'error':err}
(P/'evidence/phase06/e2e_followup_sanitized.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'result':result,'http_requests':len(requests),'assertions':len(checks),'failed':out['failed'],'error':err}))
if err:raise SystemExit(1)
