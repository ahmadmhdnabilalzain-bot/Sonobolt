"""Reference-backed event evaluation with explicit missing/failed coverage."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from mir_eval.util import match_events

from .cache import atomic_json, file_hash
from .contracts import timestamps

TASKS = {'beats', 'downbeats', 'boundaries'}


def score_events(reference: list[float], estimate: list[float], tolerance: float) -> dict:
    if not math.isfinite(tolerance) or tolerance <= 0 or tolerance > 1:
        raise ValueError('Event tolerance must be >0 and <=1 second.')
    # Matching permits each prediction and each reference event at most once.
    matching = match_events(np.asarray(reference), np.asarray(estimate), tolerance)
    tp, fp, fn = len(matching), len(estimate)-len(matching), len(reference)-len(matching)
    if not reference:
        return {'tp': tp, 'fp': fp, 'fn': fn, 'precision': None, 'recall': None, 'f1': None,
                'negative_case_pass': not estimate, 'matched_mae_seconds': None}
    precision = tp / len(estimate) if estimate else 0.0
    recall = tp / len(reference)
    return {'tp': tp, 'fp': fp, 'fn': fn, 'precision': precision, 'recall': recall,
            'f1': 2*precision*recall/(precision+recall) if precision+recall else 0.0,
            'negative_case_pass': None,
            'matched_mae_seconds': float(np.mean([abs(reference[a]-estimate[b]) for a, b in matching])) if matching else None}


def load_manifest(path: Path) -> dict:
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or data.get('manifest_version') != '1.0.0' or not isinstance(data.get('items'), list) or not data['items']:
        raise ValueError('Expected manifest_version 1.0.0 and nonempty items.')
    ids, families, hashes = set(), {}, {}
    for item in data['items']:
        required = {'id', 'audio', 'sha256', 'recording_family', 'split', 'duration_seconds', 'reference', 'provenance', 'tags'}
        if not isinstance(item, dict) or not required <= item.keys():
            raise ValueError('Manifest item is missing required identity/reference fields.')
        if not isinstance(item['id'], str) or not item['id'] or item['id'] in ids:
            raise ValueError('Manifest ids must be unique nonempty strings.')
        ids.add(item['id'])
        if item['split'] not in {'development', 'calibration', 'test'}:
            raise ValueError('Invalid evaluation split.')
        if not isinstance(item['recording_family'], str) or not item['recording_family']:
            raise ValueError('A recording family is required.')
        if not isinstance(item['tags'], list) or not all(isinstance(t, str) for t in item['tags']):
            raise ValueError('Tags must be strings.')
        if not isinstance(item['sha256'], str) or len(item['sha256']) != 64 or any(c not in '0123456789abcdef' for c in item['sha256']):
            raise ValueError('A SHA-256 recording hash is required.')
        for key, groups in ((item['recording_family'], families), (item['sha256'], hashes)):
            if key in groups and groups[key] != item['split']:
                raise ValueError('Recording family/content crosses evaluation splits.')
            groups[key] = item['split']
        duration = item['duration_seconds']
        if not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            raise ValueError('Reference duration must be positive.')
        if not isinstance(item['reference'], dict) or not item['reference'] or not set(item['reference']) <= TASKS:
            raise ValueError('References must name supported event tasks.')
        for name, points in item['reference'].items():
            timestamps(points, duration, name)
        provenance = item['provenance']
        if not isinstance(provenance, dict) or provenance.get('label_origin') not in {'synthetic', 'human_reference', 'independent_reference'}:
            raise ValueError('Predictions cannot be used as reference labels.')
        if not provenance.get('annotation_source') or not provenance.get('access_terms'):
            raise ValueError('Annotation source and access terms are required.')
    return data


def evaluate(manifest_path: Path, *, split: str = 'development', rhythm_method: str = 'baseline') -> dict:
    from .engine import analyze
    manifest = load_manifest(manifest_path)
    if split not in {'development', 'calibration', 'test'}:
        raise ValueError('Invalid evaluation split.')
    items = [item for item in manifest['items'] if item['split'] == split]
    if not items:
        raise ValueError('Selected split contains no items.')
    policy = manifest.get('policy', {})
    tolerances = policy.get('tolerance_seconds', {'beats': .07, 'downbeats': .07, 'boundaries': .5})
    for task in TASKS:
        tolerance = tolerances.get(task, .5 if task == 'boundaries' else .07)
        if not isinstance(tolerance, (int, float)) or not math.isfinite(tolerance) or not 0 < tolerance <= 1:
            raise ValueError('Invalid scoring tolerance.')
    rows = []
    for item in items:
        row = {'id': item['id'], 'recording_family': item['recording_family'], 'tags': item['tags'],
               'reference_provenance': item['provenance'], 'status': 'failed', 'tasks': {}}
        try:
            audio = (manifest_path.parent / item['audio']).resolve()
            if file_hash(audio) != item['sha256']:
                raise ValueError('Audio hash does not match reference recording.')
            report = analyze(audio, rhythm_method=rhythm_method)
            if abs(report['source']['duration_seconds'] - item['duration_seconds']) > .05:
                raise ValueError('Decoded duration differs from the reference timeline.')
            rhythm = report['analysis']['rhythm']
            predictions = {'beats': rhythm['beats_seconds'],
                           'boundaries': [p['time_seconds'] for p in report['analysis']['structure']['boundary_candidates']]}
            if 'downbeats_seconds' in rhythm:
                predictions['downbeats'] = rhythm['downbeats_seconds']
            for task, reference in item['reference'].items():
                if task not in predictions:
                    row['tasks'][task] = {'status': 'unsupported'}
                    continue
                tol = tolerances.get(task, .5 if task == 'boundaries' else .07)
                row['tasks'][task] = {'status': 'scored', 'tolerance_seconds': tol,
                                      **score_events(reference, predictions[task], tol)}
            row.update(status='analyzed', configuration=report['processing']['configuration'],
                       fingerprint=report['processing']['implementation_fingerprint'],
                       processing=report['processing'])
        except (ValueError, OSError, RuntimeError) as exc:
            row['error'] = str(exc)
        rows.append(row)
    summaries = {}
    for task in TASKS:
        eligible = [r for r, item in zip(rows, items) if task in item['reference']]
        scored = [r['tasks'][task] for r in eligible if r['tasks'].get(task, {}).get('status') == 'scored']
        if not eligible:
            continue
        f1 = [r['f1'] for r in scored if r['f1'] is not None]
        negatives = [r['negative_case_pass'] for r in scored if r['negative_case_pass'] is not None]
        summaries[task] = {'eligible': len(eligible), 'scored': len(scored), 'coverage': len(scored)/len(eligible),
                           'macro_f1': float(np.mean(f1)) if f1 else None,
                           'positive_cases': len(f1), 'negative_cases': len(negatives),
                           'negative_cases_passed': sum(negatives)}
    by_tag = defaultdict(lambda: {'items': 0, 'analyzed': 0, 'failed': 0})
    for row in rows:
        for tag in row['tags']:
            by_tag[tag]['items'] += 1
            by_tag[tag][row['status']] += 1
    return {'evaluation_version': '1.0.0', 'created_at': datetime.now(timezone.utc).isoformat(),
            'manifest_sha256': file_hash(manifest_path), 'split': split, 'rhythm_method': rhythm_method,
            'policy': policy, 'items': rows, 'summary': summaries, 'conditions': dict(by_tag),
            'failed_items': sum(r['status'] == 'failed' for r in rows),
            'scoring_method': 'mir_eval maximum event matching; one-to-one matches within explicit tolerance; no implicit intro trimming.',
            'promotion': 'Not automatically promoted. Inspect coverage, failures, task policy and independent reference quality.',
            'limitations': 'Synthetic references verify behavior only. A locally held-out split does not establish exclusion from pretrained model training.'}


def make_benchmark(destination: Path) -> Path:
    """Create independent analytic references for simple synthetic waveforms."""
    import soundfile as sf
    destination.mkdir(parents=True, exist_ok=False)
    sr = 22050
    duration = 16
    items = []
    for name, bpm in [('pulse120', 120), ('pulse90', 90), ('silence', None), ('tone', None)]:
        y = np.zeros(sr * duration, dtype=np.float32)
        beats = []
        if bpm:
            beats = list(np.arange(1, duration-1, 60/bpm))
            for t in beats:
                start = round(t*sr)
                length = round(.04*sr)
                phase = np.arange(length)/sr
                y[start:start+length] += .5*np.sin(2*np.pi*90*phase)*np.exp(-phase*80)
        elif name == 'tone':
            y = (.2*np.sin(2*np.pi*440*np.arange(len(y))/sr)).astype(np.float32)
        audio = destination / (name+'.wav')
        sf.write(audio, y, sr, subtype='FLOAT')
        items.append({'id': name, 'audio': audio.name, 'sha256': file_hash(audio), 'recording_family': name,
                      'split': 'development', 'duration_seconds': duration,
                      'reference': {'beats': [float(v) for v in beats]},
                      'tags': ['synthetic', 'pulse' if bpm else 'no-pulse'],
                      'provenance': {'label_origin': 'synthetic', 'annotation_source': 'Analytic scheduled pulse times; no model-generated labels.',
                                     'access_terms': 'Generated locally by DJAI benchmark fixture.'}})
    path = destination/'manifest.json'
    atomic_json(path, {'manifest_version': '1.0.0', 'name': 'Synthetic signal regression — not a music corpus',
                       'policy': {'tolerance_seconds': {'beats': .07, 'downbeats': .07, 'boundaries': .5}}, 'items': items})
    return path
