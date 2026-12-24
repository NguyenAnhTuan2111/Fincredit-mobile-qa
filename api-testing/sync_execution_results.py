import pathlib,csv,json,collections
P=pathlib.Path(__file__).resolve().parents[1]; M=P/'manual-testing'; run=json.loads((P/'evidence/phase04/api_run_sanitized.json').read_text()); cases=run['case_results']
def load(p):
 with p.open(encoding='utf-8',newline='') as f: r=csv.DictReader(f);return r.fieldnames,list(r)
def write(p,fields,rows):
 with p.open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
p=M/'functional_test_cases.csv';fields,rows=load(p)
for r in rows:
 c=cases.get(r['Test Case ID'])
 if c:
  r['Status']=c['status'];r['Actual Result']=f"{c['actual']} HTTP requests: {c['requests']}; assertions: {c['assertions']}.";r['Evidence Reference']='evidence/phase04/api_run_sanitized.json';r['Defect ID']=''
write(p,fields,rows)
func={r['Test Case ID']:r['Status'] for r in rows};_,mob=load(M/'mobile_test_cases.csv');states={**func,**{r['Test Case ID']:r['Status'] for r in mob}}
p=M/'RTM.csv';fields,rtm=load(p)
if 'Execution coverage' not in fields:fields.append('Execution coverage')
for r in rtm:
 ids=[i.strip() for i in r['Test Case IDs'].split(';') if i.strip()]; st=[states[i] for i in ids]; ran=[x for x in st if x in ('PASS','FAIL')]
 r['Execution coverage']='FULLY EXECUTED' if len(ran)==len(st) else 'PARTIALLY EXECUTED' if ran else 'NOT EXECUTED'
 r['Execution status']='FAIL' if 'FAIL' in st else 'PASS' if st and all(x=='PASS' for x in st) else 'BLOCKED' if not ran and 'BLOCKED' in st else 'NOT RUN'
write(p,fields,rtm)
fields=['Test Case ID','Module','HTTP requests','Assertions','Assertions passed','Assertions failed','Actual Result','Status','Evidence Reference','Defect ID']
apirows=[]
for r in rows:
 c=cases[r['Test Case ID']];cs=[x for x in run['checks'] if x['case']==r['Test Case ID']]
 apirows.append({'Test Case ID':r['Test Case ID'],'Module':r['Module'],'HTTP requests':c['requests'],'Assertions':c['assertions'],'Assertions passed':sum(x['pass'] for x in cs),'Assertions failed':sum(not x['pass'] for x in cs),'Actual Result':c['actual'],'Status':c['status'],'Evidence Reference':'evidence/phase04/api_run_sanitized.json','Defect ID':''})
write(P/'api-testing/api_execution_results.csv',fields,apirows)
print('RTM coverage',dict(collections.Counter(r['Execution coverage'] for r in rtm)))
