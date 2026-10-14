"""Constructed metadata controls for genuine installed-code closure and parent ownership.

These tests do not run pYIN, render audio, or start an OS worker. The only
controlled implementation boundary is the explicit two-leaf installed-path
list. All original-byte/FD/ancestry checks, closure construction and controller
permission/finality code below are the actual candidate implementations.
"""
from copy import deepcopy
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import types

import pytest

ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / 'development/pyin-production-integration-candidate'
NAMESPACE = '_pyin_original_implementation_closure_controls'


def _physical(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def _parents(path):
    rows=[]
    for p in [path,*path.parents]:
        s=p.lstat()
        assert stat.S_ISDIR(s.st_mode) and not p.is_symlink() and p.resolve()==p
        rows.append([str(p),s.st_dev,s.st_ino,s.st_mode])
    return rows


def _hold(path):
    assert path.is_absolute() and not path.is_symlink() and path.resolve(strict=True)==path
    before=_physical(path.lstat());parents=_parents(path.parent)
    assert stat.S_ISREG(before[2]) and before[3]==1 and before[4]<=16*1024**2
    with path.open('rb') as f:
        assert _physical(os.fstat(f.fileno()))[:-1]==before[:-1]
        raw=f.read(before[4]+1)
        assert _physical(os.fstat(f.fileno()))[:-1]==before[:-1]
    assert len(raw)==before[4] and _physical(path.lstat())==before and _parents(path.parent)==parents
    return raw,{'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},before,parents


@pytest.fixture(autouse=True)
def source_epoch():
    association_path=FOLDER/'CURRENT-SOURCE-ASSOCIATION.json'
    association_raw,association_identity,association_physical,association_parents=_hold(association_path)
    association=json.loads(association_raw)
    assert association['schema']=='queue-current-pyin-canonical-admission-v1'
    canonical_mode=os.environ.get('DJAI_PYIN_CANONICAL')
    assert canonical_mode in (None,'1')
    origin_path=FOLDER/'SOURCE-ORIGIN.json'
    raw,identity,physical,parents=_hold(origin_path)
    historical=json.loads(raw)
    assert identity=={**association['historical_private_origin'],'path':str(origin_path)}
    setup_names={'development/pyin-production-integration-candidate/tests/conftest.py',
                 'development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py'}
    assert set(association['setup_files'])==setup_names
    if canonical_mode=='1':
        origin=association
        assert len(origin['production_epochs']['integrated']['members'])==128
        assert len(origin['permanent_test_epochs']['integrated']['members'])==127
    else:
        # No historical subject or whole epoch is substituted in private mode.
        origin={**historical,'files':{**historical['files'],**association['setup_files']}}
    source_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    test_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert set(origin['production_epochs'])==set(origin['permanent_test_epochs'])=={'baseline','integrated'}
    matches=[]
    for label in ('baseline','integrated'):
        prod=origin['production_epochs'][label];tests=origin['permanent_test_epochs'][label]
        if prod['members']!=source_members or tests['members']!=test_members:continue
        assert set(prod['files'])==set(prod['members']) and set(tests['files'])==set(tests['members'])
        rows={**prod['files'],**tests['files']}
        if all(row['path']==name and _hold(ROOT/name)[1]=={**row,'path':str(ROOT/name)}
               for name,row in rows.items()):matches.append(label)
    assert len(matches)==1,'Exactly one complete source+test epoch is required; no mixed-file union.'
    selected=matches[0]
    canonical_mode=os.environ.get('DJAI_PYIN_CANONICAL')
    assert canonical_mode in (None,'1')
    if canonical_mode=='1':assert selected=='integrated'
    private_source_members=sorted(p.relative_to(ROOT).as_posix() for p in (FOLDER/'src/djai').glob('*.py'))
    private_test_members=sorted(p.relative_to(ROOT).as_posix() for p in (FOLDER/'tests').glob('*.py'))
    own=Path(__file__).relative_to(ROOT).as_posix()
    required={own,*(str((FOLDER/'src/djai'/name).relative_to(ROOT).as_posix())
        for name in ('automatic_analysis.py','mix_controller.py','pyin_frontend.py'))}
    required.update(private_source_members+private_test_members)
    assert required<=set(origin['files'])
    files={**origin['files'],**origin['production_epochs'][selected]['files'],
           **origin['permanent_test_epochs'][selected]['files']}
    held=[]
    for relative,row in files.items():
        path=ROOT/relative;body,actual,stamp,chain=_hold(path)
        assert row['path']==relative and actual=={**row,'path':str(path)}
        held.append((path,body,actual,stamp,chain))
    try:yield selected
    finally:
        for path,body,actual,stamp,chain in held:
            assert _hold(path)==(body,actual,stamp,chain)
        assert _hold(origin_path)==(raw,identity,physical,parents)
        assert _hold(association_path)==(association_raw,association_identity,association_physical,association_parents)
        assert sorted(p.relative_to(ROOT).as_posix() for p in (FOLDER/'src/djai').glob('*.py'))==private_source_members
        assert sorted(p.relative_to(ROOT).as_posix() for p in (FOLDER/'tests').glob('*.py'))==private_test_members
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))==source_members
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==test_members


