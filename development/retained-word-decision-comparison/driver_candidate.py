"""Pending source-only retained-report comparison; no CLI or reanalysis path."""
from copy import deepcopy
import hashlib
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
import types
import uuid
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LIMIT = 16 * 1024**2
RATE = 44100


def _buffer(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _digest(value):
    return hashlib.sha256(_buffer(value)).hexdigest()


def _stamp(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Retained authority needs its original absolute physical path.')
    for item in [*path.parents, path]:
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Retained authority contains an alias.')
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 <= info.st_size <= 2*1024**3:
        raise ValueError('Retained authority needs one bounded regular file.')
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _file(path):
    path = Path(path); before = _stamp(path); size = 0; sha = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            size += len(block)
            if size > before[2]:
                raise ValueError('Retained file grew during its byte proof.')
            sha.update(block)
    if size != before[2] or _stamp(path) != before:
        raise ValueError('Retained file changed during its byte proof.')
    return {'path': str(path), 'bytes': size, 'sha256': sha.hexdigest()}, before


def _read(row):
    before = _stamp(Path(row['path']))
    if type(row['bytes']) is not int or not 0 <= row['bytes'] <= LIMIT or before[2] != row['bytes']:
        raise ValueError('Original JSON identity exceeds the existing bounded budget.')
    with Path(row['path']).open('rb') as stream:
        raw = stream.read(row['bytes']+1)
    if (len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']
            or _stamp(Path(row['path'])) != before):
        raise ValueError('Original parsed JSON buffer differs from its frozen identity.')
    return json.loads(raw.decode('utf-8'), parse_constant=lambda value:
                      (_ for _ in ()).throw(ValueError(value)))


def _tree(folder):
    """Exact owned membership/physical directory proof; no alias traversal."""
    directories, files = {}, set()
    for current, children, names in os.walk(folder, followlinks=False):
        path = Path(current); info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise ValueError('Owned output directory changed or became aliased.')
        directories[str(path)] = (info.st_dev, info.st_ino)
        for child in children:
            item = (path/child).lstat()
            if not stat.S_ISDIR(item.st_mode) or stat.S_ISLNK(item.st_mode):
                raise ValueError('Owned output tree contains an aliased child.')
        for name in names:
            child = path/name; _stamp(child); files.add(str(child))
    return directories, files


def _directory(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Owned directory must keep its original physical path.')
    rows = []
    for parent in (path,*path.parents):
        info = parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or getattr(info,'st_file_attributes',0)&0x400):
            raise ValueError('Owned directory ancestry contains an alias.')
        rows.append((str(parent),info.st_dev,info.st_ino))
    return tuple(rows)


def _claim_render(parent, original_parent, outputs, statuses):
    """Register exact newly owned carriers before any fallible media audit.

    Also called when the real renderer raises. Never follow returned foreign
    paths or unknown filenames; cleanup authority derives from the exclusive
    empty parent and unchanged physical directory ancestry.
    """
    if _directory(parent) != original_parent:
        raise ValueError('Original exclusive render parent changed.')
    children = list(parent.iterdir())
    if len(children) > 1:
        raise ValueError('Unexpected additional owned render directory.')
    for folder in children:
        suffix = folder.name.removeprefix('scheduled-set-')
        if (folder.name == suffix or len(suffix) != 32
                or any(c not in '0123456789abcdef' for c in suffix)):
            raise ValueError('Unknown renderer output directory name.')
        authority = _directory(folder)
        for name, ledger in (('mix.wav',outputs),('status.json',statuses)):
            path = folder/name
            try:
                stamp = _stamp(path)
            except FileNotFoundError:
                continue  # Renderer failed before publishing this exact file.
            row = (path, authority, stamp[:2])
            if row not in ledger:
                ledger.append(row)


def _retract_file(row):
    path, directory, leaf_identity = row
    if _directory(path.parent) != directory:
        raise ValueError('Cannot retract a changed original output directory.')
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_nlink != 1 or (info.st_dev,info.st_ino) != leaf_identity):
        raise ValueError('Cannot retract a replaced/aliased output file.')
    path.unlink()


def _load_family(folder):
    """Separate original/earned namespaces; original public contracts unchanged."""
    name = '_retained_words_'+uuid.uuid4().hex
    package = types.ModuleType(name); package.__path__ = [str(folder)]
    sys.modules[name] = package
    for alias in ('cache', 'contracts', 'mix_instructions', 'performance_contract', 'scheduled_render'):
        sys.modules[name+'.'+alias] = importlib.import_module('djai.'+alias)
    modules = {}
    for alias, path in (
            ('baseline', ROOT/'development/observed-word-planner-candidate/originals/set_planner.py'),
            ('cut_boundaries', folder/'cut_boundaries.py'),
            ('word_execution', folder/'word_execution.py'),
            ('set_planner', folder/'set_planner.py')):
        spec = importlib.util.spec_from_file_location(name+'.'+alias, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        modules[alias] = module
    return modules


def _measure(observed):
    # Deliberately omit transcript/event rows; counts do not assert true absence.
    return {'policy': observed['policy'], 'tracks': [
        {'track_id': row['track_id'], 'source_sha256': row['source_sha256'],
         'cuts': [{'id': cut['id'], 'time_seconds': cut['time_seconds'],
                   'status': cut['words']['status'], 'count': cut['words']['count']}
                  for cut in row['cut_observations']['cuts']],
         'fade_regions': deepcopy(row['fade_regions'])}
        for row in observed['tracks']]}


def run_comparison(*, execution_context):
    """Proposal API: fixed protocol must be completed after earned source gates.

    Caller creates the original whole-job context before imports/admission and
    retains the enclosing real resource supervisor. This function never starts
    a new analysis budget or reads any publisher annotation.
    """
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.technique_selection import select_techniques
    from djai.scheduled_render import render_scheduled_plan, atomic_json
    from djai.performance_contract import verify_performance_execution
    from djai.jobs import WorkerResourceError
    context = execution_context
    trusted_monotonic = time.monotonic
    if not isinstance(context, ExecutionContext):
        raise ValueError('Use the original caller-owned ExecutionContext.')
    initial_context = (context.started, context.deadline, context.memory_mib,
                       context.available_floor_mib, context.clock, context._supervisor_guard)
    if (context.deadline > context.started+600 or context.memory_mib != 3072
            or context.available_floor_mib != 256):
        raise ValueError('The original whole-job resource limits are required.')
    protocol_row, _ = _file(HERE/'PROTOCOL.json')
    protocol = _read(protocol_row)
    if protocol.get('status') != 'ready_after_reviewed_prerequisites':
        raise ValueError('Observed-word GREEN and fresh retained-cloud admission are pending.')
    if (protocol.get('schema_version') != 'retained-word-decision-comparison-v1'
            or protocol.get('duration_seconds') != 60 or protocol.get('maximum_renders') != 2
            or protocol.get('allow_pair_substitution') is not False
            or protocol.get('limits') != {'seconds':600, 'memory_mib':3072, 'available_floor_mib':256}
            or len(protocol.get('retained_maps', [])) != 2):
        raise ValueError('The fixed pair, target or diagnostic limits changed.')
    historical_row = {'path': str(HERE/'HISTORICAL-INPUTS.json'), 'bytes': 1743, 'sha256': '9db754258debab2bf3fc8915eeccee88ff3daf9c056eb46aca537289d6dd8570'}
    historical = _read(historical_row)
    if protocol['fixed_inputs'] != historical:
        raise ValueError('The original two-source historical identity list changed.')
    authorities = {}
    result = {'status': 'running', 'evaluated_comparisons': 0,
              'evidence_of_artistic_improvement': False,
              'scope': 'reused accepted-estimate decision/carrier diagnostic; no gold or accuracy claim',
              'decisions': {}, 'renders': {}, 'word_observations': {}}
    outputs = []; statuses = []; reports = []; plans = {}; rendered_by_label = {}
    immutable_buffers = {}
    initial_closures = None
    source_members = tuple(sorted(str(p.resolve()) for p in (ROOT/'src/djai').glob('*.py')))
    folder = None
    folder_authority = None
    summary_owner = None
    output_tree = None

    def retain(row):
        actual, stamp = _file(Path(row['path']))
        if actual != row:
            raise ValueError('Original byte authority differs: '+row['path'])
        value = (_buffer(row), stamp)
        if row['path'] in authorities and authorities[row['path']] != value:
            raise ValueError('Attempted authority rebaseline.')
        authorities[row['path']] = value

    def pure():
        if ((context.started, context.deadline, context.memory_mib,
             context.available_floor_mib, context.clock, context._supervisor_guard) != initial_context
                or context._fatal is not None):
            raise ValueError('Original diagnostic context changed or failed.')
        if tuple(sorted(str(p.resolve()) for p in (ROOT/'src/djai').glob('*.py'))) != source_members:
            raise ValueError('Original source membership changed.')
        if initial_closures is not None and _buffer(context._closures) != initial_closures:
            raise ValueError('Original retained closures changed.')
        for value, frozen in immutable_buffers.values():
            if _buffer(value) != frozen:
                raise ValueError('Original report/request/plan/result buffer changed.')
        for path, (raw, stamp) in authorities.items():
            row, now = _file(Path(path))
            if _buffer(row) != raw or now != stamp:
                raise ValueError('Original input/output/dependency authority changed: '+path)
        if output_tree is not None and _tree(folder) != output_tree:
            raise ValueError('Original complete output membership changed.')

    def final():
        # No arbitrary callback after pure full-byte proof; account for clock cost.
        started = trusted_monotonic(); observed = initial_context[4]()
        pure()
        elapsed = trusted_monotonic()-started
        if (isinstance(observed, bool) or not isinstance(observed, (float, int))
                or not math.isfinite(observed) or observed+elapsed >= initial_context[1]):
            raise WorkerResourceError('Original whole-job deadline expired during final proof.')

    try:
        retain(protocol_row)
        retain(historical_row)
        retain(protocol['reviewed_runtime_observation'])
        for row in protocol['code_and_runtime_files']:
            retain(row)
        required = {str(p.resolve()) for p in (ROOT/'src/djai').glob('*.py')}
        relative_family = Path(protocol['final_planner_family'])
        if relative_family.is_absolute() or '..' in relative_family.parts or relative_family.parent != Path('development'):
            raise ValueError('Final earned family must be its reviewed immediate development folder.')
        family = ROOT/relative_family
        _directory(family)
        baseline_path = ROOT/'development/observed-word-planner-candidate/originals/set_planner.py'
        required.update(str(p.resolve()) for p in [Path(__file__), baseline_path,
            family/'set_planner.py', family/'word_execution.py', family/'cut_boundaries.py',
            HERE/'entry_candidate.py', ROOT/'scripts/run_guarded_check.py'])
        if not required.issubset(authorities):
            raise ValueError('Reviewed complete source inventory is missing.')
        from djai.audio import executable
        for path in (Path(sys.executable).resolve(), Path(executable('ffmpeg')).resolve(),
                     Path(executable('ffprobe')).resolve()):
            if str(path) not in authorities:
                raise ValueError('Actual interpreter/native origin is not in the reviewed inventory.')
        # Every admitted GREEN must bind these exact final executable bytes.
        # Historical first16 alone cannot admit a later corrected audit epoch.
        coverage = {'original':0, 'corner':0}
        for spec in protocol['final_word_green_gates']:
            freeze_row = spec['freeze']; retain(freeze_row)
            base = ROOT/Path(spec['freeze_family'])
            if base.parent != ROOT/'development' or Path(freeze_row['path']).parent != base:
                raise ValueError('Final GREEN freeze escaped its reviewed development family.')
            _directory(base)
            freeze = _read(freeze_row)
            gate_row = spec['guard']; retain(gate_row); gate = _read(gate_row)
            if (gate.get('status') != 'complete' or gate.get('returncode') != 0
                    or gate.get('source_inventory_unchanged') is not True
                    or gate.get('command') != spec['command'] or freeze.get('command') != spec['command']):
                raise ValueError('Final GREEN guard/freeze command or outcome differs.')
            frozen = {}
            for group, prefix in (('files',base), ('external_files',ROOT)):
                members = freeze.get(group,{})
                if not isinstance(members,dict):
                    raise ValueError('Final GREEN member inventory is malformed.')
                for name, pin in members.items():
                    path = Path(name)
                    if not path.is_absolute(): path = prefix/path
                    if '..' in path.parts:
                        raise ValueError('Final GREEN member path contains traversal.')
                    row = {'path':str(path),'bytes':pin['bytes'],'sha256':pin['sha256']}
                    retain(row); frozen[str(path)] = row
            for path in (family/'set_planner.py',family/'word_execution.py',family/'cut_boundaries.py',baseline_path):
                if str(path) not in frozen or _buffer(frozen[str(path)]) != authorities[str(path)][0]:
                    raise ValueError('Final executable bytes differ from tested GREEN membership.')
            for label in ('stdout','stderr','tests_xml'):
                row = spec['receipts'][label]; retain(row)
                if label != 'tests_xml' and row['sha256'] != gate.get(label+'_sha256'):
                    raise ValueError('Original final GREEN stream differs from its guard.')
            xml_row = spec['receipts']['tests_xml']
            if type(xml_row['bytes']) is not int or not 0 < xml_row['bytes'] <= LIMIT:
                raise ValueError('Original final JUnit exceeds the existing JSON-size budget.')
            with Path(xml_row['path']).open('rb') as stream: xml_raw = stream.read(xml_row['bytes']+1)
            if len(xml_raw) != xml_row['bytes'] or hashlib.sha256(xml_raw).hexdigest() != xml_row['sha256']:
                raise ValueError('Original final GREEN JUnit buffer changed.')
            parsed = ET.fromstring(xml_raw); suites = list(parsed.iter('testsuite'))
            counts = {key:sum(int(row.get(key,'0')) for row in suites)
                      for key in ('tests','failures','errors','skipped')}
            if counts != spec['counts'] or counts['tests'] <= 0 or any(counts[k] for k in ('failures','errors','skipped')):
                raise ValueError('Final reviewed GREEN contains missing/failed/skipped cases.')
            if '--junitxml='+str(Path(xml_row['path']).relative_to(ROOT)) not in spec['command']:
                raise ValueError('Final GREEN command does not bind the original JUnit output.')
            cases = list(parsed.iter('testcase'))
            for selection in spec['required_test_files']:
                path = ROOT/Path(selection['path'])
                if (str(path) not in frozen or str(selection['path']) not in spec['command']
                        or selection['kind'] not in coverage or type(selection['cases']) is not int):
                    raise ValueError('Final GREEN lacks its reviewed original/corner test authority.')
                amount = sum(case.get('classname','').split('.')[-1] == path.stem for case in cases)
                if amount != selection['cases']:
                    raise ValueError('Final JUnit does not contain the exact selected original/corner cases.')
                coverage[selection['kind']] += amount
        if coverage != {'original':16,'corner':3}:
            raise ValueError('Final source epoch requires all original16 and supplemental3 cases.')
        context.guard(); pure()
        modules = _load_family(family); pure()
        for source, saved in zip(historical['sources'], protocol['retained_maps']):
            retain(source)
            if (saved['path'] != historical['maps'][len(reports)]['path']
                    or saved['sha256'] != historical['maps'][len(reports)]['sha256']):
                raise ValueError('A retained original map was substituted.')
            report = _read({k:saved[k] for k in ('path', 'bytes', 'sha256')})
            if _digest(report) != historical['maps'][len(reports)]['semantic_sha256']:
                raise ValueError('Original full map semantic identity differs.')
            manifest_row = saved['manifest']; retain(manifest_row)
            if Path(manifest_row['path']) != Path(saved['path']).parent/'result.json':
                raise ValueError('Retained manifest is not the original map sibling.')
            closure = context.retain_analysis(report, source_path=source['path'],
                owned_root=historical['owned_root'])
            for row in closure['dependencies']:
                retain({key:row[key] for key in ('path','bytes','sha256')})
            reports.append(report)
        initial_closures = _buffer(context._closures)
        report_buffer = _buffer(reports)
        immutable_buffers['reports'] = (reports, report_buffer)
        context.guard(); pure()
        request = prepare_mix_request([row['path'] for row in historical['sources']], duration_seconds=60.)
        if [t['source_sha256'] for t in request['tracks']] != [s['sha256'] for s in historical['sources']]:
            raise ValueError('Prepared fixed request differs from original source pair.')
        request_buffer = _buffer(request)
        immutable_buffers['request'] = (request, request_buffer)
        root = ROOT/'.runtime/retained-word-comparison'
        root.mkdir(exist_ok=True)
        folder = root/('evaluation-'+uuid.uuid4().hex); folder.mkdir(exist_ok=False)
        folder_authority = _directory(folder)
        result['summary_path'] = str(folder/'summary.json')
        for label, planner in [('baseline', modules['baseline']), ('candidate', modules['set_planner'])]:
            context.guard(); pure()
            planning = planner.plan_mix(deepcopy(request), deepcopy(reports))
            result['decisions'][label] = {'status': planning.get('status'), 'reason': planning.get('reason')}
            if planning.get('status') != 'planned':
                continue
            selected = select_techniques(deepcopy(planning),
                {track['track_id']:deepcopy(report) for track, report in zip(request['tracks'], reports)})
            plan = selected['plan']
            if selected['status'] != 'planned' or selected['plan_sha256'] != _digest(plan):
                raise ValueError('Same-policy selector did not retain the chosen plan identity.')
            plan_buffer = _buffer(plan)
            immutable_buffers[label+'_plan'] = (plan, plan_buffer)
            observation = modules['word_execution'].observe_word_plan(request, reports, plan)
            result['word_observations'][label] = _measure(observation)
            render_parent = folder/label
            render_parent.mkdir(exist_ok=False)
            original_parent = _directory(render_parent)
            try:
                actual = render_scheduled_plan(plan, render_parent)
            except BaseException as primary:
                try:
                    _claim_render(render_parent,original_parent,outputs,statuses)
                except Exception as secondary:
                    primary.add_note('Owned renderer output registration failed: '+str(secondary)[:300])
                raise
            _claim_render(render_parent,original_parent,outputs,statuses)
            if _buffer(plan) != plan_buffer:
                raise ValueError('Renderer changed its original chosen plan.')
            verify_performance_execution(plan, actual)
            if label == 'candidate':
                modules['word_execution'].verify_observed_word_execution(plan, actual, request=request, reports=reports)
            import numpy as np
            import soundfile as sf
            path = Path(actual['path'])
            if not path.is_relative_to(folder/label):
                raise ValueError('Rendered output escaped its owned folder.')
            if not any(row[0] == path for row in outputs):
                raise ValueError('Returned output is not the exact newly owned renderer carrier.')
            output_row, _ = _file(path); retain(output_row)
            if actual['output_sha256'] != output_row['sha256'] or actual['frames'] != 60*RATE:
                raise ValueError('Actual fixed render identity or duration differs.')
            with sf.SoundFile(path) as stream:
                if (stream.format, stream.subtype, stream.channels, stream.samplerate, stream.frames) != ('WAV','FLOAT',2,RATE,60*RATE):
                    raise ValueError('Actual full render carrier differs.')
                count = 0
                for block in stream.blocks(blocksize=32768, dtype='float32', always_2d=True):
                    if not np.isfinite(block).all():
                        raise ValueError('Actual output contains nonfinite samples.')
                    count += len(block)
                if count != 60*RATE:
                    raise ValueError('Actual full render was truncated.')
            status_row, _ = _file(path.parent/'status.json')
            if _buffer(_read(status_row)) != _buffer(actual):
                raise ValueError('Actual render status differs from its saved authority.')
            retain(status_row)
            plans[label] = deepcopy(plan); rendered_by_label[label] = deepcopy(actual)
            immutable_buffers[label+'_terminal_plan'] = (plans[label], plan_buffer)
            immutable_buffers[label+'_rendered'] = (rendered_by_label[label], _buffer(actual))
            result['decisions'][label]['plan_sha256'] = _digest(plan)
            result['decisions'][label]['tracks'] = [{k:row[k] for k in
                ('track_id','source_sha256','source_start_seconds','tempo_multiplier','start_frame','frames')} for row in plan['tracks']]
            result['renders'][label] = output_row
        if _buffer(request) != request_buffer or _buffer(reports) != report_buffer:
            raise ValueError('Original request or full reports were mutated.')
        result['status'] = 'complete_technical_diagnostic' if len(plans) == 2 else 'unsupported'
        result['evaluated_comparisons'] = int(len(plans) == 2)
        if len(plans) == 2:
            result['schedule_changed'] = any(plans['baseline'].get(key) != plans['candidate'].get(key)
                for key in ('tracks','master_fade_in_frames','master_fade_out_frames'))
        result['analysis_statuses'] = [{'source_sha256':r['source']['sha256'],
            'music_understanding_status':r['processing'].get('music_understanding_status','unknown_missing'),
            'full_music_understanding':r['processing'].get('full_music_understanding'),
            'branch_statuses':[{k:row.get(k) for k in ('name','status')} for row in r['processing']['automatic_branches']],
            'lyric_coverage_status':r['analysis'].get('lyrics',{}).get('coverage_status','unknown_missing')} for r in reports]
        summary = folder/'summary.json'
        intended = _buffer(result)
        immutable_buffers['summary'] = (result, intended)
        # Save only compact metadata, never full maps/transcripts or annotations.
        atomic_json(summary, deepcopy(result))
        # Capture ownership before any fallible content/terminal audit. Later
        # atomic replacement is a foreign leaf, even if it remains regular.
        if _directory(folder) != folder_authority:
            raise ValueError('Published summary directory authority changed.')
        summary_owner = (summary,folder_authority,_stamp(summary)[:2])
        summary_row, _ = _file(summary)
        if _buffer(_read(summary_row)) != intended:
            raise ValueError('Terminal summary differs from the intended diagnostic.')
        retain(summary_row)
        output_tree = _tree(folder)
        if not output_tree[1].issubset(authorities):
            raise ValueError('Owned render tree contains unbound files.')
        context.guard(); context.verify_dependencies()
        for label in plans:
            verify_performance_execution(plans[label], rendered_by_label[label])
            if label == 'candidate':
                modules['word_execution'].verify_observed_word_execution(plans[label], rendered_by_label[label], request=request, reports=reports)
        final()
        return result
    except Exception as error:
        # A failed later proof cannot leave an accepted complete journal.
        if folder is not None:
            cleanup_errors = []
            # Every owned carrier/journal retraction is independent; all occur
            # before any fallible failed-status writer. Preserve primary error.
            for row in [*outputs,*statuses]:
                try:
                    _retract_file(row)
                except Exception as secondary:
                    cleanup_errors.append(str(secondary)[:300])
            summary = folder/'summary.json'
            try:
                if _directory(folder) != folder_authority:
                    raise ValueError('Cannot retract a changed original comparison root.')
                if summary_owner is not None:
                    _retract_file(summary_owner)
                else:
                    # An opaque writer that raises before returning cannot
                    # establish its published leaf identity. Do not infer it
                    # from current bytes or delete an uncertain replacement.
                    try:
                        summary.lstat()
                    except FileNotFoundError:
                        pass
                    else:
                        raise ValueError('Summary writer failed before ownership capture; uncertain journal retained.')
            except Exception as secondary:
                cleanup_errors.append(str(secondary)[:300])
            for path, directory, _ in statuses:
                try:
                    if _directory(path.parent) != directory or path.exists():
                        raise ValueError('Failed journal destination changed or is still occupied.')
                    atomic_json(path, {'status':'failed',
                        'reason':'Retained diagnostic proof failed; no accepted output.'})
                except Exception as secondary:
                    cleanup_errors.append(str(secondary)[:300])
            result.update(status='incomplete' if isinstance(error, WorkerResourceError) else 'failed',
                          evaluated_comparisons=0, error={'type':type(error).__name__, 'message':str(error)[:1000]})
            try:
                if _directory(folder) != folder_authority:
                    raise ValueError('Failed summary directory authority changed.')
                try:
                    summary.lstat()
                except FileNotFoundError:
                    pass
                else:
                    raise ValueError('Failed comparison journal destination is no longer owned and empty.')
                atomic_json(summary, deepcopy(result))
            except Exception as secondary:
                cleanup_errors.append(str(secondary)[:300])
            for message in cleanup_errors:
                error.add_note('Independent owned cleanup/journal failure: '+message)
        raise
