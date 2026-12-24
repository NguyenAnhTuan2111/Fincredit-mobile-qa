#!/usr/bin/env python3
"""Validate Phase 10 evidence, preservation, workbook and classifications; no API rerun."""
import collections,csv,hashlib,json,pathlib,re,xml.etree.ElementTree as ET,zipfile
P=pathlib.Path(__file__).resolve().parents[1];M=P/'manual-testing';E=P/'evidence/phase10';checks=[]
def check(name,ok):checks.append({'check':name,'pass':bool(ok)})
def read(name):
 with (M/name).open(newline='',encoding='utf8') as fp:return list(csv.DictReader(fp))
def load(name):return json.loads((E/name).read_text())
f=load('functional_regression.json');qa=load('bug001_qa_retest.json');a=load('advanced_regression.json');mu=load('mutation_execution.json');reg=read('regression_test_results.csv');m=read('mutation_test_results.csv');bugs=read('bug_reports.csv')
check('26 original corrected functional case IDs',set(f['case_results'])=={f'TC-{i:02}' for i in range(1,27)} and all(v['status']=='PASS' for v in f['case_results'].values()))
check('functional counts bind to actual assertions and requests',f['http_requests']==len(f['requests'])==165 and len(f['assertions'])==552 and f['assertions_failed']==0 and all(v['pass'] for v in f['assertions']))
check('six fresh QA retest groups passed',len(qa)==6 and len({v['id'] for v in qa})==6 and all(v['status']=='PASS' for v in qa))
for group in qa:
 assertions=[v for v in group['evidence'] if v.get('kind')=='assertion'];check('QA assertions '+group['id'],bool(assertions) and all(v['passed'] for v in assertions))
 check('QA PostgreSQL snapshot '+group['id'],any(v.get('kind')=='database' and v.get('state') for v in group['evidence']))
 if 'RACE' in group['id']:
  proof=[v for v in group['evidence'] if v.get('server_overlap_proven')];check('server overlap '+group['id'],len(proof)==1 and len({v['pid'] for v in proof[0]['both_waiters']})==2 and all(v['wait_event_type']=='Lock' and 'FOR UPDATE' in v['query'] for v in proof[0]['both_waiters']))
check('six advanced regressions plus unresolved soft close',{r['id'] for r in a}=={'P08-01','P08-02','P08-03','P08-04','P08-05','P08-06','P08-13'} and all(r['status']==('BLOCKED' if r['id']=='P08-03' else 'PASS') for r in a))
check('real rollback fault and cleanup',any(v.get('label')=='failure after in-transaction payment insert' and v.get('passed') for r in a for v in r['evidence']) and any(v.get('kind')=='cleanup' and v.get('trigger_cleanup') and v.get('server_stopped') and v.get('database_dropped') for r in a for v in r['evidence']))
check('regression CSV totals',len(reg)==39 and len({r['Regression ID'] for r in reg})==39 and collections.Counter(r['Status'] for r in reg)=={'PASS':38,'BLOCKED':1})
check('regression CSV matches functional evidence',all(next(r for r in reg if r['Original Reference']==sid)['Status']==v['status'] for sid,v in f['case_results'].items()))
check('bug closed only with retained original reproduction',len(bugs)==1 and bugs[0]['Status']=='CLOSED' and 'VERIFIED' in bugs[0]['Retest Result'] and 'evidence/phase08/advanced_execution.json' in bugs[0]['Evidence Reference'] and 'bug001_qa_retest.json' in bugs[0]['Evidence Reference'])
old=json.loads((P/'evidence/phase08/advanced_execution.json').read_text());check('P08-02 FAIL and original two reproductions preserved',old['results']['P08-02']['status']=='FAIL' and len([v for v in old['evidence'] if v.get('label')=='paid hard-delete' and v.get('status')==200 and not v['after']['payments']])>=2)
check('historical outcomes remain separate',collections.Counter(r['Status'] for r in read('advanced_test_results.csv'))=={'PASS':20,'FAIL':1,'BLOCKED':1} and collections.Counter(r['Status'] for r in read('mobile_test_cases.csv'))=={'BLOCKED':8})
for row in mu:
 check('valid mutation '+row['id'],row['status']=='KILLED' and row['detecting_assertion'].get('pass',row['detecting_assertion'].get('passed')) is False)
 check('passing baseline and restoration '+row['id'],all(v['status']=='PASS' for v in row['baseline']['case_results'].values()) and row['restored_baseline_pass'] and row['copy_restored'] and all(v['status']=='PASS' for v in row['restored_baseline']['case_results'].values()))
 check('CSV classification '+row['id'],next(v for v in m if v['Mutation ID']==row['id'])['Status']==row['status'])