@pytest.fixture
def subjects(monkeypatch,tmp_path,source_epoch):
    canonical_mode=os.environ.get('DJAI_PYIN_CANONICAL')=='1'
    before={key for key in sys.modules if key==NAMESPACE or key.startswith(NAMESPACE+'.')}
    if canonical_mode:
        assert source_epoch=='integrated'
        frontend=importlib.import_module('djai.pyin_frontend')
        automatic=importlib.import_module('djai.automatic_analysis')
        controller=importlib.import_module('djai.mix_controller')
        for module in (frontend,automatic,controller):
            name=module.__name__.split('.')[-1]+'.py'
            assert Path(module.__file__).resolve()==ROOT/'src/djai'/name
            # source_epoch already retains the entire current canonical epoch.
            association=json.loads(_hold(FOLDER/'CURRENT-SOURCE-ASSOCIATION.json')[0])
            expected=association['production_epochs']['integrated']['files']['src/djai/'+name]
            assert _hold(ROOT/'src/djai'/name)[1]=={**expected,'path':str(ROOT/'src/djai'/name)}
    else:
        assert not before
        package=types.ModuleType(NAMESPACE)
        package.__path__=[str(FOLDER/'src/djai'),str(ROOT/'src/djai')]
        package.__package__=NAMESPACE
        from djai import __version__
        package.__version__=__version__
        monkeypatch.setitem(sys.modules,NAMESPACE,package)
        def load(name):
            spec=importlib.util.spec_from_file_location(NAMESPACE+'.'+name,FOLDER/'src/djai'/(name+'.py'))
            module=importlib.util.module_from_spec(spec)
            monkeypatch.setitem(sys.modules,spec.name,module);spec.loader.exec_module(module)
            return module
        frontend=load('pyin_frontend');automatic=load('automatic_analysis');controller=load('mix_controller')
    purelib=(tmp_path/'explicit_TEST_purelib/librosa').resolve()
    (purelib/'core').mkdir(parents=True)
    sequence=purelib/'sequence.py';pitch=purelib/'core/pitch.py'
    sequence.write_bytes(b'# explicit TEST original sequence source\n')
    pitch.write_bytes(b'# explicit TEST original pitch source\n')
    monkeypatch.setattr(frontend,'_installed_paths',lambda:[sequence,pitch])
    originals=frontend.capture_implementation_sources()
    try:yield types.SimpleNamespace(frontend=frontend,automatic=automatic,controller=controller,
        paths=[sequence,pitch],originals=originals,root=tmp_path)
    finally:
        if not canonical_mode:
            for key in list(sys.modules):
                if key==NAMESPACE or key.startswith(NAMESPACE+'.'):
                    if key not in before:sys.modules.pop(key,None)


def _write(path,value):
    raw=(json.dumps(value,sort_keys=True,allow_nan=False)+'\n').encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _case(s):
    """Construct a saved partial map/worker/receipt using genuine capture code."""
    a=s.automatic
    folder=s.root/'explicit_TEST_automatic_map';folder.mkdir()
    source=s.root/'original-upload.TEST';source.write_bytes(b'original constructed upload identity')
    worker_path=folder/'pitch.json'
    artifact={'status':'complete','source_sha256':a.file_digest(source),'duration_seconds':5.,
        'result_path':str(worker_path),'recurrence_execution':{
            'implementation_sources':deepcopy(s.originals),'scope':'TEST source ownership only'}}
    artifact_hash=_write(worker_path,artifact)
    branch={'name':'pitch','status':'complete','selection':{'selection':'pyin','checkpoint_required':False},
        'result_path':str(worker_path),'artifact_sha256':artifact_hash,'artifact_semantic_sha256':a.digest(artifact)}
    branch['selection_sha256']=a.digest(branch['selection'])
    report={'source':{'sha256':a.file_digest(source),'duration_seconds':5.},
        'analysis':{'pitch_tracking':deepcopy(artifact)},'processing':{
            'automatic_manifest_path':str(folder/'result.json'),'automatic_policy':a.POLICY,
            'full_music_understanding':False,'automatic_branches':[deepcopy(branch)]}}
    manifest={'status':'partial','policy_version':a.POLICY,'source_path':str(source),
        'source_sha256':report['source']['sha256'],'full_music_understanding':False,
        'manifest_path':str(folder/'result.json'),'branches':[deepcopy(branch)],
        'map_path':str(folder/'analysis.json'),'map_semantic_sha256':a.digest(report)}
    manifest['map_sha256']=_write(folder/'analysis.json',report)
    _write(folder/'result.json',manifest)
    return types.SimpleNamespace(folder=folder,source=source,artifact=artifact,branch=branch,
        report=report,manifest=manifest,worker_path=worker_path)


