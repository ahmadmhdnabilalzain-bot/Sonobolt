"""Owned functional controls, never inferred chorus labels or music acceptance.

Only cloud pytest creates audio/runs analysis/rendering. Each case privately
loads unchanged candidate functions and explicitly substitutes TEST-ONLY
template/policy byte pins; no production eligibility profile is activated.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import types
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RATE = 44100
CLAUSE = 'switch after the second chorus of each song'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def pin(path):
    raw = Path(path).read_bytes()
    return len(raw), hashlib.sha256(raw).hexdigest()


def save(path, value):
    path.write_bytes(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode())
    return path


def changed_paths(left, right, prefix=''):
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        return [item for key in sorted(left.keys() | right.keys())
                for item in ([prefix+'/'+key] if key not in left or key not in right
                             else changed_paths(left[key], right[key], prefix+'/'+key))]
    if isinstance(left, list):
        if len(left) != len(right):
            return [prefix]
        return [item for i, (a, b) in enumerate(zip(left, right))
                for item in changed_paths(a, b, prefix+'/'+str(i))]
    return [] if left == right else [prefix]


@pytest.fixture(scope='module', autouse=True)
def source_epoch():
    # Original current127 admission is part of the RED packet, not historical
    # model acceptance. Full current source membership is retained as well.
    path = ROOT/'development/MUSIC-PLANNING-PRODUCTION-PINS.json'
    assert pin(path) == (19585, 'db4ae1ce37ff97b6859df61e0d0709fe8b61358bf05fb30627c57ed9be1b6c5d')
    rows = json.loads(path.read_bytes())['files']
    def verify():
        assert len(rows) == 127
        assert {p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')} == {
            name for name in rows if name.startswith('src/djai/')}
        for name, row in rows.items():
            assert pin(ROOT/name) == (row['bytes'], row['sha256']), name
    verify()
    yield
    verify()


@pytest.fixture(scope='module')
def basic_sources(tmp_path_factory):
    import numpy as np
    import soundfile as sf
    from djai.engine import analyze
    from djai.contracts import validate_report
    folder = tmp_path_factory.mktemp('second-chorus-owned-control')
    values = []
    for index in range(2):
        path = folder/f'owned-{index}.wav'
        times = np.arange(24*8000)/8000
        # Explicit known composition controls; these tones carry no learned
        # verse/chorus truth. Functional labels are supplied independently.
        samples = .05*np.sin(2*np.pi*(180+70*index)*times)
        sf.write(path, samples, 8000, subtype='FLOAT')
        report = analyze(path, rhythm_method='baseline', use_cache=False,
                         cache_root=folder/'cache', sound_tags=False, pitch=False,
                         voice_activity=False)
        validate_report(report)
        assert report['source']['duration_seconds'] == 24
        raw = save(folder/f'basic-{index}.json', report)
        values.append((path, report, pin(raw)))
    return values


@pytest.fixture
def modules(tmp_path, monkeypatch):
    """Private function-identical epoch; only TEST-ONLY byte anchors differ."""
    private = tmp_path/'private-candidate'
    private.mkdir()
    for name in ('control_contract.py', 'set_planner.py', 'control_execution.py', 'mix_job.py',
                 'FIXTURE-REFERENCE.json', 'TEST-POLICY.json'):
        shutil.copyfile(HERE/name, private/name)
        assert pin(private/name) == pin(HERE/name)
    package = 'djai._second_chorus_control_'+uuid.uuid4().hex
    shell = types.ModuleType(package)
    shell.__path__ = [str(private), str(ROOT/'src/djai')]
    from djai import __version__
    shell.__version__ = __version__
    monkeypatch.setitem(sys.modules, package, shell)
    # Relative production validators retain their actual public module identity.
    import djai.contracts as contracts
    import djai.mix_instructions as instructions
    monkeypatch.setitem(sys.modules, package+'.contracts', contracts)
    monkeypatch.setitem(sys.modules, package+'.mix_instructions', instructions)
    for name in ('cache', 'engine', 'automatic_analysis', 'mix_execution', 'mix_request',
                 'scheduled_render', 'performance_contract', 'technique_selection'):
        monkeypatch.setitem(sys.modules, package+'.'+name, importlib.import_module('djai.'+name))
    loaded = {}
    for name in ('control_contract', 'set_planner', 'control_execution', 'mix_job'):
        spec = importlib.util.spec_from_file_location(package+'.'+name, private/(name+'.py'))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        loaded[name] = module
    loaded['private'] = private
    yield types.SimpleNamespace(**loaded)
    for name in list(sys.modules):
        if name.startswith(package+'.') and name not in {
                package+'.contracts', package+'.mix_instructions',
                *(package+'.'+n for n in ('control_contract', 'set_planner', 'control_execution', 'mix_job'))}:
            sys.modules.pop(name, None)


def case(tmp_path, basic_sources, modules, *, variant='ordinary', target=30):
    from djai.cache import file_hash
    from djai.contracts import validate_report
    from djai.mix_request import prepare_mix_request
    from djai.mix_instructions import parse_mix_instructions
    from djai.pulse_cycles import observe_pulse_cycles
    paths, reports = [], []
    for index, (original, raw_report, raw_pin) in enumerate(basic_sources):
        path = tmp_path/f'source-{index}.wav'
        shutil.copyfile(original, path)
        assert pin(path) == pin(original)
        report = deepcopy(raw_report)
        report['source'].update(path=str(path.resolve()), name=path.name)
        report['analysis']['rhythm'] = {'status': 'estimated', 'bpm': 120.,
            'beats_seconds': [i*.5 for i in range(49)], 'downbeats_seconds': []}
        report['analysis']['pulse_cycles'] = observe_pulse_cycles(report['analysis']['rhythm'], 24.)
        alterations = changed_paths(raw_report, report)
        assert alterations and all(any(p == allowed or p.startswith(allowed+'/') for allowed in (
            '/source/path', '/source/name', '/analysis/rhythm', '/analysis/pulse_cycles')) for p in alterations)
        validate_report(report)
        save(tmp_path/f'basic-original-{index}.json', raw_report)
        save(tmp_path/f'controlled-report-{index}.json', report)
        save(tmp_path/f'fixture-evidence-{index}.json', {
            'purpose': 'control_fixture_only', 'basic_original_raw_bytes': raw_pin[0],
            'basic_original_raw_sha256': raw_pin[1], 'basic_original_semantic_sha256': digest(raw_report),
            'controlled_report_semantic_sha256': digest(report),
            'exact_changed_leaf_paths': alterations,
            'rhythm_detection_accuracy_claimed': False, 'functional_inference_claimed': False})
        assert 'semantic_structure' not in report['analysis']
        paths.append(path); reports.append(report)
    request = prepare_mix_request(paths, duration_seconds=target, instructions=CLAUSE)
    parsed = parse_mix_instructions(request['instructions']['text'])
    assert parsed['status'] == 'syntax_parsed'
    assert parsed['constraints'] == [{'kind': 'exit_after_section', 'section': 'chorus', 'ordinal': 2, 'scope': 'all_tracks'}]
    template = json.loads((HERE/'FIXTURE-REFERENCE.json').read_bytes())
    segments = template['tracks'][0]['segments']
    if variant == 'split_first':
        segments[1:2] = [{'start_seconds': 3, 'end_seconds': 4, 'functional_label': 'chorus'},
                         {'start_seconds': 4, 'end_seconds': 5, 'functional_label': 'chorus'}]
    elif variant == 'late_final':
        template['tracks'][1]['segments'][2]['end_seconds'] = 16
        template['tracks'][1]['segments'][3].update(start_seconds=16, end_seconds=18)
        template['tracks'][1]['segments'][4]['start_seconds'] = 18
    elif variant == 'unknown_prefix':
        segments[0]['functional_label'] = 'unknown'
    elif variant == 'gap_before_second':
        segments[2]['start_seconds'] = 6
    elif variant == 'only_one':
        segments[3]['functional_label'] = 'verse'
    elif variant != 'ordinary':
        raise ValueError(variant)
    template_path = save(modules.private/'FIXTURE-REFERENCE.json', template)
    policy_path = modules.private/'TEST-POLICY.json'
    # Explicit test-only eligibility boundary. No contract function is replaced.
    modules.control_contract.TEST_POLICY_PIN = pin(policy_path)
    modules.control_contract.FIXTURE_REFERENCE_PIN = pin(template_path)
    source_rows = [{'path': str(path.resolve()), 'bytes': path.stat().st_size,
                    'sha256': file_hash(path), 'duration_seconds': 24.} for path in paths]
    reference = deepcopy(template)
    for index, row in enumerate(reference['tracks']):
        assert row.pop('role') == f'track_{index+1}'
        row['source_sha256'] = source_rows[index]['sha256']
    reference_path = save(tmp_path/'bound-control-reference.json', reference)
    authority = modules.control_contract.ControlReferenceAuthority(
        reference_path, pin(reference_path)[1], policy_path, pin(policy_path)[1], source_rows=source_rows)
    save(tmp_path/'prepared-request.json', request)
    return types.SimpleNamespace(request=request, reports=reports, authority=authority,
        reference_path=reference_path, policy_path=policy_path, source_rows=source_rows,
        modules=modules, expected_ends=[12., 18. if variant=='late_final' else 12.])


def selected(planning, value):
    from djai.technique_selection import select_techniques
    result = select_techniques(planning, {t['track_id']: r for t,r in zip(value.request['tracks'], value.reports)})
    assert result['status'] == 'planned'
    assert result['plan']['tracks'] == planning['plan']['tracks']
    return result


def render(plan, output):
    import numpy as np
    import soundfile as sf
    from djai.cache import file_hash
    from djai.performance_contract import verify_performance_execution
    from djai.scheduled_render import render_scheduled_plan
    result = render_scheduled_plan(plan, output)
    verify_performance_execution(plan, result)
    assert result['status']=='complete' and result['frames']==plan['target_frames']
    assert result['plan_sha256']==digest(plan) and result['completed_preparations']==2
    assert file_hash(Path(result['path']))==result['output_sha256']
    with sf.SoundFile(result['path']) as stream:
        assert (stream.frames,stream.samplerate,stream.channels,stream.subtype)==(plan['target_frames'],RATE,2,'FLOAT')
        active=False
        for block in stream.blocks(blocksize=32768,dtype='float32',always_2d=True):
            assert np.isfinite(block).all()
            active=active or bool(np.any(block))
        assert active
    assert json.loads((Path(result['output_directory'])/'status.json').read_bytes())['output_sha256']==result['output_sha256']
    return result


@pytest.mark.parametrize('variant,target', [('split_first',30),('late_final',36)])
def test_known_second_occurrence_reaches_actual_select_and_render(tmp_path,basic_sources,modules,variant,target):
    value=case(tmp_path,basic_sources,modules,variant=variant,target=target)
    initial=digest(value.reports)
    resolved=value.authority.resolve(value.request,value.reports)
    assert resolved['status']=='eligible_control_fixture'
    assert [row['second_chorus']['end_seconds'] for row in resolved['tracks']]==value.expected_ends
    assert len(resolved['tracks'][0]['occurrences'])==2  # contiguous halves are one occurrence
    planning=modules.set_planner.plan_mix(value.request,value.reports,control_reference=value.authority)
    assert planning['status']=='planned', planning.get('reason')
    choice=selected(planning,value);plan=choice['plan']
    first,last=plan['tracks'];edge=plan['transitions'][0]
    # Independently compute original-source positions, not candidate evidence.
    assert first['source_start_seconds']+(edge['start_frame']-first['start_frame'])/RATE*first['tempo_multiplier']>=value.expected_ends[0]
    assert last['source_start_seconds']+(plan['target_frames']-plan['master_fade_out_frames']-last['start_frame'])/RATE*last['tempo_multiplier']>=value.expected_ends[1]
    assert [row['source_sha256'] for row in plan['tracks']]==[r['sha256'] for r in value.source_rows]
    assert plan['target_frames']==target*RATE and plan['request_sha256']==value.request['request_sha256']
    result=render(plan,tmp_path/'rendered')
    modules.control_execution.verify_control_execution(plan,result,value.authority)
    assert digest(value.reports)==initial
    value.authority.verify()


def job_analysis_boundary(tmp_path, monkeypatch, modules):
    """Real basic analysis during create_mix, with declared pulse substitution."""
    from djai.engine import analyze as actual_analyze
    from djai.pulse_cycles import observe_pulse_cycles
    from djai.contracts import validate_report
    seen=[]
    def controlled(path, **kwargs):
        raw=actual_analyze(path, **{**kwargs, 'use_cache':False})
        original=deepcopy(raw)
        report=deepcopy(raw)
        report['analysis']['rhythm']={'status':'estimated','bpm':120.,
            'beats_seconds':[i*.5 for i in range(49)],'downbeats_seconds':[]}
        report['analysis']['pulse_cycles']=observe_pulse_cycles(report['analysis']['rhythm'],24.)
        changed=changed_paths(original,report)
        assert changed and all(p.startswith('/analysis/rhythm') or p.startswith('/analysis/pulse_cycles') for p in changed)
        validate_report(report)
        index=len(seen)
        raw_path=save(tmp_path/f'job-real-basic-{index}.json',original)
        save(tmp_path/f'job-control-evidence-{index}.json',{
            'basic_raw_sha256':pin(raw_path)[1], 'basic_semantic_sha256':digest(original),
            'controlled_semantic_sha256':digest(report),'exact_changed_leaf_paths':changed,
            'purpose':'control_fixture_only','rhythm_detection_accuracy_claimed':False})
        seen.append(report['source']['sha256'])
        return report
    monkeypatch.setattr(modules.mix_job,'analyze',controlled)
    return seen


def test_publication_path_preserves_request_maps_selected_plan_and_output(tmp_path,basic_sources,modules,monkeypatch):
    from djai.cache import file_hash
    value=case(tmp_path,basic_sources,modules)
    seen=job_analysis_boundary(tmp_path,monkeypatch,modules)
    result=modules.mix_job.create_mix([r['path'] for r in value.source_rows],duration_seconds=30,
        instructions=CLAUSE,output_root=tmp_path/'job',control_reference=value.authority)
    assert seen==[r['sha256'] for r in value.source_rows]
    assert result['status']=='complete',result.get('error',result.get('planning',{}).get('reason'))
    saved=json.loads(Path(result['manifest_path']).read_bytes())
    assert saved==result and len(result['map_paths'])==2
    request=json.loads(Path(result['request_path']).read_bytes())
    assert request['instructions']['text']==CLAUSE and request['request_sha256']==value.request['request_sha256']
    reports=[json.loads(Path(p).read_bytes()) for p in result['map_paths']]
    resolved=value.authority.resolve(request,reports)
    assert resolved['report_sha256']==[digest(r) for r in reports]
    planning=json.loads(Path(result['planning_path']).read_bytes())
    assert planning==result['planning'] and 'technique_selection' in planning['plan']['planning_evidence']
    plan=planning['plan']; first,last=plan['tracks']; edge=plan['transitions'][0]
    assert first['source_start_seconds']+(edge['start_frame']-first['start_frame'])/RATE*first['tempo_multiplier']>=12
    assert last['source_start_seconds']+(plan['target_frames']-plan['master_fade_out_frames']-last['start_frame'])/RATE*last['tempo_multiplier']>=12
    assert result['render']['frames']==30*RATE and file_hash(Path(result['render']['path']))==result['render']['output_sha256']
    modules.control_execution.verify_control_execution(plan,result['render'],value.authority)


def test_late_control_reference_mutation_retracts_actual_job_output(tmp_path,basic_sources,modules,monkeypatch):
    value=case(tmp_path,basic_sources,modules)
    seen=job_analysis_boundary(tmp_path,monkeypatch,modules)
    reached=[]
    def progress(state):
        if state['status']=='complete':
            rendered=state['render']
            assert Path(rendered['path']).is_file() and rendered['frames']==30*RATE
            assert pin(Path(rendered['path']))[1]==rendered['output_sha256']
            reached.append(rendered['path'])
            with value.reference_path.open('ab') as stream:stream.write(b'\nlate completion observer')
    result=modules.mix_job.create_mix([r['path'] for r in value.source_rows],duration_seconds=30,
        instructions=CLAUSE,output_root=tmp_path/'job',progress=progress,control_reference=value.authority)
    assert seen==[r['sha256'] for r in value.source_rows]
    assert len(reached)==1  # Initial section refusal cannot count as mutation protection.
    assert result['status']=='failed' and result['output_cleanup']['status']=='removed'
    assert not Path(reached[0]).exists()
    assert json.loads(Path(result['manifest_path']).read_bytes())['status']=='failed'


@pytest.mark.parametrize('variant',['unknown_prefix','gap_before_second','only_one'])
def test_ordinal_unknown_is_not_repaired_by_repetition(tmp_path,basic_sources,modules,variant):
    value=case(tmp_path,basic_sources,modules,variant=variant)
    resolved=value.authority.resolve(value.request,value.reports)
    assert resolved['status']=='unsupported'
    outcome=modules.set_planner.plan_mix(value.request,value.reports,control_reference=value.authority)
    assert outcome['status']=='unsupported' and 'plan' not in outcome
    assert not list(tmp_path.rglob('mix.wav'))


def test_target_cannot_silently_cut_final_second_occurrence(tmp_path,basic_sources,modules):
    value=case(tmp_path,basic_sources,modules,target=20)
    assert value.authority.resolve(value.request,value.reports)['status']=='eligible_control_fixture'
    # Outgoing dry protection >=12 and final protected content >=12 cannot fit20.
    assert sum(value.expected_ends)>value.request['render_duration_seconds']
    outcome=modules.set_planner.plan_mix(value.request,value.reports,control_reference=value.authority)
    assert outcome['status'] in {'unsupported','infeasible'} and 'plan' not in outcome


def test_default_unqualified_chorus_still_refuses(tmp_path,basic_sources,modules):
    value=case(tmp_path,basic_sources,modules)
    outcome=modules.set_planner.plan_mix(value.request,value.reports)
    assert outcome['status']=='unsupported' and 'plan' not in outcome


def test_reference_for_wrong_source_cannot_resolve(tmp_path,basic_sources,modules):
    value=case(tmp_path,basic_sources,modules)
    request=deepcopy(value.request)
    request['tracks'][0]['source_sha256']='f'*64
    request['request_sha256']=digest({k:v for k,v in request.items() if k!='request_sha256'})
    with pytest.raises(ValueError):
        value.authority.resolve(request,value.reports)


def test_changed_full_report_after_original_binding_is_rejected(tmp_path,basic_sources,modules):
    value=case(tmp_path,basic_sources,modules)
    original=value.authority.resolve(value.request,value.reports)
    assert original['status']=='eligible_control_fixture' and original['report_sha256']==[digest(r) for r in value.reports]
    value.reports[0]['warnings'].append('late unrelated report mutation')
    with pytest.raises(ValueError):
        modules.set_planner.plan_mix(value.request,value.reports,control_reference=value.authority)


def terminal_plan(value):
    """Independent real baseline geometry for terminal-only causal cases.

