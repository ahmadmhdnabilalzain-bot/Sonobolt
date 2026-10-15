"""Fixed V08 teacher and public native30s preview; exactly one raw provider each."""
import argparse
import hashlib
import importlib.util
import inspect
import json
import math
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
RATE = 44100
FRAMES = 30*RATE
GROUPS = ('vocals', 'melodic', 'bass', 'kick', 'nonkick_percussion')
PRIMARY = ('reference', *GROUPS)
DIAGNOSTICS = ('snare', 'hi_hat', 'drum_residual', 'broad_residual')
AUDIO_ORDER = PRIMARY+DIAGNOSTICS
CALLS = {'bs_roformer': 1, 'new_five_mdx': 1, 'old_six_mdx': 0, 'htdemucs_ft': 0, 'hdemucs': 0}


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def load(name, relative):
    path = REPO/relative
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if Path(module.__file__).resolve() != path:
        raise ValueError('Fixed helper import origin differs')
    return module


def helpers():
    pin = source_pin()
    for name, row in {**pin['helper_files'], **pin['provider_files']}.items():
        path = REPO/name
        if path.stat().st_size != row['bytes'] or sha(path) != row['sha256']:
            raise ValueError('Fixed trial/provider source pin differs')
    P = load('fixed_five_provider', 'development/five-head-reusable-candidate/provider.py')
    if P.PROFILE != pin['profile']:
        raise ValueError('Fixed provider and whole-request profile differ')
    _, R, C, T = P.helpers()
    F = load('fixed_five_fixture', 'development/stem-variety-candidate/fixture.py')
    V = load('fixed_original_five_screen', 'development/stem-variety-runner-candidate/variety_runner.py')
    from djai.quality import loudness
    if Path(inspect.getfile(loudness)).resolve() != REPO/'src/djai/quality.py':
        raise ValueError('Actual complete-file meter origin differs')
    recording = pin['recording']
    if (C.SOURCE_URL, C.SOURCE_BYTES, C.SOURCE_SHA) != (recording['url'], recording['bytes'], recording['sha256']):
        raise ValueError('Only fixed public Rxbyn recording is admitted')
    return P, R, C, T, F, V, loudness


def code_proofs(R):
    pin = source_pin()
    paths = [Path(__file__), HERE/'SOURCE.json',
             *(REPO/n for n in {**pin['helper_files'], **pin['provider_files']})]
    return tuple(R.hold({'path': str(p), 'sha256': sha(p)}) for p in paths)


def arrays(inference):
    return {**{'broad-'+k: v for k, v in inference['broad'].items()},
            **{'head-'+k: v for k, v in inference['kit']['drum_heads'].items()},
            **{'group-'+k: v for k, v in inference['kit']['groups'].items()},
            **{'residual-'+k: v for k, v in inference['kit']['residuals'].items()}}


def array_identities(R, inference):
    import numpy as np
    values = arrays(inference)
    records = inference['output_records']
    if set(values) != set(records) or len(values) != 16:
        raise ValueError('Exactly16 raw records must be sealed before gold or export')
    output = {}
    for name, value in values.items():
        row = records[name]
        if (not isinstance(value, np.ndarray) or value.dtype not in (np.dtype('float32'), np.dtype('float64'))
                or value.shape != (row['frames'], 2) or not np.isfinite(value).all()
                or R.pcm_sha(value.astype(np.float32)) != row['decoded_pcm_sha256']):
            raise ValueError('Raw in-memory array differs from original saved FLOAT32 model output')
        dtype = '<f4' if value.dtype == np.dtype('float32') else '<f8'
        output[name] = {'dtype': dtype, 'frames': len(value), 'channels': 2,
                        'unrounded_array_sha256': hashlib.sha256(value.astype(dtype, copy=False).tobytes(order='C')).hexdigest(),
                        'saved_FLOAT32_pcm_sha256': row['decoded_pcm_sha256']}
    return output


def prove_inference(R, inference, sealed):
    R.reprove(sealed['proof'])
    for proof in inference['original_proofs']:
        R.reprove(proof)
    if array_identities(R, inference) != sealed['array_ids']:
        raise ValueError('Sealed raw arrays changed after inference or during scoring')


