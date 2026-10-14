"""Derive one metadata-only continuation from held dispatcher helper bodies."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def ref(path):
    raw = (ROOT/path).read_bytes()
    return {'path': path, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    original_path = '.runtime/natural-contract-five-dispatch-preparation/dispatch_once.py'
    original = (ROOT/original_path).read_text(encoding='utf-8')
    assert ref(original_path)['sha256'] == '4fd74a336b6c9fe8691ba973c05b06f9d07914d1f94d1291165045acf5969762'
    probe_path = '.runtime/natural-five-collection-probe-actual-47ba9b7554ee41b294eadc0ff887be4a/SSH.stdout.txt'
    probe = json.loads((ROOT/probe_path).read_bytes())
    assert probe['direct_nonlink_manifest_count'] == 1 and len(probe['original_glob_results']) == 2
    current = probe['records']+[r['manifest'] for r in probe['direct_nonlink_manifests']]
    current = [{k:v for k,v in r.items() if k != 'text'} for r in current]
    assert len(current) == 7
    tree = ast.parse(original)
    helpers = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name != 'main']
    assert len(helpers) == 10
    declarations = []
    for n in tree.body:
        if isinstance(n,(ast.Import,ast.ImportFrom)) or isinstance(n,ast.Assign) and any(
                isinstance(t,ast.Name) and t.id in {'ROOT','HERE','FREEZE_BYTES','FREEZE_SHA','MANIFEST_BYTES','MANIFEST_SHA','CASE_NAMES'} for t in n.targets):
            declarations.append(ast.get_source_segment(original,n))
    header = '\n'.join(declarations)+'\n'
    header += "SELF=Path('/tmp/collect_natural5_original_498721749b5847358158255d8bfe3993.py')\n"
    header += "OUTPUT=Path('/tmp/djai-natural5-metadata-continuation-498721749b5847358158255d8bfe3993')\n"
    header += 'CURRENT_PROBE_ROWS='+repr(current)+'\n'
    header += 'PROBE_REFERENCE='+repr(ref(probe_path))+'\n'
    header += '\n\n'.join(ast.get_source_segment(original,n) for n in helpers)+'\n\n'
    body = header+(HERE/'continuation_main.py.txt').read_text(encoding='utf-8')
    target = HERE/'collect_once.py'
    with target.open('xb') as stream:
        stream.write(body.encode())
    new = ast.parse(body)
    after = {n.name:ast.dump(n,include_attributes=False) for n in new.body if isinstance(n,ast.FunctionDef)}
    assert all(ast.dump(n,include_attributes=False) == after[n.name] for n in helpers)
    proposal = {'schema':'natural-five-metadata-only-continuation-source-v1', 'status':'source_only_not_invoked',
        'operator_reference':ref(target.relative_to(ROOT).as_posix()),'original_operator_reference':ref(original_path),
        'actual_current_probe_reference':ref(probe_path),'helper_ASTs_exact':[n.name for n in helpers],
        'scope':'Read original completed guard and one direct nonlink core manifest. Seven current probe owners are retained; other metadata and452 source rows are freshly captured with that temporal scope. Failed original collector remains failed; no original terminal is recreated.',
        'source_rows':452,'metadata_leaves_max':32,'metadata_leaf_bytes_max':4194304,'expanded_bytes_max':16777216,
        'remote_operator':'/tmp/collect_natural5_original_498721749b5847358158255d8bfe3993.py',
        'command':['/workspaces/djai-engine/.venv/bin/python','-I','-B','/tmp/collect_natural5_original_498721749b5847358158255d8bfe3993.py',
                   '--operator-bytes',str(len(body.encode())),'--operator-sha256',hashlib.sha256(body.encode()).hexdigest()],
        'cwd':'/workspaces/djai-engine','no_guard_test_model_render_replay':True,'natural_acceptance':False}
    p = HERE/'CONTINUATION-SOURCE-PROPOSAL.json'
    with p.open('xb') as stream:
        stream.write((json.dumps(proposal,indent=2,sort_keys=True)+'\n').encode())
    print(json.dumps({'operator':proposal['operator_reference'],'proposal':ref(p.relative_to(ROOT).as_posix())}))


if __name__ == '__main__':
    main()
