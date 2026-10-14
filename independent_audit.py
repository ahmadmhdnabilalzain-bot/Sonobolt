"""Independent offline saved-WAV review; no production assembly imports.

Only physical construction contracts are assessed. Boundary measures do not
certify musical phrasing, voice absence, perceived smoothness or professional
quality. Audio reads use at most 16,384 frames per call.
"""
from contextlib import ExitStack
import hashlib
import math
from pathlib import Path

import numpy as np
import soundfile as sf

BLOCK = 16384


def _identity(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(BLOCK):
            digest.update(chunk)
    return digest.hexdigest()


def _integer(value, low, high):
    return type(value) is int and low <= value <= high


def _hash_pcm(samples, digest):
    digest.update(samples.astype('<f4', copy=False).tobytes(order='C'))


def _comparison(first, second, first_start, second_start, count):
    first.seek(first_start)
    second.seek(second_start)
    a_hash, b_hash = hashlib.sha256(), hashlib.sha256()
    equal = True
    remaining = count
    while remaining:
        size = min(BLOCK, remaining)
        a = first.read(size, dtype='float32', always_2d=True)
        b = second.read(size, dtype='float32', always_2d=True)
        if a.shape != (size, 2) or b.shape != (size, 2):
            raise ValueError('Truncated saved PCM span.')
        equal = equal and np.array_equal(a, b)
        _hash_pcm(a, a_hash)
        _hash_pcm(b, b_hash)
        remaining -= size
    return equal and a_hash.hexdigest() == b_hash.hexdigest(), a_hash.hexdigest(), b_hash.hexdigest()


def _constant_gain_comparison(canonical, saved, source_start, saved_start, count, gain):
    """Independent sample algebra, not a call into the production gain code."""
    canonical.seek(source_start)
    saved.seek(saved_start)
    original_hash, expected_hash, actual_hash = (hashlib.sha256() for _ in range(3))
    gained_equal = True
    remaining = count
    while remaining:
        size = min(BLOCK, remaining)
        original = canonical.read(size, dtype='float32', always_2d=True)
        actual = saved.read(size, dtype='float32', always_2d=True)
        if original.shape != (size, 2) or actual.shape != (size, 2):
            raise ValueError('Truncated saved constant-gain body span.')
        expected = (original.astype(np.float64) * gain).astype(np.float32)
        gained_equal = gained_equal and np.array_equal(expected, actual)
        _hash_pcm(original, original_hash)
        _hash_pcm(expected, expected_hash)
        _hash_pcm(actual, actual_hash)
        remaining -= size
    original_digest, expected_digest, actual_digest = (
        value.hexdigest() for value in (original_hash, expected_hash, actual_hash))
    return (gained_equal and expected_digest == actual_digest,
            original_digest == actual_digest, original_digest, expected_digest, actual_digest)


def _rms(reader, first, last):
    if first >= last:
        return None
    reader.seek(first)
    energy, count = 0., 0
    remaining = last-first
    while remaining:
        size = min(BLOCK, remaining)
        pcm = reader.read(size, dtype='float64', always_2d=True)
        if pcm.shape != (size, 2):
            raise ValueError('Truncated boundary PCM.')
        energy += float(np.sum(pcm * pcm))
        count += pcm.size
        remaining -= size
    return 20 * math.log10(max(1e-8, math.sqrt(energy/count)))


def _boundary(reader, frame):
    if not 0 < frame < reader.frames:
        return {'frame': frame, 'status': 'outside_saved_audio'}
    reader.seek(frame-1)
    pair = reader.read(2, dtype='float64', always_2d=True)
    jump = pair[1]-pair[0]
    width = max(1, round(.05 * reader.samplerate))
    return {'frame': frame, 'status': 'measured', 'context_seconds': .05,
            'sample_jump_per_channel': jump.tolist(),
            'sample_jump_rms': float(np.sqrt(np.mean(jump*jump))),
            'left_window_start_frame': max(0, frame-width),
            'right_window_end_frame': min(reader.frames, frame+width),
            'left_rms_dbfs': _rms(reader, max(0,frame-width), frame),
            'right_rms_dbfs': _rms(reader, frame, min(reader.frames,frame+width))}


def audit_intro(full_path, intro_path, canonical_path, cue_source_frame,
                phrase_frames, final_bar_start_frame, *, body_gain_linear=1):
    """Review actual WAV bytes independently of planner/renderer result claims."""
    reasons, evidence = [], {}
    result = {'status': 'failed', 'technical_contract_passed': False,
              'professional_qualified': False, 'voice_absence_established': False,
              'reasons': reasons, 'evidence': evidence,
              'limitations': ['Musical bar labels and cue identity are supplied, not independently certified.',
                              'Boundary measurements do not establish perceived smoothness or taste.',
                              'Voice absence and source separation accuracy are not established.',
                              'PCM identity concerns decoded FLOAT32 sample bytes.',
                              'A declared common attenuation permits exact gained-body equivalence, not original-body bit identity.',
                              'This audit checks the saved body transform; full-output gain association and true peak require their separate source-bound measurements.']}
    try:
        if (type(body_gain_linear) not in (int, float)
                or not math.isfinite(body_gain_linear) or not 0 < body_gain_linear <= 1):
            reasons.append('invalid_body_gain')
            return result
        gain = float(body_gain_linear)
        evidence['body_gain_linear'] = gain
        paths = {name: Path(path).resolve(strict=True) for name, path in
                 (('full',full_path),('intro',intro_path),('canonical',canonical_path))}
        before = {name: _identity(path) for name,path in paths.items()}
        evidence['file_sha256'] = before
        with ExitStack() as stack:
            readers = {name: stack.enter_context(sf.SoundFile(path)) for name,path in paths.items()}
            headers = {name: {'frames': r.frames, 'sample_rate_hz': r.samplerate,
                              'channels': r.channels, 'subtype': r.subtype, 'format': r.format}
                       for name,r in readers.items()}
            evidence['headers'] = headers
            full, intro, canonical = (readers[name] for name in ('full','intro','canonical'))
            if any(r.format not in ('WAV','WAVEX') or r.channels != 2
                   or not 8000 <= r.samplerate <= 192000
                   or not 0 < r.frames/r.samplerate <= 1800 for r in readers.values()):
                reasons.append('unsupported_saved_geometry')
            if any(r.samplerate != full.samplerate for r in readers.values()):
                reasons.append('sample_rate_mismatch')
            if full.subtype != 'FLOAT' or intro.subtype != 'FLOAT':
                reasons.append('saved_output_not_float32_wav')
            if not _integer(cue_source_frame,0,canonical.frames-1):
                reasons.append('invalid_source_cue')
            if not _integer(phrase_frames,1,intro.frames//2) or intro.frames != 2*phrase_frames:
                reasons.append('invalid_intro_phrase_span')
            if (not _integer(final_bar_start_frame,1,intro.frames-1)
                    or type(phrase_frames) is not int or final_bar_start_frame <= phrase_frames):
                reasons.append('invalid_final_bar_span')
            if reasons:
                return result
            evidence.update(full_frames=full.frames, intro_frames=intro.frames,
                            canonical_frames=canonical.frames,
                            cue_source_frame=cue_source_frame, cue_output_frame=intro.frames)
            nonfinite = []
            for name,reader in readers.items():
                reader.seek(0)
                for block in reader.blocks(blocksize=BLOCK,dtype='float32',always_2d=True):
                    if not np.isfinite(block).all():
                        nonfinite.append(name)
                        break
            evidence['nonfinite_sources'] = nonfinite
            if nonfinite:
                reasons.append('nonfinite_pcm')
            expected = intro.frames+canonical.frames-cue_source_frame
            if full.frames != expected:
                reasons.append('full_frame_count_mismatch')
            prefix_equal = False
            body_equal = False
            original_identity = False
            if full.frames >= intro.frames:
                prefix_equal, _, _ = _comparison(intro,full,0,0,intro.frames)
            evidence['intro_matches_full_prefix'] = prefix_equal
            if not prefix_equal:
                reasons.append('intro_prefix_mismatch')
            if full.frames == expected:
                body_equal, original_identity, original_hash, gained_hash, saved_hash = _constant_gain_comparison(
                    canonical, full, cue_source_frame, intro.frames, canonical.frames-cue_source_frame, gain)
                evidence.update(source_body_pcm_sha256=original_hash,
                                expected_gained_body_pcm_sha256=gained_hash,
                                saved_body_pcm_sha256=saved_hash)
            evidence['post_cue_float32_pcm_identity'] = original_identity
            evidence['body_uniform_gain_equivalence'] = body_equal
            if not body_equal:
                reasons.append('post_cue_body_mismatch')
            # Comparing spans in the same SoundFile requires two independent cursors.
            with sf.SoundFile(paths['intro']) as second:
                repeated, _, _ = _comparison(intro,second,0,phrase_frames,
                                             final_bar_start_frame-phrase_frames)
            evidence['repeated_pre_effect_pcm_identity'] = repeated
            if not repeated:
                reasons.append('repeat_phrase_mismatch')
            evidence['boundaries'] = {'repeat_seam': _boundary(full,phrase_frames),
                                      'cue': _boundary(full,intro.frames)} if not nonfinite else {}
        if any(_identity(paths[name]) != digest for name,digest in before.items()):
            reasons.append('saved_file_changed_during_audit')
        result['technical_contract_passed'] = not reasons
        result['status'] = 'technical_contract_passed' if not reasons else 'failed'
        return result
    except (OSError, ValueError, RuntimeError, TypeError, OverflowError) as error:
        reasons.append('audit_input_error')
        evidence['input_error'] = str(error)
        return result
