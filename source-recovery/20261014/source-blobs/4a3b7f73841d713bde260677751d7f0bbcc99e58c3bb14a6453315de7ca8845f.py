"""Private source-bound owned-composition admission; no learned qualification."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import stat

POLICY_SHA256 = '1eeaa5c6c9db63fd2715ecd6984abbe5a34aac10dd302ccd991e8e6a1f96c9b3'
POLICY_ID = 'owned-generated-intro-control-v1'
MAX_JSON = 16*1024**2


def _buffer(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'),
                          ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, OverflowError, RecursionError) as error:
        raise ValueError('Intro authority must contain finite JSON.') from error


def _digest(value):
    return hashlib.sha256(_buffer(value)).hexdigest()


def _integer(value, label, minimum=0, maximum=1200*192000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('Invalid '+label+'.')
    return value


def _number(value, label, minimum=0., maximum=1e6):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError('Invalid '+label+'.')
    return value


def _sha(value):
    if not isinstance(value, str) or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
        raise ValueError('Invalid SHA256 authority.')
    return value


def _stamp(path):
    details = path.lstat()
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1 or path.is_symlink() or path.resolve() != path:
        raise ValueError('Intro dependency must be an original regular single-link file.')
    ancestors = []
    for parent in path.parents:
        item = parent.lstat()
        if not stat.S_ISDIR(item.st_mode) or parent.is_symlink() or parent.resolve() != parent:
            raise ValueError('Intro dependency ancestor changed or is indirect.')
        ancestors.append((str(parent), item.st_dev, item.st_ino))
    return (details.st_dev, details.st_ino, details.st_size, details.st_mtime_ns,
            details.st_ctime_ns, details.st_nlink, tuple(ancestors))


def _file_hash(path):
    value = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            value.update(block)
    return value.hexdigest()


def _proof(reference):
    if not isinstance(reference, dict):
        raise ValueError('Missing file reference.')
    spelling = reference.get('path')
    if not isinstance(spelling, str) or not Path(spelling).is_absolute():
        raise ValueError('File authority requires an absolute original path.')
    path = Path(spelling)
    size = _integer(reference.get('bytes'), 'file bytes', 1, 2*1024**3)
    sha = _sha(reference.get('sha256'))
    original = _stamp(path)
    if original[2] != size or _file_hash(path) != sha or _stamp(path) != original:
        raise ValueError('Original file bytes or physical authority differ.')
    return {'path': str(path), 'bytes': size, 'sha256': sha, 'physical': original}


def _verify(proofs):
    for row in proofs:
        path = Path(row['path'])
        if (_stamp(path) != row['physical'] or _file_hash(path) != row['sha256']
                or _stamp(path) != row['physical']):
            raise ValueError('Original intro dependency changed.')


def _read(reference):
    proof = _proof(reference)
    if proof['bytes'] > MAX_JSON:
        raise ValueError('Intro JSON exceeds the existing 16 MiB budget.')
    try:
        with Path(proof['path']).open('rb') as handle:
            payload = handle.read(min(proof['bytes']+1, MAX_JSON+1))
        if len(payload) != proof['bytes'] or hashlib.sha256(payload).hexdigest() != proof['sha256']:
            raise ValueError('Original JSON changed during reading.')
        value = json.loads(payload.decode('utf-8'), parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('Original intro JSON cannot be read.') from error
    _buffer(value)
    _verify([proof])
    return value, proof


def _code_proof():
    path = Path(__file__).resolve()
    return _proof({'path': str(path), 'bytes': path.stat().st_size, 'sha256': _file_hash(path)})


def _source(reference):
    import soundfile as sf
    proof = _proof(reference)
    frames = _integer(reference.get('frames'), 'native source frames', 1)
    rate = _integer(reference.get('sample_rate_hz'), 'native sample rate', 1, 192000)
    channels = _integer(reference.get('channels'), 'native channels', 1, 64)
    header = sf.info(proof['path'])
    # This first private slice has actual native PCM clocks. Compressed sources
    # need the genuine native decode relation, not a container duration guess.
    if header.format not in ('WAV', 'WAVEX') or header.subtype not in ('PCM_U8','PCM_16','PCM_24','PCM_32','FLOAT','DOUBLE') or (header.frames, header.samplerate, header.channels) != (frames, rate, channels):
        raise ValueError('Original native PCM source clock differs from reference.')
    if frames/rate > 1200:
        raise ValueError('Native source exceeds the existing duration limit.')
    _verify([proof])
    return proof


def _policy(reference):
    value, proof = _read(reference)
    if (proof['sha256'] != POLICY_SHA256 or value.get('schema') != 'owned-generated-intro-policy-v1'
            or value.get('purpose') != 'control_fixture_only' or value.get('policy_id') != POLICY_ID):
        raise ValueError('Unqualified policy cannot mint an instrumental intro.')
    return value, proof


def _profile(value, source, report_sha):
    if (not isinstance(value, dict) or value.get('schema') != 'owned-bar-phrase-control-v1'
            or value.get('purpose') != 'control_fixture_only' or value.get('policy_id') != POLICY_ID
            or value.get('source_sha256') != source['sha256']
            or value.get('report_semantic_sha256') != report_sha
            or value.get('sample_rate_hz') != source['sample_rate_hz']
            or value.get('source_frames') != source['frames']):
        raise ValueError('Bar profile is not bound to the original source/report.')
    bpm = _number(value.get('native_bpm'), 'qualified native BPM', 30, 400)
    beats = value.get('source_beat_frames')
    if not isinstance(beats, list) or not 2 <= len(beats) <= 16000:
        raise ValueError('Invalid original beat frame list.')
    for frame in beats:
        _integer(frame, 'original beat frame', 0, source['frames'])
    if any(a >= b for a, b in zip(beats, beats[1:])):
        raise ValueError('Original beat frames must strictly advance.')
    return bpm, beats


def _selection(value, policy, source):
    meter = value.get('meter')
    if (meter not in policy['allowed_meters'] or value.get('beat_unit') != 'quarter_note'
            or value.get('intro_status') not in ('starts_with_known_vocal','qualified_existing_clean_TEST')):
        return None, 'Meter, physical unit or no-intro evidence is unknown.'
    if type(meter['numerator']) is not int or type(meter['denominator']) is not int:
        return None, 'Meter is not independently composed.'
    bars = value.get('bar_beat_indices')
    beats = value['source_beat_frames']
    if not isinstance(bars, list) or len(bars) < 9:
        return None, 'Eight complete observed bars are unavailable.'
    for index in bars:
        _integer(index, 'bar boundary index', 0, len(beats)-1)
    if any(b-a != meter['numerator'] for a, b in zip(bars, bars[1:])):
        return None, 'Observed bar boundaries contradict their physical meter.'
    if value.get('intro_status')=='qualified_existing_clean_TEST':
        evidence=value.get('clean_intro_evidence')
        expected={'schema':'owned-clean-intro-evidence-v1','purpose':'independently_composed_TEST_only',
            'source_sha256':source['sha256'],'source_frames':source['frames'],
            'source_start_frame':beats[bars[0]],'source_end_frame':beats[bars[8]],
            'vocal_component_absent_by_construction':True,'coverage':'complete_owned_TEST_eight_bar_entry'}
        if evidence!=expected:return None,'Existing clean entry evidence is unqualified.'
    spans = value.get('phrase_bar_spans')
    if not isinstance(spans, list):
        return None, 'Complete phrase evidence is unavailable.'
    coverage = value.get('coverage')
    if not isinstance(coverage, list):
        return None, 'Original labelled coverage is unknown.'
    known = []
    for row in coverage:
        if not isinstance(row, dict):
            raise ValueError('Invalid original coverage row.')
        a = _integer(row.get('start_frame'), 'coverage start', 0, source['frames'])
        b = _integer(row.get('end_frame'), 'coverage end', 0, source['frames'])
        if a >= b:
            raise ValueError('Coverage must have positive duration.')
        if row.get('status') == 'independently_composed':
            known.append((a, b))
    for span in spans:
        if not isinstance(span, dict) or span.get('bar_count') != 8:
            continue
        first = _integer(span.get('start_bar_index'), 'phrase bar start', 0, len(bars)-1)
        if first+8 >= len(bars):
            continue
        begin, end = bars[first], bars[first+8]
        a, b = beats[begin], beats[end]
        covered = a
        for lo, hi in sorted(known):
            if lo <= covered < hi:
                covered = max(covered, hi)
        if covered < b:
            continue
        return {'source_start_frame': a, 'source_end_frame': b, 'bar_count': 8,
                'beat_count': end-begin, 'meter': deepcopy(meter), 'beat_unit': 'quarter_note',
                'native_bpm': value['native_bpm'], 'source_beat_frames': beats[begin:end+1],
                'bar_beat_indices': [x-begin for x in bars[first:first+9]],
                'phrase_bar_span': deepcopy(span)}, None
    return None, 'Complete eight-bar phrase coverage is unavailable.'


def resolve_intro_window(request, report, *, source_reference,
                         bar_profile_reference, qualification_policy_reference):
    original = _buffer([request, report, source_reference, bar_profile_reference, qualification_policy_reference])
    proofs = [_code_proof(), _source(source_reference)]
    policy, proof = _policy(qualification_policy_reference); proofs.append(proof)
    profile, proof = _read(bar_profile_reference); proofs.append(proof)
    request_sha = request.get('request_sha256')
    if _digest({k:v for k,v in request.items() if k != 'request_sha256'}) != request_sha:
        raise ValueError('Original customer request digest differs.')
    matches = [t for t in request.get('tracks', []) if t.get('source_path') == source_reference['path']
               and t.get('source_sha256') == source_reference['sha256']]
    source = report.get('source', {})
    duration = _number(source.get('duration_seconds'), 'original report duration', 1e-12, 1200)
    if (len(matches) != 1 or source.get('sha256') != source_reference['sha256']
            or source.get('path') != source_reference['path']
            or abs(duration-source_reference['frames']/source_reference['sample_rate_hz']) > 1e-6):
        raise ValueError('Request, full report and original native clock disagree.')
    report_sha = _digest(report)
    _profile(profile, source_reference, report_sha)
    selection, reason = _selection(profile, policy, source_reference)
    result = {'status': 'unsupported', 'reason': reason} if selection is None else {
        'schema': 'generated-intro-window-v1', 'status': 'test_only_eligible',
        'source_reference': deepcopy(source_reference), 'request_sha256': request_sha,
        'report_semantic_sha256': report_sha, 'bar_profile_reference': deepcopy(bar_profile_reference),
        'qualification_policy_reference': deepcopy(qualification_policy_reference),
        'qualification': 'control_fixture_only', **selection}
    if selection is not None:
        result['window_sha256'] = _digest(result)
    if _buffer([request, report, source_reference, bar_profile_reference, qualification_policy_reference]) != original:
        raise ValueError('Original admission inputs changed during observation.')
    _verify(proofs)
    return result


def _window(window):
    original = _buffer(window)
    if (not isinstance(window, dict) or window.get('schema') != 'generated-intro-window-v1'
            or window.get('status') != 'test_only_eligible' or window.get('qualification') != 'control_fixture_only'
            or _digest({k:v for k,v in window.items() if k != 'window_sha256'}) != window.get('window_sha256')):
        raise ValueError('Original admitted window seal differs.')
    source = window['source_reference']
    proofs = [_code_proof(), _source(source)]
    policy, proof = _policy(window['qualification_policy_reference']); proofs.append(proof)
    profile, proof = _read(window['bar_profile_reference']); proofs.append(proof)
    _profile(profile, source, window['report_semantic_sha256'])
    selection, reason = _selection(profile, policy, source)
    if selection is None or any(window.get(k) != v for k, v in selection.items()):
        raise ValueError('Window differs from its original qualified profile: '+str(reason))
    if _buffer(window) != original:
        raise ValueError('Admitted window changed during observation.')
    _verify(proofs)
    return proofs
