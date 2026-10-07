"""Freeze six source-bound cases, then explicitly run a serial offline CLAP pilot.

--freeze-only prepares metadata and a generated silence control. It never starts
workers. --run requires that unchanged protocol and freezes implementation
identities before the first of six bounded fresh jobs.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import struct
import uuid

from djai.audio import ROOT, executable, probe
from djai.cache import atomic_json, file_hash
from djai.jobs import run_worker


BASE = ROOT / 'benchmarks/world-instrument-pilot'
PROTOCOL_PATH = BASE / 'similarity-protocol.json'
MODEL_PATH = ROOT / 'models/clap-htsat-unfused/manifest.json'
MODEL_MANIFEST_SHA256 = '47db0f2ad375feffb053063ed97494e2e36edb58db8d14e2b9dad34217e41100'
COMMONS_SELECTION_SHA256 = 'b1ee91a5af7ec4694f53edf9ecafe0422d34e15c19b1bb29b6dbeeddcd90d010'
NAMES = ['oud', 'qanun', 'kanun', 'ney', 'darbuka', 'doumbek', 'riq', 'riqq',
         'guitar', 'harp', 'flute', 'tambourine', 'drums']
PROMPTS = [f'The sound of a {name} being played.' for name in NAMES] + [
    'The sound of singing.', 'The sound of speech.', 'Silence.']
COMMONS_IDS = ['arabic-qanun', 'darbuka', 'riq']
GUITAR_IDS = ['00_BN1-129-Eb_solo', '01_BN1-129-Eb_solo']


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def write_exclusive(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


def silence_control():
    """Deterministic RIFF WAVE, IEEE float32, mono, exactly 480,000 zero frames."""
    count, rate = 480000, 48000
    fmt = struct.pack('<HHIIHHH', 3, 1, rate, rate * 4, 4, 32, 0)
    data = b'\0' * (count * 4)
    body = (b'WAVEfmt ' + struct.pack('<I', len(fmt)) + fmt
            + b'fact' + struct.pack('<II', 4, count)
            + b'data' + struct.pack('<I', len(data)) + data)
    payload = b'RIFF' + struct.pack('<I', len(body)) + body
    path = BASE / 'controls/silence-10s-48000-float.wav'
    identity = hashlib.sha256(payload).hexdigest()
    if path.exists():
        if file_hash(path) != identity:
            raise ValueError('Existing silence control differs; refusing replacement')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(payload)
    return path, identity


def model_manifest():
    if file_hash(MODEL_PATH) != MODEL_MANIFEST_SHA256:
        raise ValueError('Pinned CLAP model manifest changed')
    return json.loads(MODEL_PATH.read_text(encoding='utf-8'))


def case_source(case_id, path, identity, reference):
    if file_hash(path) != identity:
        raise ValueError('Selected source identity changed: ' + case_id)
    header = probe(path)  # Container metadata only; no PCM decoded.
    if not 10 <= header['duration_seconds'] <= 1200:
        raise ValueError('Source cannot provide the fixed first ten seconds')
    return {'id': case_id, 'source_path': str(path.resolve()), 'source_sha256': identity,
            'source_bytes': path.stat().st_size, 'source_header': header,
            'excerpt': {'start_seconds': 0.0, 'end_seconds': 10.0,
                        'canonical_sample_rate_hz': 48000, 'canonical_channels': 1,
                        'canonical_frame_count': 480000},
            'reference': reference}


def prepare_protocol():
    selection_path = BASE / 'frozen-selection.json'
    if file_hash(selection_path) != COMMONS_SELECTION_SHA256:
        raise ValueError('Commons selection changed')
    selection = json.loads(selection_path.read_text(encoding='utf-8'))
    selected = {row['id']: row for row in selection['assets']}
    acquisition_path = BASE / 'acquisition-20260915T233208402189Z/results.json'
    acquisition = json.loads(acquisition_path.read_text(encoding='utf-8'))
    acquired = {row['id']: row for row in acquisition['results']}
    cases = []
    for case_id in COMMONS_IDS:
        reference, original = selected[case_id], acquired[case_id]
        if original['status'] != 'verified' or original['verification']['sha1'] != reference['sha1']:
            raise ValueError('Commons original is not verified against frozen publisher edition')
        cases.append(case_source(case_id, Path(original['path']), original['verification']['sha256'], {
            'positive_label': reference['label'], 'basis': 'publisher_assertion',
            'primary_prompt_index': NAMES.index(reference['label']),
            'alias_prompt_indices': [NAMES.index(alias) for alias in reference['aliases'] if alias in NAMES],
            'expert_validated': False, 'negative_labels': 'unknown', 'activity_intervals': 'unknown',
            'single_instrument_verified': False, 'author': reference['author'],
            'source_page': reference['source_page'], 'source_page_permanent': reference['source_page_permanent'],
            'publisher_upload_timestamp': reference['publisher_upload_timestamp'],
            'license': reference['license'], 'license_url': reference['license_url'],
            'provenance_note': reference['provenance_note']}))
    guitar_path = ROOT / 'benchmarks/guitarset-pilot/manifest.json'
    guitar = json.loads(guitar_path.read_text(encoding='utf-8'))
    eligible = sorted((row for row in guitar['items'] if row['id'].endswith('_solo')), key=lambda row: row['id'])
    if guitar['status'] != 'complete' or [row['id'] for row in eligible[:2]] != GUITAR_IDS:
        raise ValueError('Expected the first two sorted IDs in the existing GuitarSet solo pilot')
    for item in eligible[:2]:
        cases.append(case_source(item['id'], Path(item['audio_path']), item['audio_sha256'], {
            'positive_label': 'guitar', 'basis': 'dataset_recording_identity',
            'primary_prompt_index': 8, 'alias_prompt_indices': [], 'negative_labels': 'unknown',
            'activity_intervals': 'not_used', 'source_dataset': guitar['dataset'],
            'performer': item['performer'], 'lead_sheet_group': item['lead_sheet_group'],
            'source_url': guitar['license_source'], 'license': guitar['license'],
            'attribution': guitar['attribution'], 'selection_role': 'contrast_reference_not_negative_annotation',
            'training_overlap': 'unknown_for_CLAP; previously_inspected_development_recordings'}))
    silence_path, silence_hash = silence_control()
    cases.append(case_source('generated-silence', silence_path, silence_hash, {
        'positive_label': 'silence', 'basis': 'deterministic_zero_sample_generation',
        'primary_prompt_index': 15, 'alias_prompt_indices': [],
        'generation': 'RIFF WAVE format tag 3; fact=480000; 480000 little-endian float32 zeros; mono 48000 Hz',
        'all_source_samples_known_zero': True, 'external_audio_source': None,
        'selection_role': 'signal_control_not_natural_recording'}))
    manifest = model_manifest()
    protocol = {'protocol': 'world-instrument-clap-six-case-v1',
        'selection_method': 'three frozen Commons originals; first two existing GuitarSet solo IDs sorted lexically; generated silence',
        'case_order': [row['id'] for row in cases], 'cases': cases, 'prompts': PROMPTS,
        'prompt_policy': 'all sixteen prompts preserved in original order; no best-alias pooling or post-result substitutions',
        'score_kind': 'raw_cosine_of_unit_embeddings_not_probability',
        'rank_policy': 'competition rank 1 + number of strictly greater raw cosines; exact ties share rank',
        'primary_reference_prompt_policy': 'fixed literal label spelling; retain every alias separately; no aggregate accuracy claim',
        'model_manifest_path': str(MODEL_PATH), 'model_manifest_sha256': MODEL_MANIFEST_SHA256,
        'model': manifest, 'provenance_files': [
            {'path': str(selection_path), 'sha256': COMMONS_SELECTION_SHA256},
            {'path': str(acquisition_path), 'sha256': file_hash(acquisition_path)},
            {'path': str(guitar_path), 'sha256': file_hash(guitar_path)}],
        'worker': {'module': 'djai.clap_worker', 'result_name': 'similarity.json',
            'parameters': {'prompts': PROMPTS, 'start_seconds': 0.0},
            'fresh_workers': True, 'serial_jobs': 6, 'timeout_seconds': 600, 'memory_mib': 3072,
            'available_memory_floor_mib': 256, 'cache': False},
        'limits': ['Six exploratory cases; no held-out or population accuracy claim.',
            'Commons positives are publisher assertions, not expert labels or other-instrument absence annotations.',
            'Two guitar cases share a lead sheet; their timing predictions were previously inspected.',
            'CLAP training overlap with these recordings is unknown.',
            'Oud and ney have no positive source here; text prompts do not establish supported recognition.',
            'First ten seconds stay fixed if silent or ambiguous; no favorable-passage replacement.',
            'Retain all scores and ranks; no softmax probabilities, calibrated thresholds, alias pooling or default promotion.',
            'Stop after the first execution/contract failure and retain remaining cases as not attempted; resource limits are not relaxed.']}
    if PROTOCOL_PATH.exists():
        existing = json.loads(PROTOCOL_PATH.read_text(encoding='utf-8'))
        if {k: v for k, v in existing.items() if k != 'frozen_utc'} != protocol:
            raise ValueError('Existing similarity protocol differs; refusing overwrite')
        return existing
    protocol['frozen_utc'] = utc_now()
    write_exclusive(PROTOCOL_PATH, protocol)
    return protocol


def validate_frozen(protocol):
    if protocol.get('prompts') != PROMPTS or protocol.get('case_order') != COMMONS_IDS + GUITAR_IDS + ['generated-silence']:
        raise ValueError('Unexpected prompt or case order')
    if protocol['model'] != model_manifest():
        raise ValueError('Frozen model manifest differs')
    for record in protocol['provenance_files']:
        if file_hash(Path(record['path'])) != record['sha256']:
            raise ValueError('Frozen reference provenance changed')
    if [case['id'] for case in protocol['cases']] != protocol['case_order']:
        raise ValueError('Frozen case records differ from order')
    for case in protocol['cases']:
        path = Path(case['source_path'])
        if path.stat().st_size != case['source_bytes'] or file_hash(path) != case['source_sha256']:
            raise ValueError('Frozen original changed: ' + case['id'])


def runtime_snapshot():
    local = ['src/djai/clap_worker.py', 'src/djai/clap_model.py', 'src/djai/audio_text_similarity.py', 'src/djai/audio.py',
             'src/djai/jobs.py', 'src/djai/cache.py', 'scripts/evaluate_world_instrument_similarity.py']
    files = {name: file_hash(ROOT / name) for name in local}
    decoders = {name: {'path': executable(name), 'sha256': file_hash(Path(executable(name)))}
                for name in ('ffmpeg', 'ffprobe')}
    packages = {}
    for name in ('torch', 'transformers', 'numpy', 'scipy', 'soundfile', 'soxr', 'tokenizers', 'safetensors', 'huggingface-hub'):
        distribution = importlib.metadata.distribution(name)
        # RECORD is a distribution inventory, not a claim to rehash every library binary.
        record = distribution.read_text('RECORD')
        packages[name] = {'version': distribution.version,
            'distribution_record_sha256': hashlib.sha256(record.encode()).hexdigest() if record is not None else None}
    if packages['transformers']['version'] != '5.17.0' or not packages['torch']['version'].startswith('2.8.0'):
        raise ValueError('Frozen Transformers 5.17.0 / Torch 2.8.0 runtime required')
    clap_distribution = importlib.metadata.distribution('transformers')
    clap_code = {}
    for relative in ('transformers/models/clap/modeling_clap.py',
                     'transformers/models/clap/feature_extraction_clap.py',
                     'transformers/models/clap/processing_clap.py',
                     'transformers/models/clap/configuration_clap.py'):
        clap_code[relative] = file_hash(Path(clap_distribution.locate_file(relative)))
    return {'project_files': files, 'decoders': decoders, 'packages': packages,
            'transformers_clap_files': clap_code}


def finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_similarities(result):
    audio, texts, similarities = result['audio_embedding'], result['text_embeddings'], result['similarities']
    if not isinstance(audio, list) or len(audio) != 512 or not isinstance(texts, list) or len(texts) != 16:
        raise ValueError('Expected one audio and sixteen text embeddings, each dimension 512')
    for embedding in [audio] + texts:
        if not isinstance(embedding, list) or len(embedding) != 512 or not all(map(finite_number, embedding)):
            raise ValueError('Malformed or nonfinite embedding')
        if abs(math.fsum(value * value for value in embedding) - 1.0) > .0002:
            raise ValueError('Embedding is not normalized to unit length')
    if not isinstance(similarities, list) or len(similarities) != 16:
        raise ValueError('Expected sixteen original-order prompt scores')
    scores = []
    for prompt, embedding, row in zip(PROMPTS, texts, similarities):
        score = row['cosine']
        if row['prompt'] != prompt or not finite_number(score) or not -1 <= score <= 1:
            raise ValueError('Malformed, reordered or out-of-range raw cosine')
        if abs(math.fsum(a * b for a, b in zip(audio, embedding)) - score) > .00002:
            raise ValueError('Raw cosine differs from retained normalized embeddings')
        scores.append(score)
    for score, row in zip(scores, similarities):
        if isinstance(row['rank'], bool) or not isinstance(row['rank'], int) or row['rank'] != 1 + sum(value > score for value in scores):
            raise ValueError('Rank does not follow frozen competition-rank policy')
    return similarities


def validate_result(result, case, protocol):
    if result['status'] != 'complete' or result['source_sha256'] != case['source_sha256']:
        raise ValueError('Worker result is incomplete or source-mismatched')
    if result['model'] != protocol['model'] or result['configuration']['prompts'] != PROMPTS:
        raise ValueError('Worker model/prompts differ from frozen protocol')
    duration = result['duration_seconds']
    if not finite_number(duration) or abs(duration - case['source_header']['duration_seconds']) > .001:
        raise ValueError('Worker source duration differs')
    excerpt = result['excerpt']
    expected = {'start_seconds': 0, 'end_seconds': 10, 'sample_rate_hz': 48000, 'start_frame': 0, 'frame_count': 480000}
    if any(excerpt.get(key) != value for key, value in expected.items()):
        raise ValueError('Worker did not analyze the frozen exact excerpt')
    canonical_hash = excerpt.get('canonical_sha256')
    if not isinstance(canonical_hash, str) or len(canonical_hash) != 64 or any(c not in '0123456789abcdef' for c in canonical_hash):
        raise ValueError('Missing canonical excerpt SHA256')
    if not result.get('implementation_fingerprint'):
        raise ValueError('Worker implementation fingerprint missing')
    if result['configuration']['transformers_version'] != '5.17.0':
        raise ValueError('Worker Transformers version differs')
    return validate_similarities(result)


def run_protocol(protocol):
    validate_frozen(protocol)
    protocol_hash = file_hash(PROTOCOL_PATH)
    runtime = runtime_snapshot()  # Frozen before first worker launch.
    folder = BASE / ('similarity-evaluation-' + uuid.uuid4().hex)
    folder.mkdir()
    record = {'status': 'running', 'started_utc': utc_now(), 'protocol_path': str(PROTOCOL_PATH),
        'protocol_sha256': protocol_hash, 'runtime': runtime, 'protocol': protocol, 'results': []}
    write_exclusive(folder / 'frozen-run.json', record)
    atomic_json(folder / 'results.json', record)
    print(str(folder / 'results.json'), flush=True)
    for index, case in enumerate(protocol['cases']):
        row = {'id': case['id'], 'status': 'failed', 'reference': case['reference'],
               'source_sha256': case['source_sha256']}
        jobs = folder / case['id']
        try:
            if file_hash(PROTOCOL_PATH) != protocol_hash or runtime_snapshot() != runtime:
                raise ValueError('Protocol or runtime changed after the run freeze')
            validate_frozen(protocol)
            prediction = run_worker(Path(case['source_path']), jobs, module='djai.clap_worker',
                result_name='similarity.json', parameters={'prompts': PROMPTS, 'start_seconds': 0.0},
                timeout_seconds=600, memory_mib=3072)
            if file_hash(PROTOCOL_PATH) != protocol_hash or runtime_snapshot() != runtime:
                raise ValueError('Protocol or runtime changed during worker execution')
            validate_frozen(protocol)
            scores = validate_result(prediction, case, protocol)
            primary = scores[case['reference']['primary_prompt_index']]
            row.update(status='complete', result_path=prediction['result_path'],
                result_sha256=file_hash(Path(prediction['result_path'])), resources=prediction['resources'],
                excerpt=prediction['excerpt'], similarities=scores,
                primary_reference_prompt_observation=primary,
                implementation_fingerprint=prediction['implementation_fingerprint'])
        except (ValueError, RuntimeError, OSError, KeyError, TypeError, ImportError) as error:
            row['error'] = f'{type(error).__name__}: {error}'
            row['job_artifacts'] = [str(path) for path in jobs.glob('job-*')] if jobs.exists() else []
        record['results'].append(row)
        atomic_json(folder / 'results.json', record)
        print(case['id'], row['status'], row.get('error', ''), flush=True)
        if row['status'] == 'failed':
            for remaining in protocol['cases'][index + 1:]:
                record['results'].append({'id': remaining['id'], 'status': 'not_attempted',
                    'reference': remaining['reference'], 'source_sha256': remaining['source_sha256'],
                    'reason': 'Stopped after first execution/contract failure; investigate before a separately recorded rerun.'})
            break
    completed = [row for row in record['results'] if row['status'] == 'complete']
    record['status'] = 'complete' if len(completed) == 6 else 'partial'
    record['finished_utc'] = utc_now()
    record['summary'] = {'planned_cases': 6, 'completed_cases': len(completed),
        'failed_cases': sum(row['status'] == 'failed' for row in record['results']),
        'not_attempted_cases': sum(row['status'] == 'not_attempted' for row in record['results']),
        'score_kind': protocol['score_kind'], 'aggregate_accuracy': None,
        'worker_seconds': sum(row['resources']['elapsed_seconds'] for row in completed),
        'max_worker_rss_mib': max((row['resources']['peak_process_tree_rss_mib'] for row in completed), default=None),
        'limitations': protocol['limits']}
    atomic_json(folder / 'results.json', record)
    print(json.dumps({'status': record['status'], 'summary': record['summary'], 'path': str(folder / 'results.json')}, indent=2), flush=True)
    return 0 if len(completed) == 6 else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--freeze-only', action='store_true', help='Create and verify the static protocol; no workers')
    mode.add_argument('--run', action='store_true', help='Run exactly six bounded serial workers against the existing frozen protocol')
    args = parser.parse_args()
    if args.freeze_only:
        protocol = prepare_protocol()
        validate_frozen(protocol)
        print(json.dumps({'status': 'frozen_no_inference', 'path': str(PROTOCOL_PATH),
            'sha256': file_hash(PROTOCOL_PATH), 'cases': protocol['case_order'], 'prompts': protocol['prompts']}, indent=2))
        return 0
    if not PROTOCOL_PATH.exists():
        raise ValueError('Run --freeze-only before --run')
    return run_protocol(json.loads(PROTOCOL_PATH.read_text(encoding='utf-8')))


if __name__ == '__main__':
    raise SystemExit(main())
