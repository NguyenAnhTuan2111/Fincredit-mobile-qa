#!/usr/bin/env python3
"""Offline structural/evidence checks; does not execute application tests."""
import collections,csv,json,pathlib,re,xml.etree.ElementTree as ET,zipfile
P=pathlib.Path(__file__).resolve().parents[1];M=P/'manual-testing';E=P/'evidence/phase08';checks=[]
def check(name,condition):checks.append((name,bool(condition)))
def read(p):
 with p.open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
a=read(M/'advanced_test_results.csv');b=read(M/'bug_reports.csv');rtm=read(M/'RTM.csv');matrix=read(P/'docs/api_coverage_matrix.csv');backlog=read(P/'docs/phase08_testing_backlog.csv');functional=read(M/'functional_test_cases.csv');mobile=read(M/'mobile_test_cases.csv');j=json.loads((E/'advanced_execution.json').read_text());cases=j['results'];hist=json.loads((P/'evidence/phase04/api_run_sanitized.json').read_text())
ids={r['Scenario ID'] for r in a};check('22 backlog IDs, distinct',len(a)==22 and len(ids)==22 and ids=={r['Scenario ID'] for r in backlog}==set(cases));check('original 34 IDs distinct',len(functional)==26 and len(mobile)==8 and len({x['Test Case ID'] for x in functional+mobile})==34 and not ids.intersection(x['Test Case ID'] for x in functional+mobile))
check('scenario statuses match evidence',all(r['Status']==cases[r['Scenario ID']]['status'] for r in a));check('documented evidence and oracle',all(r['Actual Result'] and r['Actual Execution Steps'] and r['Oracle Classification and Source'] and r['Test Data and Preconditions'] and r['Requirement Clarification'] and all((P/x.strip()).is_file() for x in r['Evidence Reference'].split(';')) for r in a));check('allowed statuses',all(r['Status'] in ('PASS','FAIL','BLOCKED','NOT RUN') for r in a));check('historical phase04 evidence remains structurally intact',hist['http_requests']==163 and hist['assertions']==538 and hist['assertions_failed']==0 and len(hist['case_results'])==26)
check('confirmed defect details',len(b)==1 and b[0]['Defect ID']=='BUG-001' and b[0]['Linked Test Case ID']=='P08-02' and b[0]['Steps to Reproduce'] and b[0]['Expected Result'] and b[0]['Actual Result'] and b[0]['Evidence Reference'] and b[0]['Status']=='OPEN')
obs=[x for x in j['evidence'] if x.get('scenario')=='P08-02' and x.get('kind')=='observation' and x.get('label')=='paid hard-delete'];check('defect independently reproduced',len(obs)>=2 and all(x['status']==200 and len(x['before']['payments'])==1 and len(x['after']['payments'])==0 and len(x['after']['loan'])==0 for x in obs))
proof=[x for x in j['evidence'] if x.get('scenario')=='P08-05' and x.get('kind')=='assertion' and x.get('label')=='failure after in-transaction payment insert' and x.get('passed')];clean=[x for x in j['evidence'] if x.get('scenario')=='P08-05' and x.get('kind')=='cleanup' and x.get('database_created')];cleanup=json.loads((E/'cleanup_checks.json').read_text());check('rollback failure point and cleanup',bool(proof) and bool(clean) and all(x.get('trigger_cleanup') and x.get('database_dropped') and x.get('server_stopped') for x in clean) and cleanup['temporary_rollback_databases_remaining']==0 and cleanup['temporary_test_triggers_in_qa_database']==0)
checks_h=json.loads((E/'harness_checks.json').read_text());retest=json.loads((E/'api_runner_retest.json').read_text());check('harness propagation and identity/principal retests',len(checks_h)==10 and all(x['pass'] for x in checks_h) and set(retest['case_results'])=={'TC-02','TC-07'} and all(x['status']=='PASS' for x in retest['case_results'].values()))
finance=[x for x in j['evidence'] if x.get('scenario')=='P08-09' and x.get('kind')=='oracle' and x.get('label')=='independent Decimal fixture totals'];check('three independent amortization fixtures',bool(finance) and len(finance[-1]['fixtures'])==3);check('independent eligible credit snapshots',all(any(x.get('scenario')==sid and x.get('kind')=='oracle' and x.get('label')=='independent credit eligibility and ratios' for x in j['evidence']) for sid in ['P08-08','P08-11','P08-12','P08-13','P08-18','P08-21']))
for row in rtm:
 refs=[x.strip() for x in row['Phase 08 scenario references'].split(';') if x.strip()];statuses='; '.join(x+' '+cases[x]['status'] for x in refs);check('RTM '+row['Business Rule ID'],all(x in ids for x in refs) and row['Phase 08 scenario statuses']==statuses and (row['Phase 08 defect IDs']=='BUG-001')==('P08-02' in refs))
check('API coverage 61 unique methods/paths',len(matrix)==61 and len({(x['HTTP Method'],x['Endpoint']) for x in matrix})==61);check('coverage has executed deletions',any(x['HTTP Method']=='DELETE' and x['Endpoint']=='/loans/:loanId' and 'P08-02' in x['Existing Test Case References'] for x in matrix))
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(M/'test_design.xlsx') as z:
 check('advanced workbook sheet exists',b'Advanced Scenarios' in z.read('xl/workbook.xml'))
 for n,name in [(2,'functional_test_cases.csv'),(3,'mobile_test_cases.csv'),(4,'RTM.csv'),(5,'bug_reports.csv'),(6,'advanced_test_results.csv')]:
  with (M/name).open(newline='',encoding='utf-8') as f:cr=list(csv.reader(f))
  rows=[];root=ET.fromstring(z.read('xl/worksheets/sheet%d.xml'%n))
  for row in root.findall('x:sheetData/x:row',ns):
   v=['']*len(cr[0])
   for cell in row.findall('x:c',ns):
    letters=re.match(r'[A-Z]+',cell.attrib['r']).group();idx=0
    for c in letters:idx=idx*26+ord(c)-64
    v[idx-1]=cell.findtext('x:is/x:t',default='',namespaces=ns)
   rows.append(v)
  check('workbook matches '+name,cr==rows)
for f in E.glob('*.json'):
 text=f.read_text();check('evidence secret patterns '+f.name,not re.search(r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.',text) and not re.search(r'[\w.+-]+@example\.invalid',text) and '[DEV OTP]' not in text)
for f in [P/'api-testing/run_phase08.py',P/'api-testing/run_phase08_credit_rerun.py',P/'reports/phase08_execution_report.md',M/'advanced_test_results.csv']:
 text=f.read_text();check('no production execution target '+f.name,not re.search(r'https?://(?:fincredit\.|fincredit-api-)',text))
print('Advanced scenario outcomes:',dict(collections.Counter(x['Status'] for x in a)));print('Checks:',len(checks),'failures:',sum(not ok for _,ok in checks))
for name,ok in checks:
 if not ok:print('FAIL:',name)
(E/'structural_validation.json').write_text(json.dumps({'checks':len(checks),'failures':[name for name,ok in checks if not ok]},indent=2)+'\n')
raise SystemExit(any(not ok for _,ok in checks))
