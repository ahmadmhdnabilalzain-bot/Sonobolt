"""Root-run finite two-source B03 measurement; no musical qualification minting.

The enclosing owner supplies the original from_launch grant and separately
reviewed full runtime inventory. No deadline is started or reset by this driver.
All model predictions freeze before any reference annotation is parsed.
"""
import time
NATIVE_CLOCK = time.monotonic
import argparse
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.machinery
import json
import math
from pathlib import Path
import stat
import uuid

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
PROTOCOL_PIN = (3160, 'dbe5bbc3b379760a7e6f0a09c0504dd2b6938fce018f0f3229450ac3d4709670')
MAX_JSON = 16*1024**2


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def physical(path):
    path = Path(path)
    st = path.lstat()
    if (not path.is_absolute() or path.resolve() != path or path.is_symlink()
            or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1):
        raise ValueError('Original physical single-link authority required.')
    parents = []
    for parent in path.parents:
        item = parent.lstat()
        if parent.resolve() != parent or parent.is_symlink() or not stat.S_ISDIR(item.st_mode):
            raise ValueError('Original physical directory ancestors required.')
        parents.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return ((st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
             st.st_mtime_ns, st.st_ctime_ns), tuple(parents))


def retain(path, retained, expected=None):
    path = Path(path); stamp = physical(path); sha = hashlib.sha256(); count = 0
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            sha.update(block); count += len(block)
    row = {'path': str(path), 'bytes': count, 'sha256': sha.hexdigest()}
    if physical(path) != stamp or count != stamp[0][4] or expected is not None and row != expected:
        raise ValueError('Original authority changed.')
    original = retained.setdefault(str(path), (row, stamp))
    if original != (row, stamp):
        raise ValueError('A retained authority cannot be rebased.')
    return row