def seal_inference(R, C, inference, work, started):
    for proof in inference['original_proofs']:
        R.reprove(proof)
    p = inference['provenance']
    if (p.get('status') != 'separated_raw' or p.get('model_inference_calls') != CALLS
            or p.get('quality_acceptance_claimed') is not False
            or set(inference['kit']['groups']) != set(GROUPS)):
        raise ValueError('Actual fixed raw provider recipe differs')
    ids = array_identities(R, inference)
    path = work/'RAW-OUTPUT-SEALED.json'
    C.record(path, {'schema': 'fixed-five-provider-raw-before-gold-v1', 'model_inference_calls': CALLS,
                    'array_ids': ids, 'inference_provenance_sha256': sha(inference['provenance_path']),
                    'gold_scoring_started': False, 'delivery_gain_started': False,
                    'quality_or_cleanliness_qualified': False})
    proof = R.hold({'path': str(path), 'sha256': sha(path)})
    sealed = {'proof': proof, 'array_ids': ids}
    prove_inference(R, inference, sealed)
    R.require_budget(started, clock=time.monotonic)
    return sealed


def fixture_baseline(data):
    """Exact recorded source/recipe/native/gold identity; never reuse old metric."""
    expected = source_pin()['prior_V08']
    frozen = data['freeze']
    current = {'case': frozen['case'], 'duration_seconds': frozen['duration_seconds'],
               'source_inventory': frozen['source_inventory_before'],
               'sources_json_sha256': frozen['sources_json_sha256'],
               'native_frame_mapping': frozen['native_frame_mapping'],
               'group_support': frozen['group_support'], 'group_source_membership': frozen['group_source_membership'],
               'input_pcm': data['input_record']['decoded_pcm_sha256'],
               'group_pcm': {k: row['decoded_pcm_sha256'] for k, row in frozen['group_references'].items()}}
    if (current != expected['identity'] or frozen['source_inventory_after'] != current['source_inventory']
            or data['input_record']['frames'] != 40*RATE or data['input_record']['sample_rate_hz'] != RATE
            or data['input_record']['channels'] != 2 or data['input_record']['energy'] != expected['input_mix_energy']):
        raise ValueError('Fixed V08 source/recipe/full-tail/gold native identity differs')
    return {'passed': True, 'prior_result_sha256': expected['result_sha256'],
            'prior_13_check_pass_retained': True, 'prior_proxy_reused': False,
            'current_proxy': 'fresh current candidate BSR drums, no HD/FT/old-six forward',
            'whole_WAV_container_equality_required': False, 'decoded_PCM_and_source_recipe_joined': True}


def prove_fixture(R, data):
    import numpy as np
    for proof in data['frozen_file_proofs']:
        R.reprove(proof)
    if R.pcm_sha(data['original']) != data['input_record']['decoded_pcm_sha256']:
        raise ValueError('Original in-memory V08 mixture changed')
    for name in GROUPS:
        value = data['group_references'][name]
        row = data['freeze']['group_references'][name]
        if (not isinstance(value, np.ndarray) or value.dtype != np.dtype('float32')
                or value.shape != data['original'].shape
                or R.pcm_sha(value) != row['decoded_pcm_sha256']):
            raise ValueError('Original in-memory gold changed after fixture freeze')


def publish(R, C, path, result, prove, started):
    C.record(path, result)
    proof = R.hold({'path': str(path), 'sha256': sha(path)})
    try:
        print(json.dumps({'status': result['status'], 'result': str(path)}))
        prove()
        R.reprove(proof)
        R.require_budget(started, clock=time.monotonic)
    except BaseException:
        if path.exists() and R.physical(path) == proof[1]:
            path.unlink()
        raise
    return result


def owned_record(R, T, path, value):
    actual, row = T._save_float(path, value)
    row["decoded_pcm_sha256"] = R.pcm_sha(actual)
    proof = R.hold(row)
    row["physical"] = list(proof[1])
    row["bytes"] = path.stat().st_size
    return actual, row, proof

