#!/usr/bin/env python3
"""Structural and consistency checks; this does not execute Postman requests."""
import csv, json, pathlib, re, subprocess, xml.etree.ElementTree as ET, zipfile, collections
P=pathlib.Path(__file__).resolve().parents[1];M=P/'manual-testing';A=P/'api-testing';failures=[]
def check(ok,msg):
 if not ok:failures.append(msg)
def read(p):
 with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
f=read(M/'functional_test_cases.csv');m=read(M/'mobile_test_cases.csv');rtm=read(M/'RTM.csv');bugs=read(M/'bug_reports.csv');results=read(A/'api_execution_results.csv')
run=json.loads((P/'evidence/phase04/api_run_sanitized.json').read_text());db=json.loads((P/'evidence/phase04/database_assertions_sanitized.json').read_text())
ids=[x['Test Case ID'] for x in f+m];check(len(ids)==34 and len(set(ids))==34,'unique test IDs/count')
advanced=M/'advanced_test_results.csv';advanced_ids={x['Scenario ID'] for x in read(advanced)} if advanced.exists() else set()
valid={'PASS','FAIL','BLOCKED','NOT RUN'}
for x in f+m:
 check(x['Status'] in valid,'invalid status '+x['Test Case ID'])
 if x['Status']=='PASS':check(bool(x['Evidence Reference']) and bool(x['Actual Result']),'PASS evidence/result '+x['Test Case ID'])
 if x['Status']=='FAIL':check(bool(x['Actual Result']),'FAIL actual '+x['Test Case ID'])
for b in bugs:
 check(b['Linked Test Case ID'] in set(ids)|advanced_ids and b['Actual Result'] and b['Evidence Reference'],'defect lacks real case/actual/evidence')
check(len(results)==26 and len({x['Test Case ID'] for x in results})==26,'API result case count')
for r in results:
 check(r['Test Case ID'] in run['case_results'] and r['Status']==run['case_results'][r['Test Case ID']]['status'],'case result mismatch '+r['Test Case ID'])
check(len(run['requests'])==run['http_requests']==sum(int(x['HTTP requests']) for x in results),'HTTP request count')
check(len(run['checks'])==run['assertions']==sum(int(x['Assertions']) for x in results),'assertion count')
check(sum(int(x['Assertions failed']) for x in results)==run['assertions_failed'],'failure count')
check(db['assertions']==8 and db['passed']+db['failed']==8,'DB assertion counts')
state={x['Test Case ID']:x['Status'] for x in f+m}
for r in rtm:
 linked=[x.strip() for x in r['Test Case IDs'].split(';') if x.strip()];check(set(linked)<=set(ids) and linked,'RTM references '+r['Business Rule ID'])
 expected={x['Test Case ID'] for x in f+m if r['Business Rule ID'] in x['Business Rule ID'].split(';')};check(set(linked)==expected,'RTM case links '+r['Business Rule ID'])
 st=[state[x] for x in linked];done=sum(x in ('PASS','FAIL') for x in st);coverage='FULLY EXECUTED' if done==len(st) else 'PARTIALLY EXECUTED' if done else 'NOT EXECUTED';check(r['Execution coverage']==coverage,'RTM coverage '+r['Business Rule ID'])
 check(r['Execution status'] in valid,'RTM invalid status')
# Workbook comparison with the four authoritative CSVs.
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(M/'test_design.xlsx') as z:
 check(z.testzip() is None,'workbook ZIP integrity')
 for i,name in [(2,'functional_test_cases.csv'),(3,'mobile_test_cases.csv'),(4,'RTM.csv'),(5,'bug_reports.csv')]:
  root=ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'))
  check(root.find('x:sheetViews/x:sheetView/x:pane',ns) is not None and root.find('x:autoFilter',ns) is not None,'workbook presentation '+name)
  with (M/name).open(newline='',encoding='utf-8') as ff: cr=list(csv.reader(ff))
  xr=[]
  for row in root.findall('x:sheetData/x:row',ns):
   v=['']*len(cr[0])
   for c in row.findall('x:c',ns):
    a=re.match(r'[A-Z]+',c.attrib['r']).group();n=0
    for ch in a:n=n*26+ord(ch)-64
    v[n-1]=c.findtext('x:is/x:t',default='',namespaces=ns)
   xr.append(v)
  check(cr==xr,'CSV/workbook mismatch '+name)
