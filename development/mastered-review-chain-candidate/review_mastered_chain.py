"""Review a constant-gain mastered derivative of a freshly reviewed parent.

The parent is actual FLOAT32 PCM. Never collapse its earlier gain with the
master gain: those are two separate rounding stages. Musical holds persist.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess

REVIEWER_COMMIT = 'ac8e04fcada9ec37e2cc9d72529ab4f94fdfbb71'
REVIEWER_RELATIVE = 'development/automatic-reviewer-candidate/review_saved_audio.py'
ENGINE_COMMIT = '25895a79fe0328fe981e8564ac95d897c324376d'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def compare_master_pcm(parent, master, gain):
    """Full-file sample comparison; no tolerances or resampling forgiveness."""
    import numpy as np
    import soundfile as sf
    if type(gain) not in (int, float) or not math.isfinite(gain) or not 0 < gain <= 1:
        raise ValueError('Finite nonboosting declared gain required.')
    hashes = {key: hashlib.sha256() for key in ('parent', 'expected', 'saved')}
    with sf.SoundFile(parent) as source, sf.SoundFile(master) as output:
        geometry = (len(source), source.samplerate, source.channels)
        if geometry != (len(output), output.samplerate, output.channels):
            raise ValueError('Master frames/channels/native rate differ from parent.')
        if source.subtype != 'FLOAT' or output.subtype != 'FLOAT':
            raise ValueError('Both rounding stages must retain saved FLOAT32 WAV PCM.')
        count = mismatches = 0
        peak = 0.
        for original in source.blocks(blocksize=65536, dtype='float32', always_2d=True):
            saved = output.read(len(original), dtype='float32', always_2d=True)
            if not np.isfinite(original).all() or not np.isfinite(saved).all():
                raise ValueError('Nonfinite native PCM.')
            expected = (original.astype(np.float64) * gain).astype(np.float32)
            for key, pcm in (('parent', original), ('expected', expected), ('saved', saved)):
                hashes[key].update(np.ascontiguousarray(pcm).tobytes())
            mismatches += int(np.count_nonzero(expected.view(np.uint32) != saved.view(np.uint32)))
            peak = max(peak, float(np.max(np.abs(saved))))
            count += len(original)
        if count != geometry[0] or output.tell() != geometry[0]:
            raise ValueError('Incomplete PCM coverage.')
    return {'status': 'passed_two_stage_rounding_equivalence' if mismatches == 0 else 'failed_uniform_gain_equivalence',
            'frames': count, 'sample_rate_hz': geometry[1], 'channels': geometry[2],
            'mismatched_sample_words': mismatches, 'declared_master_gain_linear': gain,
            'parent_float32_pcm_sha256': hashes['parent'].hexdigest(),
            'expected_second_stage_float32_pcm_sha256': hashes['expected'].hexdigest(),
            'saved_master_float32_pcm_sha256': hashes['saved'].hexdigest(),
            'saved_sample_peak_linear': peak, 'parent_gain_collapsed': False}


def receipt_binding(parent_hash, master_hash, encoded_hash, receipt):
    if (receipt.get('status') != 'passed_engineering_peak_copy'
            or receipt.get('source_sha256') != parent_hash
            or receipt.get('output_sha256') != {'mastered.wav': master_hash, 'mastered.mp3': encoded_hash}
            or receipt.get('export', {}).get('source_wav_sha256') != master_hash
            or receipt.get('export', {}).get('encoded_sha256') != encoded_hash
            or receipt.get('true_peak_ceiling_dbfs') != -3.
            or receipt.get('meter_guard_db') != .1):
        raise ValueError('Master/parent/encoded receipt identity or policy contradiction.')
    gain = receipt.get('applied_gain_linear')
    if type(gain) not in (int, float) or not math.isfinite(gain) or not 0 < gain <= 1:
        raise ValueError('Invalid declared master gain.')
    return gain


def published_reviewer(repository):
    repository = Path(repository).resolve(strict=True)
    commit = subprocess.check_output(['git', '-C', str(repository), 'rev-parse', 'HEAD'], text=True).strip()
    if commit != REVIEWER_COMMIT:
        raise ValueError('Reviewer repository is not the pinned published candidate.')
    inventory = {}
    for relative in (REVIEWER_RELATIVE, 'development/automatic-reviewer-candidate/independent_audit.py'):
        path = repository / relative
        blob = subprocess.check_output(['git', '-C', str(repository), 'show', commit + ':' + relative])
        if path.read_bytes() != blob:
            raise ValueError('Published reviewer code bytes differ from committed blob.')
        inventory[relative] = digest(path)
    spec = importlib.util.spec_from_file_location('published_parent_saved_reviewer', repository / REVIEWER_RELATIVE)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module, inventory


def published_engine(repository):
    import djai.quality
    import djai.intro_preparation
    repository = Path(repository).resolve(strict=True)
    commit = subprocess.check_output(['git', '-C', str(repository), 'rev-parse', 'HEAD'], text=True).strip()
    if commit != ENGINE_COMMIT:
        raise ValueError('Measurement engine is not the pinned published source.')
    names = subprocess.check_output(['git', '-C', str(repository), 'ls-tree', '-r', '--name-only', commit, '--', 'src/djai'], text=True).splitlines()
    if len(names) != 121:
        raise ValueError('Published engine source population changed.')
    inventory = {}
    for name in names:
        path = repository / name
        if path.read_bytes() != subprocess.check_output(['git', '-C', str(repository), 'show', commit + ':' + name]):
            raise ValueError('Measurement engine source changed: ' + name)
        inventory[name] = digest(path)
    for module in (djai.quality, djai.intro_preparation):
        if not Path(module.__file__).resolve().is_relative_to(repository / 'src/djai'):
            raise ValueError('Measurement import resolved outside pinned engine.')
    return inventory


def decoded_peak(path):
    import numpy as np
    import soundfile as sf
    peak = 0.; count = 0; identity = hashlib.sha256()
    with sf.SoundFile(path) as reader:
        expected = len(reader); rate = reader.samplerate; channels = reader.channels
        for block in reader.blocks(blocksize=65536, dtype='float32', always_2d=True):
            if not np.isfinite(block).all():
                raise ValueError('Nonfinite decoded encoded PCM.')
            identity.update(np.ascontiguousarray(block).tobytes())
            peak = max(peak, float(np.max(np.abs(block)))); count += len(block)
        if count != expected:
            raise ValueError('Incomplete encoded native decode.')
    return {'frames': count, 'sample_rate_hz': rate, 'channels': channels,
            'sample_peak_dbfs': 20 * math.log10(peak) if peak else None,
            'decoded_float32_pcm_sha256': identity.hexdigest(), 'complete_decode': True}


def review_mastered_chain(*, parent_request, master, encoded, mastering_receipt,
                          expected_sha256, reviewer_repository, engine_repository):
    from djai.quality import loudness, _meter_duration
    from djai.intro_preparation import audit_intro_handoff
    import soundfile as sf
    result = {'status': 'uncertain', 'technical_classification': 'uncertain', 'release_decision': 'hold',
              'professional_qualified': False, 'musical_acceptance_claimed': False,
              'technical_contract_passed': False, 'hard_fail_reasons': [], 'evidence': {},
              'parent_gain_collapsed': False}
    reasons = result['hard_fail_reasons']; evidence = result['evidence']
    try:
        paths = {name: Path(value).resolve(strict=True) for name, value in
                 (('parent_request', parent_request), ('master', master), ('encoded', encoded), ('mastering_receipt', mastering_receipt))}
        if set(expected_sha256) != set(paths) or any(type(value) is not str or len(value) != 64 for value in expected_sha256.values()):
            raise ValueError('Caller must bind every request/receipt/audio file.')
        before = {name: digest(path) for name, path in paths.items()}
        if before != expected_sha256:
            raise ValueError('Caller identity mismatch.')
        if paths['parent_request'].stat().st_size > 2 * 1024**2 or paths['mastering_receipt'].stat().st_size > 2 * 1024**2:
            raise ValueError('Bounded JSON files required.')
        parent = json.loads(paths['parent_request'].read_bytes())
        receipt = json.loads(paths['mastering_receipt'].read_bytes())
        engine_inventory = published_engine(engine_repository)
        evidence['engine_source_sha256'] = engine_inventory; evidence['engine_commit'] = ENGINE_COMMIT
        observer, reviewer_inventory = published_reviewer(reviewer_repository)
        evidence['reviewer_commit'] = REVIEWER_COMMIT; evidence['reviewer_source_sha256'] = reviewer_inventory
        evidence['caller_file_sha256'] = before
        fresh_parent = observer.review_saved_intro(**parent)
        evidence['fresh_parent_review'] = fresh_parent
        result['uncertain_dimensions'] = fresh_parent.get('uncertain_dimensions', [])
        if fresh_parent.get('technical_contract_passed') is not True:
            reasons.append('fresh_parent_technical_review_not_passed')
            result.update(status='hard_fail', technical_classification='hard_fail')
            return result
        parent_path = Path(parent['full']).resolve(strict=True)
        actual_parent_hash = digest(parent_path)
        gain = receipt_binding(actual_parent_hash, before['master'], before['encoded'], receipt)
        pcm = compare_master_pcm(parent_path, paths['master'], gain)
        evidence['complete_master_pcm_comparison'] = pcm
        if pcm['status'] != 'passed_two_stage_rounding_equivalence':
            reasons.append('master_pcm_does_not_equal_second_stage_declared_gain')
        if reasons:
            result.update(status='hard_fail', technical_classification='hard_fail')
            return result
        header = sf.info(paths['master'])
        wav_levels = loudness(paths['master'], header.duration)
        encoded_duration = _meter_duration(paths['encoded'], header.duration)
        encoded_levels = loudness(paths['encoded'], encoded_duration)
        decoded = decoded_peak(paths['encoded'])
        handoff = audit_intro_handoff(paths['master'], sf.info(parent['intro']).frames)
        evidence.update(fresh_master_full_levels=wav_levels, fresh_encoded_full_levels=encoded_levels,
                        fresh_encoded_complete_sample_peak=decoded, fresh_master_handoff=handoff)
        for name, meter in (('master', wav_levels), ('encoded', encoded_levels)):
            peak = meter.get('true_peak_dbfs')
            if type(peak) not in (int, float) or not math.isfinite(peak):
                raise ValueError('Complete fresh true peak unavailable: ' + name)
            if peak > -3.1:
                reasons.append(name + '_fresh_true_peak_above_minus3_guard')
        if (decoded['frames'], decoded['sample_rate_hz'], decoded['channels']) != (header.frames, header.samplerate, header.channels):
            reasons.append('encoded_complete_geometry_mismatch')
        sample_peak = decoded.get('sample_peak_dbfs')
        if type(sample_peak) not in (int, float) or not math.isfinite(sample_peak) or sample_peak > -3.1:
            reasons.append('decoded_complete_sample_peak_above_minus3_guard')
        if handoff.get('status') != 'passed_engineering_policy':
            reasons.append('fresh_master_handoff_policy_not_passed')
        if any(digest(path) != before[name] for name, path in paths.items()) or digest(parent_path) != actual_parent_hash:
            reasons.append('chain_files_changed_during_review')
        if published_engine(engine_repository) != engine_inventory or published_reviewer(reviewer_repository)[1] != reviewer_inventory:
            reasons.append('review_code_changed_during_review')
        if reasons:
            result.update(status='hard_fail', technical_classification='hard_fail')
        else:
            result.update(technical_classification='technical_pass', technical_contract_passed=True)
        # The inherited musical hold deliberately survives even a physical pass.
        result['limitations'] = ['Two distinct FLOAT32 rounding stages verified on complete saved files.',
                                 'Peak and continuity compliance do not certify musical taste, vocals, codec fidelity or timing.',
                                 'The parent reviewer remains unqualified for professional musical approval.']
        return result
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, subprocess.SubprocessError) as error:
        reasons.append('chain_input_identity_or_measurement_failure')
        evidence['error'] = str(error)
        result.update(status='hard_fail', technical_classification='hard_fail')
        return result


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--request', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); request = Path(args.request); output = Path(args.output)
    if request.stat().st_size > 2 * 1024**2 or output.exists():
        raise ValueError('Bounded request and fresh output required.')
    result = review_mastered_chain(**json.loads(request.read_bytes()))
    result['wrapper_implementation_sha256'] = digest(Path(__file__))
    result['caller_request_sha256'] = digest(request)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False); stream.write('\n')


if __name__ == '__main__':
    main()
