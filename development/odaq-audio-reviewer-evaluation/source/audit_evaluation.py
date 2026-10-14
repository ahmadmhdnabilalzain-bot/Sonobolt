"""Independently recompute headline raw metrics from saved blind predictions.

Does not import the evaluator, fit thresholds, or run audio inference.
"""
import csv
import hashlib
import itertools
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import rankdata

ROOT = Path('/tmp/djai-odaq-quality-reference-20261014')
OUT = ROOT / 'evaluation-independent-audit-v1'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pearson(x, y):
    if len(x) < 3 or max(x) == min(x) or max(y) == min(y):
        return None
    xx = np.asarray(x) - np.mean(x)
    yy = np.asarray(y) - np.mean(y)
    return float(np.sum(xx * yy) / math.sqrt(float(np.sum(xx * xx) * np.sum(yy * yy))))


def tau_b(x, y):
    if len(x) < 3 or max(x) == min(x) or max(y) == min(y):
        return None
    concordant = discordant = xties = yties = 0
    for i, j in itertools.combinations(range(len(x)), 2):
        dx = np.sign(x[i] - x[j]); dy = np.sign(y[i] - y[j])
        if dx == 0 and dy == 0:
            continue
        if dx == 0:
            xties += 1
        elif dy == 0:
            yties += 1
        elif dx == dy:
            concordant += 1
        else:
            discordant += 1
    untied = concordant + discordant
    divisor = math.sqrt((untied + xties) * (untied + yties))
    return (concordant - discordant) / divisor if divisor else None


def check_group(cases, recorded):
    x = [row['pq'] for row in cases]; y = [row['human'] for row in cases]
    raw = recorded['raw']
    assert raw['cases'] == len(cases)
    assert raw['families'] == len({row['family'] for row in cases})
    actual = {'pearson': pearson(x, y), 'spearman': pearson(rankdata(x), rankdata(y)), 'kendall': tau_b(x, y)}
    for name, value in actual.items():
        assert (value is None and raw[name] is None) or math.isclose(value, raw[name], rel_tol=1e-10, abs_tol=1e-10), (name, value, raw[name])
    trials = defaultdict(list)
    for row in cases:
        trials[row['trial']].append(row)
    counts = {'strict_human_pairs': 0, 'human_ties': 0, 'correct_orders': 0, 'model_ties': 0, 'reversed_orders': 0}
    failure_pairs = set()
    for trial, rows in trials.items():
        for left, right in itertools.combinations(rows, 2):
            dh = np.sign(left['human'] - right['human']); dp = np.sign(left['pq'] - right['pq'])
            if dh == 0:
                counts['human_ties'] += 1
                continue
            counts['strict_human_pairs'] += 1
            if dp == 0:
                counts['model_ties'] += 1
            elif dp == dh:
                counts['correct_orders'] += 1
                continue
            else:
                counts['reversed_orders'] += 1
            failure_pairs.add((trial, *sorted((left['id'], right['id']))))
    orders = recorded['orders']
    assert all(orders[name] == count for name, count in counts.items())
    reported_pairs = {(row['trial'], *sorted((row['left_id'], row['right_id']))) for row in orders['failures']}
    assert failure_pairs == reported_pairs and len(reported_pairs) == len(orders['failures'])
    confident = 0
    for row in orders['failures']:
        lower, upper = row['paired_listener_difference_ci95']
        assert math.isfinite(lower) and math.isfinite(upper) and -100 <= lower <= upper <= 100
        excludes = lower > 0 or upper < 0
        assert row['human_difference_interval_excludes_zero'] == excludes
        confident += excludes
    assert confident == orders['failures_with_human_difference_ci_excluding_zero']
    if 'bootstrap' in recorded:
        boot = recorded['bootstrap']
        if raw['families'] < 2:
            assert boot['status'] == 'unsupported_fewer_than_two_independent_families' and boot['draws'] == 0
        else:
            assert boot['draws'] == 2000 and boot['seed'] == 20261014
            for name, interval in boot['intervals95'].items():
                assert interval is None or -1 <= interval[0] <= interval[1] <= 1
                assert 0 <= boot['valid_draws_by_metric'][name] <= 2000
    return {'raw': actual, 'orders': counts, 'failure_pairs': len(failure_pairs)}


