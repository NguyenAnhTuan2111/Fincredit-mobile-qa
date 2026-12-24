#!/usr/bin/env python3
"""Offline controlled checks; no API/database calls and no historical evidence writes."""
import ast, json, pathlib, re, subprocess, sys, urllib.request, urllib.error
from runner_status import outcome_exit_code
P=pathlib.Path(__file__).resolve().parents[1]
source=(P/'api-testing/run_api_tests.py').read_text(); tree=ast.parse(source)
nodes=[x for x in tree.body if isinstance(x,(ast.FunctionDef,ast.ClassDef)) and x.name in ('Failure','Blocked','check','case')]
ns={'checks':[],'cases':{},'current':'SETUP','http_count':0}
exec(compile(ast.Module(body=nodes,type_ignores=[]),'runner-extract','exec'),ns)
def fail():ns['check'](False,'controlled mismatch',3,4)
def blocked():raise ns['Blocked']('controlled prerequisite')
def error():raise ValueError('controlled runner error')
for label,fn in [('PASS',lambda:None),('FAIL',fail),('BLOCKED',blocked),('ERROR',error)]:ns['case'](label,fn)
assert {k:v['status'] for k,v in ns['cases'].items()}=={x:x for x in ('PASS','FAIL','BLOCKED','ERROR')}
assert ns['checks'][0]['actual']==3 and ns['checks'][0]['expected']==4
results=[]
for name,statuses,n,expected in [('pass',['PASS'],1,0),('failed',['FAIL'],1,1),('blocked',['BLOCKED'],1,1),('error',['ERROR'],1,1),('missing',['PASS'],2,1),('empty',[],0,1)]:
 code='from runner_status import outcome_exit_code;raise SystemExit(outcome_exit_code('+repr(statuses)+','+str(n)+'))'
 got=subprocess.run([sys.executable,'-c',code],cwd=P/'api-testing',capture_output=True).returncode
 assert got==expected
 results.append({'check':name,'actual_exit':got,'expected_exit':expected,'pass':True})
for path in (P/'api-testing/run_api_tests.py',P/'database-testing/run_concurrency_tests.py',P/'api-testing/run_phase08.py'):
 t=ast.parse(path.read_text()); assert any(isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='outcome_exit_code' for x in ast.walk(t))
results.append({'check':'case classifications and mismatch expected/actual','pass':True})
results.append({'check':'all three runners use shared fail-closed aggregation','pass':True})
advanced=ast.parse((P/'api-testing/run_phase08.py').read_text());req_node=next(x for x in advanced.body if isinstance(x,ast.FunctionDef) and x.name=='req')
class FakeResponse:
 status=200;headers={}
 def read(self):return b'{"success":true,"data":{"token":"secret","accessToken":"secret","refresh_token":"secret","user_id":42}}'
 def __enter__(self):return self
 def __exit__(self,*args):pass
class FakeOpener:
 def __init__(self):self.urls=[]
 def open(self,request,timeout):self.urls.append(request.full_url);return FakeResponse()
fake=FakeOpener();saved=[];route={'BASE':'http://127.0.0.1:3000/api/v1','opener':fake,'urllib':urllib,'json':json,'re':re,'record':lambda *a,**k:saved.append(k)}
exec(compile(ast.Module(body=[req_node],type_ignores=[]),'routing-check','exec'),route)
route['req']('GET','/health');route['BASE']='http://127.0.0.1:3101/api/v1';route['req']('GET','/health')
assert fake.urls==['http://127.0.0.1:3000/api/v1/health','http://127.0.0.1:3101/api/v1/health']
results.append({'check':'advanced runner uses current isolated backend dynamically','pass':True})
assert all(x['response']['data']=={'user_id':42} for x in saved)
results.append({'check':'token aliases removed from captured response evidence','pass':True})
(P/'evidence/phase08/harness_checks.json').write_text(json.dumps(results,indent=2)+'\n')
print('Controlled harness checks:',len(results),'passed:',len(results))
