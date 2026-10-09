"""Connected real orchestration/fusion/closure; explicit synthetic boundaries.

No inference, decoder or process is run. Installed contract fixture files and
the actual registry are reused. Only baseline observations, resource observation,
isolated supervisor and section supervisor are replaced. Their synthetic output
metadata is not a finite-audio or separation-accuracy proof.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import wave

import pytest

from djai import automatic_analysis as automatic
from djai import jobs
from djai.contracts import validate_report

ROOT = Path(__file__).resolve().parents[2]
from current_fixture_policy import declare_cheap_stub_startup


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bridge = load('_connected_spleeter_bridge_red', ROOT/'development/spleeter-automatic-bridge-candidate/bridge_candidate.py')
fixtures = load('_spleeter_existing_registry_fixtures',
    ROOT/'development/spleeter-runtime-candidate/test_runtime_contract.py')


def identity(path):
    return {'path': str(path.resolve()), 'bytes': path.stat().st_size,
            'sha256': automatic.file_digest(path)}


def write(path, value):
    automatic.write_json(path, value)
    return identity(path)


class Clock:
    now = 20.
    def __call__(self): return self.now


class Harness:
    def __init__(self, tmp_path, monkeypatch):
        self.root = tmp_path
        self.source = tmp_path/'original.wav'
        with wave.open(str(self.source), 'wb') as stream:
            stream.setnchannels(2); stream.setsampwidth(2); stream.setframerate(44100)
            stream.writeframes(b'\0'*(176400*4))
        self.source_sha = automatic.file_digest(self.source)
        self.clock = Clock()
        self.guards = []
        self.budget = automatic.SharedJobBudget(deadline_monotonic=600.,
            supervisor_guard=lambda: self.guards.append(self.clock.now), clock=self.clock)
        self.model, self.runtime = fixtures.installed(tmp_path)
        self.adapter = bridge.EvaluationSpleeterAdapters(model_root=self.model, runtime_root=self.runtime)
        self.calls, self.section_calls = [], []
        self.damage = None
        self.final_mutation = None
        self.fake_section_manifest = {'name': 'synthetic section boundary fixture', 'sha256': 'e'*64}
        monkeypatch.setattr(self.adapter, 'baseline', self.baseline)
        monkeypatch.setattr(self.adapter, 'resources', lambda: {'available_mib':4096.,'process_tree_mib':64.})
        monkeypatch.setattr(bridge, 'run_isolated_worker', self.isolated)
        # This supervisor is a tiny in-process file fixture, not HDEMUCS.
        declare_cheap_stub_startup(monkeypatch,automatic,'stems')
        monkeypatch.setattr(jobs, 'run_worker', self.sections)
        # Non-stem registry calls are the existing external installed-model
        # discovery boundary. No other model can be loaded by these tests.
        monkeypatch.setattr(automatic.LocalAdapters, 'discover',
            lambda adapter, branch: {'selection':'sections','model':deepcopy(self.fake_section_manifest)}
            if branch.name == 'sections' else None)
        self.output = tmp_path/'automatic-output'

    def baseline(self, path, cache_root):
        report = {'schema_version':'0.2.0',
            'source':{'sha256':self.source_sha,'duration_seconds':4.},
            'analysis':{'rhythm':{'status':'estimated','bpm':120.,'beats_seconds':[0.,.5,1.,1.5,2.,2.5,3.,3.5]},
                        'structure':{'boundary_candidates':[],'repetition':{'pairs':[]}},
                        'timbre':{'frames':[]}},
            'processing':{'implementation_fingerprint':'d'*64},
            'warnings':[],'capabilities':[],'evidence':[]}
        validate_report(report)
        return report

    def isolated(self, path, output_root, *, selection, timeout_seconds, memory_mib):
        self.calls.append({'path':str(path),'selection':deepcopy(selection),
                           'timeout':timeout_seconds,'memory':memory_mib,'started':self.clock.now})
        if self.damage == 'fatal': raise jobs.WorkerResourceError('Synthetic existing supervisor cancellation')
        folder = Path(output_root)/'job-boundary'
        folder.mkdir()
        dependencies = []
        canonical = folder/'canonical.wav'; canonical.write_bytes(b'synthetic independently scanned FLOAT canonical')
        dependencies.append(identity(canonical))
        stems = []
        for name in ('drums','bass','other','vocals'):
            derivative = folder/(name+'.wav'); derivative.write_bytes(('synthetic scanned '+name).encode())
            row = identity(derivative)
            dependencies.append(deepcopy(row))
            stems.append({**row,'name':name,'frames':176400,'channels':2,'sample_rate_hz':44100,
                          'time_origin_seconds':0.,'sample_peak':.1,'normalization_applied':False})
        geometry = {'frames':176400,'sample_rate_hz':44100,'channels':2,'bits_per_sample':16,
                    'format_tag':1,'expected_canonical_frames':176400,'sha256':self.source_sha,
                    'bytes':path.stat().st_size}
        request = folder/'job.json'
        request_identity = write(request,{'source':str(path),'destination':str(folder),
            'source_sha256':self.source_sha,'selection':selection,
            'configuration':bridge._contract.CONFIGURATION})
        # Include the actual existing transitive closure shape, not just WAVs.
        dependencies.extend([identity(path),*deepcopy(selection['local_assets'])])
        implementations = {str(Path(bridge.__file__).resolve()):automatic.file_digest(bridge.__file__)}
        result = {'version':'1.0.0','status':'complete','source':str(path),
            'source_sha256':self.source_sha,'duration_seconds':4.,'canonical_frames':176400,
            'canonical_path':str(canonical),'canonical_sha256':automatic.file_digest(canonical),
            'source_geometry':geometry,'model':deepcopy(selection['model']),
            'runtime':deepcopy(selection['runtime']),'configuration':deepcopy(bridge._contract.CONFIGURATION),
            'outside_model_band':'unknown','stems':stems,'reconstruction_relative_rms':.3,
            'implementation_fingerprint':'f'*64,
            'isolated_execution':{'policy_version':'direct-installed-spleeter-v1',
                'selection_sha256':automatic.digest(selection),'dependencies':dependencies,
                'source_geometry':deepcopy(geometry),'outside_model_band':'unknown',
                'separation_accuracy_verified':False},
            'supervision':{'cleanup_complete':True,'request_sha256':request_identity['sha256'],
                'worker_result_sha256_before_supervisor_fields':'1'*64,
                'implementation_hashes':implementations,
                'containment_mode':'observed_process_identities','unobserved_descendants_excluded':True},
            'limitations':['Synthetic supervisor boundary; no audio accuracy proof.']}
        if self.damage == 'roles': result['stems'][3]['name'] = 'other'
        if self.damage == 'frames': result['stems'][0]['frames'] -= 1
        if self.damage == 'boolean_frames': result['canonical_frames'] = True
        if self.damage == 'gain': result['stems'][0]['normalization_applied'] = True
        if self.damage == 'band': result['outside_model_band'] = 'complete'
        if self.damage == 'model': result['model']['name'] = 'HDEMUCS_HIGH_MUSDB'
        if self.damage == 'selection': result['isolated_execution']['selection_sha256'] = '0'*64
        if self.damage == 'accuracy': result['isolated_execution']['separation_accuracy_verified'] = True
        if self.damage == 'source': path.write_bytes(b'changed original source')
        result['result_path'] = str(folder/'separation.json')
        final = write(Path(result['result_path']), result)
        write(folder/'job-status.json', {'status':'complete','cleanup_complete':True,
            'source_sha256':self.source_sha,'request_sha256':request_identity['sha256'],
            'result_sha256':final['sha256']})
        self.clock.now += 2.
        self.last = result
        return deepcopy(result)

    def sections(self, path, output_root, *, module, result_name, parameters, timeout_seconds, memory_mib):
        assert module == 'djai.structure_worker'
        separation = json.loads(Path(parameters['separation_path']).read_text())
        self.section_calls.append({'input':separation,'parameters':deepcopy(parameters),'timeout':timeout_seconds})
        if self.final_mutation:
            Path(self.last['stems'][0]['path']).write_bytes(b'late changed derivative')
        folder = Path(output_root)/'section-boundary'; folder.mkdir()
        artifact = {'status':'complete','source_sha256':self.source_sha,'duration_seconds':4.,
            'model':deepcopy(self.fake_section_manifest),'capability_status':'estimated','segments':[],
            'vocabulary':['verse','chorus'],'method':'Synthetic section supervisor; no functional truth',
            'decision_policy':{'score_kind':'uncalibrated_model'},
            'separation_path':parameters['separation_path'],'separation_model':separation['model'],
            'implementation_fingerprint':'9'*64,'limitations':['Functional identities are unverified.'],
            'result_path':str(folder/'structure.json')}
        write(Path(artifact['result_path']), artifact)
        return artifact

    def run(self, remaining_tracks=0):
        return automatic.analyze_automatic(self.source,output_root=self.output,budget=self.budget,
            remaining_tracks=remaining_tracks,adapters=self.adapter)


@pytest.fixture
def harness(tmp_path, monkeypatch): return Harness(tmp_path, monkeypatch)


def states(report): return {row['name']:row['status'] for row in report['processing']['automatic_branches']}


def test_genuine_automatic_fusion_reuses_real_spleeter_identity_for_sections(harness):
    report = harness.run()
    assert states(report)['stems'] == states(report)['sections'] == 'complete'
    assert len(harness.calls) == len(harness.section_calls) == 1
    source = report['analysis']['sources']
    assert source['model']['name'] == 'Spleeter 4stems'
    assert source['outside_model_band'] == 'unknown'
    assert source['isolated_execution']['separation_accuracy_verified'] is False
    assert source['configuration']['model_band_ceiling_hz'] == 11025
    assert source['configuration']['independent_normalization'] is False
    assert harness.section_calls[0]['input'] == source
    assert harness.section_calls[0]['parameters']['separation_path'] == source['result_path']
    assert report['analysis']['semantic_structure']['separation_model'] == source['model']
    assert report['processing']['full_music_understanding'] is False
    assert report['analysis']['lyric_recurrence']['status'] == 'unavailable'
    validate_report(report)


def test_missing_install_is_unavailable_and_does_not_start_sections(harness):
    (harness.runtime/'runtime-manifest.json').unlink()
    report = harness.run()
    assert states(report)['stems'] == 'unavailable'
    assert states(report)['sections'] == 'dependency_unavailable'
    assert not harness.calls and not harness.section_calls
    assert 'sources' not in report['analysis']


def test_existing_corrupt_install_is_fatal_before_supervisor_launch(harness):
    (harness.runtime/'package-code.py').write_bytes(b'corrupt installed code')
    with pytest.raises(automatic.FatalAnalysisError): harness.run()
    assert not harness.calls


def test_typed_supervisor_failure_propagates_not_model_local_failure(harness):
    harness.damage = 'fatal'
    with pytest.raises(automatic.FatalAnalysisError): harness.run()
    assert not harness.section_calls


@pytest.mark.parametrize('damage',['roles','frames','boolean_frames','gain','band','model','selection','accuracy'])
def test_invalid_isolated_publication_cannot_enter_fusion_or_sections(harness, damage):
    harness.damage = damage
    with pytest.raises(automatic.FatalAnalysisError): harness.run()
    assert not harness.section_calls


def test_original_source_mutation_aborts_connected_map(harness):
    harness.damage = 'source'
    with pytest.raises(automatic.SourceChanged): harness.run()
    assert not harness.section_calls


def test_fair_share_and_remaining_time_are_forwarded_without_reset(harness):
    report = harness.run(remaining_tracks=19)
    assert states(report)['stems'] == 'complete'
    call = harness.calls[0]
    # At t=20 the real shared policy reserves90s rendering and190s baseline.
    # Each source receives15s, then its seven optional branches share that pool.
    assert 1 <= call['timeout'] < 15
    assert call['memory'] == 3072 and call['started'] == 20.
    assert len(harness.calls) == 1
    assert harness.guards


def test_actual_dependency_capture_is_extended_with_every_isolated_derivative(harness):
    report = harness.run()
    assert states(report)['stems'] == 'complete'
    base = automatic.capture_dependency_closure(report,source_path=harness.source,owned_root=harness.output)
    closure = bridge.capture_evaluation_closure(report,source_path=harness.source,owned_root=harness.output)
    baseline = {row['path'] for row in base['dependencies']}
    extended = {row['path'] for row in closure['dependencies']}
    expected = {row['path'] for row in report['analysis']['sources']['isolated_execution']['dependencies']}
    assert baseline <= extended and expected <= extended
    assert str(harness.source.resolve()) in extended
    automatic.verify_dependency_closure(closure)


def test_derivative_changed_by_section_boundary_is_rejected_before_map_return(harness):
    harness.final_mutation = True
    with pytest.raises(automatic.FatalAnalysisError): harness.run()


@pytest.mark.parametrize('target',['stem','canonical','request','model_asset','runtime_asset'])
def test_evaluation_dependency_freeze_rejects_late_changes(harness, target):
    report = harness.run()
    assert states(report)['stems'] == 'complete'
    closure = bridge.capture_evaluation_closure(report,source_path=harness.source,owned_root=harness.output)
    stem = report['analysis']['sources']
    paths = {'stem':Path(stem['stems'][0]['path']),'canonical':Path(stem['canonical_path']),
             'request':Path(stem['result_path']).parent/'job.json',
             'model_asset':harness.model/'model.index','runtime_asset':harness.runtime/'package-code.py'}
    paths[target].write_bytes(b'changed after connected closure capture')
    with pytest.raises(jobs.WorkerIntegrityError): automatic.verify_dependency_closure(closure)


def test_production_default_does_not_select_spleeter():
    assert automatic.LocalAdapters._registries['stems'] == ('djai.stem_model','installed_stem_model')