def _resave(s,c):
    c.branch['artifact_sha256']=_write(c.worker_path,c.artifact)
    c.branch['artifact_semantic_sha256']=s.automatic.digest(c.artifact)
    c.branch['selection_sha256']=s.automatic.digest(c.branch['selection'])
    c.report['analysis']['pitch_tracking']=deepcopy(c.artifact)
    c.report['processing']['automatic_branches']=[deepcopy(c.branch)]
    c.manifest['branches']=[deepcopy(c.branch)]
    c.manifest['map_semantic_sha256']=s.automatic.digest(c.report)
    c.manifest['map_sha256']=_write(c.folder/'analysis.json',c.report)
    _write(c.folder/'result.json',c.manifest)


def _capture(s,c):
    return s.automatic.capture_dependency_closure(c.report,source_path=c.source,owned_root=s.root)


def _parent(s):
    parent=s.controller.MixController.__new__(s.controller.MixController)
    parent._pitch_implementation_authority=json.dumps(s.originals,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    parent._state={'implementation':{'pitch_implementation_sources':deepcopy(s.originals)}}
    return parent


def _replace_same_bytes(path):
    replacement=path.with_name(path.name+'.independent-replacement')
    body=path.read_bytes();replacement.write_bytes(body)
    replacement_owner=(replacement.stat().st_dev,replacement.stat().st_ino)
    os.replace(replacement,path)
    assert path.read_bytes()==body
    assert (path.stat().st_dev,path.stat().st_ino)==replacement_owner
    return replacement_owner


def _captured_boundary_parent(s,monkeypatch,folder,*,capture=True):
    """Real parent capture; explicit metadata/runtime boundaries, no worker run."""
    folder.mkdir()
    paths=[folder/'librosa/sequence.py',folder/'librosa/core/pitch.py']
    for path in paths:
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'# original TEST installed source\n')
    monkeypatch.setattr(s.frontend,'_installed_paths',lambda:paths)
    originals=s.frontend.capture_implementation_sources()
    sources=[folder/'upload-a.TEST',folder/'upload-b.TEST']
    for path in sources:path.write_bytes(b'constructed original upload')
    runtime=folder/'TEST-runtime';runtime.write_bytes(b'controlled runtime identity')
    m=s.controller
    monkeypatch.setattr(m,'executable',lambda name:str(runtime))
    monkeypatch.setattr(m,'_source_inventory',lambda:[Path(m.__file__).resolve()])
    monkeypatch.setattr(m.psutil,'virtual_memory',lambda:types.SimpleNamespace(available=4*1024**3))
    parent=m.MixController(sources,duration_seconds=60,output_root=folder/'jobs')
    if capture:
        parent._started=parent._clock();parent._capture_provenance()
        assert json.loads(parent._pitch_implementation_authority)==originals
        parent._verify_provenance_files()
    return parent,paths,originals


def test_p1_closure_retains_exact_original_installed_records(subjects):
    s=subjects;c=_case(s);closure=_capture(s,c)
    rows=[r for r in closure['dependencies'] if r['role']=='pitch_implementation']
    assert rows==[{**r,'role':'pitch_implementation'} for r in s.originals]
    assert all('physical' in r and 'parents' in r for r in rows)
    assert closure['full_music_understanding'] is False
    s.automatic.verify_dependency_closure(closure)
    assert all(r['role']!='model_asset_pitch' for r in rows)


def test_p2_same_byte_foreign_inode_cannot_replace_producer_authority(subjects):
    s=subjects;c=_case(s);closure=_capture(s,c)
    original=deepcopy(s.originals[0]);foreign=_replace_same_bytes(s.paths[0])
    assert s.automatic.file_digest(s.paths[0])==original['sha256']
    assert list(foreign)!=original['physical'][:2]
    with pytest.raises(Exception,match='Original installed source owner or ancestry changed'):
        s.automatic.verify_dependency_closure(closure)
    with pytest.raises(Exception,match='Original installed source owner or ancestry changed'):
        _capture(s,c)
    assert (s.paths[0].stat().st_dev,s.paths[0].stat().st_ino)==foreign


