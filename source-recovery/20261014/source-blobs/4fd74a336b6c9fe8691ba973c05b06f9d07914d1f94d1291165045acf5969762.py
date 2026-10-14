"""Five isolated natural contract controls; observations/refusal only, no models or renders."""
import argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
HERE=Path('/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a')
SELF=Path('/tmp/dispatch_natural_contract_five_f6bbfb87cbb14686b9f52f685ea0888a.py')
ARCHIVE=Path('/tmp/natural-contract-five-source-f6bbfb87cbb14686b9f52f685ea0888a.zip')
FREEZE_BYTES=112400
FREEZE_SHA='545ce2f7975ee8e395791f0ca88cbc73872b3cf10c992d3a89cd0f82a0ff3b67'
MANIFEST_BYTES=1564
MANIFEST_SHA='f53df0b690d1457a1ee9db0d4979c1f12b934524fd93833a9cdc20b6f504634e'
ARCHIVE_BYTES=438959
ARCHIVE_SHA='eee7b3369a0c94efaca411852cf509dbe14197d7b2e9918d4f6d792cbcd913a8'
GUARD_BYTES=5784
GUARD_SHA='3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'
ZIP_NAMES=['COMMAND-MANIFEST.json', 'evidence/native-coordinate-qualification.json', 'evidence/prepared-natural-diagnostic.json', 'pytest.ini', 'src/djai/__init__.py', 'src/djai/__main__.py', 'src/djai/activation_max.py', 'src/djai/audio.py', 'src/djai/audio_text_similarity.py', 'src/djai/automatic_analysis.py', 'src/djai/basic_pitch_model.py', 'src/djai/basic_pitch_notes.py', 'src/djai/basic_pitch_worker.py', 'src/djai/batch.py', 'src/djai/beat_frontend_worker.py', 'src/djai/cache.py', 'src/djai/candidate_comparison.py', 'src/djai/candidate_proposals.py', 'src/djai/candidates.py', 'src/djai/chunks.py', 'src/djai/clap_model.py', 'src/djai/clap_worker.py', 'src/djai/cli.py', 'src/djai/contracts.py', 'src/djai/ct2_lyric_output.py', 'src/djai/cue_observations.py', 'src/djai/cut_boundaries.py', 'src/djai/deck.py', 'src/djai/deck_filter.py', 'src/djai/dedicated_voice_activity.py', 'src/djai/demo.py', 'src/djai/downbeat_constraints.py', 'src/djai/duration.py', 'src/djai/effects.py', 'src/djai/engine.py', 'src/djai/evaluation.py', 'src/djai/evaluation_uncertainty.py', 'src/djai/fast_lyric_model.py', 'src/djai/features.py', 'src/djai/filter_sweep.py', 'src/djai/fusion.py', 'src/djai/harmony.py', 'src/djai/htdemucs_model.py', 'src/djai/htdemucs_worker.py', 'src/djai/instrument_evaluation.py', 'src/djai/instrument_profile.py', 'src/djai/instrument_thresholds.py', 'src/djai/jobs.py', 'src/djai/loop_regions.py', 'src/djai/lyric_comparison_summary.py', 'src/djai/lyric_model.py', 'src/djai/lyric_recurrence.py', 'src/djai/lyrics.py', 'src/djai/lyrics_policy_diagnostic_worker.py', 'src/djai/lyrics_worker.py', 'src/djai/mix_controller.py', 'src/djai/mix_execution.py', 'src/djai/mix_gui.py', 'src/djai/mix_instructions.py', 'src/djai/mix_job.py', 'src/djai/mix_job_worker.py', 'src/djai/mix_request.py', 'src/djai/models.py', 'src/djai/music_reference.py', 'src/djai/note_evaluation.py', 'src/djai/optional_branches.py', 'src/djai/passage_activity.py', 'src/djai/passages.py', 'src/djai/performance_contract.py', 'src/djai/pitch.py', 'src/djai/pitch_distribution.py', 'src/djai/pitch_evaluation.py', 'src/djai/pitch_expression.py', 'src/djai/pitch_tracking.py', 'src/djai/pitch_worker.py', 'src/djai/prepared_set/__init__.py', 'src/djai/prepared_set/authority.py', 'src/djai/prepared_set/clock_plan.py', 'src/djai/prepared_set/component_deck.py', 'src/djai/prepared_set/decision_authority.py', 'src/djai/prepared_set/generated_intro.py', 'src/djai/prepared_set/intro_contract.py', 'src/djai/prepared_set/natural_clock.py', 'src/djai/prepared_set/natural_contract.py', 'src/djai/prepared_set/prepared_entry.py', 'src/djai/prepared_set/render_set.py', 'src/djai/prepared_set/set_clock.py', 'src/djai/prepared_set/tempo_clock.py', 'src/djai/prepared_set/word_clock.py', 'src/djai/pulse_cycles.py', 'src/djai/pyin_exact.py', 'src/djai/pyin_frontend.py', 'src/djai/quality.py', 'src/djai/render.py', 'src/djai/render_audit.py', 'src/djai/repetition.py', 'src/djai/report.py', 'src/djai/resources.py', 'src/djai/scheduled_render.py', 'src/djai/semantic.py', 'src/djai/semantic_chunks.py', 'src/djai/separation.py', 'src/djai/set_planner.py', 'src/djai/set_render.py', 'src/djai/sound_tags.py', 'src/djai/source_activity.py', 'src/djai/source_pitch.py', 'src/djai/stem_model.py', 'src/djai/stems_worker.py', 'src/djai/structure.py', 'src/djai/structure_evaluation.py', 'src/djai/structure_features.py', 'src/djai/structure_model.py', 'src/djai/structure_worker.py', 'src/djai/tag_model.py', 'src/djai/tag_model_cnn14.py', 'src/djai/technique_controls.py', 'src/djai/technique_selection.py', 'src/djai/text_evaluation.py', 'src/djai/timing.py', 'src/djai/transition.py', 'src/djai/turbo_int8_model.py', 'src/djai/turbo_lyric_model.py', 'src/djai/turbo_probe_worker.py', 'src/djai/veracity_activity_worker.py', 'src/djai/veracity_model.py', 'src/djai/veracity_network.py', 'src/djai/veracity_probe_worker.py', 'src/djai/veracity_streaming.py', 'src/djai/vocal_worker.py', 'src/djai/voice_activity_query.py', 'src/djai/word_execution.py', 'src/djai/word_overlap.py', 'src/djai/worker_publication.py', 'tests/__init__.py', 'tests/conftest.py', 'tests/controlled_sources.py', 'tests/test_natural_contract.py', 'SOURCE-FREEZE.json']
CASE_NAMES=['test_actual_unqualified_pair_cannot_compile_positive_contract', 'test_caller_qualified_flags_and_test_purpose_do_not_admit_natural', 'test_natural_source_substitution_refuses_before_planning', 'test_neutral_ramp_uses_midpoint_ratios_and_preserves_varied_cycles', 'test_genuine_create_mix_natural_branch_refuses_without_ordinary_fallback']

