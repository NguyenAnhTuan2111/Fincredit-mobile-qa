#!/usr/bin/env python3
"""Portable artifact/publication audit; no application, network or credentials needed."""
import argparse,ast,collections,csv,hashlib,json,pathlib,re,struct,urllib.parse,xml.etree.ElementTree as ET,zipfile
parser=argparse.ArgumentParser();parser.add_argument('--root',type=pathlib.Path,default=pathlib.Path(__file__).resolve().parents[1]);args=parser.parse_args();P=args.root.resolve();checks=[]
def ck(name,condition):checks.append({'check':name,'pass':bool(condition)})
def load(relative):return json.loads((P/relative).read_text())
def csvrows(relative):
 with (P/relative).open(newline='',encoding='utf8') as f:return list(csv.DictReader(f))
manifest=(P/'docs/publication_manifest.txt').read_text().splitlines();ck('sorted unique manifest',manifest==sorted(set(manifest)))
actual={str(f.relative_to(P)) for f in P.rglob('*') if f.is_file() and '.git' not in f.relative_to(P).parts and '__pycache__' not in f.relative_to(P).parts};ck('manifest matches exact candidate set',set(manifest)==actual)
for item in manifest:
 rel=pathlib.PurePosixPath(item);ck('safe public path '+item,not rel.is_absolute() and '..' not in rel.parts and not (P/item).is_symlink() and (P/item).is_file())
 forbidden=(any(x in rel.parts for x in ['node_modules','.git','Mobile_programming','Mobile_programming_api','__pycache__']) or rel.name.startswith(('.env','private_')) or rel.suffix in ['.log','.pid','.pem','.key','.p12','.pfx','.pyc','.apk','.aab'])
 ck('excluded private artifacts '+item,not forbidden)

def acceptable(value):return not value or value.startswith(('{{','<','[')) or value in ['invalid-test-token','invalid-token','invalid-test-bearer']
def json_sensitive(value):
 bad=0
 if isinstance(value,dict):
  for k,v in value.items():
   canonical=re.sub('[^a-z]','',k.lower())
   if canonical in ['token','accesstoken','refreshtoken','jwtsecret','password','ot p'.replace(' ',''),'otpcode','challengetoken','privatekey','clientsecret','servicerolekey'] and isinstance(v,str) and not acceptable(v):bad+=1
   bad+=json_sensitive(v)
  if isinstance(value.get('key'),str) and re.search(r'password|secret|token',value['key'],re.I) and isinstance(value.get('value'),str) and not acceptable(value['value']):bad+=1
 elif isinstance(value,list):bad+=sum(json_sensitive(x) for x in value)
 return bad
patterns={
 'jwt':r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]+',
 'private_key':r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
 'provider_key':r'\b(?:AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|gh[pousr]_[A-Za-z0-9]{30,})\b',
 'operator_home_path':r'/(?:home|Users)/[A-Za-z0-9._-]+/',
 'email_address':r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b',
 'literal_bearer':r'Bearer\s+[A-Za-z0-9_-]{24,}(?:\.[A-Za-z0-9_-]+)*'
}
for relative in manifest:
 file=P/relative
 if file.suffix=='.xlsx':
  with zipfile.ZipFile(file) as z:
   ck('xlsx archive integrity',z.testzip() is None);ck('xlsx no embedded/external payloads',not any(x.startswith(('xl/embeddings/','xl/externalLinks/')) or x.endswith('vbaProject.bin') for x in z.namelist()))
   texts=[z.read(n).decode('utf8') for n in z.namelist() if n.endswith(('.xml','.rels'))]
 elif file.suffix=='.png':
  data=file.read_bytes();ck('PNG signature '+relative,data.startswith(b'\x89PNG\r\n\x1a\n'));offset=8;chunks=[]
  while offset+12<=len(data):
   length=struct.unpack('>I',data[offset:offset+4])[0];chunks.append(data[offset+4:offset+8]);offset+=12+length
  ck('no screenshot text/EXIF metadata '+relative,not set(chunks).intersection({b'tEXt',b'zTXt',b'iTXt',b'eXIf'}));continue
 else:
  text=file.read_text();texts=[text]
  if file.suffix=='.py':
   try:ast.parse(text);valid=True
   except SyntaxError:valid=False
   ck('Python syntax '+relative,valid)
  if file.suffix=='.json':
   try:j=json.loads(text);ck('JSON credential aliases '+relative,json_sensitive(j)==0)
   except json.JSONDecodeError:ck('valid JSON '+relative,False)
  elif file.suffix=='.jsonl':
   try:ck('JSONL credential aliases '+relative,all(json_sensitive(json.loads(line))==0 for line in text.splitlines() if line.strip()))
   except json.JSONDecodeError:ck('valid JSONL '+relative,False)
 for label,pattern in patterns.items():ck('privacy '+label+' '+relative,not any(re.search(pattern,t) for t in texts))
 if file.suffix=='.md':
  links=re.findall(r'\]\(([^)]+)\)',text)+re.findall(r'\bsrc="([^"]+)"',text)
  for link in links:
   link=link.strip().strip('<>');link=urllib.parse.unquote(link.split('#')[0])
   if not link or re.match(r'[A-Za-z][A-Za-z0-9+.-]*:',link):continue
   target=(file.parent/link).resolve();ck('document link '+relative+' -> '+link,target.is_relative_to(P) and target.exists())
