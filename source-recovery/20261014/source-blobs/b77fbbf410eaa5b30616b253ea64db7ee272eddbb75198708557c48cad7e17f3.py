"""Prepare private test-output relocation only; do not import/execute target code."""
import ast
import hashlib
import json
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI')
folder=root/'.runtime/tmp-volume-verification-preparation';folder.mkdir(exist_ok=False)
rows=[]
for source,target,replacements in (
 ('scripts/run_guarded_check.py','.runtime/run_guarded_check_tmp.py',[
  ("folder = root/'.runtime/verification'/('guarded-'+uuid.uuid4().hex)","folder = Path('/tmp/djai-guarded-verification')/('guarded-'+uuid.uuid4().hex)"),
  ("(root/'.runtime/temp').mkdir(parents=True, exist_ok=True)","Path('/tmp/djai-guarded-temp').mkdir(parents=True, exist_ok=True)"),
  ("TEMP=str(root/'.runtime/temp'), TMP=str(root/'.runtime/temp')","TEMP='/tmp/djai-guarded-temp', TMP='/tmp/djai-guarded-temp'")]),
 ('scripts/verify_autonomous_mix.py','.runtime/verify_autonomous_mix_tmp.py',[
  ("folder = ROOT/'benchmarks/autonomous-mix'/('evaluation-'+uuid.uuid4().hex)","folder = Path('/tmp/djai-autonomous-mix')/('evaluation-'+uuid.uuid4().hex)")])):
    before=(root/source).read_bytes();text=before.decode()
    for old,new in replacements:
        assert text.count(old)==1,(source,old)
        text=text.replace(old,new)
    after=text.encode();ast.parse(after)
    with (folder/(Path(source).name+'.original.txt')).open('xb') as stream:stream.write(before)
    with (root/target).open('xb') as stream:stream.write(after)
    oldtree=ast.parse(before);newtree=ast.parse(after)
    funcs=lambda tree:{node.name:ast.dump(node,include_attributes=False) for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))}
    oldfunc,newfunc=funcs(oldtree),funcs(newtree)
    changed=[name for name in oldfunc if oldfunc[name]!=newfunc[name]]
    assert changed==['main'] and oldfunc.keys()==newfunc.keys()
    rows.append({'source':source,'before_bytes':len(before),'before_sha256':hashlib.sha256(before).hexdigest(),
      'target':target,'after_bytes':len(after),'after_sha256':hashlib.sha256(after).hexdigest(),
      'changed_function_ASTs':changed,'replacements':replacements})
manifest=json.loads((root/'.runtime/technique-parent-state-root-preparation/COMMAND-MANIFEST.json').read_bytes())
for key in ('command','guard_command'):
    manifest[key]=[x.replace('/workspaces/djai-engine/.runtime/verification-workspaces/technique-current247-', '/tmp/djai-technique-current247-')
                    .replace('/workspaces/djai-engine/.runtime/cloud-reports/technique-current247-','/tmp/djai-technique-current247-')
                    .replace('scripts/run_guarded_check.py','.runtime/run_guarded_check_tmp.py') for x in manifest[key]]
for key in ('basetemp','junit'):
    manifest['one_use'][key]=manifest['one_use'][key].replace('/workspaces/djai-engine/.runtime/verification-workspaces/technique-current247-', '/tmp/djai-technique-current247-').replace('/workspaces/djai-engine/.runtime/cloud-reports/technique-current247-', '/tmp/djai-technique-current247-')
manifest['status']='private_tmp_output_relocation_only_not_executed'
manifest['public_or_CI_activation']=False
with (folder/'TECHNIQUE42-COMMAND-MANIFEST.json').open('xb') as stream:stream.write((json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode())
proposal={'schema':'same-host-private-tmp-verification-output-relocation-v1','rows':rows,
 'scope':'Actual same public CLI/engine and original tests/caps, private driver output relocation only. No canonical script installation, current CI or music acceptance.',
 'unchanged':['ROOT/PYTHONPATH/cwd actual project','all116 production/126 permanent tests','all public worker assertion/function ASTs','same original guard caps','2/3/20 sources/durations/carrier checks','all42 original test ASTs/flags'],
 'original_cleanup_status':'Four-tree archival failed during protected process probe before archive or deletion; original roots retained.',
 'claimed_execution':False}
with (folder/'SOURCE-PROPOSAL.json').open('xb') as stream:stream.write((json.dumps(proposal,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(proposal))
