"""One fixed uploaded-pair comparison; descriptive evidence, no musical truth gate."""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import stat
import time

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT / 'development/aaliyah-reference-comparison'
RATE = 22050
HOP = 220
VERSIONS = {'numpy': '2.2.6', 'scipy': '1.15.3', 'librosa': '0.11.0'}


def identity(path):
    value = path.lstat()
    if not stat.S_ISREG(value.st_mode) or value.st_nlink != 1 or path.resolve() != path:
        raise ValueError('Expected original direct regular file: ' + str(path))
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def parents(path):
    rows = []
    for parent in path.parents:
        value = parent.lstat()
        if not stat.S_ISDIR(value.st_mode) or parent.resolve() != parent:
            raise ValueError('Indirect parent: ' + str(parent))
        rows.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return rows


def retain(path, held, expected=None):
    path = Path(path)
    original = identity(path)
    ancestry = parents(path)
    if original[4] > 32 * 1024**2:
        raise ValueError('Input exceeds finite source/metadata budget.')
    with path.open('rb') as stream:
        fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                            s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if fields(os.fstat(stream.fileno())) != original:
            raise ValueError('Original descriptor mismatch.')
        raw = stream.read(original[4] + 1)
        if fields(os.fstat(stream.fileno())) != original:
            raise ValueError('Original descriptor changed.')
    row = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if identity(path) != original or parents(path) != ancestry:
        raise ValueError('Original input changed.')
    if expected is not None and row != expected:
        raise ValueError('Pinned input differs: ' + str(path))
    held.append((path, original, ancestry, raw))
    return raw, row


def reprove(held):
    for path, original, ancestry, raw in held:
        if identity(path) != original or parents(path) != ancestry or path.read_bytes() != raw:
            raise ValueError('Original authority changed: ' + str(path))
        if identity(path) != original or parents(path) != ancestry:
            raise ValueError('Original authority changed during final read.')


def retract_original(path, owner, ancestry, primary):
    try:
        current = path.lstat()
        if (stat.S_ISREG(current.st_mode) and (current.st_dev, current.st_ino) == owner
                and parents(path) == ancestry):
            path.unlink()
    except FileNotFoundError:
        pass
    except Exception as secondary:
        primary.add_note('Original-only retraction failed: ' + repr(secondary))


def publish(path, value, held):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False, indent=2) + '\n').encode()
    if len(raw) > 16 * 1024**2:
        raise ValueError('Output exceeds metadata budget.')
    ancestry = parents(path)
    owner = None
    try:
        with path.open('xb') as stream:
            opened = os.fstat(stream.fileno())
            owner = (opened.st_dev, opened.st_ino)
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            written = os.fstat(stream.fileno())
            original = (written.st_dev, written.st_ino, written.st_mode, written.st_nlink,
                        written.st_size, written.st_mtime_ns, written.st_ctime_ns)
        if original[:2] != owner or identity(path) != original or parents(path) != ancestry or path.read_bytes() != raw:
            raise ValueError('Published original metadata changed.')
        if identity(path) != original or parents(path) != ancestry:
            raise ValueError('Metadata changed during readback.')
    except BaseException as primary:
        if owner is not None:
            retract_original(path, owner, ancestry, primary)
        raise
    held.append((path, original, ancestry, raw))
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def feature_array(y, np, librosa):
    power = librosa.feature.melspectrogram(y=y, sr=RATE, n_fft=2048,
        hop_length=HOP, n_mels=48, fmin=40, fmax=10000, power=2.0, center=True)
    logmel = np.log(np.maximum(power, 1e-10)).astype(np.float64)
    median = np.median(logmel, axis=1, keepdims=True)
    scale = np.maximum(np.median(np.abs(logmel-median), axis=1, keepdims=True), .1)
    normalized = np.clip((logmel-median)/scale, -4, 4)
    delta = librosa.feature.delta(normalized, width=9, order=1, axis=-1, mode='nearest')
    features = np.concatenate([normalized, 2*delta], axis=0)
    features /= np.maximum(np.linalg.norm(features, axis=0, keepdims=True), 1e-12)
    if not np.isfinite(features).all():
        raise ValueError('Nonfinite acoustic features.')
    return features