def test_p3_missing_duplicate_and_malformed_producer_membership_refused(subjects):
    s=subjects;c=_case(s)
    alternatives=[s.originals[:1],[s.originals[0],s.originals[0]],deepcopy(s.originals)]
    alternatives[-1][0]['physical'][0]=True
    for records in alternatives:
        c.artifact['recurrence_execution']['implementation_sources']=deepcopy(records);_resave(s,c)
        with pytest.raises(Exception,match='membership|Malformed'):_capture(s,c)
    assert s.frontend.capture_implementation_sources()==s.originals


def test_p4_parent_permission_is_exact_pair_not_directory_whitelist(subjects):
    s=subjects;c=_case(s);parent=_parent(s)
    for original in s.originals:
        assert parent._automatic_dependency_allowed({**deepcopy(original),'role':'pitch_implementation'},c.folder)
    foreign=s.paths[0].with_name('unadmitted.py');foreign.write_bytes(s.paths[0].read_bytes())
    forged={**s.originals[0],'path':str(foreign),'role':'pitch_implementation'}
    assert not parent._automatic_dependency_allowed(forged,c.folder)
    missing={k:v for k,v in s.originals[0].items() if k!='physical'}
    assert not parent._automatic_dependency_allowed({**missing,'role':'pitch_implementation'},c.folder)
    assert not parent._automatic_dependency_allowed({'path':str(foreign),'role':'unadmitted_implementation'},c.folder)


def test_p5_parent_state_and_fresh_rebaseline_cannot_replace_original_epoch(subjects):
    s=subjects;c=_case(s);parent=_parent(s)
    parent._state['implementation']['pitch_implementation_sources'][0]['sha256']='0'*64
    with pytest.raises(ValueError,match='Captured parent pitch implementation authority changed'):
        parent._automatic_dependency_allowed({**s.originals[0],'role':'pitch_implementation'},c.folder)
    parent._state['implementation']['pitch_implementation_sources']=deepcopy(s.originals)
    foreign=_replace_same_bytes(s.paths[0]);fresh=s.frontend.capture_implementation_sources()
    parent._state['implementation']['pitch_implementation_sources']=fresh
    with pytest.raises(ValueError,match='Captured parent pitch implementation authority changed'):
        parent._automatic_dependency_allowed({**fresh[0],'role':'pitch_implementation'},c.folder)
    assert (s.paths[0].stat().st_dev,s.paths[0].stat().st_ino)==foreign


def test_p6_genuine_parent_capture_and_terminal_file_proof_reject_replacement(subjects,monkeypatch):
    s=subjects;m=s.controller
    sources=[s.root/'upload-a.TEST',s.root/'upload-b.TEST']
    for p in sources:p.write_bytes(b'constructed request original bytes')
    runtime=s.root/'TEST-runtime';runtime.write_bytes(b'explicit TEST binary identity')
    monkeypatch.setattr(m,'executable',lambda name:str(runtime))
    monkeypatch.setattr(m,'_source_inventory',lambda:[Path(m.__file__).resolve()])
    monkeypatch.setattr(m.psutil,'virtual_memory',lambda:types.SimpleNamespace(available=4*1024**3))
    launches=[]
    monkeypatch.setattr(m.subprocess,'Popen',lambda *a,**k:launches.append((a,k)))
    parent=m.MixController(sources,duration_seconds=60,output_root=s.root/'controller')
    parent._capture_provenance()
    held=parent._pitch_implementation_authority
    assert json.loads(held)==s.originals
    assert parent._state['implementation']['pitch_implementation_sources']==s.originals
    parent._verify_provenance_files()
    _replace_same_bytes(s.paths[1])
    with pytest.raises(ValueError,match='Original installed source owner or ancestry changed'):
        parent._verify_provenance_files()
    assert parent._pitch_implementation_authority==held and launches==[]

    # Reach the last actual resource callback AFTER launch publication/readback.
    # Original capture/provenance/launch serialization remain genuine; Popen is
    # only a forbidden sentinel proving no process starts after replacement.
    with monkeypatch.context() as mp:
        late,paths,originals=_captured_boundary_parent(s,mp,s.root/'late-launch',capture=False)
        observed=[];called=[];guard=late._guard
        def final_guard():
            guard()
            if 'worker_launch_path' in late._state and not observed:
                observed.append(_replace_same_bytes(paths[0]))
        mp.setattr(late,'_guard',final_guard)
        def forbidden_launch(*args,**kwargs):
            called.append((args,kwargs));raise AssertionError('Popen must not be reached')
        mp.setattr(m.subprocess,'Popen',forbidden_launch)
        late._run()
        assert len(observed)==1 and called==[] and late._process is None
        assert late.snapshot()['status']=='failed' and late.snapshot()['cleanup_complete'] is True
        assert 'Original installed source owner or ancestry changed' in late.snapshot()['error']['message']
        assert json.loads(late._pitch_implementation_authority)==originals
        assert (paths[0].stat().st_dev,paths[0].stat().st_ino)==observed[0]