def parents(path):
    result = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        result.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return result

def read(path, size, digest, *, decode=True):
    ancestry = parents(path.parent)
    first = path.lstat()
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    assert path.resolve(strict=True) == path
    fields = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                           item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == fields(first)
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == fields(first)
    assert fields(path.lstat()) == fields(first) and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return json.loads(body) if decode else body

def physical(path):
    item = path.lstat()
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,
            item.st_size,item.st_mtime_ns,item.st_ctime_ns,parents(path.parent))

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def hold(path, size, digest):
    original = physical(path)
    raw = read(path, size, digest, decode=False)
    assert physical(path) == original
    return (original, raw, size, digest)

def capture(path, limit):
    """Hold a newly produced metadata leaf before its first body read."""
    original = physical(path)
    assert stat.S_ISREG(original[2]) and original[3] == 1 and original[4] <= limit
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == original[:-1]
        raw = stream.read(limit + 1)
        assert fields(os.fstat(stream.fileno())) == original[:-1]
    assert physical(path) == original and len(raw) == original[4]
    return (original, raw, len(raw), hashlib.sha256(raw).hexdigest())

def prove(held):
    for path, (original, raw, size, digest) in held.items():
        assert physical(path) == original
        assert read(path, size, digest, decode=False) == raw
        assert physical(path) == original

