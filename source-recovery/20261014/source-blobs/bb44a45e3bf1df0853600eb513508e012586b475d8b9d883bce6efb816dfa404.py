"""Build source-only exact21 isolated-worktree admission; no installation."""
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
    plan_path = '.runtime/canonical128-installation-plan-preparation/PLAN.json'
    plan = json.loads((ROOT/plan_path).read_bytes())
    assert ref(plan_path)['sha256'] == '6cbd0d6466bf77721680051b3e17e8f7d400aec250c5309b43a971bfbafab3da'
    before = json.loads((ROOT/plan['base_epoch_reference']['path']).read_bytes())
    rows = list(plan['targets'])
    public = '.runtime/canonical128-full-regression-preparation/test_canonical_prepared_refusal.py'
    assert ref(public)['sha256'] == '525aead45bdc02e974e2f61f0c4c34eff470259d214641b22994e44cc796c0cc'
    rows.append({'target': 'tests/test_canonical_prepared_refusal.py', 'before': None,
                 'after': ref(public), 'kind': 'genuine_public_refusal_regression'})
    assert len(rows) == 21 and len({r['target'] for r in rows}) == 21
    proposed = {r['path']: r for r in before['files']}
    for row in rows:
        assert ref(row['after']['path']) == row['after']
        if row['target'].startswith(('src/djai/', 'tests/')):
            proposed[row['target']] = dict(row['after'], path=row['target'])
    sources = sorted(p for p in proposed if p.startswith('src/djai/'))
    tests = sorted(p for p in proposed if p.startswith('tests/'))
    scripts = sorted(p for p in proposed if p.startswith('scripts/'))
    assert (len(sources), len(tests), len(scripts), len(proposed)) == (128, 127, 53, 308)
    peer = '.runtime/canonical128-installation-plan-independent/SOURCE-REVIEW.json'
    actual = '.runtime/canonical128-fixture-full-regression-actual-independent/QUALIFIED.json'
    assert ref(actual)['sha256'] == '4ce51a6dd2a400ed5f3e8a3b51d213d8715af94db5789ec279fd87255cd3be25'
    # Exact current independently authored bodies are pinned as source inputs;
    # the installer does not invent an independent outcome from this builder.
    manifest = {'schema': 'canonical128-isolated-review-installation-v1',
                'status': 'source_only_not_invoked',
                'source_root': str(ROOT),
                'target_root': 'C:/Users/Opera/Projects/DJAI-prepared-production-review',
                'head': '799b02783963bfb45860f9eb19f8088c885f9ec9',
                'branch': 'codex/prepared-entry-production-integration',
                'plan_reference': ref(plan_path), 'source_review_reference': ref(peer),
                'fullsuite_actual_reference': ref(actual),
                'before_epoch_reference': plan['base_epoch_reference'],
                'before_rows': before['files'], 'targets': rows,
                'after_rows': [proposed[p] for p in sorted(proposed)],
                'production_members': sources, 'permanent_test_members': tests, 'script_members': scripts,
                'target_count': 21, 'replacements': 8, 'new_files': 13,
                'scope': 'Isolated Git review copy only. Default refusal is verified safety behavior; genuine public positive CI remains required and may fail. No canonical activation, commit, merge or CI claim.'}
    raw = (json.dumps(manifest, sort_keys=True, indent=2)+'\n').encode()
    with (HERE/'MANIFEST.json').open('xb') as stream:
        stream.write(raw)
    ast.parse((HERE/'install_once.py').read_bytes())
    print(json.dumps({'manifest': ref((HERE/'MANIFEST.json').relative_to(ROOT).as_posix()),
                      'operator': ref((HERE/'install_once.py').relative_to(ROOT).as_posix())}))


if __name__ == '__main__':
    main()
