"""Source-only proposal builder; no project imports or numerical execution."""
import ast
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT/'.runtime/automatic-learned-rhythm-bridge-preparation'
PROPOSED = HERE/'proposed'
ORIGINALS = HERE/'originals'
rows = []


def write_source(target, source, replacements):
    before = source.read_bytes()
    text = before.decode(); newline = '\r\n' if '\r\n' in text else '\n'
    for old, new in replacements:
        old, new = old.replace('\n', newline), new.replace('\n', newline)
        assert text.count(old) == 1, (target, old[:80], text.count(old))
        text = text.replace(old, new, 1)
    after = text.encode(); ast.parse(after)
    for folder, raw in ((ORIGINALS, before), (PROPOSED, after)):
        path = folder/target; path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            assert path.read_bytes() == raw, str(path)
        else:
            with path.open('xb') as stream: stream.write(raw)
    diff = ''.join(difflib.unified_diff(before.decode().splitlines(keepends=True), after.decode().splitlines(keepends=True),
                                      fromfile='a/'+target, tofile='b/'+target))
    patch = HERE/'patches'/(target.replace('/','_')+'.patch'); patch.parent.mkdir(exist_ok=True)
    patch.write_text(diff, encoding='utf-8', newline='')
    rows.append({'target':target, 'before':reference(source,before), 'after':reference(PROPOSED/target,after)})


def reference(path, raw):
    name = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
    return {'path':name, 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}