def match_excerpt(reference, search, start_frame, length, np, signal):
    query = reference[:, start_frame:start_frame+length]
    if query.shape[1] != length or search.shape[1] < length:
        raise ValueError('Incomplete matching excerpt.')
    numerator = signal.fftconvolve(search, query[:, ::-1], mode='valid', axes=-1).sum(axis=0)
    sums = np.r_[0., np.cumsum(np.sum(search*search, axis=0))]
    energy = sums[length:] - sums[:-length]
    scores = numerator / np.maximum(np.sqrt(np.sum(query*query)*np.maximum(energy, 0)), 1e-12)
    if not np.isfinite(scores).all():
        raise ValueError('Nonfinite correlation.')
    available = scores.copy()
    alternatives = []
    for _ in range(5):
        index = int(np.argmax(available))
        if not math.isfinite(float(available[index])):
            break
        alternatives.append({'edited_start_seconds': index*HOP/RATE,
            'offset_seconds': (index-start_frame)*HOP/RATE,
            'cosine_similarity': float(np.clip(scores[index], -1, 1))})
        available[max(0, index-length):min(len(available), index+length+1)] = -np.inf
    best = alternatives[0]
    margin = best['cosine_similarity'] - alternatives[1]['cosine_similarity'] if len(alternatives)>1 else None
    return {'original_start_seconds': start_frame*HOP/RATE,
        'excerpt_seconds': length*HOP/RATE, 'alternatives': alternatives,
        'best_minus_next_separated_match': margin,
        'distinctive_match_heuristic': best['cosine_similarity'] >= .65 and margin is not None and margin >= .05}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze-bytes', type=int, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    args = parser.parse_args()
    started = time.monotonic(); deadline = started + 570
    def remaining():
        left = deadline-time.monotonic()
        if left <= 0:
            raise ValueError('Comparison allowance exhausted inside outer600 guard.')
        return left
    if Path.cwd() != ROOT or os.name != 'posix':
        raise ValueError('Use existing Linux workspace under original guard.')
    if not 0 < args.freeze_bytes <= 1024**2:
        raise ValueError('Invalid source-freeze bound.')
    held = []
    freeze_raw, freeze_ref = retain(HERE/'SOURCE-FREEZE.json', held,
        {'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':args.freeze_bytes,'sha256':args.freeze_sha256})
    freeze = json.loads(freeze_raw)
    if freeze['schema'] != 'aaliyah-reference-source-v1':
        raise ValueError('Wrong comparison source freeze.')
    names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    if names != freeze['production_members'] or len(names) != 116:
        raise ValueError('Canonical116 source membership differs.')
    rows = freeze['files']
    required = set(names) | {str((HERE/name).relative_to(ROOT)) for name in
                            ('run_comparison.py', 'INPUTS.json', 'README.md')}
    if len(rows) != 119 or len({r['path'] for r in rows}) != len(rows) or required != {r['path'] for r in rows}:
        raise ValueError('Source admission is incomplete.')
    buffers = {}
    for row in rows:
        relative = Path(row['path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('Unsafe source path.')
        buffers[row['path']], _ = retain(ROOT/relative, held, {**row, 'path':str(ROOT/relative)})
    config = json.loads(buffers[str((HERE/'INPUTS.json').relative_to(ROOT))])
    if config['schema'] != 'aaliyah-reference-inputs-v1' or list(config['sources']) != ['original', 'intro_clean']:
        raise ValueError('Wrong fixed uploaded pair.')
    source_refs = config['sources']
    for row in source_refs.values():
        retain(Path(row['path']), held, row)
    versions = {name:importlib.metadata.version(name) for name in VERSIONS}
    if versions != VERSIONS:
        raise ValueError('Expected existing numerical runtime versions.')
    output = Path(config['output_root'])
    if not output.is_relative_to(ROOT/'.runtime/cloud-reports') or os.path.lexists(output):
        raise ValueError('Output must be the fresh fixed ignored directory.')
    ancestry = parents(output); output.mkdir(mode=0o700)
    owner = output.lstat(); owner = (owner.st_dev, owner.st_ino, owner.st_mode)
    def proof():
        reprove(held)
        value = output.lstat()
        if owner != (value.st_dev, value.st_ino, value.st_mode) or parents(output) != ancestry or output.resolve()!=output:
            raise ValueError('Original output directory changed.')
        if names != sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')):
            raise ValueError('Source membership changed.')
        remaining()
    import numpy as np
    import scipy.signal as signal
    import librosa
    import soundfile as sf
    from djai import audio
    from djai.jobs import run_worker
    from djai.veracity_model import installed_veracity_model, MODEL_ROOT
    from djai.voice_activity_query import query_voice_activity
    executables = {}
    for name in ('ffmpeg', 'ffprobe'):
        path = Path(audio.executable(name))
        if not path.is_absolute() or path.resolve(strict=True) != path:
            raise ValueError('Decoder must be a direct absolute executable.')
        _, executables[name] = retain(path, held)
    observations = {}; features = {}
    for key, source in source_refs.items():
        proof(); native = audio.native_decoded_timeline(Path(source['path']), expected_sha256=source['sha256'])
        canonical = output/(key+'-analysis.wav')
        audio.decode_file(Path(source['path']), canonical, sample_rate=RATE, channels=1)
        y, sample_rate = sf.read(canonical, dtype='float32')
        if sample_rate != RATE or y.ndim != 1 or not np.isfinite(y).all() or not 60 <= len(y)/RATE <= 1200:
            raise ValueError('Expected complete finite60..1200s comparison recording.')
        if abs(len(y)/RATE-native['source_timeline']['duration_seconds']) > .02:
            raise ValueError('Analysis/native duration differs.')
        features[key] = feature_array(y, np, librosa)
        tempo, beats = librosa.beat.beat_track(y=y, sr=RATE, hop_length=512, trim=False)
        observations[key] = {'source_reference':source, 'native':native,
            'analysis_frames':int(len(y)), 'analysis_rate_hz':RATE,
            'estimated_bpm':float(np.asarray(tempo).reshape(-1)[0]),
            'estimated_pulse_count':int(len(beats)),
            'tempo_scope':'Global estimated pulse tempo; octave/meter/phase ambiguous, no beat/downbeat truth.',
            'feature_frames':int(features[key].shape[1])}
        del y
        proof()
    length = round(12*RATE/HOP)
    original = features['original']; edited = features['intro_clean']
    starts = [round(frac*(original.shape[1]-length)) for frac in (.2,.5,.8)]
    if not all(b-a >= length for a,b in zip(starts, starts[1:])):
        raise ValueError('The three fixed12s excerpts are not separated.')
    matches = [match_excerpt(original, edited, s, length, np, signal) for s in starts]
    offsets = [r['alternatives'][0]['offset_seconds'] for r in matches]
    consistent = all(r['distinctive_match_heuristic'] for r in matches) and max(offsets)-min(offsets) <= .35
    offset = float(np.median(offsets)) if consistent else None
    aligned = []
    if offset is not None:
        delta = round(offset*RATE/HOP); width = round(2*RATE/HOP); step = round(RATE/HOP)
        for start in range(0, original.shape[1]-width+1, step):
            other = start+delta
            if other < 0 or other+width > edited.shape[1]:
                continue
            x=original[:,start:start+width];z=edited[:,other:other+width]
            score=float(np.sum(x*z)/max(float(np.linalg.norm(x)*np.linalg.norm(z)),1e-12))
            aligned.append({'original_start_seconds':start*HOP/RATE,'edited_start_seconds':other*HOP/RATE,'cosine_similarity':score})
    matching = {'schema':'aaliyah-reference-acoustic-comparison-v1', 'status':'observed_descriptive_features',
        'sources':observations, 'versions':versions, 'decoder_executables':executables,
        'feature_policy':config['feature_policy'], 'excerpt_matches':matches,
        'offset_consensus':{'status':'three_distinctive_excerpts_agree' if consistent else 'inconclusive',
            'edited_minus_original_seconds':offset,'all_best_offsets_seconds':offsets,
            'span_seconds':max(offsets)-min(offsets),'confidence_kind':'Uncalibrated fixed correlation/uniqueness heuristic, not probability.'},
        'aligned_two_second_similarity':aligned,
        'possible_leading_added_region_seconds':[0,offset] if offset is not None and offset>0 else None,
        'duration_difference_seconds':observations['intro_clean']['native']['source_timeline']['duration_seconds']-observations['original']['native']['source_timeline']['duration_seconds'],
        'limitations':['A shared-content offset is not a proven splice, edit recipe or eight-bar boundary.','Repeated sections, changed speed/key, rearrangement or mastering can make matching ambiguous. No tempo warping or offset tuning is performed.','Feature frames use centered2048 FFT and220-sample hop; correlation grid is not calibrated onset precision.','No instrumental or voice-absence conclusion follows from acoustic features.','Body matches are acoustic similarity, not sample-identical proof or artistic acceptance.']}
    proof(); matching_ref = publish(output/'matching.json', matching, held); proof()
    model = installed_veracity_model(); voices = {}
    if model is not None:
        retain(MODEL_ROOT/'acquisition-manifest.json', held)
        for relative, item in model['assets'].items():
            retain(MODEL_ROOT/relative, held, {'path':str(MODEL_ROOT/relative),**item})
    for key, source in source_refs.items():
        if model is None or remaining()<40:
            voices[key]={'status':'unavailable','reason':'offline_model_absent' if model is None else 'insufficient_remaining_allowance','voice_absence_verified':False}
            continue
        proof()
        result=run_worker(Path(source['path']),output,module='djai.veracity_activity_worker',
            result_name='voice-activity.json',parameters={},timeout_seconds=min(120,remaining()-15),memory_mib=3072)
        raw, result_ref=retain(Path(result['result_path']),held)
        if json.loads(raw)!=result or installed_veracity_model()!=model:
            raise ValueError('Original voice artifact/model association differs.')
        end=min(60.,result['source_duration_seconds'])
        query=query_voice_activity(result,source_sha256=source['sha256'],start_seconds=0.,end_seconds=end)
        voices[key]={'status':'uncalibrated_offline_score_observation','artifact_reference':result_ref,
            'opening_query':query,'voice_absence_verified':False,'simultaneous_vocal_overlap_verified':False}
        proof()
    summary={'schema':'aaliyah-reference-comparison-result-v1','status':'complete_descriptive_comparison',
        'source_freeze_reference':freeze_ref,'matching_reference':matching_ref,'opening_voice_evidence':voices,
        'elapsed_seconds':time.monotonic()-started,'musical_acceptance':False,'voice_absence_verified':False,
        'bar_count_verified':False,'source_pre_post_identity_verified':True}
    proof(); summary_ref=publish(output/'result.json',summary,held)
    summary_owner = held[-1]
    try:
        proof()
        print(json.dumps({'status':'complete_descriptive_comparison','result':summary_ref,'matching':matching_ref}),flush=True)
        proof()
    except BaseException as primary:
        path, original_stamp, original_parents, _ = summary_owner
        retract_original(path, original_stamp[:2], original_parents, primary)
        raise


if __name__ == '__main__':
    main()