check('five distinct mutants',len(mu)==len(m)==5 and {r['id'] for r in mu}=={f'MUT-{i:02}' for i in range(1,6)})
for row in reg+m:
 for ref in row['Evidence Reference'].split(';'):check('evidence link '+ref.strip(),(P/ref.strip()).is_file())
for row in read('RTM.csv'):
 statuses='; '.join(ref+' '+(f['case_results'][ref]['status'] if ref in f['case_results'] else next(v['status'] for v in a if v['id']==ref)) for ref in row['Phase 10 regression references'].split('; ') if ref)
 check('Phase 10 RTM '+row['Business Rule ID'],row['Phase 10 regression statuses']==statuses)
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(M/'test_design.xlsx') as z:
 check('workbook ZIP integrity',z.testzip() is None)
 for n,name in [(2,'functional_test_cases.csv'),(3,'mobile_test_cases.csv'),(4,'RTM.csv'),(5,'bug_reports.csv'),(6,'advanced_test_results.csv'),(7,'regression_test_results.csv'),(8,'mutation_test_results.csv')]:
  with (M/name).open(newline='',encoding='utf8') as fp:csv_rows=list(csv.reader(fp))
  rows=[]
  for row in ET.fromstring(z.read(f'xl/worksheets/sheet{n}.xml')).findall('x:sheetData/x:row',ns):
   values=['']*len(csv_rows[0])
   for cell in row.findall('x:c',ns):
    idx=0
    for c in re.match(r'[A-Z]+',cell.attrib['r']).group():idx=idx*26+ord(c)-64
    values[idx-1]=cell.findtext('x:is/x:t',default='',namespaces=ns)
   rows.append(values)
  check('CSV/workbook '+name,rows==csv_rows)
 check('new named workbook tabs',b'Phase 10 Regression' in z.read('xl/workbook.xml') and b'Phase 10 Mutations' in z.read('xl/workbook.xml'))
h=load('historical_preservation.json')
check('all historical file hashes preserved',not h['changed_files'] and all(pathlib.Path(path).is_file() and hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()==digest for path,digest in h['sha256_before'].items()))
source=load('source_hashes.json');check('main runtime source preserved during mutation tests',load('main_source_integrity.json')['all_application_source_unchanged_during_experiments'] and all(hashlib.sha256((P.parent/'Mobile_programming_api'/path).read_bytes()).hexdigest()==digest for path,digest in source.items()))
check('fix diff retained',(E/'bug001_source_fix.diff').is_file() and 'FOR UPDATE' in (E/'bug001_source_fix.diff').read_text() and 'fail(409' in (E/'bug001_source_fix.diff').read_text())
check('16 primary disposable databases/servers cleaned',len(load('cleanup.json'))==16 and all(v['database_dropped'] and v['server_stopped'] for v in load('cleanup.json')))
check('final live cleanup checks',all(load('final_environment_checks.json').values()))
for file in E.iterdir():
 if file.name!='quality_control.json' and file.suffix in ('.json','.txt','.diff'):
  text=file.read_text();check('redaction scan '+file.name,not re.search(r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.',text) and not re.search(r'[\w.+-]+@(?:example\.invalid|example\.test)',text) and '[DEV OTP]' not in text)
workbook=load('workbook_open_check.json');check('LibreOffice workbook open and conversion',workbook['exit_code']==0 and workbook['converted_workbook_exists'])
check('both requested reports exist',all((P/'reports'/v).is_file() for v in ['phase10_regression_report.md','mutation_testing_report.md']))
failures=[v['check'] for v in checks if not v['pass']];(E/'quality_control.json').write_text(json.dumps({'checks':len(checks),'failures':failures,'details':checks},indent=2)+'\n')
print('Phase 10 structural checks:',len(checks),'failures:',len(failures))
for failure in failures:print('FAIL:',failure)
raise SystemExit(bool(failures))
