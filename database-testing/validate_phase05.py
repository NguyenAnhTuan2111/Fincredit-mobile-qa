#!/usr/bin/env python3
"""Validate Phase 05 sanitized evidence and portfolio structural consistency."""
import csv,json,pathlib,re,collections,zipfile,xml.etree.ElementTree as ET
P=pathlib.Path(__file__).resolve().parents[1];E=P/'evidence/phase05';M=P/'manual-testing'; checks=[]
def ck(name,ok):checks.append({'name':name,'pass':bool(ok)})
def jsonl(p):return {o['check']:o for o in (json.loads(s) for s in p.read_text().splitlines() if s.startswith('{'))}
a=jsonl(E/'data_integrity_sanitized.jsonl');f=jsonl(E/'financial_reconciliation_sanitized.jsonl');ttext=(E/'constraint_transaction_sanitized.txt').read_text();t={o['check']:o for o in (json.loads(s) for s in ttext.splitlines() if s.startswith('{'))};run=json.loads((E/'concurrency_and_credit_sanitized.json').read_text())
# 9 aggregate observations from the read-only integrity script.
p=a['POPULATION'];ck('population',p['users']==p['synthetic_users']+p['unclassified_users'] and p['users']>0 and p['loans']>0)
cohorts=a['POPULATION-CLASSIFIED']['cohorts'];bycohort={x['cohort']:x for x in cohorts}
ck('population-classification',set(bycohort)=={'bundled_demo_seed_user_1','phase02_synthetic','phase04_password_synthetic','phase04_phase05_labeled_synthetic'} and bycohort['bundled_demo_seed_user_1']['users']==1 and bycohort['phase02_synthetic']['users']==2 and bycohort['phase04_password_synthetic']['users']==1 and bycohort['phase04_phase05_labeled_synthetic']['users']==26 and all(sum(x[k] for x in cohorts)==p[k] for k in ['users','loans','schedules','payments','assets']))
ck('DB-01',a['DB-01']['orphan_loans']==0 and a['DB-01']['all_loans']==p['loans'])
ck('DB-03',a['DB-03']['duplicate_groups']==0 and a['DB-03']['schedules_inspected']==p['schedules'])
ck('DB-04',a['DB-04']['payments_inspected']==p['payments'] and a['DB-04']['synthetic_amount_mismatch']==0 and a['DB-04']['unclassified_amount_mismatch']==0)
ck('DB-05',a['DB-05']['duplicate_payment_groups']==0 and a['DB-05']['synthetic_duplicate_groups']==0)
ck('DB-07',a['DB-07']['cross_owner_links']==0 and a['DB-07']['cross_owner_legacy_links']==0 and a['DB-07']['collateral_links_inspected']==p['collateral_links'])
c=a['DB-09'];ck('DB-09-integrity',c['primary_keys']==21 and c['foreign_keys']==23 and c['unvalidated_fks']==0 and all(c[k] for k in ['unique_schedule','unique_credit_profile','idempotency_composite_pk']) and all(c[k]==0 for k in ['orphans_loans','orphans_schedules','orphans_payments','orphans_collateral','duplicate_profile_users']))
meta=a['DB-09-constraint-metadata']['constraints']; expected=[('loans','p','PRIMARY KEY (loan_id)'),('loans','f','FOREIGN KEY (user_id)'),('payment_schedules','f','FOREIGN KEY (loan_id)'),('payments','f','FOREIGN KEY (schedule_id)'),('assets','f','FOREIGN KEY (user_id)'),('loan_collaterals','p','PRIMARY KEY (loan_id, asset_id)'),('credit_profiles','u','UNIQUE (user_id)')]
ck('DB-09-metadata',all(any(x['table']==table and x['type']==typ and x['definition'].startswith(definition) for x in meta) for table,typ,definition in expected))
# 4 aggregate observations from exact DECIMAL financial SQL.
q=f['DB-02-l1'];ck('DB-02-l1',q['schedule_count']==1 and q['matches_oracle'] and q['principal']==5000000 and q['interest']==600000 and q['total']==5600000 and q['remaining']==55000000)
q=f['DB-02-fraction'];ck('DB-02-fraction',q['schedule_count']==3 and q['expected_rows']==3)
q=f['DB-06'];ck('DB-06',q['known_opening_outstanding']==60000000 and q['paid_principal']==5000000 and q['outstanding']==55000000 and q['payment_count']==1 and q['reconciled'])
q={x['label']:x for x in f['DB-08-ratios']['fixtures']};ck('DB-08-ratios',set(q)=={'DTI','LTV','EQUAL'} and all(x['stored_dti']==x['independent_dti']==.28 for x in q.values()) and q['LTV']['stored_ltv']==q['LTV']['independent_ltv']==.6 and q['LTV']['distinct_asset_ids']==1 and q['EQUAL']['stored_ltv']==q['EQUAL']['independent_ltv']==.3 and q['EQUAL']['distinct_asset_ids']==2 and q['EQUAL']['collateral_value']==200000000)
# 5 observations from explicitly rolled-back DB-level tests.
ck('DB-09-SQLSTATE-unique','DB-09 unique SQLSTATE=23505' in ttext)
ck('DB-09-SQLSTATE-fk','DB-09 foreign key SQLSTATE=23503' in ttext)
b=t['DB-10-before'];mid=t['DB-10-during'];after=t['DB-10-after'];ck('DB-10-before',b['outstanding']==55000000 and b['payment_count']==1 and b['schedule_count']==2)
ck('DB-10-during',mid['outstanding']==55000001 and mid['loan_row_hash']!=b['loan_row_hash'])
ck('DB-10-after',all(after[k]==b[k] for k in ['outstanding','loan_row_hash','payment_count','payment_rows_hash','schedule_count','schedule_rows_hash']))
assertions_file={'sql_evidence_assertions':len(checks),'passed':sum(x['pass'] for x in checks),'failed':sum(not x['pass'] for x in checks),'results':checks}
(E/'sql_assertions_sanitized.json').write_text(json.dumps(assertions_file,indent=2)+'\n')
# Structural checks separate from the 17 SQL evidence assertions.
struct=[]
def sc(name,ok):struct.append({'name':name,'pass':bool(ok)})
sc('runner 129 assertions',len(run['assertions'])==129 and all(x['pass'] for x in run['assertions']) and not run['errors'])
runner_source=(P/'database-testing/run_concurrency_tests.py').read_text()
sc('runner local-only target',"base='http://127.0.0.1:3000/api/v1'" in runner_source and 'ProxyHandler({})' in runner_source and not re.search(r'https?://(?:fincredit\.|fincredit-api-)',runner_source))
trials=run['trials'];sc('four distinct race fixtures',len(trials)==4 and len({x['fixture']['loan_id'] for x in trials})==4 and len({x['fixture']['schedule_id'] for x in trials})==4)
sc('client timing recorded without server-overlap claim',all(x['client_intervals_overlap'] and x['server_execution_overlap_proven'] is False and all(r['start_utc'] and r['end_utc'] for r in x['responses']) for x in trials))
snaps=run['credit_direct']['snapshots'];sc('six direct credit snapshots',len(snaps)==6 and [s['risk_level'] for s in snaps]==['LOW','UNKNOWN','LOW','MEDIUM','MEDIUM','HIGH'] and snaps[0]['credit_score']==794 and snaps[1]['credit_score'] is None)
for name in ['phase05_data_integrity.sql','phase05_financial_reconciliation.sql']:
 text=(P/'database-testing'/name).read_text();sc(name+' read-only transaction','BEGIN READ ONLY;' in text and 'ROLLBACK;' in text and not re.search(r'^\s*(INSERT|UPDATE|DELETE|CREATE|ALTER|DROP|TRUNCATE)\b',text,re.M|re.I))
