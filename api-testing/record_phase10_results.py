#!/usr/bin/env python3
"""Publish Phase 10 CSV records from retained actual evidence; does not run tests."""
import csv,json,pathlib
P=pathlib.Path(__file__).resolve().parents[1];M=P/'manual-testing';E=P/'evidence/phase10'
load=lambda name:json.loads((E/name).read_text())
f=load('functional_regression.json');retests=load('bug001_qa_retest.json');advanced=load('advanced_regression.json');mutants=load('mutation_execution.json')
assert len(f['case_results'])==26 and all(v['status']=='PASS' for v in f['case_results'].values())
assert len(retests)==6 and all(v['status']=='PASS' for v in retests)
assert all(v['status']=='PASS' for v in advanced if v['id']!='P08-03')
def read(name):
 with (M/name).open(newline='',encoding='utf8') as fp:r=csv.DictReader(fp);return list(r.fieldnames),list(r)
def write(name,fields,rows):
 with (M/name).open('w',newline='',encoding='utf8') as fp:w=csv.DictWriter(fp,fieldnames=fields);w.writeheader();w.writerows(rows)
reg=[]
for case,value in f['case_results'].items():reg.append({'Regression ID':'P10-'+case,'Original Reference':case,'Group':'Functional API/PostgreSQL','Expected Result':'All original corrected case assertions pass using fresh fixtures.','Actual Result':value['actual']+f" Requests={value['requests']}; assertions={value['assertions']}.",'Status':value['status'],'Evidence Reference':'evidence/phase10/functional_regression.json','Defect ID':''})
for group,name in [(retests,'BUG-001 independent QA retest'),(advanced,'Advanced regression')]:
 for row in group:
  reg.append({'Regression ID':'P10-'+row['id'],'Original Reference':'BUG-001' if row['id'].startswith('BUG001-') else row['id'],'Group':name,'Expected Result':('Policy must be approved before test execution.' if row['id']=='P08-03' else 'Preserve financial history, ownership and existing supported operations according to the referenced case.'),'Actual Result':row['actual'],'Status':row['status'],'Evidence Reference':'evidence/phase10/'+('bug001_qa_retest.json' if group is retests else 'advanced_regression.json'),'Defect ID':'BUG-001' if row['id'].startswith('BUG001-') or row['id']=='P08-02' else ''})
write('regression_test_results.csv',list(reg[0]),reg)
mut=[]
for row in mutants:
 a=row.get('detecting_assertion',{});label=a.get('assertion',a.get('label',''))
 mut.append({'Mutation ID':row['id'],'Selected Test Cases':'; '.join(row['selected_cases']),'Clean Baseline':'PASS' if all(v['status']=='PASS' for v in row.get('baseline',{}).get('case_results',{}).values()) else 'FAIL','Status':row['status'],'Detecting Assertion':label,'Actual':json.dumps(a.get('actual')),'Expected':json.dumps(a.get('expected')),'Restored Baseline':'PASS' if row.get('restored_baseline_pass') and row.get('copy_restored') else 'FAIL','Evidence Reference':'evidence/phase10/mutation_execution.json; evidence/phase10/'+row['id'].lower()+'.diff','Notes':'One mutation on isolated disposable source copy and PostgreSQL; original evaluation retained.'})
write('mutation_test_results.csv',list(mut[0]),mut)
fields,bugs=read('bug_reports.csv')
assert len(bugs)==1 and bugs[0]['Defect ID']=='BUG-001'
b=bugs[0];b['Status']='CLOSED';b['Retest Result']='VERIFIED in Phase 10: six fresh-fixture QA groups passed, covering partial/full repayment, exact preservation, unpaid deletion, foreign deletion, subsequent repayment and both proven server-lock overlap orders. Developer PGlite results are separate.'
ref='evidence/phase10/bug001_qa_retest.json; evidence/phase10/bug001_source_fix.diff'
if ref not in b['Evidence Reference']:b['Evidence Reference']+='; '+ref
write('bug_reports.csv',fields,bugs)
fields,rows=read('RTM.csv');extra=['Phase 10 regression references','Phase 10 regression statuses','Phase 10 defect status']
for key in extra:
 if key not in fields:fields.append(key)
case_results={k:v['status'] for k,v in f['case_results'].items()};advanced_results={r['id']:r['status'] for r in advanced}
for row in rows:
 refs=[x.strip() for x in row['Test Case IDs'].split(';') if x.strip() in case_results]+[x.strip() for x in row['Phase 08 scenario references'].split(';') if x.strip() in advanced_results]
 row[extra[0]]='; '.join(refs);row[extra[1]]='; '.join(ref+' '+(case_results.get(ref) or advanced_results[ref]) for ref in refs);row[extra[2]]='BUG-001 CLOSED / VERIFIED (Phase 10); P08 FAIL retained' if row['Phase 08 defect IDs']=='BUG-001' else ''
write('RTM.csv',fields,rows)
print('Recorded',len(reg),'regression rows and',len(mut),'mutation rows. BUG-001 CLOSED with verification evidence.')
