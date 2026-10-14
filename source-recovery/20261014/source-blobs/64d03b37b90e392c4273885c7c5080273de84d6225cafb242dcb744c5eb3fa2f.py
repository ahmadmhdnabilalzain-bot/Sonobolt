"""Prepare a finite installer and plan; never invoke the installer."""
import ast
import hashlib
import json
from pathlib import Path
import uuid

ROOT = Path.cwd()
BASE = 'development/ci-current116-fixture-admission-repair-successor/'
PREP = '.runtime/ci-current116-fixture-repair-installation-preparation/'
OUT = ROOT / PREP
SOURCE = BASE + 'SOURCE-PROPOSAL.json'
SOURCE_BYTES = 73508
SOURCE_SHA = 'a251a358d44fc7cc786d3aba8a73a0888b14b74e9a494e2b9d0bd4f567d24d53'
ORIGINAL = '.runtime/turbo-current-adjacent-operator-preparation/install_current_adjacent_once.py'


def encoded(d):
    return (json.dumps(d, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def ref(path, raw):
    return {'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def write(name, raw):
    with (OUT/name).open('xb') as f:
        f.write(raw)
    assert (OUT/name).read_bytes() == raw


MAIN = '''def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--self-bytes', required=True, type=int)
    parser.add_argument('--self-sha256', required=True)
    parser.add_argument('--install', required=True, action='store_true')
    args = parser.parse_args()
    root = args.root
    require(sys.version_info[:2] == (3, 11), 'Use the reviewed installed Python 3.11 runtime.')
    require(root.is_absolute() and root.resolve(strict=True) == root
            and Path.cwd().resolve(strict=True) == root, 'Use exact active repository cwd.')
    self_path = Path(__file__).absolute()
    require(self_path == root/OPERATOR, 'Operator path changed.')
    held = {self_path: hold(self_path, (args.self_bytes, args.self_sha256))}
    def retain(row):
        row_shape(row); path = relative(root, row['path'])
        proof = hold(path, (row['bytes'], row['sha256']))
        if path in held:
            require(held[path] == proof, 'Contradictory original authority.')
        else:
            held[path] = proof
        return path, proof
    _, proposal_proof = retain({'path':PROPOSAL,'bytes':PROPOSAL_BYTES,'sha256':PROPOSAL_SHA})
    _, plan_proof = retain({'path':PLAN,'bytes':PLAN_BYTES,'sha256':PLAN_SHA})
    proposal = decode(proposal_proof[0]); plan = decode(plan_proof[0])
    require(proposal['schema'] == 'ci-current116-fixture-repair-complete-source-proposal-v1'
            and proposal['status'] == 'source_only_pending_independent_review_not_installed_not_executed'
            and len(proposal['files']) == proposal['owned_count'] == 30
            and len(proposal['external_files']) == proposal['external_count'] == 344,
            'Exact reviewed 374-row proposal shape differs.')
    rows = [{'path':PROPOSAL_BASE+'/'+name, **row} for name,row in proposal['files'].items()]
    rows += [{'path':name, **row} for name,row in proposal['external_files'].items()]
    require(len({r['path'] for r in rows}) == 374, 'Proposal duplicates original identities.')
    for row in rows:
        retain(row)
    require(plan['schema'] == 'ci-current116-fixture-installation-manifest-v1'
            and plan['status'] == 'prospective_root_only_not_invoked'
            and plan['attempt'] == ATTEMPT and len(plan['entries']) == 13
            and [e['target'] for e in plan['entries']] == list(TARGETS)
            and plan['source_proposal_reference'] == {'path':PROPOSAL,'bytes':PROPOSAL_BYTES,'sha256':PROPOSAL_SHA},
            'Exact thirteen-target installation plan differs.')
    materials = []; new_parents = {}
    existing = 0; new = 0
    for entry in plan['entries']:
        require(set(entry) == {'target','kind','before','after','preserved_original','proposed_body'},
                'Installation entry shape differs.')
        target = relative(root, entry['target'])
        row_shape(entry['after'])
        require(entry['after']['path'] == entry['target']
                and target.relative_to(root).as_posix() in TARGETS
                and not target.is_relative_to(root/'.github')
                and not target.is_relative_to(root/'src') and not target.is_relative_to(root/'tests'),
                'Forbidden installation target.')
        proposed_path, proposed = retain(entry['proposed_body'])
        require(proposed_path == root/PROPOSAL_BASE/'proposed'/entry['target']
                and identity(proposed[0]) == (entry['after']['bytes'],entry['after']['sha256']),
                'Exact staged body association differs.')
        if entry['kind'] == 'existing':
            existing += 1
            original_path, original = retain(entry['before'])
            backup_path, backup = retain(entry['preserved_original'])
            require(original_path == target and entry['before']['path'] == entry['target']
                    and backup_path == root/PROPOSAL_BASE/'originals'/entry['target']
                    and backup[0] == original[0], 'Preserved predecessor association differs.')
        else:
            require(entry['kind'] == 'new' and entry['before'] is None
                    and entry['preserved_original'] is None, 'New target cannot claim a predecessor.')
            new += 1
            new_parents[target] = ancestry(target)
            require(not os.path.lexists(target), 'New CURRENT metadata already exists.')
        materials.append((target, proposed[0], entry))
    require(existing == 8 and new == 5, 'Require exactly eight existing and five absent targets.')
    sources = proposal['production_members']; tests = proposal['permanent_test_members']
    require(plan['production_members'] == sources and plan['permanent_test_members'] == tests,
            'Plan source/test membership differs.')
    def membership():
        require(sorted(p.relative_to(root).as_posix() for p in (root/'src/djai').rglob('*.py')) == sources
                and len(sources) == 116 and
                sorted(p.relative_to(root).as_posix() for p in (root/'tests').rglob('*.py')) == tests
                and len(tests) == 125, 'Whole canonical source/test epoch changed.')
    def unpublished_absence(published):
        for path, parents in new_parents.items():
            require(ancestry(path) == parents, 'New target original ancestors changed.')
            if path not in published:
                require(not os.path.lexists(path), 'Foreign new-target collision; refuse publication.')
    membership()
    require(set(sources+tests) <= {p.relative_to(root).as_posix() for p in held}, 'Missing whole epoch proofs.')
    reprove(held, {}); unpublished_absence({})
    folder = root/PREPARATION/('attempt-'+ATTEMPT)
    folder_parents = ancestry(folder)
    require(not os.path.lexists(folder), 'One-use installation attempt already exists.')
    folder.mkdir()
    folder_owner = (folder.lstat().st_dev,folder.lstat().st_ino,folder.lstat().st_mode)
    def directory_proof():
        s = folder.lstat()
        require((s.st_dev,s.st_ino,s.st_mode) == folder_owner and stat.S_ISDIR(s.st_mode)
                and folder.resolve(strict=True) == folder and ancestry(folder) == folder_parents,
                'Original installation directory changed.')
    staged = {}; backups = {}; published = {}; receipt = None
    try:
        directory_proof(); reprove(held, {}); membership(); unpublished_absence({})
        # Preserve all eight original targets and stage all thirteen before any publication.
        for index,(target,body,entry) in enumerate(materials):
            directory_proof(); unpublished_absence({})
            if entry['kind'] == 'existing':
                backup_path = folder/(str(index).zfill(2)+'-original.txt')
                backups[backup_path] = owned_write(backup_path, held[target][0], ancestry(backup_path))
            parents = held[target][2] if entry['kind'] == 'existing' else new_parents[target]
            temporary = target.with_name(target.name+'.fixture-epoch-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(temporary), 'Staging collision; refuse replacement.')
            staged[target] = (temporary, owned_write(temporary,body,parents))
        require(len(backups) == 8 and len(staged) == 13, 'All backups/stages must precede publication.')
        directory_proof(); reprove(held, {}); reprove(backups, {}); membership(); unpublished_absence({})
        for temporary,proof in staged.values():
            require(hold(temporary) == proof, 'Original stage changed before publication.')
        for target,body,entry in materials:
            directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
            membership(); unpublished_absence(published)
            temporary, staging = staged[target]
            require(hold(temporary) == staging, 'Original stage changed.')
            if entry['kind'] == 'existing':
                require(ancestry(target) == held[target][2] and hold(target) == held[target],
                        'Concurrent predecessor changed; refuse replacement.')
                # Serialized writer proof; no kernel compare-and-swap claim.
                os.replace(temporary,target)
                result = hold(target,identity(body))
                require(result[1][:6] == staging[1][:6] and result[2] == staging[2],
                        'Publication lost original stage owner.')
            else:
                require(ancestry(target) == new_parents[target] and not os.path.lexists(target),
                        'New target collided before exclusive publication.')
                result = owned_write(target,staging[0],new_parents[target])
                require(hold(temporary) == staging, 'Stage changed during new-target publication.')
            published[target] = result
        require(len(published) == 13, 'Incomplete thirteen-target publication.')
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(); unpublished_absence(published)
        # Only the five unused, still-original stages may be removed.
        for target,body,entry in materials:
            if entry['kind'] == 'new':
                temporary,proof = staged[target]
                require(hold(temporary) == proof, 'Original new-target stage changed before cleanup.')
                remove_owned(temporary,proof[1][:4],proof[2])
                require(not os.path.lexists(temporary), 'Owned stage cleanup failed or foreign stage appeared.')
        value = {'schema':'ci-current116-fixture-installation-receipt-v1',
                 'status':'source_installed_fresh_exact_SHA_CI_pending','attempt':ATTEMPT,
                 'source_proposal':{'path':PROPOSAL,'bytes':PROPOSAL_BYTES,'sha256':PROPOSAL_SHA},
                 'installation_manifest':{'path':PLAN,'bytes':PLAN_BYTES,'sha256':PLAN_SHA},
                 'installed':[entry['after'] for _,_,entry in materials],
                 'original_predecessor_owners':[{'identity':entry['before'],
                                                'physical':held[target][1],'parents':held[target][2]}
                                               for target,_,entry in materials if entry['kind']=='existing'],
                 'originally_absent_targets':[{'path':str(p),'parents':v} for p,v in new_parents.items()],
                 'original_backups':[{'path':str(p),'bytes':len(v[0]),'sha256':hashlib.sha256(v[0]).hexdigest(),
                                     'physical':v[1],'parents':v[2]} for p,v in backups.items()],
                 'published_original_owners':[{'path':str(p),'physical':v[1],'parents':v[2]} for p,v in published.items()],
                 'source_members':116,'permanent_python_files':125,'tests_executed':False,
                 'ci_execution':False,'workflow_installed':False,'merge_clearance':False}
        receipt_path = folder/'INSTALLED.json'
        receipt = (receipt_path,owned_write(receipt_path,encoded(value),ancestry(receipt_path)))
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(); unpublished_absence(published)
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed at final proof.')
        print(json.dumps({'installed':13,'existing':8,'new':5,'receipt':str(receipt[0]),
                          'receipt_bytes':len(receipt[1][0]),
                          'receipt_sha256':hashlib.sha256(receipt[1][0]).hexdigest(),
                          'tests_executed':False,'ci_execution':False,'merge_clearance':False}),flush=True)
        directory_proof(); reprove(held,published); reprove(published,{}); reprove(backups,{})
        membership(); unpublished_absence(published)
        require(hold(receipt[0]) == receipt[1], 'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:
            remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        for temporary,proof in staged.values():
            remove_owned(temporary,proof[1][:4],proof[2])
        # Keep literal backups, completed publications and foreign leaves for root recovery.
        raise


if __name__ == '__main__':
    main()
'''


def main():
    assert not OUT.exists()
    raw = (ROOT/SOURCE).read_bytes()
    assert len(raw)==SOURCE_BYTES and hashlib.sha256(raw).hexdigest()==SOURCE_SHA
    source = json.loads(raw)
    assoc = json.loads((ROOT/BASE/'BOOTSTRAP-ASSOCIATION.json').read_bytes())
    proposal = json.loads((ROOT/BASE/'PROPOSAL.json').read_bytes())
    before = {r['path']:r for r in proposal['historical_originals']+assoc['preserved_ci_originals']}
    attempt = uuid.uuid4().hex
    entries = []
    for r in assoc['prospective_installation_rows']:
        target = r['path']
        material = BASE+'proposed/'+target
        body = (ROOT/material).read_bytes()
        assert ref(target,body)==r
        if target in before:
            assert ref(target,(ROOT/target).read_bytes())==before[target]
            original_path = BASE+'originals/'+target
            assert (ROOT/original_path).read_bytes()==(ROOT/target).read_bytes()
            original_ref = ref(original_path,(ROOT/original_path).read_bytes())
            kind = 'existing'; original = before[target]
        else:
            assert not (ROOT/target).exists() and not (ROOT/target).is_symlink()
            kind = 'new'; original = None; original_ref = None
        entries.append({'target':target,'kind':kind,'before':original,'after':r,
                        'preserved_original':original_ref,'proposed_body':ref(material,body)})
    assert len(entries)==13 and sum(e['kind']=='existing' for e in entries)==8
    plan = {'schema':'ci-current116-fixture-installation-manifest-v1',
            'status':'prospective_root_only_not_invoked','attempt':attempt,
            'source_proposal_reference':ref(SOURCE,raw),'entries':entries,
            'production_members':source['production_members'],
            'permanent_test_members':source['permanent_test_members'],
            'publication_semantics':'All eight predecessor backups and thirteen stages precede publication. Existing os.replace serialized proof has no kernel CAS guarantee. New targets use exclusive original-owner xb writes; collisions fail closed. Preserve partial publications and foreign targets; clean only owned stages/receipt on failure.',
            'claims':{'tests_executed':False,'ci_execution':False,'merge_clearance':False}}
    plan_raw=encoded(plan)
    old=(ROOT/ORIGINAL).read_bytes()
    assert len(old)==15401 and hashlib.sha256(old).hexdigest()=='453856d123684fafef59d7549b820e4249d51cc2e9e57d62b01a59c00c9a9621'
    text=old.decode()
    helpers=text[text.index('MAX_LEAF ='):text.index('def main():')]
    targets=tuple(e['target'] for e in entries)
    header='"""Root-only finite fixture/CI source installation; no tests or target imports."""\n'+\
           'import argparse\nimport hashlib\nimport json\nimport os\nfrom pathlib import Path, PurePosixPath\nimport re\nimport stat\nimport sys\n\n'
    constants={'PROPOSAL':SOURCE,'PROPOSAL_BYTES':SOURCE_BYTES,'PROPOSAL_SHA':SOURCE_SHA,
               'PLAN':PREP+'INSTALLATION-MANIFEST.json','PLAN_BYTES':len(plan_raw),
               'PLAN_SHA':hashlib.sha256(plan_raw).hexdigest(),'ATTEMPT':attempt,
               'TARGETS':targets,'PROPOSAL_BASE':BASE.rstrip('/'),
               'PREPARATION':PREP.rstrip('/'),'OPERATOR':PREP+'install_fixture_admissions_once.py'}
    code=(header+''.join(k+' = '+repr(v)+'\n' for k,v in constants.items())+'\n'+helpers+MAIN).encode()
    ast.parse(code)
    a={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(old).body if isinstance(n,ast.FunctionDef)}
    b={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(code).body if isinstance(n,ast.FunctionDef)}
    assert set(a)==set(b) and [n for n in a if a[n]!=b[n]]==['main']
    OUT.mkdir()
    write('INSTALLATION-MANIFEST.json',plan_raw)
    write('install_fixture_admissions_once.py',code)
    prep={'schema':'ci-current116-fixture-installer-source-preparation-v1','status':'source_only_uninvoked',
          'operator_reference':ref(PREP+'install_fixture_admissions_once.py',code),
          'plan_reference':ref(PREP+'INSTALLATION-MANIFEST.json',plan_raw),
          'source_proposal_reference':ref(SOURCE,raw),'original_operator_reference':ref(ORIGINAL,old),
          'exact_inherited_helper_count':len(a)-1,'all_inherited_helper_asts_exact':True,
          'inherited_helper_source_area_bytes_exact':True,'attempt':attempt,
          'operator_command':['<installed Python 3.11>','-I','-B',PREP+'install_fixture_admissions_once.py',
                              '--root','<exact repository root>','--self-bytes',str(len(code)),
                              '--self-sha256',hashlib.sha256(code).hexdigest(),'--install'],
          'target_count':13,'existing_count':8,'new_count':5,'source_row_count':374,
          'tests_executed':False,'ci_execution':False,'merge_clearance':False}
    prep_raw=encoded(prep);write('PREPARATION.json',prep_raw)
    for r in (prep['operator_reference'],prep['plan_reference'],ref(PREP+'PREPARATION.json',prep_raw)):
        print(json.dumps(r))


if __name__ == '__main__':
    main()
