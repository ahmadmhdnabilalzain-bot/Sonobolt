"""Independent saved-control audit; no generation helper or model imports.

Run only on the approved cloud audio host. This certifies the frozen physical
inputs and blind request envelope, never a prediction or musical approval.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

SOURCES = {
    'choral': (479994,
        'bdf60bc5ac20b8084ea48cb72cf689a286f28ecdf36217c96a44d0d65db6d98e',
        '67d0ac3469a14b819af80230ee02351164e673b49fde9d650f2805e30976eb11'),
    'jazz': (480000,
        'd78d171be762b97caff709b637c12024586ef5a37beb3fa74ecd07cf17b54480',
        'afdd203a92ee09bcb4102adfbf77ddf31a6f86913120b5563420cf30875632db'),
}
BOUNDS = {'clean': None, 'gap': [4.0, 4.5],
          'level_jump': [4.0, 6.0], 'clipping': [3.0, 7.0]}
PROTOCOL_SHA256 = '4e3141fe5acdb2ed4c309c008564bd2dde1624727c84c100262c0274a1c8ab4d'
REQUEST_KEYS = {'audio_path', 'audio_sha256', 'frames', 'model_pcm_sha256',
                'model_path', 'prompt', 'result_path'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'Duplicate JSON key')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Nonfinite JSON constant: ' + value)
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique,
                      parse_constant=invalid)


def pcm_sha(pcm):
    import numpy as np
    return hashlib.sha256(np.ascontiguousarray(pcm, dtype='<f4').tobytes()).hexdigest()


def validate_protocol(protocol):
    require(protocol['native_rate_hz'] == 48000 and protocol['total_cases'] == 8 and
            protocol['no_padding_or_trimming'] is True, 'Native protocol differs')
    require(protocol['baseline']['sample_peak_dbfs'] == -12 and
            protocol['level_jump']['gain_db'] == 9 and
            protocol['clipping']['limit_fraction_of_clean_region_peak'] == 0.1,
            'Transform protocol differs')
    for kind in ('gap', 'level_jump', 'clipping'):
        declared = protocol[kind]
        require([declared['start_seconds'], declared['end_seconds']] == BOUNDS[kind] and
                [declared['start_frame'], declared['end_frame']] ==
                [round(t * 48000) for t in BOUNDS[kind]], 'Interval protocol differs')
    require(protocol['model']['max_new_tokens'] == 64 and
            protocol['evaluation']['cases_required_to_pass'] == 8 and
            protocol['evaluation']['boundary_tolerance_seconds'] == 0.25,
            'Evaluation protocol differs')
    require(protocol['response_schema']['event_types'] == ['gap', 'level_jump', 'clipping'],
            'Response type protocol differs')
    prompt = protocol.get('proposed_shared_prompt')
    require(isinstance(prompt, str) and len(prompt) > 40, 'Missing frozen prompt')
    require(not re.search(r'\b(?:jazz|choral)\b|4\.5|4\.75|5\.25', prompt, re.I),
            'Source identity or expected boundary leaked in prompt')
    return prompt


def reconstruct(source, kind):
    """Direct arithmetic specified by the original frozen protocol."""
    import numpy as np
    peak = float(np.max(np.abs(source.astype(np.float64))))
    require(peak > 0, 'Silent source')
    baseline_gain = 10 ** (-12 / 20) / peak
    clean = (source.astype(np.float64) * baseline_gain).astype(np.float32)
    expected = clean.copy()
    evidence = {'baseline_gain_linear': baseline_gain}
    if kind != 'clean':
        a, b = (round(t * 48000) for t in BOUNDS[kind])
        if kind == 'gap':
            expected[a:b] = 0
        elif kind == 'level_jump':
            expected[a:b] = (clean[a:b].astype(np.float64) *
                             10 ** (9 / 20)).astype(np.float32)
        elif kind == 'clipping':
            region = clean[a:b].astype(np.float64)
            limit = float(np.max(np.abs(region))) * 0.1
            clipped = np.minimum(np.maximum(region, -limit), limit)
            original_rms = float(np.sqrt(np.mean(region * region)))
            clipped_rms = float(np.sqrt(np.mean(clipped * clipped)))
            require(clipped_rms > 0 and original_rms > 0, 'Silent clipping region')
            gain = original_rms / clipped_rms
            expected[a:b] = (clipped * gain).astype(np.float32)
            affected = np.any(np.abs(region) > limit, axis=1)
            require(int(affected.sum()) > 0, 'No clipping saturation')
            require(float(affected.mean()) >= 0.25, 'Insufficient severe saturation')
            final = expected[a:b].astype(np.float64)
            evidence.update(clip_threshold=limit,
                saturated_frames=int(affected.sum()),
                saturated_frame_fraction=float(affected.mean()),
                rms_compensation_gain=gain,
                rms_relative_error=abs(float(np.sqrt(np.mean(final * final))) /
                                       original_rms - 1))
            require(evidence['rms_relative_error'] < 1e-6, 'Clipping RMS mismatch')
        require(np.array_equal(expected[:a], clean[:a]) and
                np.array_equal(expected[b:], clean[b:]), 'Unexpected outer edits')
        require(expected[a:b].tobytes() != clean[a:b].tobytes(),
                'Vacuous defect over unchanged/silent music')
        region = clean[a:b].astype(np.float64)
        changed = expected[a:b].astype(np.float64)
        evidence.update(clean_region_rms=float(np.sqrt(np.mean(region * region))),
                        saved_region_rms=float(np.sqrt(np.mean(changed * changed))),
                        changed_frames=int(np.any(expected[a:b] != clean[a:b], axis=1).sum()))
    require(np.isfinite(expected).all() and float(np.max(np.abs(expected))) < 1,
            'Nonfinite or unit-range clipping')
    return expected, evidence


def verify(out, protocol_path):
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    out = Path(out).resolve()
    protocol_path = Path(protocol_path).resolve()
    require(sha(protocol_path) == PROTOCOL_SHA256, 'Independent reviewed protocol bytes differ')
    protocol = load(protocol_path)
    prompt = validate_protocol(protocol)
    prompt_sha = hashlib.sha256(prompt.encode()).hexdigest()
    freeze_path = out / 'SOURCE-FREEZE.json'
    freeze = load(freeze_path)
    require(freeze['prompt_sha256'] == prompt_sha, 'Source freeze prompt differs')
    require(str(protocol_path) in freeze['files'] and
            freeze['files'][str(protocol_path)] == sha(protocol_path),
            'Protocol is not bound by source freeze')
    truth_path = out / 'CONTROL-TRUTH.json'
    rows = load(truth_path)['cases']
    require(isinstance(rows, list) and len(rows) == 8, 'Exactly eight cases required')
    require({(r['source'], r['kind']) for r in rows} ==
            {(source, kind) for source in SOURCES for kind in BOUNDS},
            'Missing, duplicate, or unexpected source/condition')
    require(len({r['case_id'] for r in rows}) == 8, 'Duplicate case ID')
    acquisition_path = out / 'sources' / 'acquisition.json'
    acquisition = load(acquisition_path)
    acquired = {r['name']: r for r in acquisition['sources']}
    require(set(acquired) == set(SOURCES), 'Acquisition source set differs')
    bindings = {str(p): sha(p) for p in
                (protocol_path, freeze_path, truth_path, acquisition_path)}
    for path, digest in freeze['files'].items():
        require(Path(path).is_file() and sha(path) == digest, 'Frozen source drift')
        bindings[str(Path(path).resolve())] = digest
    originals = {}
    for source, (frames, raw_sha, native_sha) in SOURCES.items():
        path = out / 'sources' / (source + '.wav')
        require(sha(path) == raw_sha, 'Original source file identity differs')
        pcm, rate = sf.read(path, dtype='float32', always_2d=True)
        require(rate == 48000 and pcm.shape == (frames, 2), 'Native source geometry differs')
        require(np.isfinite(pcm).all() and pcm_sha(pcm) == native_sha,
                'Original decoded source identity differs')
        require(acquired[source]['sha256'] == raw_sha and
                acquired[source]['pcm_sha256'] == native_sha and
                acquired[source]['frames'] == frames, 'Acquisition binding differs')
        originals[source] = pcm
        bindings[str(path)] = raw_sha
    audited = []
    for row in rows:
        identifier = row['case_id']
        require(isinstance(identifier, str) and re.fullmatch(r'[a-f0-9]{20}', identifier),
                'Case ID must be opaque twenty-character hex')
        source, kind = row['source'], row['kind']
        frames, raw_sha, _ = SOURCES[source]
        require(row['bounds'] == BOUNDS[kind] and row['frames'] == frames and
                row['rate'] == 48000 and row['channels'] == 2 and
                row['source_sha256'] == raw_sha, 'Truth/source-clock binding differs')
        folder = out / 'cases' / identifier
        audio = folder / 'audio.wav'
        request_path = folder / 'request.json'
        info = sf.info(audio)
        require(info.format == 'WAV' and info.subtype == 'FLOAT', 'Saved control must be FLOAT WAV')
        saved, rate = sf.read(audio, dtype='float32', always_2d=True)
        require(rate == 48000 and saved.shape == (frames, 2), 'Saved case geometry differs')
        expected, physical = reconstruct(originals[source], kind)
        require(saved.tobytes() == expected.tobytes(), 'Every-sample physical transform differs')
        require(sha(audio) == row['audio_sha256'] and
                pcm_sha(saved) == row['native_pcm_sha256'], 'Saved case hash differs')
        model_input = resample_poly(np.mean(saved, axis=1, dtype=np.float32),
                                    up=1, down=3).astype(np.float32)
        require(model_input.shape == (frames // 3,) and
                np.isfinite(model_input).all(), 'Model input clock/geometry differs')
        model_sha = pcm_sha(model_input)
        require(model_sha == row['model_pcm_sha256'], 'Model input identity differs')
        request = load(request_path)
        require(row.get('request_sha256') == sha(request_path),
                'Truth does not bind immutable blind request')
        require(set(request) == REQUEST_KEYS, 'Blind request has unexpected fields')
        require(request['prompt'] == prompt and request['frames'] == frames and
                request['audio_sha256'] == row['audio_sha256'] and
                request['model_pcm_sha256'] == model_sha, 'Blind request binding differs')
        require(Path(request['audio_path']).resolve() == audio.resolve() and
                Path(request['result_path']).resolve() == (folder / 'prediction.json').resolve() and
                Path(request['model_path']).resolve() == (out / 'model').resolve(),
                'Blind request paths differ')
        require(not (folder / 'prediction.json').exists(), 'Audit must precede first prediction')
        bindings[str(audio)] = row['audio_sha256']
        bindings[str(request_path)] = sha(request_path)
        audited.append({'case_id': identifier, 'source': source, 'kind': kind,
                        'native_frames': frames, 'model_frames': len(model_input),
                        'audio_sha256': row['audio_sha256'],
                        'native_pcm_sha256': pcm_sha(saved),
                        'model_pcm_sha256': model_sha,
                        'request_sha256': sha(request_path), 'physical': physical})
    require(all(Path(path).is_file() and sha(path) == digest
                for path, digest in bindings.items()), 'Input changed during audit')
    return {'schema': 'djai.qwen_saved_control_independent_audit.v1',
            'status': 'physical_inputs_and_blind_requests_verified', 'cases': audited,
            'protocol_sha256': sha(protocol_path), 'prompt_sha256': prompt_sha,
            'source_freeze_sha256': sha(freeze_path),
            'control_truth_sha256': sha(truth_path), 'input_hashes': bindings,
            'no_generation_helper_import': True, 'source_inventory_unchanged': True,
            'model_executed': False, 'prediction_evaluated': False,
            'physical_screen_passed': False, 'professional_qualified': False,
            'production_ready': False,
            'limits': ['Two public families; checkpoint training overlap unknown',
                       '16kHz mono excludes stereo and frequencies above8kHz',
                       'Input audit is not listener or musical judgment']}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('out')
    parser.add_argument('protocol')
    parser.add_argument('report')
    args = parser.parse_args()
    report = Path(args.report).resolve()
    require(not report.exists(), 'Audit report already exists')
    result = verify(args.out, args.protocol)
    report.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + '\n')
    print(json.dumps({'status': result['status'], 'cases': len(result['cases']),
                      'report_sha256': sha(report), 'model_executed': False}))


if __name__ == '__main__':
    main()
