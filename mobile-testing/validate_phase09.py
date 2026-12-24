#!/usr/bin/env python3
"""Check current Phase 09 records and sanitized evidence; does not execute mobile actions."""
import csv,json,pathlib,re,collections,zipfile,xml.etree.ElementTree as ET
P=pathlib.Path(__file__).resolve().parents[1];M=P/'manual-testing';E=P/'evidence/phase06';checks=[]
def ck(name,ok):checks.append({'name':name,'pass':bool(ok)})
def read(p):
 with p.open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
f=read(M/'functional_test_cases.csv');m=read(M/'mobile_test_cases.csv');smoke=read(M/'smoke_test_results.csv');e2e=read(M/'e2e_execution_results.csv');rtm=read(M/'RTM.csv');bugs=read(M/'bug_reports.csv')
ck('functional results preserved',len(f)==26 and all(x['Status']=='PASS' for x in f))
ck('mobile IDs and blocked outcomes',len(m)==8 and {x['Test Case ID'] for x in m}=={f'MT-{i:02}' for i in range(1,9)} and collections.Counter(x['Status'] for x in m)=={'BLOCKED':8})
android=[x for x in smoke if x['Test ID'].startswith('MOB-SMK-')]
ck('Android smoke status',len(android)==5 and collections.Counter(x['Status'] for x in android)=={'PASS':4,'BLOCKED':1})
ck('earlier API smoke retained',len([x for x in smoke if x['Test ID'].startswith('SMK-') and x['Status']=='PASS'])==8)
for row in m:
 ck('mobile blocker '+row['Test Case ID'],bool(row['Actual Result']) and bool(row['Evidence Reference']))
for row in smoke:
 if row['Status']=='PASS':
  for ref in row['Evidence reference'].split(';'):
   ck('smoke evidence '+row['Test ID'],(P/ref.strip()).is_file())
ck('no unsubstantiated defect rows',all(b.get('Actual Result') and b.get('Evidence Reference') for b in bugs))
ck('E2E layer statuses',len(e2e)==3 and {x['Flow ID'] for x in e2e}=={'E2E-01','E2E-02','E2E-03'} and all(x['Mobile UI']=='BLOCKED' and x['REST API']=='PASS' and x['PostgreSQL']=='PASS' and x['Overall status']=='BLOCKED' for x in e2e))
for row in e2e:
 for ref in row['Evidence'].split(';'):ck('E2E evidence '+row['Flow ID'],(P/ref.strip()).is_file())
main=json.loads((E/'api_db_subset_sanitized.json').read_text());follow=json.loads((E/'e2e_followup_sanitized.json').read_text())
ck('API/DB actual run counts',main['http_requests']==len(main['requests'])==43 and len(main['assertions'])==123 and main['assertions_failed']==0 and follow['http_requests']==len(follow['requests'])==11 and len(follow['assertions'])==28 and follow['failed']==0 and not main['error'] and not follow['error'])
ck('fresh subset E2Es',set(main['flows'])=={'E2E-01','E2E-02','E2E-03'} and all(x['api']=='PASS' and x['database']=='PASS' and x['mobile']=='NOT RUN' for x in main['flows'].values()) and follow['result']['owner_get']=='PASS' and follow['result']['credit_first_and_second_db']=='PASS')
ck('screenshot is PNG', (E/'MOB-SMK-02-offline-login.png').read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
pre=(E/'preflight_sanitized.txt').read_text();ck('network restoration documented','Wi-Fi enabled, mobile data=1, local backend TCP probe reachable, and app process absent' in pre)
state={x['Test Case ID']:x['Status'] for x in f+m}
for row in rtm:
 ids=[i.strip() for i in row['Test Case IDs'].split(';') if i.strip()];statuses=[state.get(i) for i in ids];done=sum(x in ('PASS','FAIL') for x in statuses);cov='FULLY EXECUTED' if done==len(statuses) else 'PARTIALLY EXECUTED' if done else 'NOT EXECUTED';expected='FAIL' if 'FAIL' in statuses else 'PASS' if statuses and all(x=='PASS' for x in statuses) else 'BLOCKED' if 'BLOCKED' in statuses else 'NOT RUN'
 ck('RTM '+row['Business Rule ID'],None not in statuses and row['Execution coverage']==cov and row['Execution status']==expected)
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(M/'test_design.xlsx') as z:
 for i,name in [(2,'functional_test_cases.csv'),(3,'mobile_test_cases.csv'),(4,'RTM.csv'),(5,'bug_reports.csv')]:
  with (M/name).open(newline='',encoding='utf-8') as fp:cr=list(csv.reader(fp))
  root=ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'));xr=[]
  for row in root.findall('x:sheetData/x:row',ns):
   values=['']*len(cr[0])
   for c in row.findall('x:c',ns):
    chars=re.match(r'[A-Z]+',c.attrib['r']).group();n=0
    for ch in chars:n=n*26+ord(ch)-64
    values[n-1]=c.findtext('x:is/x:t',default='',namespaces=ns)
   xr.append(values)
  ck('workbook '+name,cr==xr)
for p in E.iterdir():
 if p.suffix.lower() in ('.json','.jsonl','.txt'):
  t=p.read_text();ck('secret pattern scan '+p.name,not re.search(r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.',t) and not re.search(r'\[DEV OTP\]|[\w.+-]+@example\.invalid',t))
for path in [P/'mobile-testing/prepare_phase06_fixtures.py',P/'mobile-testing/verify_phase06_followups.py']:
 text=path.read_text();ck('local-only target '+path.name,'http://127.0.0.1:3000/api/v1' in text and 'ProxyHandler({})' in text and not re.search(r'https?://(?:fincredit\.|fincredit-api-)',text))

for file in (P/'evidence/phase09').iterdir():
 if file.suffix in ('.json','.txt'):
  data=file.read_text();ck('phase09 secret scan '+file.name,not re.search(r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.',data) and not re.search(r'\[DEV OTP\]|[\w.+-]+@example\.invalid',data))
for row in m:
 for ref in row['Evidence Reference'].split(';'):ck('phase09 mobile evidence '+row['Test Case ID'],(P/ref.strip()).is_file())
ck('phase09 report exists',(P/'reports/phase09_execution_report.md').is_file())
print('Functional:',len(f),'PASS:',sum(x['Status']=='PASS' for x in f))
print('Android smoke:',dict(collections.Counter(x['Status'] for x in android)))
print('Mobile cases:',dict(collections.Counter(x['Status'] for x in m)))
print('Full E2E:',dict(collections.Counter(x['Overall status'] for x in e2e)),'API/DB subsets:',sum(x['REST API']=='PASS' and x['PostgreSQL']=='PASS' for x in e2e))
print('API/DB subset requests:',main['http_requests']+follow['http_requests'],'assertions:',len(main['assertions'])+len(follow['assertions']),'failed:',main['assertions_failed']+follow['failed'])
print('Structural checks:',len(checks),'failed:',sum(not x['pass'] for x in checks))
for x in checks:
 if not x['pass']:print('FAIL:',x['name'])
raise SystemExit(1 if any(not x['pass'] for x in checks) else 0)