def main():
    assert not OUT.exists()
    report_path = ROOT / 'evaluation-v1/REPORT.json'
    report = json.loads(report_path.read_bytes())
    protocol_path = ROOT / 'benchmark-frozen-v2/PROTOCOL-FREEZE.json'
    assert sha(protocol_path) == report['protocol_sha256'] == '3753d1892a84d992f841b84309420011c7a27c21b1f2f5a774d40f7c7a0035da'
    protocol = json.loads(protocol_path.read_bytes())
    labels_path = ROOT / 'benchmark-frozen-v2/HUMAN-LABELS.json'
    assert sha(labels_path) == protocol['human_labels_sha256']
    labels = json.loads(labels_path.read_bytes())['clips']
    pred_path = Path(report['prediction_origin'])
    assert sha(pred_path) == report['predictions_sha256']
    predictions = json.loads(pred_path.read_bytes())
    assert predictions['human_labels_read'] is False and len(predictions['batches']) == 23
    mapping = json.loads((ROOT / 'audio-prepared-v1/WINDOW-MAP.json').read_bytes())['windows']
    windows = {row['id']: row for row in mapping}
    clip_scores = defaultdict(list); seen = set()
    for batch in predictions['batches']:
        score_path = Path(batch['scores']); assert sha(score_path) == batch['scores_sha256']
        guard_path = Path(batch['guard_receipt']); assert sha(guard_path) == batch['guard_receipt_sha256']
        guard = json.loads(guard_path.read_bytes()); assert guard['status'] == 'complete' and guard['returncode'] == 0
        scored = json.loads(score_path.read_bytes()); assert scored['model_sha256'] == report['model_sha256']
        for row in scored['segments']:
            assert row['id'] not in seen; seen.add(row['id'])
            origin = windows[row['id']]
            assert row['native_pcm_sha256'] == origin['native_pcm_sha256']
            assert (row['source_start_frame'], row['source_end_frame']) == (origin['pack_start_frame'], origin['pack_end_frame'])
            clip_scores[origin['clip_id']].append(row['scores']['PQ'])
    assert seen == set(windows) and len(seen) == 184
    csv_path = ROOT / 'range-metadata-v2/ODAQ_results.csv'
    assert sha(csv_path) == '99283f9c67c27e0f7d47cccec366b59b62e971ea6cc9c1672bf6feb2992d601e'
    human = defaultdict(list)
    with csv_path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            human[(row['item'], row['process'])].append(float(row['score']))
    cases = []
    for row in labels:
        votes = human[(row['trial'], row['process'])]; assert len(votes) == 26
        cases.append({**row, 'human': sum(votes) / 26, 'pq': sum(clip_scores[row['id']]) / len(clip_scores[row['id']])})
    calibration = [row for row in cases if row['split'] == 'calibration' and row['condition'].startswith('Q')]
    heldout = [row for row in cases if row['split'] == 'heldout' and row['condition'].startswith('Q')]
    assert len(calibration) == 40 and len(heldout) == 45
    assert not ({row['family'] for row in calibration} & {row['family'] for row in heldout})
    checked = {'primary': check_group(heldout, report['primary']['all_heldout'])}
    for domain in ('music', 'dialogue_mixture'):
        checked[domain] = check_group([row for row in heldout if row['domain'] == domain], report['primary'][domain])
    for method in ('LP', 'PE', 'SH', 'TM', 'UN', 'DE'):
        checked[method] = check_group([row for row in heldout if row['method'] == method], report['per_method'][method])
    checked['secondary'] = check_group([row for row in cases if row['split'] == 'heldout'], report['secondary_all_heldout_conditions'])
    assert report['professional_qualified'] is False and report['DJ_taste_qualified'] is False and report['universal_track_support'] is False
    result = {'status': 'passed_independent_raw_metric_and_order_recomputation', 'report_sha256': sha(report_path),
              'audit_implementation_sha256': sha(Path(__file__)), 'groups': checked, 'calibration_refitted': False,
              'bootstrap_reexecuted': False, 'professional_qualified': False,
              'limits': 'Independent headline metrics/order membership and receipt checks; bootstrap algorithm negative controls passed separately. This audit does not certify the model or musical quality.'}
    OUT.mkdir(); (OUT / 'AUDIT.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
    print(json.dumps({'status': result['status'], 'output': str(OUT), 'audit_sha256': sha(OUT / 'AUDIT.json'), 'groups': checked}, indent=2))


if __name__ == '__main__':
    main()