for relative,column in [('manual-testing/functional_test_cases.csv','Evidence Reference'),('manual-testing/mobile_test_cases.csv','Evidence Reference'),('manual-testing/advanced_test_results.csv','Evidence Reference'),('manual-testing/regression_test_results.csv','Evidence Reference'),('manual-testing/mutation_test_results.csv','Evidence Reference'),('manual-testing/bug_reports.csv','Evidence Reference'),('manual-testing/smoke_test_results.csv','Evidence reference'),('manual-testing/e2e_execution_results.csv','Evidence')]:
 for row in csvrows(relative):
  for ref in row[column].split(';'):
   if ref.strip():ck('CSV evidence '+ref.strip(),(P/ref.strip()).is_file())
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(P/'manual-testing/test_design.xlsx') as z:
 for n,name in [(2,'functional_test_cases.csv'),(3,'mobile_test_cases.csv'),(4,'RTM.csv'),(5,'bug_reports.csv'),(6,'advanced_test_results.csv'),(7,'regression_test_results.csv'),(8,'mutation_test_results.csv')]:
  with (P/'manual-testing'/name).open(newline='',encoding='utf8') as f:expected=list(csv.reader(f))
  rows=[]
  for row in ET.fromstring(z.read(f'xl/worksheets/sheet{n}.xml')).findall('x:sheetData/x:row',ns):
   values=['']*len(expected[0])
   for cell in row.findall('x:c',ns):
    ncol=0
    for char in re.match('[A-Z]+',cell.attrib['r']).group():ncol=ncol*26+ord(char)-64
    values[ncol-1]=cell.findtext('x:is/x:t',default='',namespaces=ns)
   rows.append(values)
  ck('workbook/CSV '+name,rows==expected)
m=load('evidence/publication/final_metrics.json');f=csvrows('manual-testing/functional_test_cases.csv');mobile=csvrows('manual-testing/mobile_test_cases.csv');a=csvrows('manual-testing/advanced_test_results.csv');rtm=csvrows('manual-testing/RTM.csv');coverage=csvrows('docs/api_coverage_matrix.csv')
ck('design counts and analyzed inventory',len(f)==m['original_functional_cases']==26 and len(mobile)==m['original_mobile_cases']==8 and len(a)==m['advanced_scenarios']==22 and len(rtm)==m['implementation_derived_business_rules']==20 and len({(r['HTTP Method'],r['Endpoint']) for r in coverage})==m['logical_api_operations_analyzed']==61)
ck('34 distinct original cases',len({r['Test Case ID'] for r in f+mobile})==34)
case_status={r['Test Case ID']:r['Status'] for r in f+mobile}
for row in rtm:
 ids=[ref.strip() for ref in row['Test Case IDs'].split(';') if ref.strip()];statuses=[case_status.get(ref) for ref in ids];done=sum(s in ['PASS','FAIL'] for s in statuses);coverage_state='FULLY EXECUTED' if done==len(statuses) else 'PARTIALLY EXECUTED' if done else 'NOT EXECUTED';status='FAIL' if 'FAIL' in statuses else 'PASS' if all(s=='PASS' for s in statuses) else 'BLOCKED' if 'BLOCKED' in statuses else 'NOT RUN';ck('original RTM '+row['Business Rule ID'],None not in statuses and row['Execution coverage']==coverage_state and row['Execution status']==status)
