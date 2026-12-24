#!/usr/bin/env python3
"""Update workbook case/RTM/defect sheets from authoritative portfolio CSV files."""
import csv,html,pathlib,zipfile,os,tempfile
P=pathlib.Path(__file__).resolve().parents[1]; M=P/'manual-testing'; wb=M/'test_design.xlsx'
def col(n):
 s=''
 while n:n,r=divmod(n-1,26);s=chr(65+r)+s
 return s
def make_sheet(filename):
 with (M/filename).open(newline='',encoding='utf-8') as f: rows=list(csv.reader(f))
 head=rows[0]; parts=['<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><sheetFormatPr defaultRowHeight="15"/><cols>']
 for i,h in enumerate(head,1):
  width=14 if 'ID' in h or h in ('Priority','Status','Risk level') else 42 if h in ('Test Steps','Expected Result','Actual Result','Preconditions','Test Data','Source reference') else 25
  parts.append(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>')
 parts.append('</cols><sheetData>')
 for i,row in enumerate(rows,1):
  parts.append(f'<row r="{i}" ht="{30 if i==1 else 60}" customHeight="1">')
  for j,v in enumerate(row,1):
   if v:parts.append(f'<c r="{col(j)}{i}" t="inlineStr" s="{1 if i==1 else 2}"><is><t xml:space="preserve">{html.escape(v,quote=False)}</t></is></c>')
  parts.append('</row>')
 parts.append(f'</sheetData><autoFilter ref="A1:{col(len(head))}{len(rows)}"/></worksheet>')
 return ''.join(parts).encode()
replace={'xl/worksheets/sheet2.xml':'functional_test_cases.csv','xl/worksheets/sheet3.xml':'mobile_test_cases.csv','xl/worksheets/sheet4.xml':'RTM.csv','xl/worksheets/sheet5.xml':'bug_reports.csv'}
advanced=M/'advanced_test_results.csv'
if advanced.exists():replace['xl/worksheets/sheet6.xml']='advanced_test_results.csv'
extra_sheets=[
 (7,'rId8','Phase 10 Regression','regression_test_results.csv'),
 (8,'rId9','Phase 10 Mutations','mutation_test_results.csv'),
]
extra_sheets=[entry for entry in extra_sheets if (M/entry[3]).exists()]
for number,_,_,filename in extra_sheets:
 replace[f'xl/worksheets/sheet{number}.xml']=filename
fd,tmp=tempfile.mkstemp(prefix='qa-xlsx-',suffix='.xlsx',dir=M);os.close(fd)
try:
 with zipfile.ZipFile(wb) as source,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as dest:
  for name in source.namelist():
   data=make_sheet(replace[name]) if name in replace else source.read(name)
   if advanced.exists() and name=='xl/workbook.xml' and b'Advanced Scenarios' not in data:
    data=data.replace(b'</sheets>',b'<sheet name="Advanced Scenarios" sheetId="6" r:id="rId7"/></sheets>')
   if advanced.exists() and name=='xl/_rels/workbook.xml.rels' and b'worksheets/sheet6.xml' not in data:
    data=data.replace(b'</Relationships>',b'<Relationship Id="rId7" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet6.xml"/></Relationships>')
   if advanced.exists() and name=='[Content_Types].xml' and b'/xl/worksheets/sheet6.xml' not in data:
    data=data.replace(b'</Types>',b'<Override PartName="/xl/worksheets/sheet6.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
   for number,rid,title,filename in extra_sheets:
    target=f'worksheets/sheet{number}.xml'
    if name=='xl/workbook.xml' and f'name="{title}"'.encode() not in data:
     data=data.replace(b'</sheets>',f'<sheet name="{title}" sheetId="{number}" r:id="{rid}"/></sheets>'.encode())
    if name=='xl/_rels/workbook.xml.rels' and target.encode() not in data:
     data=data.replace(b'</Relationships>',f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="{target}"/></Relationships>'.encode())
    if name=='[Content_Types].xml' and f'/xl/{target}'.encode() not in data:
     data=data.replace(b'</Types>',f'<Override PartName="/xl/{target}" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'.encode())
   dest.writestr(name,data)
  if advanced.exists() and 'xl/worksheets/sheet6.xml' not in source.namelist():dest.writestr('xl/worksheets/sheet6.xml',make_sheet('advanced_test_results.csv'))
  for number,_,_,filename in extra_sheets:
   target=f'xl/worksheets/sheet{number}.xml'
   if target not in source.namelist():dest.writestr(target,make_sheet(filename))
 os.replace(tmp,wb)
finally:
 if os.path.exists(tmp):os.remove(tmp)
print('Synchronized workbook from CSV files.')