def acquire_native_clip(R, C, T, work, started):
    """Full native decode; unchanged first30s, with source/decoder owners retained."""
    import numpy as np
    import soundfile as sf
    source = work / "source.mp3"
    C.acquire(C.SOURCE_URL, source, C.SOURCE_BYTES, C.SOURCE_SHA)
    source_proof = R.hold({"path": str(source), "sha256": C.SOURCE_SHA})
    R.require_budget(started, clock=time.monotonic)
    native = work / "native-source.wav"
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n", "-protocol_whitelist", "file,pipe",
               "-i", str(source), "-map", "0:a:0", "-vn", "-c:a", "pcm_f32le", str(native)]
    decoded = subprocess.run(command, check=False, capture_output=True, timeout=90)
    C.record(work / "NATIVE-DECODE.json", {
        "command": command, "returncode": decoded.returncode,
        "stdout_sha256": hashlib.sha256(decoded.stdout).hexdigest(),
        "stderr_sha256": hashlib.sha256(decoded.stderr).hexdigest(),
        "no_resampling_downmix_seek_normalization": True})
    if decoded.returncode:
        raise ValueError("Full native original decode failed")
    native_proof = R.hold({"path": str(native), "sha256": sha(native)})
    info = sf.info(native)
    if info.samplerate != RATE or info.channels != 2 or info.frames < FRAMES:
        raise ValueError("Selected native source must be44.1k stereo and at least30s")
    with sf.SoundFile(native) as reader:
        original = reader.read(FRAMES, dtype="float32", always_2d=True)
    if original.shape != (FRAMES, 2) or not np.isfinite(original).all() or not np.any(original):
        raise ValueError("Selected native thirty-second original is incomplete, nonfinite or silent")
    original, row, proof = owned_record(R, T, work / "native-30s.wav", original)
    for item in (source_proof, native_proof, proof):
        R.reprove(item)
    R.require_budget(started, clock=time.monotonic)
    mapping = {"original_recording": {"path": str(source), "sha256": C.SOURCE_SHA, "bytes": C.SOURCE_BYTES},
               "full_native_decode": {"path": str(native), "sha256": native_proof[2], "frames": info.frames,
                                      "sample_rate_hz": info.samplerate, "channels": info.channels,
                                      "format": info.format, "subtype": info.subtype},
               "excerpt": {"native_start_frame": 0, "native_end_frame": FRAMES,
                           "canonical_start_frame": 0, "canonical_end_frame": FRAMES,
                           "sample_rate_hz": RATE, "channels": 2, "frames": FRAMES,
                           "decoded_pcm_sha256": row["decoded_pcm_sha256"]},
               "clock_basis": "FFmpeg native decoded frame0; encoded packet-delay clock not established",
               "resampling_downmix_retime_padding_normalization_applied": False}
    C.record(work / "SOURCE-CLIP-FREEZE.json", {"schema": "public-native-thirty-second-clip-v1",
              "source": source_pin()["recording"], "mapping": mapping, "input_record": row,
              "retained_original_proofs": [dict(path=str(p), physical=list(s), sha256=h)
                                            for p, s, h in (source_proof, native_proof, proof)],
              "model_inference_performed": False})
    return original, row, proof, mapping, (source_proof, native_proof, proof)

def candidates(original, inference):
    import numpy as np
    groups = inference["kit"]["groups"]
    if set(groups) != set(PRIMARY[1:]):
        raise ValueError("Exactly five named requested raw groups required")
    arrays = {"reference": original, **groups,
              "snare": inference["kit"]["drum_heads"]["snare"],
              "hi_hat": inference["kit"]["drum_heads"]["hh"],
              "drum_residual": inference["kit"]["residuals"]["drum_separation"],
              "broad_residual": inference["kit"]["residuals"]["broad_separation"]}
    canonical = {}
    for name in AUDIO_ORDER:
        value = arrays[name]
        if (not isinstance(value, np.ndarray) or value.dtype not in (np.dtype("float32"), np.dtype("float64")) or
                value.shape != (FRAMES, 2) or not np.isfinite(value).all()):
            raise ValueError("Raw candidate must match finite native float geometry")
        # The frozen reusable writer saved each raw group/residual as FLOAT32.
        # Cast exactly once to that representation BEFORE applying common gain;
        # meter_saved additionally requires identity with the actual saved PCM.
        canonical[name] = value.astype("float32", copy=False)
        if not np.isfinite(canonical[name]).all():
            raise ValueError("Raw saved FLOAT32 candidate cast is nonfinite")
    return canonical