write_source('src/djai/automatic_analysis.py', ROOT/'src/djai/automatic_analysis.py', [
    ('import importlib\n', 'import importlib\nimport importlib.metadata\n'),
    ("    Branch('notes', 'polyphonic_notes', minimum_available_mib=768),\n",
     "    Branch('notes', 'polyphonic_notes', minimum_available_mib=768),\n"
     "    # Observation-only installed small0; preserve all seven original branches.\n"
     "    # This startup floor is admission policy, not a runtime guarantee.\n"
     "    Branch('rhythm_model', 'rhythm_model', minimum_available_mib=1536, minimum_startup_seconds=10.),\n"),
    ("        'notes': ('djai.basic_pitch_model', 'installed_basic_pitch'),\n",
     "        'notes': ('djai.basic_pitch_model', 'installed_basic_pitch'),\n"
     "        'rhythm_model': ('djai.models', 'installed_model'),\n"),
    ("        value = getattr(importlib.import_module(module), name)()\n        result = deepcopy(value[1] if isinstance(value, tuple) else value)\n",
     "        try:\n            value = getattr(importlib.import_module(module), name)()\n"
     "        except (ValueError, OSError) as error:\n"
     "            if module == 'djai.models':\n"
     "                raise ProvenanceChanged('Installed rhythm model integrity failed.') from error\n"
     "            raise\n"
     "        result = deepcopy(value[1] if isinstance(value, tuple) else value)\n"
     "        if module == 'djai.models' and result is not None:\n"
     "            try:\n                version = importlib.metadata.version('beat-this')\n"
     "            except importlib.metadata.PackageNotFoundError:\n                return None\n"
     "            if version != result.get('code_version'):\n"
     "                raise ProvenanceChanged('Installed rhythm model runtime differs from its registry.')\n"),
    ("                'djai.basic_pitch_model': ('nmp.onnx',),\n",
     "                'djai.basic_pitch_model': ('nmp.onnx',),\n                'djai.models': ('small0.ckpt',),\n"),
    ("        if capture is not None:\n            capture.charge('asset_capture_seconds', started)\n        return identities\n",
     "        if module_name == 'djai.models':\n"
     "            distribution = importlib.metadata.distribution('beat-this')\n"
     "            files = distribution.files\n"
     "            if files is None:\n                raise ProvenanceChanged('Installed rhythm runtime source inventory is unavailable.')\n"
     "            names = sorted(item for item in files if str(item).startswith('beat_this/') and str(item).endswith('.py'))\n"
     "            if not names or len(names) != len(set(names)):\n"
     "                raise ProvenanceChanged('Installed rhythm runtime source inventory is invalid.')\n"
     "            for name in names:\n"
     "                asset = Path(distribution.locate_file(name)).absolute()\n"
     "                proof = _queue_file_identity(asset) if capture is None else capture.read(asset)\n"
     "                identities.append({'path': str(asset), 'bytes': proof[0][4], 'sha256': proof[2]})\n"
     "        if capture is not None:\n            capture.charge('asset_capture_seconds', started)\n        return identities\n"),
    ("            'notes': ('djai.basic_pitch_worker', 'polyphonic-notes.json', {}),\n",
     "            'notes': ('djai.basic_pitch_worker', 'polyphonic-notes.json', {}),\n"
     "            'rhythm_model': ('djai.rhythm_worker', 'rhythm-model.json',\n"
     "                             {'selection': deepcopy(selected), 'cpu_threads': 2}),\n"),
    ("    def attach(self, report, branch, artifact):\n        from djai.fusion import attach_derived\n",
     "    def attach(self, report, branch, artifact):\n"
     "        if branch.name == 'rhythm_model':\n"
     "            from djai.rhythm_worker import validate_observation\n"
     "            from djai.contracts import AdapterEvidence\n"
     "            from djai import __version__\n"
     "            validate_observation(artifact, report['source'])\n"
     "            result = deepcopy(report)\n"
     "            observation = deepcopy(artifact['rhythm'])\n"
     "            observation.update(source_sha256=artifact['source_sha256'],\n"
     "                source_duration_seconds=artifact['source_duration_seconds'],\n"
     "                artifact_reference={'path': artifact['result_path'], 'sha256': file_digest(artifact['result_path'])},\n"
     "                dual_logits_available=False, musical_quality_verified=False)\n"
     "            result['analysis']['rhythm_model'] = observation\n"
     "            result.setdefault('evidence', []).append(AdapterEvidence('rhythm_model', observation['method'],\n"
     "                __version__, observation['status'], artifact['source_sha256'], artifact['duration_seconds'],\n"
     "                22050, 'uncalibrated_model', deepcopy(artifact['configuration']),\n"
     "                observation['checkpoint_sha256']).to_dict())\n"
     "            result['capabilities'].append({'name': 'Learned beat/downbeat observations',\n"
     "                'status': observation['status'], 'detail': 'Installed model hypotheses only; baseline remains primary, meter and musical quality are not established.'})\n"
     "            return result\n"
     "        from djai.fusion import attach_derived\n"),
    ("    _bound_linked_authorities(artifact, folder)\n    if branch.name == 'pitch'",
     "    if branch.name == 'rhythm_model':\n"
     "        from djai.rhythm_worker import validate_observation\n"
     "        validate_observation(artifact, report['source'])\n"
     "    _bound_linked_authorities(artifact, folder)\n    if branch.name == 'pitch'")])

write_source('src/djai/models.py', ROOT/'src/djai/models.py', [
    ('def beat_this_rhythm(y, sr: int, checkpoint: Path, manifest: dict) -> dict:\n',
     'def beat_this_rhythm(y, sr: int, checkpoint: Path, manifest: dict, *, cpu_threads: int = 4) -> dict:\n'
     "    if type(cpu_threads) is not int or cpu_threads not in (2, 4):\n"
     "        raise ValueError('Beat model threads must be two or the original four-thread default.')\n"),
    ('    torch.set_num_threads(4)\n', '    torch.set_num_threads(cpu_threads)\n')])