text=(P/'database-testing/phase05_constraint_testing.sql').read_text();sc('constraint test ends with rollback','BEGIN;' in text and 'ROLLBACK;' in text and not re.search(r'^\s*(CREATE|ALTER|DROP|TRUNCATE)\b',text,re.M|re.I))
with (P/'database-testing/database_execution_results.csv').open(newline='') as fp:rows=list(csv.DictReader(fp))
sc('unique result checks',len(rows)==len({r['Check ID'] for r in rows}))
sc('observation group count',len(a)==9 and len(f)==4 and len(t)==3 and 'SQLSTATE=23505' in ttext and 'SQLSTATE=23503' in ttext and len(run['credit_direct']['snapshots'])==6 and 2*len(trials)==8)
sc('evidence references resolve',all(all((P/v.strip()).is_file() for v in r['Evidence'].split(';') if v.strip()) for r in rows if r['Status']=='PASS'))
with (M/'functional_test_cases.csv').open(newline='',encoding='utf-8') as fp:func=list(csv.DictReader(fp))
with (M/'mobile_test_cases.csv').open(newline='',encoding='utf-8') as fp:mob=list(csv.DictReader(fp))
sc('functional/mobile counts unchanged',len(func)==26 and all(r['Status']=='PASS' for r in func) and len(mob)==8 and all(r['Status']=='NOT RUN' for r in mob))
sc('PASS evidence populated',all(r['Evidence'] and r['Actual result'] for r in rows if r['Status']=='PASS'))
with (M/'RTM.csv').open(newline='',encoding='utf-8') as fp: rtm=list(csv.DictReader(fp))
valid_ids={r['Check ID'] for r in rows}
sc('Phase 05 RTM check references',all(set(re.findall(r'(?:DB|CON)-\d{2}(?:-(?:APP|REPEAT))?', r.get('Phase 05 database evidence',''))) <= valid_ids for r in rtm))
sc('rollback application not claimed',any(r['Check ID']=='DB-10-APP' and r['Status'] in ('NOT RUN','BLOCKED') for r in rows))
for path in E.iterdir():
 if path.is_file():
  text=path.read_text();sc('secret scan '+path.name,not re.search(r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.',text) and not re.search(r'\[DEV OTP\]|@example\.invalid',text))
# CSV/workbook current authoritative values.
ns={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(M/'test_design.xlsx') as z:
 for i,name in [(2,'functional_test_cases.csv'),(3,'mobile_test_cases.csv'),(4,'RTM.csv'),(5,'bug_reports.csv')]:
  with (M/name).open(newline='',encoding='utf-8') as fp:cr=list(csv.reader(fp))
  root=ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'));xr=[]
  for row in root.findall('x:sheetData/x:row',ns):
   v=['']*len(cr[0])
   for cell in row.findall('x:c',ns):
    letters=re.match(r'[A-Z]+',cell.attrib['r']).group();num=0
    for ch in letters:num=num*26+ord(ch)-64
    v[num-1]=cell.findtext('x:is/x:t',default='',namespaces=ns)
   xr.append(v)
  sc('CSV workbook '+name,cr==xr)
print('SQL evidence assertions:',len(checks),'passed:',sum(x['pass'] for x in checks),'failed:',sum(not x['pass'] for x in checks))
print('Runner assertions:',len(run['assertions']),'passed:',sum(x['pass'] for x in run['assertions']),'failed:',sum(not x['pass'] for x in run['assertions']))
print('SQL observation groups: 32 = 9 integrity + 4 financial + 5 transaction/constraint + 6 credit snapshots + 8 concurrency snapshots')
print('Structural checks:',len(struct),'failed:',sum(not x['pass'] for x in struct))
for x in checks+struct:
 if not x['pass']:print('FAIL:',x['name'])
raise SystemExit(1 if any(not x['pass'] for x in checks+struct) else 0)