def publish(path, raw, *, completion=False):
    """Preserve copy failures; retract only an owned failed completion publication."""
    ancestry = parents(path.parent)
    first = None
    try:
        with path.open('xb') as stream:
            first = fields(os.fstat(stream.fileno()))
            assert stat.S_ISREG(first[2]) and first[3] == 1
            assert fields(path.lstat()) == first and parents(path.parent) == ancestry
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            last = fields(os.fstat(stream.fileno()))
            assert last[:4] == first[:4] and last[4] == len(raw)
            assert fields(path.lstat()) == last and parents(path.parent) == ancestry
        assert fields(path.lstat()) == last
        retained = hold(path, len(raw), hashlib.sha256(raw).hexdigest())
        assert retained[0][:-1] == last and retained[0][-1] == ancestry
        return retained
    except BaseException as primary:
        if completion and first is not None:
            try:
                if parents(path.parent) == ancestry and fields(path.lstat())[:4] == first[:4]:
                    path.unlink()
            except BaseException as secondary:
                primary.add_note('Completion original-owner cleanup also failed: '+repr(secondary))
        raise

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def members(base, prefix):
    return sorted(p.relative_to(base).as_posix() for p in (base/prefix).rglob('*.py'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-jobs-asserted',action='store_true',required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--operator-bytes',type=int,required=True)
    parser.add_argument('--operator-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==SELF
    assert Path(sys.executable).resolve()==(ROOT/'.venv/bin/python').resolve(strict=True)
    assert args.archive==ARCHIVE
    held={SELF:hold(SELF,args.operator_bytes,args.operator_sha256),ARCHIVE:hold(ARCHIVE,ARCHIVE_BYTES,ARCHIVE_SHA)}
    def safe(base,name):
        p=PurePosixPath(name)
        assert not p.is_absolute() and p.as_posix()==name and '..' not in p.parts and '\\' not in name
        return base/name
    payload={}
    with zipfile.ZipFile(io.BytesIO(held[ARCHIVE][1])) as z:
        info=z.getinfo('SOURCE-FREEZE.json')
        assert not info.flag_bits&1 and info.file_size==FREEZE_BYTES
        raw=z.read(info);assert hashlib.sha256(raw).hexdigest()==FREEZE_SHA
        freeze=json.loads(raw)
        assert freeze['schema']=='natural-contract-successor-source-freeze-v1'
        assert len(freeze['owned_files'])==138 and len(freeze['external_files'])==314 and freeze['row_count']==452
        assert len(freeze['production_members'])==116 and len(freeze['permanent_test_members'])==126
        assert len(freeze['prospective_production_members'])==130 and len(freeze['script_members'])==53
        rows=[{'path':r['candidate_path'],'bytes':r['bytes'],'sha256':r['sha256']} for r in freeze['owned_files']]
        rows.append({'path':'SOURCE-FREEZE.json','bytes':FREEZE_BYTES,'sha256':FREEZE_SHA})
        assert len(rows)==139 and len({r['path'] for r in rows})==139
        assert len(z.infolist())==139 and len(set(z.namelist()))==139 and z.namelist()==ZIP_NAMES
        assert set(z.namelist())=={r['path'] for r in rows} and z.testzip() is None
        assert sum(r['bytes'] for r in rows)<=16*1024**2
        for row in rows:
            safe(HERE,row['path'])
            assert Path(row['path']).suffix in ('.py','.txt','.md','.json') or row['path']=='pytest.ini'
            info=z.getinfo(row['path']);assert not info.flag_bits&1 and info.file_size==row['bytes'] and 0<=row['bytes']<=4*1024**2
            body=z.read(info);assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
            payload[row['path']]=body
    assert (len(payload['COMMAND-MANIFEST.json']),hashlib.sha256(payload['COMMAND-MANIFEST.json']).hexdigest())==(MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(payload['COMMAND-MANIFEST.json'])
    assert plan['schema']=='natural-contract-successor-prospective-controls-v1' and plan['expected_cases']==5
    assert plan['case_names']==CASE_NAMES and plan['selection']==['tests/test_natural_contract.py']
    assert plan['limits']=={'available_floor_mib':256,'cpu_threads':2,'deadline_seconds':600,'minimum_launch_mib':1536,'process_tree_mib':3072}
    assert plan['maximum_create_mix_calls']==1 and plan['maximum_optional_model_workers']==0 and plan['maximum_renders']==0
    assert plan['canonical_activation'] is False and plan['natural_acceptance'] is False
    assert (plan['canonical_source_members'],plan['prospective_source_members'],plan['permanent_test_members'],plan['script_members'])==(116,130,126,53)
    external=freeze['external_files'];assert len({r['path'] for r in external})==314
    for row in external:
        path=safe(ROOT,row['path']);assert 0<=row['bytes']<=16*1024**2
        held[path]=hold(path,row['bytes'],row['sha256'])
    guard=ROOT/'.runtime/run_guarded_check_tmp.py';assert held[guard][2:]==(GUARD_BYTES,GUARD_SHA)
    def originals():
        assert members(ROOT,'src/djai')==freeze['production_members']
        assert members(ROOT,'tests')==freeze['permanent_test_members']
        assert members(ROOT,'scripts')==freeze['script_members']
        prove(held)
    originals()
    assert HERE.parent==Path('/tmp') and not os.path.lexists(HERE)
    before=parents(HERE.parent);HERE.mkdir(exist_ok=False);owner=parents(HERE)
    generated={}
    for name,raw in payload.items():
        target=safe(HERE,name);target.parent.mkdir(parents=True,exist_ok=True)
        generated[target]=publish(target,raw)
    expected_tests=sorted(r['path'] for r in rows if r['path'].startswith('tests/') and r['path'].endswith('.py'))
    runroot=HERE/'execution';runroot.mkdir(exist_ok=False);runowner=parents(runroot)
    def final():
        assert parents(HERE)==owner and parents(HERE.parent)==before and parents(runroot)==runowner
        assert members(HERE,'src/djai')==freeze['prospective_production_members']
        assert members(HERE,'tests')==expected_tests
        originals();prove(generated)
    python=str(ROOT/'.venv/bin/python')
    child=[python,'-B','-m','pytest','-q','-vv','-c',str(HERE/'pytest.ini'),'--rootdir='+str(HERE),
        str(HERE/'tests/test_natural_contract.py'),'--import-mode=importlib','-p','no:cacheprovider',
        '--basetemp='+str(HERE/'pytest-temp'),'--junitxml='+str(HERE/'tests.xml')]
    command=[python,'-B',str(guard),'--minimum-launch-mib','1536','--',*child]
    for arg in child:
        if arg.startswith(('--basetemp=','--junitxml=')):assert not os.path.lexists(arg.split('=',1)[1])
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update({'PYTHONPATH':str(HERE/'src'),'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1',
        'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'})
    limits={k:v for k,v in plan['limits'].items() if k!='cpu_threads'}
    post={'canonical_external_rows':314,'candidate_rows':138,'canonical_production_members':116,
          'canonical_permanent_members':126,'canonical_script_members':53,'candidate_production_members':130,'errors':[]}
    manifest_ref={'path':str(HERE/'COMMAND-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA}
    freeze_ref={'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA}
    generated[runroot/'DISPATCH.json']=publish(runroot/'DISPATCH.json',encode({'schema':'natural-contract-five-dispatch-v1',
        'status':'prepared_before_guard','command':command,'limits':limits,'root_no_jobs_asserted':args.no_jobs_asserted,
        'source_freeze_reference':freeze_ref,'source_manifest_reference':manifest_ref,
        'source_zip_reference':{'path':str(ARCHIVE),'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA},
        'expected_cases':[{'classname':'tests.test_natural_contract','name':name} for name in CASE_NAMES],
        'maximum_create_mix_calls':1,'maximum_optional_model_workers':0,'maximum_renders':0,
        'qualification_claimed':False,'natural_acceptance':False,'canonical_activation':False}))
    final()
    with (runroot/'guard-parent-stdout.txt').open('xb') as output,(runroot/'guard-parent-stderr.txt').open('xb') as error:
        oo=fields(os.fstat(output.fileno()));eo=fields(os.fstat(error.fileno()))
        assert oo==fields((runroot/'guard-parent-stdout.txt').lstat()) and eo==fields((runroot/'guard-parent-stderr.txt').lstat())
        final()
        completed=subprocess.run(command,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=output,stderr=error)
        output.flush();error.flush();os.fsync(output.fileno());os.fsync(error.fileno())
        of=fields(os.fstat(output.fileno()));ef=fields(os.fstat(error.fileno()));assert of[:4]==oo[:4] and ef[:4]==eo[:4]
        for path,stamp in ((runroot/'guard-parent-stdout.txt',of),(runroot/'guard-parent-stderr.txt',ef)):
            proof=capture(path,4*1024**2);assert proof[0][:-1]==stamp;generated[path]=proof
        assert fields(os.fstat(output.fileno()))==of and fields(os.fstat(error.fileno()))==ef
    final()
    parent_lines=generated[runroot/'guard-parent-stdout.txt'][1].decode('utf-8',errors='strict').splitlines()
    assert len(parent_lines)==1
    result_path=Path(parent_lines[0]);assert result_path.name=='result.json' and result_path.parent.parent==Path('/tmp/djai-guarded-verification')
    assert result_path.parent.name.startswith('guarded-') and len(result_path.parent.name)==40
    metadata={};observations=[];omissions=[]
    def retain(path,name):
        assert name not in metadata and len(metadata)<31
        proof=capture(path,4*1024**2)
        if path in generated:assert proof==generated[path]
        else:generated[path]=proof
        metadata[name]=proof[1]
        observations.append({'archive_member':name,'original_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3]},'original_physical':proof[0]})
    def optional(path,name):
        if os.path.lexists(path):retain(path,name)
        else:omissions.append({'path':str(path),'reason':'original_producer_did_not_publish_leaf'})
    retain(result_path,'guard/result.json')
    result=json.loads(metadata['guard/result.json']);assert result['output_directory']==str(result_path.parent)
    assert result['command']==child and result['limits']==limits
    assert (result['status']=='complete' and result.get('returncode')==completed.returncode==0) or (result['status']=='failed' and completed.returncode==1)
    for leaf in ('stdout.txt','stderr.txt'):optional(result_path.parent/leaf,'guard/'+leaf)
    if result['status']=='complete':
        assert result['source_inventory_unchanged'] is True
        for name in ('stdout','stderr'):assert hashlib.sha256(metadata['guard/'+name+'.txt']).hexdigest()==result[name+'_sha256']
    optional(HERE/'tests.xml','tests.xml')
    # The two historical records are current byte-exact transport inputs. Their
    # current local owners do not recreate historical original path ownership.
    for leaf in ('prepared-natural-diagnostic.json','native-coordinate-qualification.json'):
        retain(HERE/'evidence'/leaf,'inputs/'+leaf)
    basetemp=HERE/'pytest-temp'
    manifests=sorted(basetemp.glob('*/output/mix-job-*/result.json')) if os.path.lexists(basetemp) else []
    assert len(manifests)<=1
    if manifests:
        manifest=manifests[0];folder=manifest.parent
        assert folder.parent.name=='output' and folder.parent.parent.parent==basetemp
        assert folder.name.startswith('mix-job-') and len(folder.name)==40
        retain(manifest,'core/result.json');core=json.loads(metadata['core/result.json'])
        assert core['manifest_path']==str(manifest)
        for leaf in ('request.json','planning.json'):optional(folder/leaf,'core/'+leaf)
        optional(folder/'prepared-entry/unsupported.json','core/unsupported.json')
        for i,path in enumerate(core.get('map_paths',[])):
            assert i<2;path=Path(path);assert path.is_relative_to(folder)
            retain(path,'core/map-'+str(i)+'.json')
        for i,item in enumerate(core.get('automatic_analysis',[])):
            assert i<2;path=Path(item['closure']['manifest_path']);assert path.is_relative_to(folder)
            retain(path,'core/automatic-'+str(i)+'.json')
    else:omissions.append({'path':str(basetemp),'reason':'no_original_genuine_create_mix_manifest_published'})
    final()
    terminal=runroot/'TERMINAL.json'
    generated[terminal]=publish(terminal,encode({'schema':'natural-contract-five-terminal-v1','status':'closed_guard_returned',
        'returncode':completed.returncode,'source_postflight':post,'qualification_claimed':False,'case_counts_not_inferred':True}),completion=True)
    try:
        for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):
            retain(runroot/leaf,'operator/'+leaf)
        collection={'schema':'natural-contract-five-original-metadata-stream-v1','guard_status_as_recorded':result['status'],
            'guard_returncode_as_recorded':result.get('returncode'),'operator_returncode':completed.returncode,
            'original_records':observations,'original_omissions':omissions,'source_postflight':post,
            'source_freeze_reference':freeze_ref,'source_manifest_reference':manifest_ref,
            'counts_not_inferred':True,'media_or_model_bodies_collected':False,'qualification_claimed':False,
            'natural_acceptance':False,'canonical_activation':False}
        metadata['COLLECTION.json']=encode(collection)
        assert len(metadata)<=32 and sum(map(len,metadata.values()))<=16*1024**2
        final();buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for name,body in metadata.items():archive.writestr(name,body)
        packed=buffer.getvalue();assert len(packed)<=16*1024**2
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            assert archive.namelist()==list(metadata) and archive.testzip() is None
            assert all(archive.read(name)==body for name,body in metadata.items())
        digest=hashlib.sha256(packed).hexdigest();final()
        print('NATURAL_CONTRACT_FIVE_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
        encoded=base64.b64encode(packed).decode('ascii')
        for offset in range(0,len(encoded),65536):print(encoded[offset:offset+65536],flush=True)
        final();print('NATURAL_CONTRACT_FIVE_METADATA_END '+str(len(packed))+' '+digest,flush=True);final()
    except BaseException as primary:
        try:
            if physical(terminal)==generated[terminal][0]:terminal.unlink()
        except BaseException as secondary:primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise
    return completed.returncode


if __name__=='__main__':raise SystemExit(main())
