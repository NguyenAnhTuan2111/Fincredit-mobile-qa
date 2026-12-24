#!/usr/bin/env python3
"""Validate Phase 03 design artifacts without accessing credentials or runtime data."""
import csv, re, zipfile, pathlib, collections, xml.etree.ElementTree as ET
P=pathlib.Path(__file__).resolve().parents[1]; M=P/'manual-testing'; errors=[]
def check(ok,msg):
 if not ok: errors.append(msg)
def readcsv(name):
 with (M/name).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
f=readcsv('functional_test_cases.csv');m=readcsv('mobile_test_cases.csv');rtm=readcsv('RTM.csv'); bugs=readcsv('bug_reports.csv'); smoke=readcsv('smoke_test_results.csv')
ids=[r['Test Case ID'] for r in f+m]; bids=[r['Business Rule ID'] for r in rtm]
check(len(f)==26 and len(m)==8 and len(rtm)==20,'unexpected design counts')
check(len(ids)==len(set(ids)),'duplicate case IDs'); check(len(bids)==len(set(bids)),'duplicate rule IDs')
for row in f+m:
 check(row['Status']=='NOT RUN',f"new case not NOT RUN: {row['Test Case ID']}")
 check(not row['Actual Result'] and not row['Evidence Reference'] and not row['Defect ID'],f"populated result/evidence/defect: {row['Test Case ID']}")
 check(bool(row['Expected Result'].strip()) and bool(row['Test Steps'].strip()),f"missing expectation or steps: {row['Test Case ID']}")
 check(all(x in bids for x in row['Business Rule ID'].split(';')),f"invalid rule: {row['Test Case ID']}")
check(not bugs,'defect template must not contain fictional defects')
api=(P/'api-testing/api_test_specifications.md').read_text();db=(P/'database-testing/database_test_specifications.md').read_text();e2e=(P/'docs/e2e_test_flows.md').read_text()
apiids=set(re.findall(r'^\| (API-\d+) \|',api,re.M));dbids=set(re.findall(r'^\| (DB-\d+) \|',db,re.M)); eids=set(re.findall(r'^## (E2E-\d+)',e2e,re.M))
check(len(apiids)==15,'API specification count');check(len(dbids)==8,'DB specification count');check(len(eids)==3,'E2E count')
for row in rtm:
 c=[x.strip() for x in row['Test Case IDs'].split(';') if x.strip()];a=[x.strip() for x in row['API verification references'].split(';') if x.strip()];d=[x.strip() for x in row['Database verification references'].split(';') if x.strip()]
 check(bool(c) and set(c)<=set(ids),f"uncovered or invalid cases for {row['Business Rule ID']}")
 check(set(a)<=apiids and set(d)<=dbids,f"invalid API/DB reference for {row['Business Rule ID']}")
 expected={case['Test Case ID'] for case in f+m if row['Business Rule ID'] in case['Business Rule ID'].split(';')}
 check(set(c)==expected,f"RTM links do not match case rules for {row['Business Rule ID']}")
 check(row['Execution status']=='NOT RUN' and not row['Defect IDs'],f"invalid RTM status for {row['Business Rule ID']}")
for row in smoke:
 if row['Test ID'] in ['MOB-SMK-02','MOB-SMK-03','MOB-SMK-04','MOB-SMK-05']:
  check(row['Status']=='NOT RUN' and not row['Actual result'], 'outdated mobile smoke status')
# Validate method/path against the Phase 01 route inventory; compare dynamic segments by shape.
inventory=(P/'docs/api_inventory.md').read_text()
routes=[]
for method,path in re.findall(r'^\| (GET|POST|PUT|PATCH|DELETE) \| `([^`]+)`',inventory,re.M):
 routes.append((method,path))
def valid_endpoint(method,path):
 path=path.split('?',1)[0]
 for rm,rp in routes:
  if rm!=method: continue
  rx='^'+re.sub(r':[A-Za-z][A-Za-z0-9]*',r'[^/]+',rp.rstrip('/'))+'$'
  if re.match(rx,path.rstrip('/')):return True
 return False
for method,path in re.findall(r'(GET|POST|PUT|PATCH|DELETE) `(/[^`]+)`',api):
 check(valid_endpoint(method,path),f'unknown endpoint {method} {path}')
# Ensure XML is readable, every cell is the same as the CSV source, and workbook presentation elements are present.
NS={'x':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(M/'test_design.xlsx') as z:
 check(z.testzip() is None,'workbook zip corrupt')
 rule_sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
 workbook_rules=[r.findtext('x:c/x:is/x:t',default='',namespaces=NS) for r in rule_sheet.findall('x:sheetData/x:row',NS)][1:]
 check(workbook_rules==bids,'workbook business rule IDs do not match RTM')
 wb=ET.fromstring(z.read('xl/workbook.xml'))
 names=[s.attrib['name'] for s in wb.findall('x:sheets/x:sheet',NS)]
 check(names==['Business Rules','Functional Test Cases','Mobile Test Cases','RTM','Defect Reports'],'workbook sheet names')
 for i,filename in [(2,'functional_test_cases.csv'),(3,'mobile_test_cases.csv'),(4,'RTM.csv'),(5,'bug_reports.csv')]:
  root=ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'))
  check(root.find('x:sheetViews/x:sheetView/x:pane',NS) is not None and root.find('x:autoFilter',NS) is not None,f'workbook sheet {i} presentation')
  with (M/filename).open(newline='',encoding='utf-8') as fcsv: csvrows=list(csv.reader(fcsv))
  xmlrows=[]
  for r in root.findall('x:sheetData/x:row',NS):
   values=['']*len(csvrows[0])
   for c in r.findall('x:c',NS):
    letters=re.match(r'[A-Z]+',c.attrib['r']).group();n=0
    for ch in letters:n=n*26+ord(ch)-64
    values[n-1]=c.findtext('x:is/x:t',default='',namespaces=NS)
   xmlrows.append(values)
  check(csvrows==xmlrows,f'CSV/workbook mismatch: {filename}')
# Secrets are scanned by patterns; placeholder words are permitted, not secret values.
for p in [P/'docs/business_rules.md',P/'docs/test_plan.md',P/'docs/test_design_summary.md',P/'docs/e2e_test_flows.md',P/'api-testing/api_test_specifications.md',P/'database-testing/database_test_specifications.md',M/'functional_test_cases.csv',M/'mobile_test_cases.csv',M/'RTM.csv']:
 t=p.read_text()
 check(not re.search(r'eyJ[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{12,}\.',t),f'possible JWT in {p.name}')
 check(not re.search(r'https?://(?:fincredit\.|fincredit-api-)',t),f'production URL in {p.name}')
print(f'Rules {len(rtm)}; functional {len(f)}; mobile {len(m)}; API specs {len(apiids)}; DB specs {len(dbids)}; E2E {len(eids)}')
print('Design coverage:',sum(bool(x['Test Case IDs']) for x in rtm),'/',len(rtm),'; designed cases NOT RUN:',sum(x['Status']=='NOT RUN' for x in f+m),'/',len(f+m))
print('Prior smoke:',dict(collections.Counter(x['Status'] for x in smoke)))
print('Structural failures:',len(errors))
for e in errors: print('FAIL:',e)
raise SystemExit(1 if errors else 0)