def test_p7_late_same_byte_mutation_after_hash_before_original_final_proof(subjects,monkeypatch):
    s=subjects;c=_case(s);closure=_capture(s,c)
    original_hash=s.automatic.file_digest
    last=Path(closure['dependencies'][-1]['path']);reached=[]
    def hash_then_mutate(path):
        result=original_hash(path)
        if Path(path)==last and not reached:
            reached.append(_replace_same_bytes(s.paths[0]))
        return result
    monkeypatch.setattr(s.automatic,'file_digest',hash_then_mutate)
    with pytest.raises(Exception,match='Original installed source owner or ancestry changed'):
        s.automatic.verify_dependency_closure(closure)
    assert len(reached)==1
    assert original_hash(s.paths[0])==s.originals[0]['sha256']
    assert (s.paths[0].stat().st_dev,s.paths[0].stat().st_ino)==reached[0]

    # Controller final JSON readback occurs AFTER its initial provenance proof.
    with monkeypatch.context() as mp:
        parent,paths,originals=_captured_boundary_parent(s,mp,s.root/'late-completion')
        parent._pending_completion={'output_path':str(s.root/'explicit-TEST-not-audio'),
            'output_sha256':'0'*64,'frames':1,'sample_rate_hz':44100}
        manifest=Path(parent._state['manifest_path']);original_read=s.controller._read_json;observed=[]
        def final_read(path):
            value=original_read(path)
            if Path(path)==manifest and value.get('status')=='complete' and not observed:
                observed.append(_replace_same_bytes(paths[0]))
            return value
        mp.setattr(s.controller,'_read_json',final_read)
        with pytest.raises(ValueError,match='Original installed source owner or ancestry changed'):
            parent._publish_verified_complete()
        assert len(observed)==1 and parent.snapshot()['status']!='complete'
        assert json.loads(parent._pitch_implementation_authority)==originals
        assert (paths[0].stat().st_dev,paths[0].stat().st_ino)==observed[0]

    # Pending-dependency read occurs AFTER provenance proof and BEFORE return.
    with monkeypatch.context() as mp:
        parent,paths,originals=_captured_boundary_parent(s,mp,s.root/'late-public-return')
        manifest=parent.folder/'explicit-TEST-worker-receipt.json'
        value={'status':'complete','manifest_path':str(manifest),'scope':'constructed finality only'}
        _write(manifest,value)
        stdout=Path(parent._state['stdout_path']);stdout.write_bytes(b'constructed worker stdout')
        pending=parent.folder/'explicit-TEST-final-dependency';pending.write_bytes(b'original pending bytes')
        digest=s.controller.file_hash
        parent._state.update(status='complete',stage='complete',output_path='explicit_TEST_unplayable',
            output_sha256='0'*64,frames=1,sample_rate_hz=44100)
        parent._core_receipt=(value,digest(manifest),digest(stdout))
        parent._pending_authorities={pending:digest(pending)};observed=[]
        def final_hash(path):
            result=digest(path)
            if Path(path)==pending and not observed:
                observed.append(_replace_same_bytes(paths[0]))
            return result
        mp.setattr(s.controller,'file_hash',final_hash)
        result=parent.public_result()
        assert len(observed)==1 and result['status']=='failed' and parent.snapshot()['status']=='failed'
        assert 'output_path' not in parent.snapshot()
        assert 'Original installed source owner or ancestry changed' in result['error']['message']
        assert json.loads(parent._pitch_implementation_authority)==originals
        assert (paths[0].stat().st_dev,paths[0].stat().st_ino)==observed[0]


def test_p8_original_pitch_dependency_cannot_be_relabelled_as_model_asset(subjects):
    s=subjects;c=_case(s)
    c.branch['selection']['local_assets']=[{k:r[k] for k in ('path','bytes','sha256')} for r in s.originals]
    _resave(s,c)
    with pytest.raises(Exception,match='cannot be relabeled or recaptured'):_capture(s,c)
    assert s.frontend.capture_implementation_sources()==s.originals