collection=json.loads((A/'FINCREDIT.postman_collection.json').read_text());env=json.loads((A/'local.environment.example.json').read_text())
check(collection.get('info',{}).get('schema','').endswith('/collection/v2.1.0/collection.json'),'Postman version metadata')
folders=collection.get('item',[]);check(len(folders)==8,'Postman folder count')
names={x['key'] for x in collection.get('variable',[])}|{x['key'] for x in env.get('values',[])}
required={'base_url','root_url','user_a_email','user_a_password','user_b_email','user_b_password','access_token_a','access_token_b','loan_id','asset_id','schedule_id','session_id','idempotency_key'}
check(required<=names,'missing collection/environment variable')
items=[r for fdr in folders for r in fdr.get('item',[])];check(len(items)==31,'collection request count')
inv=(P/'docs/api_inventory.md').read_text();routes=re.findall(r'^\| (GET|POST|PUT|PATCH|DELETE) \| `([^`]+)`',inv,re.M)
def route_ok(method,url):
 if url=='{{root_url}}/health':return method=='GET'
 if not url.startswith('{{base_url}}/'):return False
 path=url[len('{{base_url}}'):].split('?')[0]
 for rm,rp in routes:
  if rm==method and re.match('^'+re.sub(r':[A-Za-z][A-Za-z0-9]*',r'[^/]+',rp.rstrip('/'))+'$',path.rstrip('/')):return True
 return False
scripts=[]
for item in items:
 r=item.get('request',{});url=r.get('url','');check(isinstance(url,str) and route_ok(r.get('method'),url),'unknown/nonlocal collection URL '+item.get('name',''))
 tests=[e for e in item.get('event',[]) if e.get('listen')=='test'];check(bool(tests),'no tests '+item['name'])
 for event in tests:
  js='\n'.join(event['script']['exec']);check(js.count('pm.test(')>=3,'weak test assertions '+item['name']);scripts.append((item['name'],js))
 for v in re.findall(r'{{([^{}]+)}}',json.dumps(r)):check(v in names,'undefined variable '+v)
for e in collection.get('event',[]):scripts.append(('collection prerequest','\n'.join(e['script']['exec'])))
for name,js in scripts:
 result=subprocess.run(['node','--check','-'],input=js,text=True,capture_output=True,timeout=5)
 check(result.returncode==0,'JavaScript syntax '+name)
for value in env.get('values',[]):
 if any(x in value['key'].lower() for x in ('password','access_token','credit_token')):check(value.get('value')=='','nonempty private environment value '+value['key'])
for val in collection.get('variable',[]):
 if any(x in val['key'].lower() for x in ('password','access_token','credit_token')):check(val.get('value')=='','nonempty private collection value '+val['key'])
for path in list(A.glob('*.json'))+list((P/'evidence/phase04').glob('*.json')):
 text=path.read_text();check(not re.search(r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.',text),'possible JWT in '+path.name)
 check(not re.search(r'https?://(?:fincredit\.|fincredit-api-)',text),'production target in '+path.name)
print('Functional statuses:',dict(collections.Counter(x['Status'] for x in f)))
print('Mobile statuses:',dict(collections.Counter(x['Status'] for x in m)))
print('RTM coverage:',dict(collections.Counter(x['Execution coverage'] for x in rtm)))
print('HTTP runner:',run['http_requests'],'assertions:',run['assertions'],'failed:',run['assertions_failed'],'DB assertions:',db['assertions'],'failed:',db['failed'])
print('Postman collection: folders',len(folders),'requests',len(items),'scripts syntax checked',len(scripts),'not executed')
print('Structural failures:',len(failures))
for x in failures:print('FAIL:',x)
raise SystemExit(1 if failures else 0)