def candidate_records(input_record, inference):
    records = inference["output_records"]
    return {"reference": input_record,
            **{name: records["group-" + name] for name in PRIMARY[1:]},
            "snare": records["head-snare"], "hi_hat": records["head-hh"],
            "drum_residual": records["residual-drum_separation"],
            "broad_residual": records["residual-broad_separation"]}

def measured_peak(sample_peak, report, *, duration):
    if type(sample_peak) not in (int, float) or not math.isfinite(sample_peak) or sample_peak < 0:
        raise ValueError("Invalid measured sample peak")
    if sample_peak == 0:
        if report.get("status") != "exact_digital_silence":
            raise ValueError("Digital-zero evidence differs")
        return None
    peak = report.get("true_peak_dbfs")
    covered = report.get("complete_source_duration_seconds")
    if (type(peak) not in (int, float) or not math.isfinite(peak) or
            type(covered) not in (int, float) or not math.isfinite(covered) or abs(covered - duration) > 1 / RATE):
        raise ValueError("Nonzero saved file lacks its complete-file finite true-peak report")
    return float(peak)

def meter_saved(R, path, value, record, proof, loudness):
    import numpy as np
    import soundfile as sf
    if (Path(record["path"]) != path or Path(proof[0]) != path or record["sha256"] != proof[2] or
            record["physical"] != list(proof[1])):
        raise ValueError("Saved listening record/original proof association differs")
    R.reprove(proof)
    actual, rate = sf.read(path, dtype="float32", always_2d=True)
    if (rate != RATE or actual.shape != (FRAMES, 2) or not np.isfinite(actual).all() or
            R.pcm_sha(actual) != record["decoded_pcm_sha256"] or R.pcm_sha(value) != record["decoded_pcm_sha256"]):
        raise ValueError("Saved listening waveform differs from original exact candidate PCM")
    sample_peak = float(np.max(np.abs(actual)))
    duration = FRAMES / RATE
    level = loudness(path, duration) if sample_peak else {
        "status": "exact_digital_silence", "true_peak_dbfs": None,
        "complete_source_duration_seconds": duration, "measurement_performed": False}
    peak = measured_peak(sample_peak, level, duration=duration)
    R.reprove(proof)
    return {"sample_peak": sample_peak, "true_peak_dbfs": peak,
            "rms": float(np.sqrt(np.mean(actual.astype("float64") ** 2))), "complete_file_meter": level}

def common_gain(meters):
    peaks = []
    for item in meters.values():
        peak = measured_peak(item["sample_peak"], item["complete_file_meter"], duration=FRAMES / RATE)
        if peak is not None:
            peaks.append(peak)
    if not peaks:
        raise ValueError("A nonzero reference must determine the common listening gain")
    gain_db = min(0., -3.9 - max(peaks))
    return 10 ** (gain_db / 20), gain_db

def validate_delivery(meter):
    peak = measured_peak(meter["sample_peak"], meter["complete_file_meter"], duration=FRAMES / RATE)
    if meter["sample_peak"] > 10 ** (-3 / 20) or (peak is not None and peak > -3):
        raise ValueError("Saved listening file exceeds user minus3dB ceiling")