ck('historical advanced and current regression separated',collections.Counter(r['Status'] for r in a)==m['phase08_advanced_statuses']=={'PASS':20,'FAIL':1,'BLOCKED':1} and collections.Counter(r['Status'] for r in csvrows('manual-testing/regression_test_results.csv'))=={'PASS':38,'BLOCKED':1})
ck('current mobile and smoke counts',collections.Counter(r['Status'] for r in mobile)=={'BLOCKED':8} and collections.Counter(r['Status'] for r in csvrows('manual-testing/smoke_test_results.csv') if r['Test ID'].startswith('MOB-'))=={'PASS':4,'BLOCKED':1})
e2e=csvrows('manual-testing/e2e_execution_results.csv');ck('E2E layers remain distinct',len(e2e)==3 and all(r['Mobile UI']==r['Overall status']=='BLOCKED' and r['REST API']==r['PostgreSQL']=='PASS' for r in e2e))
bugs=csvrows('manual-testing/bug_reports.csv');ck('BUG001 verified/closed',len(bugs)==1 and bugs[0]['Status']=='CLOSED' and 'VERIFIED' in bugs[0]['Retest Result'])
qa=load('evidence/regression/bug001_qa_retest.json');advanced=load('evidence/regression/advanced_regression.json');functional=load('evidence/regression/functional_regression.json')
ck('latest recorded regression groups',len(qa)==6 and all(r['status']=='PASS' for r in qa) and len(functional['case_results'])==26 and all(r['status']=='PASS' for r in functional['case_results'].values()) and sum(r['status']=='PASS' for r in advanced)==6 and next(r for r in advanced if r['id']=='P08-03')['status']=='BLOCKED')
old=load('evidence/advanced/advanced_execution.json');ck('P0802 FAIL and PASS retained',old['results']['P08-02']['status']=='FAIL' and next(r for r in advanced if r['id']=='P08-02')['status']=='PASS')
mu=load('evidence/regression/mutation_execution.json');ck('five valid mutations and baseline/restoration',len(mu)==5 and all(r['status']=='KILLED' and r['copy_restored'] and r['restored_baseline_pass'] and all(v['status']=='PASS' for v in r['baseline']['case_results'].values()) and r['detecting_assertion'].get('pass',r['detecting_assertion'].get('passed')) is False for r in mu))
collection=load('api-testing/FINCREDIT.postman_collection.json')
def count(items):return sum(count(r['item']) if 'item' in r else 1 for r in items)
ck('Postman design count',count(collection['item'])==31 and m['postman_collection_executed'] is False)
ck('historical structural and cleanup counts',load('evidence/regression/quality_control.json')['checks']==144 and not load('evidence/regression/quality_control.json')['failures'] and load('evidence/regression/historical_preservation.json')['tracked_files']==52 and len(load('evidence/regression/cleanup.json'))+sum(bool(v.get('database_dropped')) for r in advanced for v in r['evidence'] if v.get('kind')=='cleanup')==17)
runtime=load('evidence/publication/runtime_verification.json');ck('loaded runtime fix targeted check',runtime['runtime_history_guard_status']==409 and runtime['financial_state_preserved'] and runtime['listener_owner_verified'] and runtime['public_table_count']==21 and runtime['database_health']=={'success':True,'database':'connected'})
audit=load('evidence/publication/originals_audit_results.json');ck('known private values and original preservation audit',audit.get('original_historical_files_checked',0)>0 and not audit.get('original_historical_files_changed',['missing']) and audit.get('known_private_values_checked',0)>0 and not audit.get('candidate_files_matching_known_private_values',['missing']))
pub=load('evidence/publication/publication_audit.json');ck('audited public-file set matches manifest',pub['public_files']==len(manifest) and len(pub['screenshots_visually_reviewed'])==3 and 'PENDING USER REVIEW' in pub['approval_status'])
failures=[r['check'] for r in checks if not r['pass']];result={'checks':len(checks),'failures':failures,'manifest_files':len(manifest),'scope':'Artifact checks only; no HTTP or suites executed; selected patterns are not exhaustive secret detection.'};(P/'evidence/publication/publication_validation.json').write_text(json.dumps(result,indent=2)+'\n');print('Publication checks:',len(checks),'failures:',len(failures),'files:',len(manifest))
for failure in failures:print('FAIL:',failure)
raise SystemExit(bool(failures))