write_source('src/djai/engine.py', ROOT/'src/djai/engine.py', [
    ('            cache_root: Path | None = None, sound_tags: bool = False, pitch: bool = False, voice_activity: bool = False) -> dict:\n',
     '            cache_root: Path | None = None, sound_tags: bool = False, pitch: bool = False, voice_activity: bool = False,\n'
     '            rhythm_threads: int = 4) -> dict:\n'
     "    if type(rhythm_threads) is not int or rhythm_threads not in (2, 4):\n"
     "        raise ValueError('Rhythm threads must be two or the original four-thread default.')\n"),
    ('base=analyze(path,rhythm_method=rhythm_method,use_cache=use_cache,cache_root=cache_root,sound_tags=sound_tags,pitch=pitch)',
     'base=analyze(path,rhythm_method=rhythm_method,use_cache=use_cache,cache_root=cache_root,sound_tags=sound_tags,pitch=pitch,\n'
     "                     **({'rhythm_threads':rhythm_threads} if rhythm_threads != 4 else {}))"),
    ("    configuration['pitch'] = pitch\n",
     "    if model is not None and rhythm_threads != 4:\n        configuration['rhythm_threads'] = rhythm_threads\n"
     "    configuration['pitch'] = pitch\n"),
    ('        report = _analyze(path, model=model, sound_tags=sound_tags, pitch=pitch)\n',
     '        report = _analyze(path, model=model, sound_tags=sound_tags, pitch=pitch,\n'
     "                          **({'rhythm_threads':rhythm_threads} if rhythm_threads != 4 else {}))\n"),
    ('def _analyze(path: Path, model=None, sound_tags=False, pitch=False) -> dict:\n',
     'def _analyze(path: Path, model=None, sound_tags=False, pitch=False, rhythm_threads=4) -> dict:\n'),
    ("        analysis['rhythm'] = beat_this_rhythm(y, ANALYSIS_RATE, *model)\n",
     "        analysis['rhythm'] = beat_this_rhythm(y, ANALYSIS_RATE, *model,\n"
     "                                              **({'cpu_threads':rhythm_threads} if rhythm_threads != 4 else {}))\n")])

write_source('src/djai/jobs.py', Path('C:/Users/Opera/Projects/DJAI-prepared-production-review/src/djai/jobs.py'), [
    ("                'djai.veracity_activity_worker': 'voice-activity.json'}\n",
     "                'djai.veracity_activity_worker': 'voice-activity.json',\n"
     "                'djai.rhythm_worker': 'rhythm-model.json'}\n")])

for name, target in [('rhythm_worker.py','src/djai/rhythm_worker.py'),
                     ('test_learned_rhythm_bridge.py','tests/test_learned_rhythm_bridge.py')]:
    raw=(HERE/name).read_bytes();ast.parse(raw)
    path=PROPOSED/target;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(raw)
    rows.append({'target':target,'before':None,'after':reference(path,raw)})

out={'schema':'automatic-installed-learned-rhythm-observation-source-v1','status':'inactive_source_only_unexecuted',
     'targets':rows,'branch_count_before':7,'branch_count_after':8,
     'scope':'Separate next slice: no changes to the current natural/shared-kernel packet or canonical source.',
     'observation_contract':'analysis.rhythm_model preserves baseline analysis.rhythm/pulse_cycles/timing. Model hypotheses remain uncalibrated; no automatic musical-quality, meter, bar or mix acceptance. No original dual logits are available.',
     'limits':{'original_job_seconds':600,'original_analysis_reserve_seconds':90,'original_process_tree_mib':3072,
               'new_worker_cpu_threads':2,'full_source_seconds':1200,'downloads':0},
     'runtime_closure':'Existing installed-model registry binds small0.ckpt and manifest; exact registered beat_this Python sources are retained before and after the worker. Native numerical dependencies are represented by existing environment/engine fingerprints, not claimed to have new binary calibration.',
     'tests':'New wiring, deferral, source/model integrity and no-promotion controls authored first. No target imports/tests/model runs performed. Existing seven-branch historical receipts remain historical; prospective all-suite fixture count changes need separate review if affected.',
     'pending':'Source peer, finite controlled RED/GREEN execution by root, and later genuine installed full-song observation before activation. Path natural producer must explicitly consume rhythm_model only under its calibrated exact-checkpoint policy.'}
raw=(json.dumps(out,indent=2,sort_keys=True)+'\n').encode()
with (HERE/'SOURCE-PROPOSAL.json').open('xb') as stream:stream.write(raw)
print(json.dumps(reference(HERE/'SOURCE-PROPOSAL.json',raw)))