def export_common(R, C, T, arrays, records, proofs, work, loudness, started):
    import numpy as np
    if tuple(arrays) != AUDIO_ORDER or set(records) != set(AUDIO_ORDER):
        raise ValueError("Exact ten-file listening manifest required")
    for name, value in arrays.items():
        if value.dtype != np.dtype("float32") or value.shape != (FRAMES, 2) or not np.isfinite(value).all():
            raise ValueError("Raw listening candidate geometry differs")
    proof_map = {str(p[0]): p for p in proofs}
    raw_meters = {}
    for name, value in arrays.items():
        R.require_budget(started, clock=time.monotonic)
        row = records[name]
        raw_meters[name] = meter_saved(R, Path(row["path"]), value, row, proof_map[row["path"]], loudness)
    gain, gain_db = common_gain(raw_meters)
    destination = work / "export"
    destination.mkdir(exist_ok=False)
    outputs, output_proofs = {}, []
    for name, value in arrays.items():
        R.require_budget(started, clock=time.monotonic)
        target = (value.astype("float64") * gain).astype("float32")
        actual, row, proof = owned_record(R, T, destination / (name + ".wav"), target)
        meter = meter_saved(R, Path(row["path"]), target, row, proof, loudness)
        validate_delivery(meter)
        outputs[name] = {**row, "file": name + ".wav", "meter": meter,
                         "common_gain_linear": gain, "common_gain_db": gain_db,
                         "every_saved_sample_matches_float32_float64_raw_times_common_gain": True}
        output_proofs.append(proof)
    for proof in (*proofs, *output_proofs):
        R.reprove(proof)
    return outputs, tuple(output_proofs), raw_meters, gain_db


def measure(work_root, asset_work_root, acquisition_path):
    started = time.monotonic()
    P, R, C, T, F, V, _ = helpers()
    work = Path(work_root).resolve()
    work.mkdir(parents=True, exist_ok=False)
    source_proofs = code_proofs(R)
    data = F.build_fixture(work, 'V08', acquisition_path=acquisition_path)
    freeze_proof = R.hold({'path': str(data['freeze_path']), 'sha256': sha(data['freeze_path'])})
    admitted = P.load_admission(asset_work_root)
    inference = P.run_inference(data['original'], input_record=data['input_record'], input_proof=data['input_proof'],
                                admitted=admitted, work_root=work, started=started)
    sealed = seal_inference(R, C, inference, work, started)
    # No gold arrays or supports have entered the raw provider. Scoring begins only here.
    association = fixture_baseline(data)
    prove_fixture(R, data)
    R.reprove(freeze_proof)
    criteria_path = REPO/'development/stem-variety-runner-candidate/CRITERIA.json'
    criteria = json.loads(criteria_path.read_bytes())
    metrics = {name: T.measure_named(data['group_references'][name], inference['kit']['groups'][name],
                                    data['group_support'][name], rate=RATE) for name in GROUPS}
    proxy = T.measure_named(data['group_references']['kick'], inference['broad']['drums'],
                            data['group_support']['kick'], rate=RATE)
    proxy['estimate_is_isolated_kick'] = False
    energy = F.energy(data['original'])
    if energy != data['freeze']['input_mix_energy']:
        raise ValueError('Actual saved mixture energy changed')
    assessment = V.screen(metrics, proxy, energy, criteria)
    if len(assessment['checks']) != 13:
        raise ValueError('Original fixed V08 thirteen engineering checks changed')
    result = {'schema': 'fixed-V08-bsr-five-head-research-trial-v1', 'status': 'measured', 'mode': 'measure',
              'case': 'V08', 'fixed_trial_denominator': 2, 'profile': P.PROFILE,
              'model_inference_calls': inference['provenance']['model_inference_calls'],
              'fixture': data['freeze'], 'input': data['input_record'], 'baseline_association': association,
              'prior_BSR_drums_PCM_match': inference['output_records']['broad-drums']['decoded_pcm_sha256'] == source_pin()['prior_V08']['broad_drums_pcm'],
              'metrics': metrics, 'drums_as_kick_proxy': proxy, 'proxy_is_fresh_current_BSR': True,
              'input_mix_energy': energy, 'assessment': assessment, 'criteria_sha256': sha(criteria_path),
              'raw_output_seal_sha256': sealed['proof'][2], 'inference': inference['provenance'],
              'inference_provenance_sha256': sha(inference['provenance_path']), 'output_records': inference['output_records'],
              'elapsed_seconds': time.monotonic()-started, 'original_variety_denominator_retained': True,
              'quality_acceptance_claimed': False, 'professional_or_natural_quality_qualified': False,
              'new_model_training_or_fitted_gain_delay_EQ': False}
    proofs = (*source_proofs, *data['frozen_file_proofs'], freeze_proof, sealed['proof'])
    def prove():
        for proof in proofs:
            R.reprove(proof)
        prove_inference(R, inference, sealed)
        prove_fixture(R, data)
        fixture_baseline(data)
    return publish(R, C, work/'MEASURE-RESULT.json', result, prove, started)


