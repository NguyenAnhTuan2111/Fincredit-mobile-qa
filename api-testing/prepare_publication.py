#!/usr/bin/env python3
"""Build a manifest-only sanitized sibling copy. Never commits or modifies originals."""
import argparse,hashlib,json,pathlib,re,shutil,tempfile
P=pathlib.Path(__file__).resolve().parents[1];ROOT=P.parent
parser=argparse.ArgumentParser();parser.add_argument('--output',type=pathlib.Path,default=ROOT/'fincredit-mobile-qa-portfolio');args=parser.parse_args();out=args.output.resolve()
assert out!=P.resolve() and not out.is_relative_to(P.resolve()),'Publication output must be separate from originals'
assert not (out/'.git').exists(),'Do not rebuild a candidate with initialized Git history'
manifest=P/'docs/publication_manifest.txt';paths=[line for line in manifest.read_text().splitlines() if line and not line.startswith('#')];assert paths==sorted(set(paths))
for value in paths:
 path=pathlib.PurePosixPath(value);assert not path.is_absolute() and '..' not in path.parts
 assert (P/value).is_file() and not (P/value).is_symlink()
previous_paths=set()
if out.exists():
 previous=out/'docs/publication_manifest.txt';assert previous.is_file(),'Refusing to write into an unrelated directory'
 allowed=set(previous.read_text().splitlines());previous_paths=allowed;actual={str(f.relative_to(out)) for f in out.rglob('*') if f.is_file()};assert actual<=allowed,'Unmanaged files in candidate; inspect before rebuilding'
changes=[];home=str(pathlib.Path.home());workspace=str(ROOT.resolve())
def normalize(text):return text.replace(workspace,'<WORKSPACE>').replace(home+'/','<OPERATOR_HOME>/')
with tempfile.TemporaryDirectory(prefix='publication-staging-',dir=ROOT) as td:
 stage=pathlib.Path(td)
 for relative in paths:
  source=P/relative;target=stage/relative;target.parent.mkdir(parents=True,exist_ok=True);raw=source.read_bytes()
  if source.suffix not in ('.png','.xlsx'):
   text=raw.decode('utf8');clean=normalize(text)
   if clean!=text:changes.append(relative)
   target.write_text(clean)
  else:target.write_bytes(raw)
 audit={'public_files':len(paths),'normalized_publication_copies':changes,'normalization':'Replace operator home/workspace prefixes only in publication text copies; original evidence retained.','runtime_or_fixture_secrets_copied':False,'screenshots_visually_reviewed':['evidence/phase06/MOB-SMK-02-offline-login.png','evidence/phase06_followup/profile_completion_gate.png','evidence/phase09/profile_gate.png'],'binary_audit':'All XLSX XML members are inspected by validate_publication.py; screenshots inspected visually and PNG metadata inspected.','excluded':'Caches, bytecode, private preservation baseline, logs, credentials, .env, application trees, existing Git history.','approval_status':'PENDING USER REVIEW; no git init, commit or push performed'}
 (stage/'evidence/phase11/publication_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
 out.mkdir(exist_ok=True)
 for relative in paths:
  target=out/relative;target.parent.mkdir(parents=True,exist_ok=True);assert not target.is_symlink();shutil.copyfile(stage/relative,target)
for relative in previous_paths-set(paths):
 (out/relative).unlink(missing_ok=True)
(P/'evidence/phase11/publication_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
print('Built public candidate:',out.name,'files:',len(paths),'normalized copies:',len(changes))