def read_json(reference, retained):
    retain(reference['path'], retained, reference)
    if type(reference['bytes']) is not int or not 0 < reference['bytes'] <= MAX_JSON:
        raise ValueError('Metadata exceeds the original16MiB bound.')
    with Path(reference['path']).open('rb') as stream:
        raw = stream.read(reference['bytes']+1)
    if len(raw) != reference['bytes'] or hashlib.sha256(raw).hexdigest() != reference['sha256']:
        raise ValueError('Parsed buffer differs from original reference.')
    value = json.loads(raw, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    encode(value)
    retain(reference['path'], retained, reference)
    return value


def publish(path, value, retained):
    raw = encode(value)
    if len(raw) > MAX_JSON:
        raise ValueError('Publication exceeds the original16MiB bound.')
    with path.open('xb') as stream:
        stream.write(raw)
    return retain(path, retained, {'path':str(path), 'bytes':len(raw),
                                  'sha256':hashlib.sha256(raw).hexdigest()})


def proof(retained):
    for path, (row, stamp) in tuple(retained.items()):
        retain(path, retained, row)
        if physical(path) != stamp:
            raise ValueError('Original physical association changed.')


def number(value, name, low=0, high=1200):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError('Invalid '+name)
    return value


def events(values):
    if not isinstance(values, list) or len(values) > 60001:
        raise ValueError('Invalid bounded event sequence.')
    result = [number(v, 'event') for v in values]
    if any(a >= b for a,b in zip(result, result[1:])):
        raise ValueError('Events must be unique and chronological.')
    return result


def match(reference, predicted, tolerance):
    """Maximum cardinality chronological matching; each event used once."""
    i = j = 0; pairs = []
    while i < len(reference) and j < len(predicted):
        if predicted[j] < reference[i]-tolerance:
            j += 1
        elif predicted[j] > reference[i]+tolerance:
            i += 1
        else:
            pairs.append((i,j)); i += 1; j += 1
    return pairs


def event_scores(reference, predicted, tolerance):
    reference, predicted = events(reference), events(predicted)
    pairs = match(reference, predicted, tolerance)
    return {'reference_count':len(reference), 'prediction_count':len(predicted),
        'matches':len(pairs), 'precision':len(pairs)/len(predicted) if predicted else 0.,
        'recall':len(pairs)/len(reference) if reference else 0.,
        'f1':2*len(pairs)/(len(reference)+len(predicted)) if reference or predicted else 0.,
        'tolerance_seconds':tolerance, 'matched_original_indices':[list(p) for p in pairs],
        'signed_errors_seconds':[predicted[j]-reference[i] for i,j in pairs]}


def reference_grid(record):
    """Use original explicit beat-position/unit fields, never infer 4/4."""
    duration = number(record['file_metadata']['duration'], 'reference duration', .001)
    annotations = [a for a in record['annotations'] if a['namespace'] == 'beat_position']
    if len(annotations) != 1 or not isinstance(annotations[0]['data'], list):
        raise ValueError('One original explicit beat-position sequence required.')
    rows = annotations[0]['data']
    if not 2 <= len(rows) <= 60001:
        raise ValueError('Invalid bounded metrical reference.')
    times = events([r['time'] for r in rows])
    for index, row in enumerate(rows):
        value = row['value']
        for key in ('position', 'measure', 'num_beats', 'beat_units'):
            if type(value[key]) is not int or value[key] <= 0:
                raise ValueError('Explicit positive integer reference unit/position required.')
        if value['position'] > value['num_beats'] or times[index] > duration:
            raise ValueError('Reference position lies outside its original scope.')
        if index:
            previous = rows[index-1]['value']
            if ((value['num_beats'], value['beat_units']) !=
                    (previous['num_beats'], previous['beat_units'])
                    or (value['measure'], value['position']) !=
                    ((previous['measure']+1,1) if previous['position'] == previous['num_beats']
                     else (previous['measure'],previous['position']+1))):
                raise ValueError('Reference gap/change is not a complete fixed-meter window.')
    return duration, rows, times


def frame(time_seconds, rate):
    value = Fraction(time_seconds)*rate
    return {'nearest_source_frame':round(value), 'exact_frame_numerator':value.numerator,
            'exact_frame_denominator':value.denominator}


def score_reference(record, prediction, clock, measurement):
    duration, rows, beats = reference_grid(record)
    native = clock['source_timeline']; rate = native['sample_rate_hz']; count = native['frames']
    if abs(duration-native['duration_seconds']) > measurement['duration_tolerance_seconds']:
        raise ValueError('Exact source/reference edition duration disagrees.')
    rhythm = prediction['analysis']['rhythm']
    predicted = events(rhythm['beats_seconds']); down = events(rhythm.get('downbeats_seconds', []))
    down_indices = [i for i,r in enumerate(rows) if r['value']['position'] == 1]
    down_times = [beats[i] for i in down_indices]
    beat_score = event_scores(beats, predicted, measurement['beat_tolerance_seconds'])
    down_score = event_scores(down_times, down, measurement['downbeat_tolerance_seconds'])
    beat_matches = dict(beat_score['matched_original_indices'])
    down_matches = dict(down_score['matched_original_indices'])
    windows = []; bars = measurement['bars']
    for first in range(max(0, len(down_indices)-bars)):
        begin, end = down_indices[first], down_indices[first+bars]
        original = rows[begin]['value']; required = list(range(begin,end+1))
        paired = [beat_matches.get(i) for i in required]
        down_paired = [down_matches.get(i) for i in range(first,first+bars+1)]
        endpoints = [frame(beats[i],rate) for i in (begin,end)]
        source_ok = all(0 <= x['nearest_source_frame'] <= count for x in endpoints)
        complete_beats = None not in paired and paired == list(range(paired[0],paired[0]+len(paired)))
        complete_down = None not in down_paired and down_paired == list(range(down_paired[0],down_paired[0]+len(down_paired)))
        passed = source_ok and complete_beats and complete_down
        windows.append({'reference_start_beat_index':begin, 'reference_end_beat_index':end,
            'reference_downbeat_indices':list(range(first,first+bars+1)),
            'bars':bars, 'reference_meter':{'numerator':original['num_beats'],
                                          'denominator':original['beat_units']},
            'reference_source_endpoints':endpoints, 'source_capacity_verified':source_ok,
            'beat_correspondence_complete_no_extra_between_endpoints':complete_beats,
            'downbeat_correspondence_complete_no_extra_between_endpoints':complete_down,
            'observed_reference_unit_correspondence':'passed_template_window' if passed else 'not_established',
            'matching_predicted_beat_indices':paired,
            'matching_predicted_downbeat_indices':down_paired,
            'predicted_source_endpoints':([frame(predicted[paired[0]],rate),frame(predicted[paired[-1]],rate)]
                                           if complete_beats else None),
            'phrase_qualification':'unavailable_no_phrase_reference',
            'intro_eligibility':'not_qualified_by_this_development_measurement'})
    alternative = {'half_even':event_scores(beats[::2],predicted,measurement['beat_tolerance_seconds']),
        'half_odd':event_scores(beats[1::2],predicted,measurement['beat_tolerance_seconds']),
        'double_interpolated':event_scores(sorted(beats+[(a+b)/2 for a,b in zip(beats,beats[1:])]),
                                          predicted,measurement['beat_tolerance_seconds'])}
    return {'beat_scores':beat_score, 'downbeat_scores':down_score,
        'metrical_level_diagnostics':alternative, 'windows':windows,
        'reference_coverage_seconds':[beats[0],beats[-1]],
        'unannotated_tail_seconds':max(0.,native['duration_seconds']-beats[-1]),
        'window_denominator':len(windows),
        'template_windows_passing':sum(w['observed_reference_unit_correspondence']=='passed_template_window' for w in windows),
        'confidence':'not_calibrated_same_composition_development_reference',
        'natural_phrase_no_intro_and_voice_absence':'not_measured'}


def run_measurement(*, launch_reference, runtime_admission_reference):
    retained = {}; result_ref = None; result_path = None
    protocol_ref = retain(HERE/'B03-PROTOCOL.json',retained)
    if (protocol_ref['bytes'],protocol_ref['sha256']) != PROTOCOL_PIN:
        raise ValueError('Exact original finite protocol required.')
    protocol = read_json(protocol_ref,retained)
    protocol_bytes = encode(protocol)
    runtime = read_json(runtime_admission_reference,retained)
    runtime_bytes = encode(runtime)
    if runtime.get('schema') != 'intro-rhythm-runtime-admission-v1':
        raise ValueError('Root-reviewed full original runtime inventory required.')
    if (not isinstance(runtime.get('files'),list) or not runtime['files']
            or len({r['path'] for r in runtime['files']}) != len(runtime['files'])):
        raise ValueError('Unique original runtime file rows required.')
    launch = read_json(launch_reference,retained); launch_bytes = encode(launch)
    timing = launch['execution']; deadline = timing['deadline_monotonic']
    started = timing['started_monotonic']
    if (type(started) not in (int,float) or type(deadline) not in (int,float)
            or not math.isfinite(started) or not math.isfinite(deadline)
            or not started < deadline <= started+600 or NATIVE_CLOCK() >= deadline
            or timing['memory_mib'] != 3072 or timing['available_floor_mib'] != 256):
        raise ValueError('Original unchanged allowance expired or invalid before runtime imports.')
    for row in runtime['files']:
        if NATIVE_CLOCK() >= deadline:
            raise ValueError('Original allowance expired during runtime admission.')
        retain(row['path'],retained,row)
    implementation = timing['implementation']
    launch_pairs = [(r['path'],r['sha256']) for r in timing['source_identities']]
    launch_pairs += [(r[key],r['sha256']) for r in implementation['source_inventory']
                     for key in ('path','archive_path')]
    launch_pairs += [(implementation[key],implementation['controller_sha256'])
                     for key in ('controller_path','controller_archive')]
    launch_pairs += [(implementation[role+'_path'],implementation[role+'_sha256'])
                     for role in ('python','supervisor_python','ffmpeg','ffprobe')]
    for path,expected_sha in launch_pairs:
        if NATIVE_CLOCK() >= deadline or retain(path,retained)['sha256'] != expected_sha:
            raise ValueError('Original launch authority changed or allowance expired.')
    admitted = {row['path']:row for row in runtime['files']}
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    if members != runtime['source_members'] or str(Path(__file__).resolve()) not in admitted:
        raise ValueError('Current source membership and actual measurement driver must be admitted.')
    for name in members:
        if str(ROOT/name) not in admitted:
            raise ValueError('Runtime inventory omits original production source.')
    for name in ('djai','psutil','beat_this','torch','torchaudio','soxr'):
        spec = importlib.machinery.PathFinder.find_spec(name)
        if (spec is None or spec.origin is None or str(Path(spec.origin).resolve()) != runtime['import_roots'].get(name)
                or str(Path(spec.origin).resolve()) not in admitted):
            raise ValueError('Original selected runtime import origin differs.')
    manifest = retain(ROOT/protocol['manifest_relative_path'],retained)
    if (manifest['bytes'],manifest['sha256']) != (protocol['manifest_bytes'],protocol['manifest_sha256']):
        raise ValueError('Original acquisition manifest changed.')
    source_refs = []; annotation_refs = []
    for case in protocol['cases']:
        source_refs.append(retain(ROOT/case['audio_relative_path'],retained, {
            'path':str(ROOT/case['audio_relative_path']),'bytes':case['audio_bytes'],'sha256':case['audio_sha256']}))
        # Hash only before predictions: reference body is not parsed here.
        annotation_refs.append(retain(ROOT/case['annotation_relative_path'],retained, {
            'path':str(ROOT/case['annotation_relative_path']),'bytes':case['annotation_bytes'],'sha256':case['annotation_sha256']}))
    if launch['paths'] != [r['path'] for r in source_refs] or len(source_refs) != 2:
        raise ValueError('Only the two original assigned sources may execute.')
    from djai import audio, engine, models
    from djai.contracts import validate_report
    from djai.mix_execution import ExecutionContext
    context, bound_launch = ExecutionContext.from_launch(launch_reference['path'],launch_reference['sha256'])
    if bound_launch != launch:
        raise ValueError('Original typed launch changed.')
    original_context = (context.started,context.deadline,context.clock,context._supervisor_guard,
                        context.memory_mib,context.available_floor_mib)
    original_launch_object = context._launch; original_closures = encode(context._closures)
    for role in ('ffmpeg','ffprobe'):
        if str(Path(audio.executable(role)).resolve()) not in admitted:
            raise ValueError('Actual decoder not admitted.')
    selected = models.installed_model()
    if selected is None or str(selected[0].resolve()) not in admitted:
        raise ValueError('Exact installed BeatThis checkpoint must be admitted.')
    owned = Path(launch['output_root'])/('finite-b03-'+uuid.uuid4().hex); owned.mkdir(exist_ok=False)
    result_path = owned/'results.json'
    record = {'schema':'finite-b03-measurement-result-v1','status':'running',
        'protocol_reference':protocol_ref,'runtime_admission_reference':deepcopy(runtime_admission_reference),
        'launch_reference':deepcopy(launch_reference),'selected_model':deepcopy(selected[1]),
        'original_deadline_monotonic':deadline,'case_count':2,
        'qualification':'development_only_no_provider_promotion','cases':[
            {'id':c['id'],'status':'not_attempted','score_status':'not_scored','source_reference':source_refs[i],
             'annotation_reference':annotation_refs[i]} for i,c in enumerate(protocol['cases'])]}
    publish(owned/'started.json',record,retained)
    predictions = []
    try:
        for index, source in enumerate(source_refs):
            context.guard(); context.verify_dependencies(); proof(retained)
            clock = audio.native_decoded_timeline(Path(source['path']),expected_sha256=source['sha256'])
            context.guard()
            prediction = engine.analyze(Path(source['path']),rhythm_method='beat-this',use_cache=False,
                sound_tags=False,pitch=False,voice_activity=False,cache_root=owned/'unused-cache')
            context.guard(); validate_report(prediction)
            if (prediction['source']['sha256'] != source['sha256']
                    or prediction['source']['duration_seconds'] != clock['source_duration_seconds']
                    or prediction['source']['sample_rate_hz'] != clock['source_timeline']['sample_rate_hz']
                    or prediction['source']['channels'] != clock['source_timeline']['channels']
                    or prediction['analysis']['rhythm'].get('checkpoint_sha256') != selected[1]['sha256']):
                raise ValueError('Original source clock or selected model differs from prediction.')
            prediction_ref = publish(owned/(str(index)+'-prediction.json'),prediction,retained)
            predictions.append(encode(prediction))
            record['cases'][index].update(status='predicted',prediction_reference=prediction_ref,
                prediction_semantic_sha256=digest(prediction),native_source_clock=clock)
        # Both originals freeze before any annotation JSON interpretation.
        context.guard(); context.verify_dependencies(); proof(retained)
        for index,row in enumerate(record['cases']):
            context.guard()
            reference = read_json(annotation_refs[index],retained)
            prediction = json.loads(predictions[index])
            row['scores'] = score_reference(reference,prediction,row['native_source_clock'],protocol['measurement'])
            row.update(status='complete_development_measurement',score_status='scored_template_reference')
        record.update(status='complete_development_measurement',completed_cases=2,
            scored_cases=2,confident_automatic_profiles=0,
            limits=['Same-composition, model-training-overlap development references.',
                    'Template quarter-note correspondence is not independent human beat-feel or phrase truth.',
                    'No natural-song opening, voice-absence or leakage qualification.'])
        context.guard(); context.verify_dependencies()
        proof_started = NATIVE_CLOCK(); observed = context.clock()
        number(observed,'final caller clock',0,float('inf'))
        proof(retained)
        if (encode(protocol) != protocol_bytes or encode(runtime) != runtime_bytes
                or encode(bound_launch) != launch_bytes or context._launch is not original_launch_object
                or encode(context._launch[2]) != launch_bytes or context._fatal is not None
                or encode(context._closures) != original_closures
                or original_context != (context.started,context.deadline,context.clock,context._supervisor_guard,
                                         context.memory_mib,context.available_floor_mib)
                or members != sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))):
            raise ValueError('Original request/runtime/source/allowance changed.')
        elapsed = NATIVE_CLOCK()-proof_started
        if not math.isfinite(elapsed) or elapsed < 0 or observed+elapsed >= deadline:
            raise ValueError('Original whole-job allowance expired during final proof.')
        result_ref = publish(result_path,record,retained)
        proof(retained)
        if observed+NATIVE_CLOCK()-proof_started >= deadline:
            raise ValueError('Original allowance expired during saved measurement proof.')
        return result_ref
    except BaseException as error:
        if result_ref is not None and result_path is not None:
            # Retract only this original exclusive complete receipt, without rebasing it.
            saved, stamp = retained[str(result_path)]
            if physical(result_path) == stamp:
                result_path.unlink()
        record.update(status='failed',error={'type':type(error).__name__,'message':str(error)},
                      completed_cases=sum(r['status']=='complete_development_measurement' for r in record['cases']))
        publish(owned/'failed.json',record,{})
        # Fatal ownership/resource/identity failures never become negative musical scores.
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--launch',type=Path,required=True)
    parser.add_argument('--launch-bytes',type=int,required=True)
    parser.add_argument('--launch-sha256',required=True)
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--runtime-bytes',type=int,required=True)
    parser.add_argument('--runtime-sha256',required=True)
    args = parser.parse_args()
    # Root-reviewed input references; original from_launch checks actual live owner.
    result = run_measurement(launch_reference={'path':str(args.launch),'bytes':args.launch_bytes,
        'sha256':args.launch_sha256},runtime_admission_reference={'path':str(args.runtime),
        'bytes':args.runtime_bytes,'sha256':args.runtime_sha256})
    print(encode(result).decode('utf-8'))


if __name__ == '__main__':
    main()
