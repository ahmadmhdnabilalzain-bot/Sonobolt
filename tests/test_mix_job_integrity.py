"""Execute the production orchestrator with cheap, explicit expensive boundaries.

No decoder, music model or actual WAV is exercised here. Source/artifact bytes
and canonical hashes are real; fake audio info describes fixture output. The
production performance and word validators are reused. The source-header
probe is an explicit cheap boundary for the opaque input bytes; source hashes,
valid schedule geometry, observation projection and terminal checks stay real.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch
import tempfile


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
        ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class JobIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.paths = [self.root/'a.input', self.root/'b.input']
        for index,path in enumerate(self.paths):path.write_bytes(('original '+str(index)).encode())
        self.calls = {'render':0}
        # Import before patching the lightweight fixture dependencies. Reuse
        # real versioned control validation; these identity tests do not infer
        # or execute actual audio to satisfy that separate boundary.
        from djai.performance_contract import SUPPORTED_SCHEMAS, verify_performance_execution
        from djai.automatic_analysis import write_json as write_analysis_json
        from djai import scheduled_render, word_execution
        # The genuine word audit validates source hashes and plan geometry;
        # only media-header discovery is substituted for these opaque inputs.
        def source_header(path):
            if Path(path).resolve() not in {source.resolve() for source in self.paths}:
                raise AssertionError('Unexpected source-header fixture path')
            return {'duration_seconds':2.}
        self.probe_patch=patch.object(scheduled_render,'probe',source_header)
        self.probe_patch.start();self.addCleanup(self.probe_patch.stop)
        namespace = 'djai_job_integrity_fixture'
        package = ModuleType(namespace);package.__path__=[]
        modules = {namespace:package, namespace+'.word_execution':word_execution}
        def dependency(name, **values):
            module = ModuleType(namespace+'.'+name)
            for key,value in values.items():setattr(module,key,value)
            modules[module.__name__] = module
        def atomic_json(path,value):
            path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
            staging=path.with_suffix('.tmp')
            staging.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False),encoding='utf-8')
            staging.replace(path)
        def prepare(paths,**kwargs):
            request={'request_schema_version':'1.0','sample_rate_hz':44100,'target_frames':66150,
                'instructions':{'text':kwargs.get('instructions') or ''},'tracks':[
                {'track_id':f'track-{index+1:03d}','source_path':str(path),
                 'source_sha256':file_hash(path),'source_header':{'duration_seconds':2.}}
                 for index,path in enumerate(paths)]}
            request['request_sha256']=digest(request)
            return request
        def parse(text):return {'status':'none_requested','clauses':[]}
        def analyze(path,**kwargs):
            return {'schema_version':'0.2.0',
                'source':{'sha256':file_hash(path),'duration_seconds':2.},
                'analysis':{'rhythm':{'status':'unavailable','bpm':None,
                    'beats_seconds':[],'downbeats_seconds':[]},
                    'timbre':{'frames':[]},'structure':{'boundary_candidates':[]}},
                'evidence':[],'capabilities':[],'warnings':[],'processing':{}}
        def unexpected_automatic_analysis(*args,**kwargs):
            raise AssertionError('Context-free identity fixture unexpectedly entered automatic model analysis')
        def unexpected_technique_selection(*args,**kwargs):
            raise AssertionError('Context-free identity fixture unexpectedly entered supervised technique selection')
        def plan(request,reports):
            chosen={'plan_schema_version':'scheduled-performance-plan-v1','sample_rate_hz':44100,
                'target_frames':66150,'request_sha256':request['request_sha256'],
                'tracks':[{**deepcopy(row),'source_start_seconds':0.,'tempo_multiplier':1.,
                    'start_frame':index*22050,'frames':44100}
                    for index,row in enumerate(request['tracks'])],'transitions':[{
                    'outgoing_track_id':'track-001','incoming_track_id':'track-002',
                    'start_frame':22050,'frames':22050,'technique':'bass_exchange'}]}
            chosen['planning_evidence'] = {'observed_word_boundaries':
                word_execution.observe_word_plan(request,reports,chosen)}
            return {'status':'planned','request_sha256':request['request_sha256'],
                'instructions':parse(request['instructions']['text']),'plan':chosen,'plan_sha256':digest(chosen)}
        def render(plan,folder):
            self.calls['render']+=1
            path=Path(folder)/'mix.wav';path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(b'fixture output; no actual audio')
            return {'status':'complete','path':str(path),'frames':66150,'sample_rate_hz':44100,
                'output_sha256':file_hash(path),'plan_sha256':digest(plan)}
        dependency('cache',atomic_json=atomic_json,file_hash=file_hash)
        dependency('contracts',validate_report=lambda report:None)
        dependency('engine',analyze=analyze)
        dependency('automatic_analysis',analyze_automatic=unexpected_automatic_analysis,
                   analyze_automatic_pair=unexpected_automatic_analysis,
                   write_json=write_analysis_json)
        dependency('technique_selection',select_techniques=unexpected_technique_selection)
        dependency('performance_contract',SUPPORTED_SCHEMAS=SUPPORTED_SCHEMAS,
                   verify_performance_execution=verify_performance_execution)
        dependency('mix_instructions',parse_mix_instructions=parse)
        dependency('mix_request',prepare_mix_request=prepare)
        dependency('set_planner',plan_mix=plan)
        dependency('scheduled_render',render_scheduled_plan=render)
        soundfile=ModuleType('soundfile')
        soundfile.info=lambda path:SimpleNamespace(frames=66150,samplerate=44100,channels=2)
        modules['soundfile']=soundfile
        self.module_patch=patch.dict(sys.modules,modules)
        self.module_patch.start();self.addCleanup(self.module_patch.stop)
        spec=importlib.util.spec_from_file_location(namespace+'.mix_job',Path(__file__).resolve().parents[1]/'src/djai/mix_job.py')
        self.module=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.module)

    def invoke(self,progress=None):
        return self.module.create_mix(self.paths,duration_seconds=1.5,output_root=self.root/'jobs',progress=progress)

    def check_plan_damage(self,damage):
        original=self.module.plan_mix
        def changed(request,reports):
            result=original(request,reports);damage(result);return result
        self.module.plan_mix=changed
        result=self.invoke()
        self.assertEqual(result['status'],'failed')
        self.assertEqual(self.calls['render'],0)

    def test_planning_request_identity(self):
        self.check_plan_damage(lambda result:result.update(request_sha256='0'*64))

    def test_embedded_plan_request_identity(self):
        def change(result):
            result['plan']['request_sha256']='0'*64;result['plan_sha256']=digest(result['plan'])
        self.check_plan_damage(change)

    def test_complete_plan_digest(self):
        self.check_plan_damage(lambda result:result.update(plan_sha256='0'*64))

    def test_renderer_plan_identity(self):
        original=self.module.render_scheduled_plan
        def changed(plan,folder):
            result=original(plan,folder);result['plan_sha256']='0'*64;return result
        self.module.render_scheduled_plan=changed
        result=self.invoke()
        self.assertEqual(result['status'],'failed')
        self.assertFalse(Path(result['render']['path']).exists())

    def test_saved_planning_mutation_at_completion(self):
        def changed(state):
            if state['stage']=='complete':
                path=Path(state['planning_path']);value=json.loads(path.read_text(encoding='utf-8'))
                value['fabricated']=True;path.write_text(json.dumps(value),encoding='utf-8')
        result=self.invoke(changed)
        self.assertEqual(result['status'],'failed')
        self.assertFalse(Path(result['render']['path']).exists())

    def test_unchanged_valid_fixture_completes(self):
        result=self.invoke()
        self.assertEqual(result['status'],'complete')
        self.assertEqual(json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')),result)

    def test_authority_bytes_change_between_semantic_read_and_hash(self):
        original=self.module.file_hash;changed=False
        def racing(path):
            nonlocal changed
            if Path(path).name=='request.json' and not changed:
                changed=True
                value=json.loads(Path(path).read_text(encoding='utf-8'));value['fabricated']=True
                Path(path).write_text(json.dumps(value),encoding='utf-8')
            return original(path)
        self.module.file_hash=racing
        result=self.invoke()
        self.assertEqual(result['status'],'failed')
        self.assertEqual(self.calls['render'],0)

    def test_completion_manifest_must_represent_expected_object(self):
        original=self.module.atomic_json
        def racing(path,value):
            original(path,value)
            if Path(path).name=='result.json' and value.get('status')=='complete':
                Path(path).write_text('{"status":"fabricated"}',encoding='utf-8')
        self.module.atomic_json=racing
        result=self.invoke()
        self.assertEqual(result['status'],'failed')
        self.assertEqual(json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')),result)

    def test_locked_invalid_output_still_has_durable_failed_result(self):
        original=Path.unlink
        def locked(path,*args,**kwargs):
            if path.name=='mix.wav':raise PermissionError('fixture output is locked')
            return original(path,*args,**kwargs)
        def changed(state):
            if state['stage']=='complete':
                with Path(state['render']['path']).open('ab') as stream:stream.write(b'changed')
        with patch.object(Path,'unlink',locked):
            result=self.invoke(changed)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['output_cleanup']['status'],'failed')
        self.assertTrue(Path(result['output_cleanup']['retained_path']).is_file())
        self.assertEqual(json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')),result)

    def test_one_shot_failure_journal_error_cannot_skip_output_cleanup(self):
        original=self.module.atomic_json;failed_once=False
        def journal(path,value):
            nonlocal failed_once
            if Path(path).name=='result.json' and value.get('status')=='failed' and not failed_once:
                failed_once=True;raise OSError('fixture first failure journal write rejected')
            original(path,value)
        self.module.atomic_json=journal
        def changed(state):
            if state['stage']=='complete':
                with Path(state['render']['path']).open('ab') as stream:stream.write(b'changed')
        result=self.invoke(changed)
        self.assertEqual(result['status'],'failed')
        self.assertFalse(Path(result['render']['path']).exists())
        self.assertIn('persistence_error',result)
        self.assertEqual(json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')),result)

    def test_failure_callback_cannot_publish_a_success_manifest(self):
        def changed(state):
            if state['stage']=='complete':
                with Path(state['render']['path']).open('ab') as stream:stream.write(b'changed')
            elif state['stage']=='failed':
                Path(state['manifest_path']).write_text('{"status":"complete"}',encoding='utf-8')
        result=self.invoke(changed)
        self.assertEqual(result['status'],'failed')
        self.assertEqual(json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')),result)

    def test_nonserializable_renderer_plan_mutation_cannot_skip_owned_cleanup(self):
        original_plan=self.module.plan_mix
        original_render=self.module.render_scheduled_plan
        captured={}
        before={path:file_hash(path) for path in self.paths}
        def planning(request,reports):
            value=original_plan(request,reports)
            captured['planning']=value
            return value
        def changed(plan,folder):
            # Publish a valid fixture result first. Then corrupt the shared
            # chosen planning object with a value finite JSON cannot encode.
            rendered=original_render(plan,folder)
            captured['output_path']=Path(rendered['path'])
            captured['planning']['plan']['nonserializable_control']=object()
            return rendered
        self.module.plan_mix=planning
        self.module.render_scheduled_plan=changed
        result=None;unexpected=None
        try:
            result=self.invoke()
        except Exception as error:
            unexpected=error
        self.assertEqual(self.calls['render'],1)
        self.assertFalse(captured['output_path'].exists(),
            'Owned output survived the shared-plan serialization failure: '+repr(unexpected))
        self.assertIsNone(unexpected,'Failure handling must return a finite durable failed record.')
        self.assertEqual(result['status'],'failed')
        self.assertEqual(result['output_cleanup']['status'],'removed')
        self.assertIn('error',result)
        self.assertEqual(json.loads(Path(result['manifest_path']).read_text(encoding='utf-8')),result)
        json.dumps(result,ensure_ascii=False,allow_nan=False)
        self.assertEqual({path:file_hash(path) for path in self.paths},before)


if __name__=='__main__':unittest.main()