def preview(work_root, asset_work_root):
    started = time.monotonic()
    P, R, C, T, _, _, loudness = helpers()
    work = Path(work_root).resolve()
    work.mkdir(parents=True, exist_ok=False)
    source_proofs = code_proofs(R)
    original, row, proof, mapping, native_proofs = acquire_native_clip(R, C, T, work, started)
    mapping_path = work/'SOURCE-CLIP-FREEZE.json'
    mapping_proof = R.hold({'path': str(mapping_path), 'sha256': sha(mapping_path)})
    admitted = P.load_admission(asset_work_root)
    inference = P.run_inference(original, input_record=row, input_proof=proof, admitted=admitted,
                                work_root=work, started=started)
    sealed = seal_inference(R, C, inference, work, started)
    retained = (*source_proofs, *native_proofs, mapping_proof, *inference['original_proofs'], sealed['proof'])
    outputs, output_proofs, raw_meters, gain_db = export_common(
        R, C, T, candidates(original, inference), candidate_records(row, inference), retained, work, loudness, started)
    attribution_path = work/'export/ATTRIBUTION.txt'
    with attribution_path.open('x', encoding='utf8', newline='\n') as stream:
        stream.write('Rxbyn - Bad Side. Original: https://www.jamendo.com/track/1556580/bad-side\n'
                     'CC BY3.0: https://creativecommons.org/licenses/by/3.0/\n'
                     'Modifications: unchanged native first30s; BSR four-stem and five-head MDX separation; '
                     'one common nonboosting linear delivery gain aiming-3.9dBFS TP. No EQ, compression or limiting.\n'
                     'Natural isolated-instrument purity and professional listening quality remain UNQUALIFIED. '
                     'Checkpoint commercial eligibility is unestablished.\n')
    attribution_proof = R.hold({'path': str(attribution_path), 'sha256': sha(attribution_path)})
    result = {'schema': 'fixed-public-bsr-five-head-listening-candidate-v1',
              'status': 'listening_candidate_created_quality_unqualified', 'mode': 'preview',
              'case': 'Rxbyn_Bad_Side_native_0_30', 'fixed_trial_denominator': 2,
              'source': source_pin()['recording'], 'source_clip_mapping': mapping, 'input': row,
              'profile': P.PROFILE, 'model_inference_calls': inference['provenance']['model_inference_calls'],
              'audio_order': list(AUDIO_ORDER), 'exports': outputs, 'raw_complete_file_meters': raw_meters,
              'common_nonboosting_gain_db': gain_db, 'common_gain_target_true_peak_dbfs': -3.9,
              'saved_complete_file_true_peak_ceiling_dbfs': -3.,
              'raw_output_seal_sha256': sealed['proof'][2], 'inference': inference['provenance'],
              'inference_provenance_sha256': sha(inference['provenance_path']),
              'elapsed_seconds': time.monotonic()-started, 'audio_files': 10,
              'technical_export_pass': True, 'isolation_quality_qualified': False,
              'professional_listening_qualified': False, 'natural_ground_truth_available': False,
              'engineering_screen_pass_claimed': False, 'original_failures_and_denominators_retained': True,
              'additional_EQ_compression_limiting_per_stem_normalization': False}
    def prove():
        for item in (*retained, *output_proofs, attribution_proof):
            R.reprove(item)
        prove_inference(R, inference, sealed)
    return publish(R, C, work/'export/RESULT.json', result, prove, started)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('measure', 'preview'), required=True)
    parser.add_argument('--work-root', type=Path, required=True)
    parser.add_argument('--asset-work-root', type=Path, required=True)
    parser.add_argument('--acquisition-path', type=Path)
    args = parser.parse_args()
    if args.mode == 'measure':
        if args.acquisition_path is None:
            parser.error('Fixed V08 requires its exact scoped acquisition metadata')
        measure(args.work_root, args.asset_work_root, args.acquisition_path)
    else:
        if args.acquisition_path is not None:
            parser.error('Public native preview cannot accept a fixture substitution')
        preview(args.work_root, args.asset_work_root)


if __name__ == '__main__':
    main()
