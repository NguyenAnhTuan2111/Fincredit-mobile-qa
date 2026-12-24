#!/usr/bin/env python3
"""Check sanitized phase 04 read-only query results against independent fixture values."""
import json,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
path=P/'evidence/phase04/database_readonly_sanitized.jsonl'
r={x['check']:x for x in (json.loads(line) for line in path.read_text().splitlines() if line.strip())}
a=r['DB-02']['installments']; b={x['label']:x for x in r['DB-05']['scenarios']}; c={x['label']:x for x in r['DB-08']['scenarios']}
checks={
'DB-01':r['DB-01']['loan_count']==1 and r['DB-01']['all_owned'] is True,
'DB-02':len(a)==3 and [(x['principal'],x['interest'],x['total'],x['remaining']) for x in a]==[(33.34,1,34.34,66.67),(33.34,.67,34.01,33.33),(33.33,.33,33.66,0)],
'DB-03':r['DB-03']['dates']==['2027-02-28','2027-03-31'] and r['DB-03']['duplicate_groups']==0,
'DB-04':r['DB-04']['payment_count']==1 and all(r['DB-04'][k] for k in ['matches_schedule','manual','paid']),
'DB-05':set(b)=={'KEYMISMATCH','REPLAY'} and all(v['payment_count']==1 for v in b.values()),
'DB-06':r['DB-06']['opening_principal']==60000000 and r['DB-06']['outstanding']==55000000 and r['DB-06']['paid_principal']==5000000 and r['DB-06']['reconciled'],
'DB-07':r['DB-07']['mismatched_collateral_links']==0 and r['DB-07']['mismatched_legacy_links']==0,
'DB-08':set(c)=={'DTI','EQUAL','LTV'} and all(v['stored_dti']==v['independent_dti']==.28 for v in c.values()) and c['EQUAL']['stored_ltv']==c['EQUAL']['independent_ltv']==.3 and c['LTV']['stored_ltv']==c['LTV']['independent_ltv']==.6 and c['EQUAL']['collateral_value']==200000000 and c['LTV']['collateral_value']==100000000}
output={'assertions':len(checks),'passed':sum(checks.values()),'failed':sum(not x for x in checks.values()),'checks':checks}
(P/'evidence/phase04/database_assertions_sanitized.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(output))
raise SystemExit(1 if output['failed'] else 0)
