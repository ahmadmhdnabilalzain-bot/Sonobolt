"""Standalone saved DRUMS+OTHER loop; supplied case estimates, no detectors."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import soundfile as sf
from djai.intro_audio import (restrain_accompaniment, assemble_prefix,
    fade_melody_preroll, source_drum_sweep, apply_uniform_output_gain)
from djai.intro_preparation import match_intro_levels, audit_intro_handoff
from djai.quality import master_peak_copy, loudness

SPEC = Path(__file__).with_name('SOURCE.json')
RATE = 44100
ROLES = ('source', 'drums', 'other')


def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pcm_hash(pcm):
    return hashlib.sha256(np.asarray(pcm, dtype='<f4').tobytes(order='C')).hexdigest()


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def pcm(value):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float32
            or value.ndim != 2 or value.shape[1] != 2 or not len(value)
            or not np.isfinite(value).all() or np.max(np.abs(value)) > 1e6):
        raise ValueError('invalid_native_PCM')
    return value


def offsets_valid(offsets, frames):
    if (not isinstance(offsets, (list, tuple)) or len(offsets) not in (5, 9)
            or any(type(x) is not int for x in offsets) or offsets[0] != 0
            or offsets[-1] != frames or any(b <= a for a, b in zip(offsets, offsets[1:]))):
        raise ValueError('invalid_bar_offsets')
    widths = np.diff(offsets).astype(np.float64)
    return bool(np.max(np.abs(widths/np.median(widths)-1)) <= .03)


def pair_intro(drums, other, rate, offsets):
    """Ordinary input-only pair kernel: one stable8 or a repeated stable4."""
    pcm(drums); pcm(other)
    if drums.shape != other.shape or type(rate) is not int or not 8000 <= rate <= 192000:
        raise ValueError('pair_geometry_mismatch')
    stable = offsets_valid(offsets, len(drums))
    if len(offsets) == 9 and stable:
        count, repeat, mode = len(drums), 1, 'single_supplied_stable_eight_bar_phrase'
    else:
        count = offsets[4]
        if not offsets_valid(offsets[:5], count):
            raise ValueError('no_stable_four_bar_donor')
        repeat, mode = 2, 'four_bar_phrase_repeated_twice'
    d, o = drums[:count], other[:count]
    quiet, treatment = restrain_accompaniment(o, d, rate)
    phrase = (d.astype(np.float64)+quiet.astype(np.float64)).astype(np.float32)
    base = np.concatenate([phrase]*repeat)
    selected = list(offsets[:9] if repeat == 1 else offsets[:5])
    last_width = selected[-1]-selected[-2]
    return base, {'method': mode, 'input_roles': ['drums', 'other'], 'no_placeholder_stems': True,
        'intro_frames': len(base), 'final_bar_start_frame': len(base)-last_width,
        'selected_source_bar_offsets_frames': selected, 'geometric_width_tolerance_fraction': .03,
        'eight_bar_donor_geometrically_stable': stable if len(offsets) == 9 else None,
        'repeat_sample_identity': bool(np.array_equal(base[:count], base[count:])) if repeat == 2 else None,
        'accompaniment_treatment': treatment, 'drum_gain_linear_before_level_match': 1.,
        'source_hit_positions_preserved': True, 'musical_bar_authority': 'supplied_estimate_not_detector'}


def fit_whoosh(whoosh, rate, output_frames, final_bar):
    """Nonrhythmic duration fit; never infer source tempo from length."""
    pcm(whoosh)
    if (type(rate) is not int or not 8000 <= rate <= 192000
            or type(output_frames) is not int or not 0 <= final_bar < output_frames
            or output_frames-final_bar < 2):
        raise ValueError('invalid_effect_clock')
    from scipy.signal import resample
    width = output_frames-final_bar
    fitted = resample(whoosh.astype(np.float64), width, axis=0)
    fitted *= np.sin(np.linspace(0., np.pi, width))[:, None]**2
    peak = float(np.max(np.abs(fitted), initial=0))
    if not math.isfinite(peak) or peak <= 1e-12:
        raise ValueError('silent_or_invalid_whoosh')
    gain = min(1., .025/peak)
    effect = np.zeros((output_frames, 2), dtype=np.float32)
    effect[final_bar:] = (fitted*gain).astype(np.float32)
    effect[final_bar] = effect[-1] = 0
    return effect, {'method': 'nonrhythmic_Fourier_duration_resample_then_sine_squared_envelope',
        'source_BPM': None, 'beatlocked_roll_activated': False, 'source_rate_hz': rate,
        'source_frames': len(whoosh), 'target_frames': width, 'gain_linear': gain,
        'sample_peak_limit_before_intro_level_match': .025,
        'pitch_and_duration_changed': True, 'effect_only_final_bar': True}


def join_pair(base, effect, source, other, cue, final_bar, protected_tail):
    pcm(base); pcm(effect); pcm(source); pcm(other)
    if (source.shape != other.shape or base.shape != effect.shape or type(cue) is not int
            or not 0 < cue < len(source) or type(final_bar) is not int
            or not 0 <= final_bar < len(base)):
        raise ValueError('join_geometry_mismatch')
    width = len(base)-final_bar
    if cue < width:
        raise ValueError('source_pickup_unavailable')
    pickup, melody = fade_melody_preroll(source[cue-width:cue], other[cue-width:cue], RATE,
                                        protected_tail_frames=protected_tail)
    prefix, junction = assemble_prefix(base, effect, pickup, final_bar, base_fade_frames=width)
    output = np.concatenate((prefix, source[cue:]))
    if not np.array_equal(output[len(base):], source[cue:]):
        raise ValueError('original_body_changed')
    junction.update(source_cue_frame=cue, source_preroll_start_frame=cue-width,
        melody_entry=melody, original_mix_pickup_separate_from_two_stem_base=True,
        post_cue_PCM_identity_before_uniform_gain=True,
        source_body_PCM_sha256=pcm_hash(source[cue:]),
        joined_body_PCM_sha256=pcm_hash(output[len(base):]),
        source_original_last_protected_pickup_exact=bool(np.array_equal(prefix[-protected_tail:],
            source[cue-protected_tail:cue])) if protected_tail else None)
    # The outgoing fade/effect end at zero, so the last protected sample is the original.
    return output, junction


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def validate_urls(urls):
    if not isinstance(urls, dict) or set(urls) != set(ROLES):
        raise ValueError('three_input_URL_roles_required')
    parsed = {}
    for role in ROLES:
        url = urls[role]
        if not isinstance(url, str) or '\x00' in url:
            raise ValueError('invalid_input_URL')
        item = urllib.parse.urlsplit(url)
        if item.scheme != 'https' or item.netloc != 'de2.mvsep.com' or item.fragment:
            raise ValueError('unapproved_input_URL_origin_or_job')
        query = urllib.parse.parse_qs(item.query, strict_parsing=True)
        if set(query)-{'dl'} or any(len(v) != 1 for v in query.values()):
            raise ValueError('unapproved_input_URL_query')
        parsed[role] = item
    match = re.fullmatch(r'/storage/temp/([0-9a-f]{2})/(\d{14}-([0-9a-f]{10})-[A-Za-z0-9_-]+)\.mp3', parsed['source'].path)
    if not match or match[1] != match[3][:2]:
        raise ValueError('unapproved_input_URL_path')
    for role in ('drums', 'other'):
        expected = '/storage/processed/'+match[1]+'/'+match[2]+'_bs6stem_mt_0_'+role+'.mp3'
        if parsed[role].path != expected:
            raise ValueError('stem_input_URL_job_or_role_mismatch')
    return urls


def download(url, path, *, cap, expected_bytes=None, expected_sha=None):
    opener = urllib.request.build_opener(NoRedirect)
    request = urllib.request.Request(url, headers={'Accept-Encoding': 'identity', 'User-Agent': 'DJAI-saved-stem-intro/1'})
    with opener.open(request, timeout=60) as response, Path(path).open('xb') as target:
        if response.status != 200 or response.headers.get('Content-Encoding', 'identity') != 'identity':
            raise ValueError('HTTP_body_status_or_encoding')
        size = 0
        while block := response.read(65536):
            size += len(block)
            if size > cap:
                raise ValueError('HTTP_body_byte_limit')
            target.write(block)
    digest = file_hash(path)
    if (not size or expected_bytes is not None and size != expected_bytes
            or expected_sha is not None and digest != expected_sha):
        raise ValueError('download_identity_mismatch')
    return {'bytes': size, 'sha256': digest}


def decode_native(path, destination):
    probe = subprocess.run(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe',
        '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate,channels', '-of', 'json', str(path)],
        capture_output=True, timeout=30, check=True)
    streams = json.loads(probe.stdout)['streams']
    if len(streams) != 1 or (int(streams[0]['sample_rate']), streams[0]['channels']) != (RATE, 2):
        raise ValueError('input_native_rate_or_channels_mismatch')
    subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-v', 'error', '-xerror',
        '-protocol_whitelist', 'file,pipe', '-i', str(path), '-map', '0:a:0', '-vn',
        '-map_metadata', '-1', '-c:a', 'pcm_f32le', '-n', str(destination)],
        capture_output=True, timeout=180, check=True)
    value, rate = sf.read(destination, dtype='float32', always_2d=True)
    if rate != RATE or len(value) != 7827840:
        raise ValueError('input_decoded_frames_mismatch_no_crop_or_pad')
    return pcm(value)


def source_check():
    spec = json.loads(SPEC.read_text(encoding='utf-8'))
    repo = Path(__file__).resolve().parents[2]
    for relative, expected in spec['reused_files'].items():
        path = repo/relative
        if file_hash(path) != expected['sha256'] or path.stat().st_size != expected['bytes']:
            raise ValueError('reused_source_changed')
    return spec


def verify_release(source, saved, intro_frames, cue, gain):
    pcm(saved)
    expected = apply_uniform_output_gain(source[cue:], gain, allow_boost=True)
    body = saved[intro_frames:]
    if not np.array_equal(expected, body):
        raise ValueError('released_original_body_gain_equivalence_failed')
    peak = float(np.max(np.abs(saved)))
    if peak > 10**(-3/20):
        raise ValueError('released_sample_peak_above_minus3')
    return {'body_gain_linear': gain, 'body_expected_PCM_sha256': pcm_hash(expected),
        'body_saved_PCM_sha256': pcm_hash(body), 'every_body_frame_verified': True,
        'inserted_gap_frames': 0, 'sample_peak': peak}


def render(root, effect_name):
    spec = source_check()
    urls = json.loads(os.environ['DJAI_MVSEP_INTRO_INPUTS'])
    validate_urls(urls)
    inputs, export = root/'inputs', root/'export'
    inputs.mkdir(); export.mkdir()
    identities, arrays = {}, {}
    for role in ROLES:
        path = inputs/(role+'.mp3')
        identities[role] = download(urls[role], path, cap=20*1024**2,
            expected_sha=spec['source_mp3_sha256'] if role == 'source' else None)
        arrays[role] = decode_native(path, root/(role+'-decoded.wav'))
    source, drums, other = (arrays[k] for k in ('source', 'drums', 'other'))
    start, end = spec['donor_source_frames']
    base, construction = pair_intro(drums[start:end], other[start:end], RATE, spec['donor_bar_offsets_frames'])
    final_bar = construction['final_bar_start_frame']
    if (len(base), final_bar) != (862596, 754992):
        raise ValueError('case_estimated_intro_clock_mismatch')
    if effect_name == 'whoosh':
        sweep = inputs/'sweep.wav'
        identities['sweep'] = download(spec['sweep']['url'], sweep, cap=1024**2, expected_bytes=299762)
        whoosh, sweep_rate = sf.read(sweep, dtype='float32', always_2d=True)
        if sweep_rate != 48000 or sf.info(sweep).subtype != 'PCM_24':
            raise ValueError('CC0_sweep_geometry_mismatch')
        effect, effect_info = fit_whoosh(whoosh, sweep_rate, len(base), final_bar)
    elif effect_name == 'source_drums':
        effect, effect_info = source_drum_sweep(drums[start:end], RATE, len(base), final_bar)
    else:
        raise ValueError('unknown_transition_effect')
    cue = spec['cue_source_frame']
    base, effect, levels = match_intro_levels(base, effect, source[cue:cue+(end-start)], RATE,
                                             defer_output_headroom=True)
    raw, junction = join_pair(base, effect, source, other, cue, final_bar, 26901)
    raw_path = root/'unmastered.wav'
    sf.write(raw_path, raw, RATE, subtype='FLOAT')
    mastering = master_peak_copy(raw_path, root/'master', ceiling_dbfs=-3., export_mp3=True,
                                 normalize_peak=True)
    shutil.copyfile(mastering['wav_path'], export/'full.wav')
    shutil.copyfile(mastering['mp3_path'], export/'full.mp3')
    saved, saved_rate = sf.read(export/'full.wav', dtype='float32', always_2d=True)
    if saved_rate != RATE:
        raise ValueError('saved_native_clock_changed')
    verification = verify_release(source, saved, len(base), cue, mastering['applied_gain_linear'])
    handoff = audit_intro_handoff(export/'full.wav', len(base))
    if handoff['status'] != 'passed_engineering_policy':
        raise ValueError('saved_handoff_exceeds_existing_3LU_policy')
    for name, value in [('intro.wav', saved[:len(base)]), ('preview.wav', saved[:45*RATE])]:
        sf.write(export/name, value, RATE, subtype='FLOAT')
    exports = {}
    for name in ('full.wav', 'full.mp3', 'intro.wav', 'preview.wav'):
        path = export/name
        header = sf.info(path)
        meter = loudness(path, header.duration)
        if type(meter.get('true_peak_dbfs')) not in (int, float) or meter['true_peak_dbfs'] > -3.:
            raise ValueError('derivative_true_peak_ceiling_failed')
        exports[name] = {'sha256': file_hash(path), 'bytes': path.stat().st_size,
            'frames': header.frames, 'rate': header.samplerate, 'channels': header.channels,
            'meter': meter}
    if (exports['full.wav']['sha256'] != mastering['output_sha256']['mastered.wav']
            or exports['full.mp3']['sha256'] != mastering['output_sha256']['mastered.mp3']):
        raise ValueError('mastered_export_identity_changed')
    for role in ROLES:
        if file_hash(inputs/(role+'.mp3')) != identities[role]['sha256']:
            raise ValueError('original_download_changed')
    result = {'schema': 'saved-two-stem-intro-case-v1', 'status': 'rendered_engineering_candidate',
        'published_musical_quality': False, 'input_encoding': 'current_MVSEP_320kbps_MP3_not_lossless',
        'inputs': identities, 'construction': construction, 'effect': effect_info, 'levels': levels,
        'junction': junction, 'body_verification': verification, 'mastering': mastering,
        'handoff': handoff, 'exports': exports, 'sample_rate_hz': RATE,
        'cue_source_frame': cue, 'cue_output_frame': len(base), 'source_frames': len(source),
        'output_frames': len(saved), 'cue_grid_authority': 'prior_human_accepted_case_estimates_reused',
        'automatic_cue_or_grid_solved': False, 'vocal_absence_established': False,
        'limitations': ['Baseline is DRUMS+OTHER; separate original fullmix pickup enters final bar.',
            'Stem leakage, musical coherence and transition taste require listening.',
            'OTHER is broad accompaniment; midband treatment is not instrument isolation.',
            'No bass placeholder or four-stem production report was manufactured.',
            'WAV preserves decoded source body under one constant gain; MP3 is lossy.']}
    write_json(export/'RESULT.json', result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('source', 'render'), default='render')
    parser.add_argument('--work-root', type=Path)
    parser.add_argument('--effect', choices=('whoosh', 'source_drums'), default='whoosh')
    args = parser.parse_args()
    if args.mode == 'source':
        source_check()
        print(json.dumps({'status': 'source_identity_checked_no_audio'}))
        return 0
    root = args.work_root.absolute()
    root.mkdir(parents=True, exist_ok=False)
    try:
        render(root, args.effect)
        print(json.dumps({'status': 'rendered_engineering_candidate'}))
        return 0
    except BaseException as error:
        # Never expose URLs, provider responses, secrets or exception strings.
        write_json(root/'FAILED.json', {'status': 'failed', 'exception_type': type(error).__name__,
            'HTTP_status': error.code if isinstance(error, urllib.error.HTTPError) else None,
            'musical_acceptance': False})
        print(json.dumps({'status': 'failed', 'exception_type': type(error).__name__}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