The plain request goes through the genuine original planner and real selector.
Only afterward this owned control plan binds the section request SHA. This is
not claimed as successful section planning; actual renderer/policy validation
must succeed before the new protection check is exercised.
"""
    from djai.set_planner import plan_mix
    plain=deepcopy(value.request)
    plain['instructions']={'text':'','status':'none_requested'}
    plain['request_sha256']=digest({k:v for k,v in plain.items() if k!='request_sha256'})
    planning=plan_mix(plain,value.reports)
    assert planning['status']=='planned', planning.get('reason')
    plan=selected(planning,value)['plan']
    plan['request_sha256']=value.request['request_sha256']
    assert value.authority.resolve(value.request,value.reports)['status']=='eligible_control_fixture'
    return plan


@pytest.mark.parametrize('changed',['source','reference','policy'])
def test_late_physical_authority_change_after_render_is_rejected(tmp_path,basic_sources,modules,changed):
    value=case(tmp_path,basic_sources,modules)
    plan=terminal_plan(value);result=render(plan,tmp_path/'actual-safe-render')
    paths={'source':Path(value.source_rows[0]['path']),'reference':value.reference_path,'policy':value.policy_path}
    path=paths[changed];original=pin(path)
    with path.open('ab') as stream:stream.write(b'\nlate owned authority change')
    assert pin(path)!=original
    with pytest.raises(ValueError):
        modules.control_execution.verify_control_execution(plan,result,value.authority)


@pytest.mark.parametrize('kind',['cut','echo','scratch'])
def test_real_rendered_intrusions_cannot_claim_protected_chorus(tmp_path,basic_sources,modules,kind):
    value=case(tmp_path,basic_sources,modules)
    plan=terminal_plan(value)
    edge=plan['transitions'][0];out=plan['tracks'][0]
    plan['plan_schema_version']='scheduled-performance-plan-v2';plan['effect_automation']=[]
    if kind in {'cut','echo'}:
        # A valid original-source overlap across10–12 creates real suppression
        # or exciter intrusion. The current echo grammar cannot place an exciter
        # before its overlap, so this is honestly a combined overlap/read case.
        out['frames']=12*RATE
        plan['tracks'][1].update(start_frame=10*RATE,frames=20*RATE)
        edge.update(start_frame=10*RATE,frames=2*RATE)
        if kind=='cut':
            edge.update(technique='cut_exchange',cut_start_frame=11*RATE,cut_frames=128)
        else:
            plan['effect_automation']=[{'kind':'echo','transition_index':0,'track_id':out['track_id'],
                'source_sha256':out['source_sha256'],'prepared_start_frame':10*RATE,
                'source_frames':RATE//4,'start_frame':10*RATE,'wet_gain':.25,
                'output_end_frame':10*RATE+RATE//2,'delay_frames':RATE//4,'decays':[.5]}]
    else:
        # Safe dry overlap, but a backward read reaches10.5s inside chorus2.
        assert edge['start_frame']/RATE>=12
        length=1024
        plan['effect_automation']=[{'kind':'scratch','transition_index':0,'track_id':out['track_id'],
            'source_sha256':out['source_sha256'],'prepared_start_frame':round(10.5*RATE),
            'source_frames':length,'start_frame':edge['start_frame'],'wet_gain':.25,
            'output_end_frame':edge['start_frame']+length,'frames':length,'half_width':32,
            'position_knots':[{'frame':0,'value':length-1},{'frame':length-1,'value':0}],
            'gain_knots':[{'frame':0,'value':1},{'frame':length-1,'value':1}],
            'dry_gain_knots':[{'frame':0,'value':.5},{'frame':length-1,'value':.5}]}]
    result=render(plan,tmp_path/('actual-'+kind))
    assert result['status']=='complete'  # Existing media/control proof genuinely reached.
    with pytest.raises(ValueError,match='(?i)chorus|protect|control'):
        modules.control_execution.verify_control_execution(plan,result,value.authority)


def test_independent_safe_actual_terminal_control(tmp_path,basic_sources,modules):
    value=case(tmp_path,basic_sources,modules)
    plan=terminal_plan(value)
    assert plan['transitions'][0]['start_frame']/RATE>=12
    last=plan['tracks'][1]
    assert (plan['target_frames']-plan['master_fade_out_frames']-last['start_frame'])/RATE>=12
    result=render(plan,tmp_path/'actual-safe')
    modules.control_execution.verify_control_execution(plan,result,value.authority)


def test_final_master_fade_cannot_hide_second_chorus_cut(tmp_path,basic_sources,modules):
    value=case(tmp_path,basic_sources,modules,variant='late_final',target=36)
    plan=terminal_plan(value)
    # Keep a valid36s two-deck schedule, but final dry tail ends exactly at18s;
    # the original nonzero fade starts inside the independently declared chorus.
    plan['tracks'][0]['frames']=20*RATE
    plan['tracks'][1].update(start_frame=18*RATE,frames=18*RATE)
    plan['transitions'][0].update(start_frame=18*RATE,frames=2*RATE)
    assert plan['master_fade_out_frames']>0
    result=render(plan,tmp_path/'actual-late-final')
    with pytest.raises(ValueError,match='(?i)chorus|protect|control'):
        modules.control_execution.verify_control_execution(plan,result,value.authority)
