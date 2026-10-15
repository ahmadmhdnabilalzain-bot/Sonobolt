"""Explicit, supervised source-derived intro preparation; no APIs or uploads."""
from copy import deepcopy
from pathlib import Path, PurePosixPath, PureWindowsPath
from collections import Counter
import hashlib
import json
import math
import time
import uuid
import tempfile
import os

import numpy as np
import soundfile as sf

from .cache import file_hash, atomic_json
from .intro_audio import make_intro, assemble_prefix, fade_melody_preroll, apply_uniform_output_gain
from .intro_selection import select_intro


def _read(path):
    path = Path(path).resolve(strict=True)
    if path.stat().st_size > 16 * 1024**2:
        raise ValueError('Intro evidence exceeds the 16 MiB input limit.')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate evidence key.')
            result[key] = value
        return result
    result = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs,
                        parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite evidence.')))
    if not isinstance(result, dict):
        raise ValueError('Intro evidence must be a JSON object.')
    return result


def grid_from_report(report, rate):
    """Use actual estimated downbeats; never manufacture bars from BPM alone."""
    rhythm = report.get('analysis', {}).get('rhythm', {})
    source_hash = report.get('source', {}).get('sha256')
    beats, bars = rhythm.get('beats_seconds', []), rhythm.get('downbeats_seconds', [])
    unsupported = {'status': 'unsupported', 'source_sha256': source_hash,
                   'reason': 'Supported estimated beat/downbeat phase is unavailable.'}
    if (rhythm.get('status') != 'estimated' or type(rate) is not int
            or not 8000 <= rate <= 192000 or not isinstance(beats, list)
            or not isinstance(bars, list) or len(beats) < 9 or len(bars) < 5):
        return unsupported
    for values in (beats, bars):
        if (any(type(v) not in (float, int) or not math.isfinite(v) or v < 0 for v in values)
                or any(a >= b for a, b in zip(values, values[1:]))):
            return unsupported
    beat_array = np.asarray(beats)
    coverage = rhythm.get('coverage_seconds')
    if coverage is not None:
        duration = report.get('source', {}).get('duration_seconds')
        if (not isinstance(coverage, list) or len(coverage) != 2 or coverage[0] != 0
                or any(type(v) not in (float, int) or not math.isfinite(v) for v in coverage)
                or type(duration) not in (float, int) or not math.isfinite(duration)
                or not 0 < coverage[1] <= duration
                or any(value > coverage[1] for value in beats+bars)):
            return unsupported
    period = float(np.median(np.diff(beat_array)))
    positions = []
    for bar in bars:
        index = int(np.searchsorted(beat_array, bar))
        choices = [i for i in (index-1, index) if 0 <= i < len(beats)]
        closest = min(choices, key=lambda i: abs(beats[i]-bar))
        if abs(beats[closest]-bar) > max(1/rate, period*.03):
            return unsupported
        positions.append(closest)
    if any(a >= b for a, b in zip(positions, positions[1:])):
        return unsupported
    intervals = [b-a for a, b in zip(positions, positions[1:])]
    meter, count = Counter(intervals).most_common(1)[0]
    if not 2 <= meter <= 7:
        return unsupported
    pruning = None
    if count/len(intervals) < .8:
        # Occasional extra mid-bar predictions can disrupt adjacent spacing
        # while most observed anchors still agree on one counted phase.
        # Keep only actual observations; missing downbeats are never filled.
        phase, support = Counter(index % meter for index in positions).most_common(1)[0]
        if support/len(positions) < .8:
            return unsupported
        retained = [index for index in positions if index % meter == phase]
        spans = [b-a for a, b in zip(retained, retained[1:])]
        regular = sum(span == meter for span in spans)
        consecutive = any(retained[i:i+5] == list(range(retained[i], retained[i]+4*meter+1, meter))
                          for i in range(len(retained)-4))
        if not spans or regular/len(spans) < .8 or not consecutive:
            return unsupported
        pruning = {'retained_indices': retained,
                   'rejected_indices': [index for index in positions if index % meter != phase],
                   'observed_phase_support_fraction': support/len(positions),
                   'policy_support_fraction': .8, 'beat_index_phase': phase,
                   'retained_spacing_support_fraction': regular/len(spans),
                   'limitations': ['Support fractions are engineering admission evidence, not probabilities.',
                                   'No missing beat or downbeat is synthesized.',
                                   'Local donor and vocal-cue support still require separate checks.',
                                   'The retained bar phase remains an unqualified model hypothesis.']}
        positions = retained
    result = {'status': 'estimated', 'source_sha256': source_hash,
            'sample_rate_hz': rate, 'beats_per_bar': meter,
            'beat_frames': [round(v*rate) for v in beats],
            'downbeat_indices': positions, 'time_origin_seconds': 0,
            'method': 'dominant spacing between estimated downbeats on the reported beat grid',
            'meter_qualified': False}
    if pruning is not None:
        result['phase_pruning'] = pruning
        result['method'] = 'observed dominant beat-index phase pruning; no invented downbeats'
    if coverage is not None:
        result['coverage_seconds'] = coverage
        result['coverage_kind'] = 'bounded_opening_estimate_later_source_unknown'
    return result


def _bound_rhythm_report(report, source):
    identity = file_hash(source)
    if (report.get('status') != 'complete' or report.get('source_sha256') != identity
            or report.get('source', {}).get('sha256') != identity):
        raise ValueError('Rhythm report does not bind the unchanged original source.')
    result_path = Path(report.get('result_path', '')).absolute()
    if (not result_path.is_file() or result_path.resolve(strict=True) != result_path
            or result_path.name != 'intro-rhythm.json'):
        raise ValueError('Rhythm report lacks its owned completed origin.')
    status_path, request_path = result_path.parent/'job-status.json', result_path.parent/'job.json'
    supervision = report.get('supervision')
    if not status_path.is_file() or not request_path.is_file() or not isinstance(supervision, dict):
        raise ValueError('Rhythm report lacks a completed supervisor/request origin.')
    status, request = _read(status_path), _read(request_path)
    implementations = supervision.get('implementation_hashes')
    required = {'intro_rhythm_worker.py', 'models.py', 'audio.py', 'jobs.py', 'intro_preparation.py'}
    if report.get('backend') == 'allinone_opening':
        required.update({'structure_model.py', 'structure_features.py'})
    current = {str(Path(__file__).with_name(name).resolve(strict=True)):
               file_hash(Path(__file__).with_name(name)) for name in required}
    identities = status.get('observed_process_identities')
    raw_hash = supervision.get('worker_result_sha256_before_supervisor_fields')
    resources, limits = status.get('resources'), status.get('limits')
    valid_resources = (isinstance(resources, dict) and isinstance(limits, dict)
        and all(type(resources.get(name)) in (int, float) and math.isfinite(resources[name])
                and resources[name] > 0 for name in ('peak_process_tree_rss_mib', 'elapsed_seconds'))
        and type(limits.get('timeout_seconds')) in (int, float) and 1 <= limits['timeout_seconds'] <= 600
        and type(limits.get('memory_mib')) in (int, float) and 512 <= limits['memory_mib'] <= 3072
        and resources['elapsed_seconds'] <= limits['timeout_seconds']
        and resources['peak_process_tree_rss_mib'] <= limits['memory_mib'])
    valid_observed = (isinstance(identities, list) and bool(identities)
        and all(isinstance(row, dict) and type(row.get('pid')) is int and row['pid'] > 0
                and type(row.get('creation_time')) in (int, float)
                and math.isfinite(row['creation_time']) and row['creation_time'] > 0 for row in identities))
    if (status.get('status') != 'complete' or status.get('cleanup_complete') is not True
            or supervision.get('cleanup_complete') is not True or not valid_observed or not valid_resources
            or report.get('resources') != resources
            or not isinstance(raw_hash, str) or len(raw_hash) != 64
            or any(character not in '0123456789abcdef' for character in raw_hash)
            or status.get('cleanup_state') != 'verified_observed_identities'
            or status.get('containment_mode') != 'observed_pid_birth'
            or supervision.get('containment_mode') != 'observed_pid_birth'
            or status.get('unobserved_descendants_excluded') is not True
            or supervision.get('unobserved_descendants_excluded') is not True
            or status.get('source_sha256') != identity or request.get('source_sha256') != identity
            or request.get('source') != str(source) or request.get('destination') != str(result_path.parent)
            or request.get('producer_module') != 'djai.intro_rhythm_worker'
            or report.get('producer_module') != 'djai.intro_rhythm_worker'
            or request.get('backend', 'beat_this') != report.get('backend')
            or status.get('result_sha256') != file_hash(result_path)
            or _read(result_path) != report
            or status.get('request_sha256') != file_hash(request_path)
            or supervision.get('request_sha256') != file_hash(request_path)
            or status.get('worker_result_sha256_before_supervisor_fields') != supervision.get('worker_result_sha256_before_supervisor_fields')
            or not isinstance(implementations, dict) or status.get('implementation_hashes') != implementations
            or any(implementations.get(path) != expected for path, expected in current.items())):
        raise ValueError('Rhythm origin/request/supervision/current implementation closure differs.')
    from .audio import native_decoded_timeline, probe
    native = native_decoded_timeline(source, expected_sha256=identity)
    if (report.get('source_timeline') != native['source_timeline']
            or status.get('source_header') != probe(source)
            or report.get('source', {}).get('sample_rate_hz') != native['source_timeline']['sample_rate_hz']
            or report.get('source', {}).get('channels') != native['source_timeline']['channels']
            or report.get('source', {}).get('duration_seconds') != native['source_duration_seconds']):
        raise ValueError('Rhythm report native original source clock differs.')
    bindings = report.get('dependencies_sha256', {})
    if not isinstance(bindings, dict):
        raise ValueError('Invalid rhythm dependency bindings.')
    for path, expected in bindings.items():
        if file_hash(Path(path).resolve(strict=True)) != expected:
            raise ValueError('Rhythm report dependency changed.')
    if report.get('backend') == 'beat_this':
        from .models import installed_model
        installed = installed_model()
        if installed is None:
            raise ValueError('Primary rhythm checkpoint is no longer installed.')
        checkpoint, manifest = installed
        checkpoint = Path(checkpoint).resolve(strict=True)
        manifest_path = checkpoint.parent/'manifest.json'
        if (report.get('model') != manifest
                or bindings.get(str(source)) != identity
                or bindings.get(str(checkpoint)) != manifest.get('sha256')
                or bindings.get(str(manifest_path)) != file_hash(manifest_path)
                or file_hash(checkpoint) != manifest.get('sha256')):
            raise ValueError('Primary rhythm checkpoint/manifest closure differs from installed model.')
    if report.get('backend') == 'allinone_opening':
        from .structure_model import installed_structure_model
        current = installed_structure_model()
        if (not bindings or current is None or report.get('model') != current
                or report.get('analysis', {}).get('rhythm', {}).get('coverage_seconds') is None):
            raise ValueError('Independent rhythm model/coverage closure is unavailable.')
    return dict(bindings, **{str(path): file_hash(path) for path in (result_path, status_path, request_path)})


def _independent_rhythm_available():
    import importlib.util
    from .structure_model import installed_structure_model
    return (all(importlib.util.find_spec(name) is not None for name in ('torch', 'allin1_infer', 'madmom_infer'))
            and installed_structure_model() is not None)


def _automatic_rhythm_grid(source, separation_path, output_root, remaining):
    """Keep both backend receipts; fallback admits no unsupported primary anchors."""
    from .jobs import run_worker
    record = _read(separation_path)
    rate = sf.info(record['canonical_path']).samplerate
    primary = run_worker(source, output_root/'analysis', module='djai.intro_rhythm_worker',
                         result_name='intro-rhythm.json', parameters={'producer_module': 'djai.intro_rhythm_worker'},
                         timeout_seconds=remaining(600), memory_mib=3072)
    _bound_rhythm_report(primary, source)
    grid = grid_from_report(primary, rate)
    reports = [{'backend': 'beat_this', 'result_path': primary['result_path'],
                'sha256': file_hash(Path(primary['result_path'])), 'grid_status': grid['status']}]
    selected = 0
    if grid['status'] != 'estimated' and _independent_rhythm_available():
        secondary = run_worker(source, output_root/'analysis', module='djai.intro_rhythm_worker',
                               result_name='intro-rhythm.json', parameters={
                                   'backend': 'allinone_opening',
                                   'producer_module': 'djai.intro_rhythm_worker',
                                   'separation_path': str(Path(separation_path).resolve(strict=True)),
                                   'separation_sha256': file_hash(Path(separation_path))},
                               timeout_seconds=remaining(600), memory_mib=3072)
        _bound_rhythm_report(secondary, source)
        grid = grid_from_report(secondary, rate)
        reports.append({'backend': 'allinone_opening', 'result_path': secondary['result_path'],
                        'sha256': file_hash(Path(secondary['result_path'])), 'grid_status': grid['status']})
        selected = 1
    grid['rhythm_evidence'] = {'reports': reports, 'selected_report_index': selected,
                              'method': 'primary refusal retained; independent observed opening backend fallback',
                              'professional_qualified': False}
    return grid


def _verify_grid_rhythm_evidence(grid, source, info, dependencies):
    evidence = grid.get('rhythm_evidence')
    if evidence is None:
        return
    reports, selected = evidence.get('reports'), evidence.get('selected_report_index')
    if (not isinstance(reports, list) or not 1 <= len(reports) <= 2
            or type(selected) is not int or not 0 <= selected < len(reports)):
        raise ValueError('Invalid source-bound grid report closure.')
    converted = []
    for row in reports:
        path = Path(row['result_path']).resolve(strict=True)
        if file_hash(path) != row['sha256']:
            raise ValueError('Original rhythm backend receipt changed.')
        report = _read(path)
        dependencies.update(_bound_rhythm_report(report, source))
        dependencies[str(path)] = row['sha256']
        converted.append(grid_from_report(report, info.samplerate))
    actual = {key: value for key, value in grid.items() if key != 'rhythm_evidence'}
    if actual != converted[selected]:
        raise ValueError('Selected grid differs from replayed observed rhythm report.')


def _inputs(source, separation_path, grid_path):
    source = Path(source).resolve(strict=True)
    separation_path, grid_path = Path(separation_path).resolve(strict=True), Path(grid_path).resolve(strict=True)
    separation, grid = _read(separation_path), _read(grid_path)
    identity = file_hash(source)
    if separation.get('status') != 'complete' or separation.get('source_sha256') != identity:
        raise ValueError('Separation does not bind the unchanged original recording.')
    if grid.get('source_sha256') != identity:
        raise ValueError('Rhythm evidence belongs to a different original recording.')
    canonical = Path(separation['canonical_path']).resolve(strict=True)
    if file_hash(canonical) != separation.get('canonical_sha256'):
        raise ValueError('Canonical source changed.')
    info = sf.info(canonical)
    if (info.channels != 2 or info.frames != separation.get('canonical_frames')
            or not 8000 <= info.samplerate <= 192000 or not 0 < info.duration <= 1800):
        raise ValueError('Unsupported canonical source geometry.')
    rows = separation.get('stems')
    if not isinstance(rows, list) or len(rows) != 4 or {r.get('name') for r in rows} != {'drums', 'bass', 'other', 'vocals'}:
        raise ValueError('Exactly four aligned broad stems are required.')
    dependencies = {str(source): identity, str(canonical): separation['canonical_sha256'],
                    str(separation_path): file_hash(separation_path), str(grid_path): file_hash(grid_path)}
    _verify_grid_rhythm_evidence(grid, source, info, dependencies)
    stems = {}
    for row in rows:
        path = Path(row['path']).resolve(strict=True)
        if (row.get('time_origin_seconds') != 0 or type(row.get('time_origin_seconds')) not in (int, float)
                or row.get('normalization_applied') is not False
                or (row.get('frames'), row.get('channels'), row.get('sample_rate_hz')) != (info.frames, 2, info.samplerate)):
            raise ValueError('Stem origin, normalization or alignment is invalid.')
        if file_hash(path) != row.get('sha256'):
            raise ValueError('A separated stem changed.')
        header = sf.info(path)
        if (header.frames, header.channels, header.samplerate) != (info.frames, 2, info.samplerate):
            raise ValueError('Actual stem header differs from its declared alignment.')
        dependencies[str(path)] = row['sha256']
        stems[row['name']] = path
    if len(set(stems.values())) != 4 or canonical in stems.values():
        raise ValueError('Canonical source and stems must be distinct files.')
    _verify_canonical_source(source, canonical, info)
    return source, canonical, stems, grid, info, dependencies


def _verify_canonical_source(source, canonical, info):
    """Independently bind reused canonical PCM to the actual original decode."""
    if source == canonical:
        return
    def compare(decoded):
        with sf.SoundFile(decoded) as left, sf.SoundFile(canonical) as right:
            if (left.frames, left.channels, left.samplerate) != (right.frames, right.channels, right.samplerate):
                raise ValueError('Canonical PCM does not match original source geometry.')
            while True:
                a = left.read(16384, dtype='float32', always_2d=True)
                b = right.read(16384, dtype='float32', always_2d=True)
                if not np.array_equal(a, b) or not np.isfinite(a).all():
                    raise ValueError('Canonical PCM does not match original source decode.')
                if not len(a):
                    return
    if source.suffix.lower() == '.wav':
        native = sf.info(source)
        if (native.channels, native.samplerate) == (2, info.samplerate):
            compare(source)
            return
    from .audio import decode_file
    with tempfile.TemporaryDirectory(prefix='djai-intro-source-check-') as folder:
        decoded = Path(folder)/'original.wav'
        decode_file(source, decoded, sample_rate=info.samplerate, channels=2)
        compare(decoded)


def revoke_intro_publication(owned_root, reason):
    """Replace only the owned receipt; retain audio and logs as failed evidence."""
    root = Path(owned_root).absolute()
    if not root.exists():
        return
    if root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError('Cannot revoke an intro through a changed owner directory.')
    receipt = root/'intro.json'
    if receipt.exists() and (receipt.is_symlink() or receipt.resolve(strict=True) != receipt):
        raise ValueError('Cannot revoke an aliased intro receipt.')
    atomic_json(receipt, {'status': 'failed', 'preparation_status': 'failed',
                         'published': False, 'professional_qualified': False,
                         'error': str(reason)[:2000]})


def _verify(dependencies):
    for name, expected in dependencies.items():
        if file_hash(Path(name)) != expected:
            raise ValueError('Intro input changed during preparation.')


def verify_intro_publication(result, owned_root, source_path):
    """Recheck bound inputs and exports after worker exit and before publication."""
    owned_root = Path(owned_root).absolute()
    if owned_root.resolve(strict=True) != owned_root:
        raise ValueError('Intro publication owner became an alias.')
    dependencies = result.get('dependencies_sha256')
    source = Path(source_path).resolve(strict=True)
    if (not isinstance(dependencies, dict) or dependencies.get(str(source)) != result.get('source_sha256')
            or result.get('professional_qualified') is not False
            or result.get('voice_absence_established') is not False):
        raise ValueError('Intro source or qualification authority is invalid.')
    _verify(dependencies)
    state = result.get('preparation_status')
    if state == 'unsupported':
        if 'audio' in result:
            raise ValueError('Unsupported preparation cannot publish audio.')
        return
    if state != 'prepared_experimental':
        raise ValueError('Unsupported intro publication state.')
    anchor_policy = result.get('vocal_anchor_policy', 'corroborated_word_timestamp')
    cue_selection = result.get('selection', {}).get('cue_selection', {})
    activity = cue_selection.get('vocal_activity', {})
    if anchor_policy == 'first_sustained_context_v1':
        _verify_context_anchor(result)
    elif anchor_policy == 'first_sustained_phrase_v1':
        _verify_sustained_anchor(result)
    elif anchor_policy not in ('corroborated_word_timestamp', 'acoustic_phrase_start_v1', 'acoustic_phrase_start_v2'):
        raise ValueError('Unknown published vocal anchor policy.')
    if anchor_policy == 'acoustic_phrase_start_v2':
        _verify_voice_anchor_v2(result)
    if anchor_policy == 'acoustic_phrase_start_v1':
        preservation = result.get('acoustic_anchor_preservation', {})
        word = activity.get('first_word', {})
        first, end, onset = word.get('start_frame'), word.get('end_frame'), activity.get('onset_frame')
        cue, output = result.get('cue_source_frame'), result.get('cue_output_frame')
        if (activity.get('evidence_kind') != 'acoustic_phrase_anchor'
                or activity.get('vocal_anchor_policy') != anchor_policy
                or activity.get('word_onset_tolerance_applied') is not False
                or any(type(v) is not int for v in (first, end, onset, cue, output))
                or not 0 <= first <= onset < end
                or cue_selection.get('vocal_onset_frame') != onset
                or cue_selection.get('source_frame') != cue
                or result['selection'].get('cue_source_frame') != cue):
            raise ValueError('Published acoustic anchor differs from its original word span or source cue.')
        junction = result['junction']
        width = output-result['construction']['final_bar_start_frame']
        frames = _word_span_preroll(result['selection'], cue, width)
        if (preservation.get('policy') != anchor_policy
                or preservation.get('original_first_word_source_span_frames') != [first, end]
                or preservation.get('original_first_word_output_span_frames') != [output+first-cue, output+end-cue]
                or preservation.get('acoustic_onset_source_frame') != onset
                or preservation.get('bar_cue_source_frame') != cue
                or preservation.get('word_span_preroll_frames') != frames
                or preservation.get('source_preroll_start_frame') != max(0, cue-width)
                or junction.get('source_preroll_start_frame') != preservation['source_preroll_start_frame']
                or preservation.get('source_pickup_head_fade_frames') != junction.get('source_pickup_head_fade_frames')
                or preservation.get('protected_tail_frames') != junction.get('melody_entry', {}).get('protected_tail_frames', 0)
                or preservation.get('protected_tail_frames', 0) < frames
                or junction.get('trimmed_preroll_frames') != 0
                or preservation.get('first_word_span_trimmed_or_shifted') is not False
                or preservation.get('pre_roll_voice_presence_or_absence_established') is not False):
            raise ValueError('Published acoustic anchor lost its protected original first-word mapping.')
    elif activity.get('evidence_kind') == 'acoustic_phrase_anchor' or 'acoustic_anchor_preservation' in result:
        raise ValueError('An acoustic anchor cannot be relabeled as the legacy word-onset policy.')
    if anchor_policy != 'acoustic_phrase_start_v2' and (activity.get('evidence_kind') == 'acoustic_voice_anchor_v2'
            or 'acoustic_voice_anchor_preservation_v2' in result):
        raise ValueError('V2 acoustic evidence cannot be relabeled as a legacy policy.')
    if anchor_policy != 'first_sustained_phrase_v1' and (activity.get('evidence_kind') == 'first_sustained_voice_phrase'
            or 'sustained_phrase_preservation_v1' in result):
        raise ValueError('Sustained phrase evidence cannot be relabeled as an older policy.')
    if anchor_policy != 'first_sustained_context_v1' and (activity.get('evidence_kind') == 'first_sustained_context_phrase' or 'sustained_context_preservation_v1' in result):
        raise ValueError('Context entry cannot be relabeled as an older policy.')
    for name, basename in [('full', 'prepared-song.wav'), ('intro', 'intro.wav'), ('preview', 'preview.wav')]:
        path = Path(result['audio'][name]).absolute()
        expected = owned_root/basename
        if path != expected or path.resolve(strict=True) != expected:
            raise ValueError('Intro audio escaped its owned publication directory.')
        if file_hash(path) != result['output_sha256'][basename]:
            raise ValueError('Intro audio changed after rendering.')
    if result.get('headroom_policy') == 'final_peak_minus3_v1':
        policy = result.get('final_peak', {})
        peaks = policy.get('released_peaks', {})
        mastering = policy.get('mastering', {})
        gain = mastering.get('applied_gain_linear')
        if (policy.get('policy') != 'final_peak_minus3_v1'
                or policy.get('true_peak_ceiling_dbfs') != -3.
                or mastering.get('status') != 'passed_engineering_peak_copy'
                or type(gain) not in (int, float) or not math.isfinite(gain) or not 0 < gain <= 1
                or result.get('verification', {}).get('body_gain_linear') != gain
                or mastering.get('output_sha256', {}).get('mastered.wav') != result['output_sha256']['prepared-song.wav']
                or policy.get('derivative_pcm_prefix_identity') is not True):
            raise ValueError('Invalid versioned final intro gain or prefix proof.')
        expected_names = {'prepared-song.wav', 'intro.wav', 'preview.wav'}
        if 'mp3' in result['audio']:
            expected_names.add('prepared-song.mp3')
            path = Path(result['audio']['mp3']).absolute()
            if (path != owned_root/'prepared-song.mp3' or path.resolve(strict=True) != path
                    or file_hash(path) != result['output_sha256']['prepared-song.mp3']):
                raise ValueError('Intro MP3 escaped or changed after peak verification.')
        if set(peaks) != expected_names:
            raise ValueError('Final intro peak proof does not cover every released derivative.')
        for basename, row in peaks.items():
            if (row.get('sha256') != result['output_sha256'][basename]
                    or type(row.get('true_peak_dbfs')) not in (int, float)
                    or not math.isfinite(row['true_peak_dbfs']) or row['true_peak_dbfs'] > -3.
                    or type(row.get('sample_peak_linear')) not in (int, float)
                    or not math.isfinite(row['sample_peak_linear'])
                    or not 0 <= row['sample_peak_linear'] <= 10**(-3/20)):
                raise ValueError('Released intro derivative lacks the final -3 dB peak proof.')
    _verify(dependencies)


class IntroHeadroomError(ValueError):
    """Measured donor gain matching is infeasible; carries actual meter evidence."""
    def __init__(self, message, evidence):
        super().__init__(message)
        self.evidence = evidence


def match_intro_levels(base, effect, body_reference, rate, *, defer_output_headroom=False):
    """Match the first repeated phrase to a source passage with the real EBU meter.

    This is gain matching, not mastering or a musical-energy assessment. Refuse
    unavailable evidence or infeasible headroom instead of clipping the intro.
    """
    from .quality import loudness
    from .intro_audio import _pcm, _frame
    if type(defer_output_headroom) is not bool:
        raise ValueError('Deferred output headroom requires an explicit boolean policy.')
    rate = _frame(rate, 'sample rate', minimum=8000, maximum=192000)
    arrays = [_pcm(x, label) for x, label in ((base, 'intro base'), (effect, 'intro effect'),
                                            (body_reference, 'source reference'))]
    if any(x.dtype != np.float32 for x in arrays) or base.shape != effect.shape:
        raise ValueError('Level matching requires aligned FLOAT32 base/effect and stereo reference.')
    if min(len(base)//2, len(body_reference)) < math.ceil(rate*.4):
        raise ValueError('Level matching needs measurable source and intro windows of at least400ms.')
    ceiling = -1.15
    with tempfile.TemporaryDirectory(prefix='djai-intro-loudness-') as folder:
        def scan(name, pcm):
            path = Path(folder)/(name+'.wav')
            sf.write(path, pcm, rate, subtype='FLOAT')
            return loudness(path, len(pcm)/rate)
        def measured(row):
            if (row.get('status') != 'measured'
                    or any(type(row.get(k)) not in (int, float) or not math.isfinite(row[k])
                           for k in ('integrated_lufs', 'true_peak_dbfs'))):
                raise ValueError('Source/intro loudness or true peak is unavailable.')
            return row
        raw_phrase = measured(scan('raw-phrase', base[:len(base)//2]))
        raw_full = measured(scan('raw-base', base))
        reference = measured(scan('source-reference', body_reference))
        gain_db = reference['integrated_lufs']-raw_phrase['integrated_lufs']
        evidence = {'status': 'unsupported_headroom', 'raw_intro': raw_phrase,
                    'raw_full_intro': raw_full, 'source_reference': reference,
                    'requested_gain_db': gain_db, 'true_peak_ceiling_dbfs': ceiling}
        if not defer_output_headroom and raw_full['true_peak_dbfs']+gain_db > ceiling:
            raise IntroHeadroomError('Requested intro loudness match exceeds supported true-peak headroom.', evidence)
        gain = 10**(gain_db/20)
        matched_base, matched_effect = (x.astype(np.float64)*gain for x in (base, effect))
        if not np.isfinite(matched_base).all() or not np.isfinite(matched_effect).all():
            raise ValueError('Level-matched intro/effect contains nonfinite PCM.')
        if not defer_output_headroom and np.max(np.abs(matched_base+matched_effect), initial=0) >= 1:
            raise IntroHeadroomError('Level-matched intro/effect lacks finite sample headroom.', evidence)
        matched_base, matched_effect = matched_base.astype(np.float32), matched_effect.astype(np.float32)
        matched = measured(scan('matched-phrase', matched_base[:len(base)//2]))
        combined = measured(scan('matched-base-and-effect', matched_base+matched_effect))
        delta = matched['integrated_lufs']-reference['integrated_lufs']
        if abs(delta) > .3:
            raise ValueError('Measured intro level/headroom failed the publication policy.')
        if not defer_output_headroom and combined['true_peak_dbfs'] > -1.1:
            evidence.update(matched_intro=matched, combined_intro_effect=combined)
            raise IntroHeadroomError('Measured intro/effect exceeds the supported true-peak headroom.', evidence)
    return matched_base, matched_effect, {
        'status': 'matched_pending_uniform_output_headroom' if defer_output_headroom else 'matched',
        'method': 'ffmpeg_ebu_phrase_reference_single_intro_gain',
        'raw_intro': raw_phrase, 'source_reference': reference, 'matched_intro': matched,
        'combined_intro_effect': combined, 'requested_gain_db': gain_db, 'applied_gain_db': gain_db,
        'matched_reference_delta_lu': delta, 'true_peak_ceiling_dbfs': ceiling,
        'reference_frames': len(body_reference), 'intro_phrase_frames': len(base)//2,
        'body_gain': 1., 'body_modified': False,
        'limitations': ['Reference matching is an engineering policy, not a universal DJ loudness target.',
                        'Integrated passage loudness does not certify every local dynamic change.',
                        'Short-window loudness range is not used for acceptance.',
                        'This is gain matching without compression or limiting.']}


def _prepare_ranked_donor(stems, selection, canonical, info, dependencies, *, defer_output_headroom=False):
    """Try only the already admitted donors, only after measured headroom refusal."""
    candidates = selection.get('candidates')
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 3:
        raise ValueError('Intro preparation requires one to three already admitted donor candidates.')
    attempts = []
    for ordinal, candidate in enumerate(candidates):
        _verify(dependencies)
        first, last = candidate['source_start_frame'], candidate['source_end_frame']
        if (type(first) is not int or type(last) is not int
                or not 0 <= first < last <= info.frames or last-first > info.samplerate*120):
            raise ValueError('Donor exceeds the bounded aligned source phrase allowance.')
        passages = {}
        for name in ('drums', 'bass', 'other'):
            with sf.SoundFile(stems[name]) as reader:
                reader.seek(first)
                passages[name] = reader.read(last-first, dtype='float32', always_2d=True)
        base, effect, construction = make_intro(passages['drums'], passages['bass'], passages['other'],
                                                info.samplerate, candidate['bar_offsets_frames'])
        with sf.SoundFile(canonical) as reader:
            reader.seek(selection['cue_source_frame'])
            reference = reader.read(min(last-first, info.frames-selection['cue_source_frame']),
                                    dtype='float32', always_2d=True)
        attempt = {'candidate_ordinal': ordinal, 'source_candidate': candidate}
        try:
            options = {'defer_output_headroom': True} if defer_output_headroom else {}
            base, effect, levels = match_intro_levels(base, effect, reference, info.samplerate, **options)
        except IntroHeadroomError as error:
            attempt.update(status='unsupported_headroom', reason=str(error), level_evidence=error.evidence)
            attempts.append(attempt)
            continue
        attempt.update(status='passed_relative_levels_pending_output_headroom' if defer_output_headroom
                       else 'passed_level_and_headroom_policy', level_evidence=levels)
        attempts.append(attempt)
        _verify(dependencies)
        selected = {**selection, **candidate, 'selected_candidate_ordinal': ordinal}
        construction['level_matching'] = levels
        construction['candidate_level_review'] = {
            'status': 'selected', 'selected_candidate_ordinal': ordinal, 'attempts': attempts,
            'maximum_candidates': 3,
            'method': 'ranked admitted donors; retry only measured gain-matching headroom refusal',
            'professional_qualified': False,
            'limitations': ['Alternate donors retain the same cue, source identity and level/peak gates.',
                            'No limiter, compression, body processing or headroom threshold relaxation is applied.',
                            'Passing headroom is not professional musical acceptance.']}
        return selected, base, effect, construction, reference
    _verify(dependencies)
    raise IntroHeadroomError('No admitted donor passes unchanged intro gain-matching headroom policies.',
                             {'status': 'unsupported_headroom', 'maximum_candidates': 3, 'attempts': attempts})


def audit_intro_handoff(path, cue_frame):
    """Apply an explicit local loudness-step policy to continuous saved audio."""
    from .quality import temporal_loudness
    from .intro_audio import _frame
    header = sf.info(path)
    cue_frame = _frame(cue_frame, 'saved source cue', minimum=1, maximum=header.frames-1)
    meter = temporal_loudness(Path(path), header.duration)
    cue = cue_frame/header.samplerate
    report = {'status': 'failed', 'professional_qualified': False,
              'maximum_boundary_delta_lu': 3., 'cue_seconds': cue,
              'maximum_observation_distance_seconds': .12,
              'momentary_delta_lu': None, 'short_term_delta_lu': None,
              'meter': meter,
              'method': 'continuous_M_before_vs_400ms_after_and_S_before_vs_3s_after',
              'limitations': ['The3LU limit is a project engineering policy, not an EBU artistic rule.',
                              'Observation timestamps are quantized to approximately100ms.',
                              'Loudness matching does not certify tonal balance, punch or musical judgment.']}
    for key, delay, target in [('momentary_lufs', .4, 'momentary_delta_lu'),
                                ('short_term_lufs', 3., 'short_term_delta_lu')]:
        before = [row for row in meter['frames']
                  if cue-.12 <= row['time_seconds'] <= cue and row[key] is not None]
        after = [row for row in meter['frames']
                 if cue+delay <= row['time_seconds'] <= cue+delay+.12 and row[key] is not None]
        if not before or not after:
            report['reason'] = 'Complete before/after loudness windows are unavailable.'
            return report
        report[target] = after[0][key]-before[-1][key]
        report[key+'_observations'] = {'before': before[-1], 'after': after[0]}
    if all(abs(report[key]) <= 3. for key in ('momentary_delta_lu', 'short_term_delta_lu')):
        report['status'] = 'passed_engineering_policy'
    else:
        report['reason'] = 'Saved handoff exceeds the configured loudness-step policy.'
    return report


def prepare_prefix_with_level_review(base, effect, preroll, rate, final_bar_start,
                                    beats_per_bar, body_reference, *, defer_output_headroom=False):
    """Review up to nine groove fades/lifts against actual rendered local levels.

    The accompaniment admission and source pickup stay on their original
    timeline. The outgoing donor's fade can become shorter, with at most
    3 dB of smooth gain admission confined to its final beat.
    """
    from .intro_audio import _pcm, _frame
    if type(defer_output_headroom) is not bool:
        raise ValueError('Deferred output headroom requires an explicit boolean policy.')
    if type(rate) is not int or not 8000 <= rate <= 192000:
        raise ValueError('Prefix review requires a supported source sample rate.')
    if type(beats_per_bar) is not int or not 2 <= beats_per_bar <= 7:
        raise ValueError('Prefix review requires the supported estimated meter.')
    base = _pcm(base, 'intro base')
    reference = _pcm(body_reference, 'body level reference')
    final_bar_start = _frame(final_bar_start, 'final bar start', maximum=len(base)-1)
    if len(base) > 240*rate or len(reference) < math.ceil(3.2*rate):
        raise ValueError('Bounded complete local loudness windows are required.')
    width = len(base)-final_bar_start
    candidates = list(dict.fromkeys([width, max(1, round(width/beats_per_bar)),
                                    max(1, round(width/(2*beats_per_bar)))]))
    beat = max(1, round(width/beats_per_bar))
    # A lift works with a short ending fade; a full-bar fade would attenuate
    # the same last-beat lift. Preserve the original three unlifted choices.
    lifted_fades = list(dict.fromkeys([beat, max(1, round(beat/2)), max(1, round(beat/4))]))
    choices = [(0., frames) for frames in candidates]
    choices += [(gain, frames) for gain in (1.5, 3.) for frames in lifted_fades]
    attempts = []
    # Preserve the global meter's 100 ms tick phase in the shortened scan.
    tick = max(0, math.floor((len(base)/rate-3.3)*10))
    start = round(tick*rate/10)
    if len(base)-start < 3*rate:
        raise ValueError('Intro is too short for a complete pre-cue short-term window.')
    with tempfile.TemporaryDirectory(prefix='djai-prefix-review-') as folder:
        for gain_db, fade_frames in choices:
            shaped = base
            if gain_db:
                shaped = base.copy()
                gains = np.full(beat, 10**(gain_db/20))
                rise = max(1, beat//4)
                gains[:rise] = 1+(10**(gain_db/20)-1)*(.5-.5*np.cos(np.linspace(0., np.pi, rise)))
                shaped[-beat:] = (shaped[-beat:].astype(np.float64)*gains[:, None]).astype(np.float32)
            prefix, junction = assemble_prefix(shaped, effect, preroll, final_bar_start,
                                                base_fade_frames=fade_frames)
            attempt = {'base_fade_frames': fade_frames, 'final_beat_gain_db': gain_db, 'status': 'failed'}
            attempts.append(attempt)
            if not np.isfinite(prefix).all() or (not defer_output_headroom and float(np.max(np.abs(prefix))) >= 1):
                attempt['reason'] = 'Candidate lacks sample headroom.'
                continue
            excerpt = np.concatenate((prefix[start:], reference[:math.ceil(3.2*rate)]))
            path = Path(folder)/('candidate-'+str(gain_db)+'-'+str(fade_frames)+'.wav')
            sf.write(path, excerpt, rate, subtype='FLOAT')
            report = audit_intro_handoff(path, len(prefix)-start)
            peak = report['meter']['summary'].get('true_peak_dbfs')
            attempt.update(momentary_delta_lu=report['momentary_delta_lu'],
                           short_term_delta_lu=report['short_term_delta_lu'], true_peak_dbfs=peak)
            if (report['status'] != 'passed_engineering_policy'
                    or type(peak) not in (int, float) or not math.isfinite(peak)
                    or not defer_output_headroom and peak > -1.1):
                attempt['reason'] = report.get('reason', 'Candidate lacks measured true-peak headroom.')
                continue
            reviewed_status = ('passed_relative_levels_pending_output_headroom' if defer_output_headroom
                               else 'passed_engineering_policy')
            attempt['status'] = reviewed_status
            junction['level_review'] = {
                'status': reviewed_status, 'attempts': attempts,
                'accepted_base_fade_frames': fade_frames,
                'accepted_final_beat_gain_db': gain_db, 'final_beat_gain_frames': beat,
                'method': 'bounded groove fades and final-beat gains reviewed on saved local PCM',
                'professional_qualified': False,
                'limitations': ['Local M/S and peak policy checks do not establish groove or professional taste.',
                                'No song body processing or reference gain adjustment is performed.',
                                'The complete saved output requires its separate final check.']}
            return prefix, junction
    raise ValueError('No bounded groove fade passes the local loudness and peak policies.')


def _vocal_path_identity(value):
    """Recognize old/new path spellings without resolving a foreign host path."""
    if not isinstance(value, str) or not value or '\0' in value:
        raise ValueError('Vocal-entry rebound needs absolute path strings.')
    windows = PureWindowsPath(value)
    if windows.is_absolute():
        parts = value.replace('\\', '/').split('/')
        identity = ('windows', windows)
    elif PurePosixPath(value).is_absolute():
        parts = value.split('/')
        identity = ('posix', PurePosixPath(value))
    else:
        raise ValueError('Vocal-entry rebound needs absolute POSIX or Windows paths.')
    if any(part in {'.', '..'} for part in parts):
        raise ValueError('Vocal-entry rebound paths must not contain dot components.')
    return identity


def _validate_vocal_rebindings(mapping):
    if not isinstance(mapping, dict):
        raise ValueError('Vocal-entry rebound path mapping is invalid.')
    originals, destinations = set(), set()
    for original, destination in mapping.items():
        before, after = _vocal_path_identity(original), _vocal_path_identity(destination)
        if before in originals or after in destinations:
            raise ValueError('Vocal-entry rebound paths have duplicate authorities.')
        originals.add(before)
        destinations.add(after)


def _rebind_vocal_path(value, mapping):
    """Only explicitly path-valued request/result comparisons use this helper."""
    _validate_vocal_rebindings(mapping)
    _vocal_path_identity(value)
    return mapping.get(value, value)


def _rebind_vocal_evidence(value, mapping):
    """Copy a typed location view; never rewrite decoder/model/content strings."""
    _validate_vocal_rebindings(mapping)
    rebound = deepcopy(value)
    if not mapping or not isinstance(rebound, dict):
        return rebound

    def path_slot(record, name):
        if name in record:
            record[name] = _rebind_vocal_path(record[name], mapping)

    def identity_map(record, name):
        if name not in record:
            return
        original = record[name]
        if not isinstance(original, dict):
            raise ValueError('Vocal-entry path identity map is malformed.')
        relocated, seen = {}, set()
        for path, digest in original.items():
            target = _rebind_vocal_path(path, mapping)
            identity = _vocal_path_identity(target)
            if identity in seen:
                raise ValueError('Vocal-entry rebound identity keys collide.')
            seen.add(identity)
            relocated[target] = digest
        record[name] = relocated

    kind = rebound.get('evidence_kind')
    if kind == 'corroborated_vocal_phrase':
        path_slot(rebound, 'result_path')
        reports = rebound.get('reports')
        if isinstance(reports, dict):
            for name in ('voice', 'words'):
                if isinstance(reports.get(name), dict):
                    path_slot(reports[name], 'path')
        identity_map(rebound, 'dependencies_sha256')
        identity_map(rebound, 'evidence_exports_sha256')
        supervision = rebound.get('supervision')
        if isinstance(supervision, dict):
            identity_map(supervision, 'implementation_hashes')
    elif kind in {'dedicated_voice_activity', 'word_timing'}:
        canonical = rebound.get('canonical')
        if isinstance(canonical, dict):
            path_slot(canonical, 'path')
    return rebound


def _verify_mono_source_decode(source, canonical, rate):
    from .audio import decode_file
    with tempfile.TemporaryDirectory(prefix='djai-vocal-source-check-') as folder:
        decoded = Path(folder)/'source.wav'
        decode_file(source, decoded, sample_rate=rate, channels=1)
        with sf.SoundFile(decoded) as expected, sf.SoundFile(canonical) as actual:
            if (expected.frames, expected.samplerate, expected.channels) != (actual.frames, actual.samplerate, actual.channels):
                raise ValueError('Vocal-entry canonical differs from the original source decode.')
            while True:
                left, right = (reader.read(16384, dtype='float32', always_2d=True) for reader in (expected, actual))
                if not np.array_equal(left, right) or not np.isfinite(left).all():
                    raise ValueError('Vocal-entry canonical PCM differs from the original source decode.')
                if not len(left):
                    break


def _vocal_report_projection(result, owned_root, source_path, *, include_first_positive=False, include_sustained_context=False):
    """Validate typed acoustic/decoder reports, then rederive every selector row."""
    from .intro_worker import voice_intervals, installed_vocal_entry_models
    from .lyrics_worker import inspect_decoded_segments
    source = Path(source_path).resolve(strict=True)
    root = Path(owned_root).absolute()
    if root.resolve(strict=True) != root:
        raise ValueError('Vocal-entry evidence owner became an alias.')
    dependencies = result.get('dependencies_sha256')
    exports = result.get('evidence_exports_sha256')
    reports = result.get('reports')
    if (result.get('evidence_kind') != 'corroborated_vocal_phrase'
            or result.get('status') != 'estimated'
            or result.get('professional_qualified') is not False
            or result.get('lead_vocal_identification_qualified') is not False
            or not isinstance(dependencies, dict)
            or dependencies.get(str(source)) != result.get('source_sha256')
            or not isinstance(exports, dict) or not isinstance(reports, dict)
            or set(reports) != {'voice', 'words'}):
        raise ValueError('Vocal-entry evidence lacks typed model reports and unchanged source authority.')
    _verify(dependencies)
    for name in ('voice', 'words'):
        record = reports[name]
        if not isinstance(record, dict) or set(record) != {'path', 'sha256'}:
            raise ValueError('Vocal-entry typed report association is invalid.')
        path = Path(record['path']).absolute()
        if root not in path.parents or path.resolve(strict=True) != path or exports.get(str(path)) != record['sha256']:
            raise ValueError('Vocal-entry typed report escaped its owned evidence exports.')
        if file_hash(path) != record['sha256']:
            raise ValueError('Vocal-entry typed report changed.')
    voice, words = (_rebind_vocal_evidence(_read(reports[name]['path']), result.get('_report_path_rebindings', {})) for name in ('voice', 'words'))
    rate, frames = result.get('sample_rate_hz'), result.get('frames')
    if (type(rate) is not int or not 8000 <= rate <= 192000
            or type(frames) is not int or frames <= 0 or result.get('time_origin_seconds') != 0
            or type(result.get('time_origin_seconds')) not in (int, float)):
        raise ValueError('Vocal-entry native frame geometry/origin is invalid.')
    native = voice.get('source_timeline')
    if (voice.get('status') != 'complete' or voice.get('evidence_kind') != 'dedicated_voice_activity'
            or voice.get('source_sha256') != result['source_sha256']
            or not isinstance(native, dict) or native.get('time_origin_seconds', 0) != 0
            or type(native.get('frames')) is not int or native['frames'] <= 0
            or type(native.get('sample_rate_hz')) is not int
            or abs(native['frames']/native['sample_rate_hz']-frames/rate) > .02
            or words.get('status') != 'complete' or words.get('evidence_kind') != 'word_timing'
            or words.get('source_sha256') != result['source_sha256']
            or words.get('source_timeline') != native or words.get('time_origin_seconds') != 0):
        raise ValueError('Vocal-entry voice/word reports do not share the unchanged source clock.')
    from .audio import native_decoded_timeline
    actual_native = native_decoded_timeline(source, expected_sha256=result['source_sha256'])
    if native != actual_native['source_timeline']:
        raise ValueError('Vocal-entry native source frame/rate/channel clock differs from the actual original decode.')
    installed_voice, installed_words, _, _, backend = installed_vocal_entry_models()
    if (result.get('models') != {'voice': installed_voice, 'words': installed_words}
            or voice.get('model') != installed_voice or words.get('model') != installed_words
            or words.get('backend') != backend):
        raise ValueError('Vocal-entry reports do not identify the installed pinned models.')
    expected_exports = {str(Path(reports[name]['path']).absolute()) for name in ('voice', 'words')}
    for name, report_rate in ((voice, 22050), (words, 16000)):
        canonical = name.get('canonical')
        if not isinstance(canonical, dict):
            raise ValueError('Vocal-entry report lacks its actual canonical decode.')
        path = Path(canonical.get('path', '')).absolute()
        if root not in path.parents or path.resolve(strict=True) != path:
            raise ValueError('Vocal-entry canonical escaped its owned directory.')
        header = sf.info(path)
        if ((header.samplerate, header.channels, header.frames) !=
                (report_rate, 1, canonical.get('frames'))
                or canonical.get('sample_rate_hz') != report_rate or canonical.get('channels') != 1
                or abs(header.duration-frames/rate) > .02
                or exports.get(str(path)) != canonical.get('sha256')):
            raise ValueError('Vocal-entry canonical geometry/hash does not match the source clock.')
        expected_exports.add(str(path))
        _verify_mono_source_decode(source, path, report_rate)
    if set(exports) != expected_exports or len(exports) != 4:
        raise ValueError('Vocal-entry evidence requires exactly two typed reports and both actual canonical decodes.')
    _verify(exports)
    count = 1 + voice['canonical']['frames']//315
    if (voice.get('frame_count') != count
            or voice.get('frame_centers_seconds') != [i/70 for i in range(count)]
            or voice.get('configuration', {}).get('diagnostic_threshold') != .51
            or voice.get('configuration', {}).get('comparison') != 'strictly_greater'):
        raise ValueError('Vocal-entry singing score timeline or diagnostic configuration differs.')
    coverage = words.get('coverage_seconds')
    if words.get('configuration') != {
            'window_seconds': 30, 'maximum_coverage_seconds': 120,
            'task': 'transcribe', 'word_timestamps': True, 'temperature': 0,
            'beam_size': 3, 'condition_on_previous_text': False, 'vad_filter': False,
            'prompt': None, 'device': 'cpu', 'compute_type': 'int8'}:
        raise ValueError('Vocal-entry decoder configuration is missing or differs from the bounded unprompted policy.')
    if type(coverage) not in (int, float) or not math.isfinite(coverage) or coverage != min(120., frames/rate):
        raise ValueError('Vocal-entry word coverage does not include the complete bounded source opening.')
    end = min(frames, round(coverage*rate))
    intervals = voice_intervals(voice, rate, frames, end)
    projected, offset = [], 0.
    windows = words.get('windows')
    if not isinstance(windows, list) or not 1 <= len(windows) <= 4:
        raise ValueError('Vocal-entry report lacks bounded original decoder windows.')
    for window in windows:
        finish = min(offset+30., coverage)
        if (not isinstance(window, dict) or window.get('start_seconds') != offset
                or abs(window.get('end_seconds', -1)-finish) > 1/16000
                or not isinstance(window.get('decoded_segments'), list)
                or len(window['decoded_segments']) > 1024):
            raise ValueError('Vocal-entry decoder windows are incomplete or use another clock.')
        accepted, _ = inspect_decoded_segments(window['decoded_segments'], offset, finish-offset)
        if accepted != window.get('segments'):
            raise ValueError('Vocal-entry accepted words differ from the original decoder projection.')
        detected = window.get('detected_language')
        if not isinstance(detected, dict) or not isinstance(detected.get('code'), (str, type(None))):
            raise ValueError('Vocal-entry detected language provenance is missing.')
        for segment in accepted:
            for word in segment['words']:
                first, last = round(word['start_seconds']*rate), round(word['end_seconds']*rate)
                if 0 <= first < last <= end and word['text'].strip():
                    projected.append({'start_frame': first, 'end_frame': last, 'text': word['text'],
                                      'score': word['score'], 'language': detected['code'],
                                      'segment_text': segment['text']})
        offset = finish
    if abs(offset-coverage) > 1/16000:
        raise ValueError('Vocal-entry decoder coverage has an unexamined opening or gap.')
    transcription = result.get('transcription')
    if (result.get('intervals') != intervals or not isinstance(transcription, dict)
            or transcription.get('coverage_start_frame') != 0
            or transcription.get('coverage_end_frame') != end or transcription.get('words') != projected):
        raise ValueError('Vocal-entry selector intervals/words differ from the typed real report projection.')
    from .intro_selection import lexical_word_projection
    expected_projection = lexical_word_projection(projected)
    actual_projection = transcription.get('lexical_projection')
    if actual_projection != expected_projection:
        # Reuse an observed older producer only when the narrower normalizer
        # preserves every retained word and exclusion. Never rewrite receipts.
        replay = json.loads(json.dumps(actual_projection))
        legacy_normalization = 'NFKC casefold, combining-mark removal, boundary punctuation stripping'
        if (not isinstance(replay, dict) or not isinstance(replay.get('policy'), dict)
                or replay['policy'].get('normalization') != legacy_normalization):
            raise ValueError('Vocal-entry caption exclusions differ from the preserved original decoder words.')
        replay['policy']['normalization'] = expected_projection['policy']['normalization']
        if replay != expected_projection:
            raise ValueError('Vocal-entry caption exclusions differ from the preserved original decoder words.')
    _verify(dependencies)
    if include_sustained_context:
        from .intro_selection import sustained_phrase_groups
        positive = voice_intervals(voice, rate, frames, end, retain_short_positive=True)
        try:
            grouping = sustained_phrase_groups(positive, rate, frames, end)
        except ValueError as error:
            grouping = {'schema': 'sustained-voice-grouping-v1', 'status': 'unsupported', 'reason': str(error)}
        context = {'schema': 'validated-raw-voice-context-v1', 'source_sha256': result['source_sha256'],
            'voice_report_path': str(Path(reports['voice']['path']).absolute()),
            'voice_report_sha256': reports['voice']['sha256'], 'model': voice['model'],
            'words_report_path': str(Path(reports['words']['path']).absolute()),
            'words_report_sha256': reports['words']['sha256'], 'word_model': words['model'],
            'native_source_timeline': native, 'sample_rate_hz': rate, 'frames': frames,
            'time_origin_seconds': 0, 'coverage_start_frame': 0, 'coverage_end_frame': end,
            'threshold': .51, 'comparison': 'strictly_greater', 'short_positive_events_retained': True,
            'all_positive_intervals': positive,
            'grouping': grouping}
        return exports, context
    if include_first_positive:
        positive = voice_intervals(voice, rate, frames, end, retain_short_positive=True)
        return exports, {
            'interval': positive[0] if positive else None,
            'voice_report_sha256': reports['voice']['sha256'],
            'sample_rate_hz': rate, 'frames': frames,
            'coverage_start_frame': 0, 'coverage_end_frame': end,
            'threshold': .51, 'comparison': 'strictly_greater',
            'short_positive_events_retained': True,
            'method': 'first positive event from the validated full original author-smoothed voice report; no150ms deletion',
            'voice_accuracy_or_first_phonation_qualified': False}
    return exports


def _vocal_entry_input(path, source, canonical, stems, info, dependencies, *,
                       vocal_anchor_policy='corroborated_word_timestamp'):
    """Admit only completed supervised model evidence or an unchanged rebound."""
    if path is None:
        return None
    path = Path(path).resolve(strict=True)
    supplied = _read(path)
    mapping = {}
    origin_path = path
    if supplied.get('evidence_kind') == 'rebound_vocal_entry':
        if set(supplied) != {'evidence_kind', 'origin_result_path', 'path_rebindings'}:
            raise ValueError('Vocal-entry rebound must preserve its original supervised receipt.')
        origin_path = Path(supplied['origin_result_path']).resolve(strict=True)
        mapping = supplied['path_rebindings']
        if not isinstance(mapping, dict) or not mapping:
            raise ValueError('Vocal-entry rebound path mapping is invalid.')
        _validate_vocal_rebindings(mapping)
    original = _read(origin_path)
    supervision = original.get('supervision')
    status_path, request_path = origin_path.parent/'job-status.json', origin_path.parent/'job.json'
    if (not isinstance(supervision, dict) or supervision.get('cleanup_complete') is not True
            or not status_path.is_file() or not request_path.is_file()):
        raise ValueError('Vocal-entry evidence lacks a completed supervised model job.')
    status, request = _read(status_path), _read(request_path)
    identities = status.get('observed_process_identities')
    implementation = supervision.get('implementation_hashes')
    required_modules = {'intro_worker.py', 'intro_preparation.py', 'intro_selection.py',
                        'veracity_activity_worker.py', 'lyrics_worker.py', 'jobs.py'}
    result_path = original.get('result_path')
    destination = request.get('destination')
    valid_owned_result = (isinstance(result_path, str) and isinstance(destination, str)
                          and result_path in {destination.rstrip('/\\')+separator+'intro.json'
                                              for separator in ('/', '\\')})
    valid_implementation = (isinstance(implementation, dict)
                            and required_modules.issubset({Path(name).name for name in implementation})
                            and all(isinstance(name, str) and isinstance(digest, str)
                                    and len(digest) == 64 and all(c in '0123456789abcdef' for c in digest)
                                    for name, digest in implementation.items()))
    valid_observation = (isinstance(identities, list) and bool(identities)
                         and all(isinstance(row, dict) and type(row.get('pid')) is int and row['pid'] > 0
                                 and type(row.get('creation_time')) in (int, float)
                                 and math.isfinite(row['creation_time']) and row['creation_time'] > 0
                                 for row in identities))
    if (status.get('status') != 'complete' or status.get('cleanup_complete') is not True
            or status.get('result_sha256') != file_hash(origin_path)
            or status.get('request_sha256') != file_hash(request_path)
            or supervision.get('request_sha256') != file_hash(request_path)
            or status.get('source_sha256') != original.get('source_sha256')
            or request.get('source_sha256') != original.get('source_sha256')
            or request.get('mode') != 'vocal_evidence'
            or supervision.get('implementation_hashes') != status.get('implementation_hashes')
            or not valid_implementation or not valid_observation or not valid_owned_result
            or status.get('cleanup_state') != 'verified_observed_identities'
            or status.get('containment_mode') != 'observed_pid_birth'
            or supervision.get('containment_mode') != 'observed_pid_birth'
            or status.get('unobserved_descendants_excluded') is not True
            or supervision.get('unobserved_descendants_excluded') is not True
            or _rebind_vocal_path(request.get('source'), mapping) != str(source)
            or _rebind_vocal_path(result_path, mapping) != str(origin_path)):
        raise ValueError('Vocal-entry evidence supervision/request/result chain is inconsistent.')
    evidence = _rebind_vocal_evidence(original, mapping)
    # Raw voice reports intentionally remain unchanged when moving a job.
    # Rebound paths are applied only for validation, never rewritten in place.
    if mapping:
        evidence['_report_path_rebindings'] = mapping
    if (evidence.get('source_sha256') != dependencies[str(source)]
            or evidence.get('canonical_sha256') != dependencies[str(canonical)]
            or evidence.get('vocals_sha256') != dependencies[str(stems['vocals'])]
            or evidence.get('sample_rate_hz') != info.samplerate or evidence.get('frames') != info.frames):
        raise ValueError('Vocal-entry evidence belongs to another source or timeline.')
    root = Path(evidence.get('result_path', str(origin_path))).absolute().parent
    if vocal_anchor_policy == 'first_sustained_context_v1':
        if request.get('word_context_policy') != vocal_anchor_policy or request.get('language') is not None or mapping:
            raise ValueError('Context report must originate from its explicit original supervised request.')
        exports, context, phrase = _context_vocal_projection(evidence, root, source)
        report = _read(phrase['report_path'])
        if report['grid_reference'] != {'path': request['grid_path'], 'sha256': request['grid_sha256']}:
            raise ValueError('Context observed grid differs from the original supervised request.')
        evidence = dict(evidence, raw_voice_context=context, phrase_context=phrase)
    elif vocal_anchor_policy == 'first_sustained_phrase_v1':
        exports, context = _vocal_report_projection(evidence, root, source, include_sustained_context=True)
        evidence = dict(evidence, raw_voice_context=context)
    elif vocal_anchor_policy in ('acoustic_phrase_start_v1', 'acoustic_phrase_start_v2'):
        exports, first_positive = _vocal_report_projection(evidence, root, source, include_first_positive=True)
        # The witness is recomputed from the already validated original report,
        # not accepted from a saved selector flag or written into old receipts.
        evidence = dict(evidence, earliest_positive_voice_witness=first_positive)
    else:
        exports = _vocal_report_projection(evidence, root, source)
    dependencies.update(evidence['dependencies_sha256'])
    dependencies.update(exports)
    dependencies.update({str(p): file_hash(p) for p in (path, origin_path, status_path, request_path)})
    return evidence


def verify_vocal_entry_evidence_publication(result, owned_root, source_path):
    """Closure before/after supervisor decoration; production reuse checks status."""
    if result.get('word_context_policy') == 'first_sustained_context_v1':
        _context_vocal_projection(result, owned_root, source_path)
        return
    _vocal_report_projection(result, owned_root, source_path)

def _uniform_headroom(prefix, canonical, reference, info):
    """Choose linked attenuation from actual assembled-prefix and source peaks.

    FLOAT32 intermediates may exceed unity, but remain private and unclipped.
    Source-wide peak conservatively bounds the retained original body.
    Final complete saved output still needs its separate measured gates.
    """
    from .quality import loudness
    ceiling, meter_rounding_guard = -1.15, .05
    with tempfile.TemporaryDirectory(prefix='djai-uniform-output-') as folder:
        def scan(name, pcm):
            path = Path(folder)/(name+'.wav')
            sf.write(path, pcm, info.samplerate, subtype='FLOAT')
            return loudness(path, len(pcm)/info.samplerate)
        def measured(row):
            if (row.get('status') != 'measured'
                    or any(type(row.get(k)) not in (int, float) or not math.isfinite(row[k])
                           for k in ('integrated_lufs', 'true_peak_dbfs'))):
                raise ValueError('Uniform output headroom requires finite measured levels and true peak.')
            return row
        untrimmed_prefix = measured(scan('untrimmed-prefix', prefix))
        original_source = measured(loudness(canonical, info.frames/info.samplerate))
        controlling_peak = max(untrimmed_prefix['true_peak_dbfs'], original_source['true_peak_dbfs'])
        gain_db = min(0., ceiling-meter_rounding_guard-controlling_peak)
        gain = float(10**(gain_db/20))
        trimmed = apply_uniform_output_gain(prefix, gain)
        gained_reference = apply_uniform_output_gain(reference, gain)
        actual_reference = measured(scan('gained-reference', gained_reference))
        actual_intro = measured(scan('gained-first-phrase', trimmed[:len(prefix)//2]))
        delta = actual_intro['integrated_lufs']-actual_reference['integrated_lufs']
        if not math.isfinite(delta) or abs(delta) > .3:
            raise ValueError('Uniform output gain failed measured phrase/reference continuity.')
    return trimmed, gain, {
        'status': 'planned_pending_complete_saved_output',
        'method': 'one_constant_linked_stereo_gain_on_entire_intro_and_body',
        'untrimmed_prefix': untrimmed_prefix, 'original_full_source': original_source,
        'applied_gain_db': gain_db, 'applied_gain_linear': gain,
        'true_peak_ceiling_dbfs': ceiling, 'meter_rounding_guard_db': meter_rounding_guard,
        'gained_reference': actual_reference, 'gained_intro_phrase': actual_intro,
        'matched_reference_delta_lu': delta,
        'limiting_applied': False, 'compression_applied': False,
        'original_source_file_modified': False, 'professional_qualified': False,
        'limitations': ['Full original source peak conservatively bounds the retained body.',
                        'FFmpeg observations are rounded to 0.1 dB/LU.',
                        'Constant gain preserves relative levels, not professional musical quality.',
                        'Complete saved output and encoded derivatives need fresh true-peak checks.']}


def _final_peak_outputs(assembled, destination, prefix_frames, info, *, export_mp3):
    """Reuse whole-file mastering; all WAV excerpts come from that one final PCM."""
    from .quality import master_peak_copy, loudness, _decoded_sample_peak, _peak_measurement
    mastered = master_peak_copy(assembled, assembled.parent/'mastered',
                                ceiling_dbfs=-3., export_mp3=export_mp3)
    full, intro, preview = (destination/name for name in ('prepared-song.wav', 'intro.wav', 'preview.wav'))
    os.link(mastered['wav_path'], full)
    with sf.SoundFile(full) as reader:
        sf.write(intro, reader.read(prefix_frames, dtype='float32', always_2d=True),
                 info.samplerate, subtype='FLOAT')
        reader.seek(0)
        sf.write(preview, reader.read(min(reader.frames, info.samplerate*60), dtype='float32', always_2d=True),
                 info.samplerate, subtype='FLOAT')
    exports = [full, intro, preview]
    mp3 = None
    if export_mp3:
        mp3 = destination/'prepared-song.mp3'
        os.link(mastered['mp3_path'], mp3)
        exports.append(mp3)
    with sf.SoundFile(full) as reader:
        for path, frames in ((intro, prefix_frames), (preview, min(reader.frames, info.samplerate*60))):
            reader.seek(0)
            expected = reader.read(frames, dtype='float32', always_2d=True)
            actual, rate = sf.read(path, dtype='float32', always_2d=True)
            if rate != info.samplerate or not np.array_equal(expected, actual):
                raise ValueError('Saved intro/preview PCM differs from the final mastered full prefix.')
    peaks = {}
    full_frames = sf.info(full).frames
    for path in exports:
        identity = file_hash(path)
        samples = _decoded_sample_peak(path)
        levels = loudness(path, samples['frames']/samples['sample_rate_hz'])
        peak = _peak_measurement(levels)
        if path == mp3 and (samples['sample_rate_hz'] != info.samplerate or samples['frames'] != full_frames):
            raise ValueError('MP3 decoder changed the final intro native frame clock; export refused.')
        if (peak > -3. or samples['sample_peak_linear'] > 10**(-3/20)
                or samples['file_sha256'] != identity or file_hash(path) != identity):
            raise ValueError('Released intro derivative exceeds or changed during final -3 dB peak verification.')
        peaks[path.name] = {'sha256': identity, 'true_peak_dbfs': peak,
                           'sample_peak_linear': samples['sample_peak_linear'],
                           'native_decode': samples, 'meter': levels}
    # The assembled source is private temporary PCM, not a published dependency.
    mastered['source_path'] = None
    mastered['source_role'] = 'private_unattenuated_assembly_removed_after_validation'
    mastered['wav_path'] = str(full)
    mastered['mp3_path'] = str(mp3) if mp3 else None
    return full, intro, preview, mp3, {
        'policy': 'final_peak_minus3_v1', 'true_peak_ceiling_dbfs': -3.,
        'mastering': mastered, 'released_peaks': peaks,
        'same_selected_gain_for_all_outputs': True,
        'derivatives_read_from_final_full_pcm': True,
        'derivative_pcm_prefix_identity': True}


def _replay_sustained_activity(activity):
    """Bind group replay to the original validated report, never saved labels."""
    from .intro_worker import voice_intervals
    from .intro_selection import sustained_phrase_groups, sustained_phrase_record, _same_sustained_record
    if (activity.get('schema') != 'first-sustained-phrase-anchor-v1'
            or activity.get('evidence_kind') != 'first_sustained_voice_phrase'
            or activity.get('vocal_anchor_policy') != 'first_sustained_phrase_v1'):
        raise ValueError('Sustained phrase evidence needs its own unmodified schema and policy.')
    context = activity.get('raw_voice_context', {})
    path = Path(context.get('voice_report_path', '')).absolute()
    if path.resolve(strict=True) != path or file_hash(path) != context.get('voice_report_sha256'):
        raise ValueError('Sustained phrase raw voice report changed or became an alias.')
    voice = _read(path)
    rate, frames, end = context.get('sample_rate_hz'), context.get('frames'), context.get('coverage_end_frame')
    if (voice.get('source_sha256') != context.get('source_sha256')
            or voice.get('model') != context.get('model')
            or voice.get('source_timeline') != context.get('native_source_timeline')
            or voice.get('configuration', {}).get('diagnostic_threshold') != .51
            or voice.get('configuration', {}).get('comparison') != 'strictly_greater'):
        raise ValueError('Sustained phrase report/source/model configuration association differs.')
    events = voice_intervals(voice, rate, frames, end, retain_short_positive=True)
    if (not _same_sustained_record(events, context.get('all_positive_intervals'))
            or not _same_sustained_record(sustained_phrase_groups(events, rate, frames, end), context.get('grouping'))):
        raise ValueError('Sustained phrase events or group membership differ from the actual raw report.')
    word_path = Path(context.get('words_report_path', '')).absolute()
    if word_path.resolve(strict=True) != word_path or file_hash(word_path) != context.get('words_report_sha256'):
        raise ValueError('Sustained phrase original ASR report changed.')
    words = _read(word_path)
    if (words.get('source_sha256') != context.get('source_sha256')
            or words.get('model') != context.get('word_model')
            or words.get('source_timeline') != voice.get('source_timeline')
            or words.get('time_origin_seconds') != 0):
        raise ValueError('Sustained phrase ASR/report source-clock association changed.')
    from .lyrics_worker import inspect_decoded_segments
    projected, offset = [], 0.
    for window in words.get('windows', []):
        finish = min(offset+30., end/rate)
        if window.get('start_seconds') != offset or abs(window.get('end_seconds', -1)-finish) > 1/16000:
            raise ValueError('Sustained phrase original ASR coverage has a gap or changed boundary.')
        accepted, _ = inspect_decoded_segments(window.get('decoded_segments'), offset, finish-offset)
        if accepted != window.get('segments'):
            raise ValueError('Sustained phrase ASR accepted words differ from the raw decoder.')
        for segment in accepted:
            for word in segment['words']:
                first, last = round(word['start_seconds']*rate), round(word['end_seconds']*rate)
                if 0 <= first < last <= end and word['text'].strip():
                    projected.append({'start_frame': first, 'end_frame': last, 'text': word['text'],
                        'score': word['score'], 'language': window['detected_language']['code'], 'segment_text': segment['text']})
        offset = finish
    transcript = activity.get('original_transcription', {})
    if abs(offset-end/rate) > 1/16000 or transcript.get('words') != projected:
        raise ValueError('Sustained phrase original transcription was erased or changed.')
    replay = sustained_phrase_record(context, activity.get('original_transcription'))
    if not _same_sustained_record(activity, dict(replay, method=activity.get('method'), vocals_sha256=activity.get('vocals_sha256'))):
        raise ValueError('Sustained phrase selected group, lexical audit or protected span changed.')
    return replay


def _sustained_span(selection, cue, width):
    entry = selection.get('cue_selection', {}); activity = entry.get('vocal_activity', {})
    replay = _replay_sustained_activity(activity)
    span, onset = replay['protected_source_span_frames'], replay['onset_frame']
    if (selection.get('cue_policy') != 'first_sustained_phrase'
            or any(type(x) is not int for x in [*span, onset, cue, width])
            or not 0 <= span[0] <= onset < span[1] or width <= 0):
        raise ValueError('A separate sustained phrase cue and native protected span are required.')
    preroll = max(0, cue-span[0]); start = max(0, cue-width)
    head = min(128, cue-start) if cue-start > 1 else 0
    if (preroll and span[0] < start+head
            or entry.get('protected_span_preroll_frames') != preroll
            or entry.get('protected_vocal_source_span_frames') != span):
        raise ValueError('Selected sustained phrase or original lexical pickup cannot be trimmed or head-faded.')
    return span, preroll


def _verify_sustained_anchor(result):
    cue, output = result.get('cue_source_frame'), result.get('cue_output_frame')
    final_bar = result.get('construction', {}).get('final_bar_start_frame')
    if any(type(v) is not int for v in (cue, output, final_bar)):
        raise ValueError('Sustained phrase publication lacks native integer cue geometry.')
    selection = result.get('selection', {}); entry = selection.get('cue_selection', {})
    activity = entry.get('vocal_activity', {}); context = activity.get('raw_voice_context', {})
    span, preroll = _sustained_span(selection, cue, output-final_bar)
    proof = result.get('sustained_phrase_preservation_v1', {}); junction = result['junction']
    onset = activity['onset_frame']
    if (proof.get('schema') != 'sustained-phrase-span-preservation-v1'
            or proof.get('policy') != 'first_sustained_phrase_v1'
            or 'acoustic_anchor_preservation' in result or 'acoustic_voice_anchor_preservation_v2' in result
            or context.get('source_sha256') != result.get('source_sha256')
            or result.get('dependencies_sha256', {}).get(context.get('voice_report_path')) != context.get('voice_report_sha256')
            or result.get('dependencies_sha256', {}).get(context.get('words_report_path')) != context.get('words_report_sha256')
            or entry.get('vocal_onset_frame') != onset or entry.get('source_frame') != cue
            or selection.get('cue_source_frame') != cue
            or proof.get('protected_source_span_frames') != span
            or proof.get('protected_output_span_frames') != [output+span[0]-cue, output+span[1]-cue]
            or proof.get('selected_group_index') != activity['voice_grouping']['selected_group_index']
            or proof.get('omitted_prefix_group_indices') != activity['voice_grouping']['omitted_prefix_group_indices']
            or proof.get('acoustic_onset_source_frame') != onset or proof.get('bar_cue_source_frame') != cue
            or proof.get('protected_span_preroll_frames') != preroll
            or proof.get('source_preroll_start_frame') != max(0, cue-(output-final_bar))
            or junction.get('source_preroll_start_frame') != proof.get('source_preroll_start_frame')
            or proof.get('source_pickup_head_fade_frames') != junction.get('source_pickup_head_fade_frames')
            or proof.get('protected_tail_frames') != junction.get('melody_entry', {}).get('protected_tail_frames', 0)
            or proof.get('protected_tail_frames', 0) < preroll or junction.get('trimmed_preroll_frames') != 0
            or proof.get('protected_span_trimmed_or_shifted') is not False
            or proof.get('earlier_voice_classified_as_effects') is not False
            or proof.get('first_phonation_or_lead_vocal_qualified') is not False):
        raise ValueError('Sustained phrase publication or permitted-prefix mapping is inconsistent.')


def _voice_span_v2(selection, cue, width):
    entry = selection.get('cue_selection', {})
    activity = entry.get('vocal_activity', {})
    span = activity.get('protected_source_span_frames')
    onset = activity.get('onset_frame')
    if (activity.get('schema') != 'acoustic-voice-anchor-v2'
            or activity.get('evidence_kind') != 'acoustic_voice_anchor_v2'
            or activity.get('vocal_anchor_policy') != 'acoustic_phrase_start_v2'
            or activity.get('lexical_prerequisite_applied') is not False or 'first_word' in activity
            or not isinstance(span, list) or len(span) != 2
            or any(type(x) is not int for x in [*span, onset, cue, width])
            or not 0 <= span[0] <= onset < span[1] or width <= 0):
        raise ValueError('V2 needs its own native acoustic span, never an invented first word.')
    frames = max(0, cue-span[0]); start = max(0, cue-width)
    head = min(128, cue-start) if cue-start > 1 else 0
    if (frames and span[0] < start+head
            or entry.get('protected_span_preroll_frames') != frames
            or entry.get('protected_vocal_source_span_frames') != span):
        raise ValueError('V2 protected source span cannot be trimmed or faded to fit.')
    return span, frames


def _verify_voice_anchor_v2(result):
    cue, output = result.get('cue_source_frame'), result.get('cue_output_frame')
    final_bar = result.get('construction', {}).get('final_bar_start_frame')
    if any(type(value) is not int for value in (cue, output, final_bar)):
        raise ValueError('V2 publication cue/output/native bar frame types differ.')
    width = output-final_bar
    selection = result.get('selection', {}); entry = selection.get('cue_selection', {})
    activity = entry.get('vocal_activity', {}); span, frames = _voice_span_v2(selection, cue, width)
    proof = result.get('acoustic_voice_anchor_preservation_v2', {}); junction = result['junction']
    witness = activity.get('earliest_positive_voice_witness', {}); voice = activity.get('corroborating_voice_interval', {})
    onset = activity['onset_frame']
    if (proof.get('schema') != 'acoustic-voice-span-preservation-v2'
            or proof.get('policy') != 'acoustic_phrase_start_v2' or 'acoustic_anchor_preservation' in result
            or witness.get('interval') != voice or voice.get('start_frame') != onset
            or entry.get('vocal_onset_frame') != onset or entry.get('source_frame') != cue
            or selection.get('cue_source_frame') != cue
            or proof.get('protected_source_span_frames') != span
            or proof.get('protected_output_span_frames') != [output+span[0]-cue, output+span[1]-cue]
            or proof.get('acoustic_onset_source_frame') != onset or proof.get('bar_cue_source_frame') != cue
            or proof.get('protected_span_preroll_frames') != frames
            or proof.get('source_preroll_start_frame') != max(0, cue-width)
            or junction.get('source_preroll_start_frame') != max(0, cue-width)
            or proof.get('source_pickup_head_fade_frames') != junction.get('source_pickup_head_fade_frames')
            or proof.get('protected_tail_frames') != junction.get('melody_entry', {}).get('protected_tail_frames', 0)
            or proof.get('protected_tail_frames', 0) < frames or junction.get('trimmed_preroll_frames') != 0
            or proof.get('protected_span_trimmed_or_shifted') is not False
            or proof.get('first_phonation_or_lead_vocal_qualified') is not False):
        raise ValueError('V2 acoustic source/output preservation mapping is inconsistent.')


def _word_span_preroll(selection, cue, width):
    """Retain uncertainty from an acoustic anchor without trimming a word span."""
    activity = selection.get('cue_selection', {}).get('vocal_activity', {})
    if activity.get('evidence_kind') == 'first_sustained_context_phrase':
        return _context_span(selection, cue, width)[1]
    if activity.get('evidence_kind') == 'first_sustained_voice_phrase':
        return _sustained_span(selection, cue, width)[1]
    if activity.get('evidence_kind') == 'acoustic_voice_anchor_v2':
        return _voice_span_v2(selection, cue, width)[1]
    if activity.get('evidence_kind') != 'acoustic_phrase_anchor':
        return 0
    word = activity['first_word']
    first, end = word['start_frame'], word['end_frame']
    if (type(first) is not int or type(end) is not int
            or not 0 <= first <= activity['onset_frame'] < end):
        raise ValueError('Acoustic anchor must retain its original first-word source span.')
    frames = max(0, cue-first)
    start = max(0, cue-width)
    head = min(128, cue-start) if cue-start > 1 else 0
    if frames and first < start+head:
        raise ValueError('Original first-word pre-roll cannot fit beyond the retained source pickup head fade.')
    if selection['cue_selection'].get('word_span_preroll_frames') != frames:
        raise ValueError('Declared first-word pre-roll differs from the selected source cue.')
    return frames


def prepare_from_evidence(source, separation_path, grid_path, destination, *, cue_policy='first_vocal',
                          vocal_evidence_path=None, vocal_pickup_policy='preserve_bounded_pickup',
                          headroom_policy='preserve_source_pcm', export_mp3=False,
                          vocal_anchor_policy='corroborated_word_timestamp'):
    """Prepare and verify saved WAVs from bound existing analysis evidence."""
    destination = Path(destination).absolute()
    if cue_policy == 'first_sustained_phrase':
        if vocal_anchor_policy not in ('first_sustained_phrase_v1', 'first_sustained_context_v1'):
            raise ValueError('Sustained phrase cue requires its separate explicit anchor policy.')
    elif (vocal_anchor_policy not in ('corroborated_word_timestamp', 'acoustic_phrase_start_v1', 'acoustic_phrase_start_v2')
            or vocal_anchor_policy != 'corroborated_word_timestamp' and cue_policy != 'first_vocal'):
        raise ValueError('Unsupported vocal anchor policy for the requested cue.')
    if headroom_policy not in ('preserve_source_pcm', 'uniform_output_gain', 'final_peak_minus3_v1'):
        raise ValueError('Unknown intro headroom policy.')
    if type(export_mp3) is not bool or export_mp3 and headroom_policy != 'final_peak_minus3_v1':
        raise ValueError('MP3 export requires the versioned final peak policy.')
    uniform = headroom_policy == 'uniform_output_gain'
    final_peak = headroom_policy == 'final_peak_minus3_v1'
    if destination.exists():
        raise FileExistsError('Intro output directory already exists.')
    source, canonical, stems, grid, info, dependencies = _inputs(source, separation_path, grid_path)
    anchor_evidence_options = ({'vocal_anchor_policy': vocal_anchor_policy}
                               if vocal_anchor_policy != 'corroborated_word_timestamp' else {})
    vocal_evidence = _vocal_entry_input(vocal_evidence_path, source, canonical, stems, info, dependencies,
                                       **anchor_evidence_options)
    selection = select_intro(stems, grid, cue_policy=cue_policy, vocal_evidence=vocal_evidence,
                             vocal_pickup_policy=vocal_pickup_policy, vocal_anchor_policy=vocal_anchor_policy)
    result = {'status': 'complete', 'source_sha256': dependencies[str(source)],
              'preparation_status': 'unsupported', 'selection': selection, 'headroom_policy': headroom_policy,
              'professional_qualified': False, 'voice_absence_established': False,
              'dependencies_sha256': dependencies, 'vocal_anchor_policy': vocal_anchor_policy,
              'limitations': ['Musical meter, donor and cue are estimated; no expert acceptance.',
                             'Broad separated accompaniment may contain vocal leakage.',
                              ('Original song body has only a recorded common output attenuation.' if uniform or final_peak
                              else 'Original song body is preserved as decoded FLOAT32 PCM.')]}
    if selection['status'] != 'selected':
        _verify(dependencies)
        destination.mkdir(parents=True, exist_ok=False)
        atomic_json(destination/'intro.json', result)
        return result
    try:
        options = {'defer_output_headroom': True} if uniform or final_peak else {}
        selection, base, effect, construction, reference = _prepare_ranked_donor(
            stems, selection, canonical, info, dependencies, **options)
    except IntroHeadroomError as error:
        destination.mkdir(parents=True, exist_ok=False)
        failure = {'status': 'failed', 'preparation_status': 'failed', 'published': False,
                   'error': str(error), 'headroom_evidence': error.evidence,
                   'source_sha256': dependencies[str(source)], 'professional_qualified': False}
        atomic_json(destination/'failure.json', failure)
        atomic_json(destination/'intro.json', failure)
        raise
    result['selection'] = selection
    cue = selection['cue_source_frame']
    width = len(base)-construction['final_bar_start_frame']
    preroll_source_start = max(0, cue-width)
    word_preroll = _word_span_preroll(selection, cue, width)
    with sf.SoundFile(canonical) as reader:
        reader.seek(preroll_source_start)
        preroll = reader.read(min(cue, width), dtype='float32', always_2d=True)
    melody_entry = {'status': 'not_applicable', 'reason': 'No source preroll.'}
    if len(preroll):
        with sf.SoundFile(stems['other']) as reader:
            reader.seek(preroll_source_start)
            other_preroll = reader.read(len(preroll), dtype='float32', always_2d=True)
        pickup = selection.get('cue_selection', {}).get('vocal_pickup_frames', 0)
        protected = min(len(preroll), max(pickup, word_preroll, math.ceil(len(preroll)/selection['beats_per_bar'])))
        preroll, melody_entry = fade_melody_preroll(preroll, other_preroll, info.samplerate,
                                                 protected_tail_frames=protected)
        melody_entry.update(status='applied', source_start_frame=preroll_source_start,
                            source_end_frame=cue, body_after_cue_modified=False)
    prefix, junction = prepare_prefix_with_level_review(
        base, effect, preroll, info.samplerate, construction['final_bar_start_frame'],
        selection['beats_per_bar'], reference, **options)
    junction.update(source_preroll_start_frame=preroll_source_start, melody_entry=melody_entry)
    if vocal_anchor_policy == 'acoustic_phrase_start_v1':
        word = selection['cue_selection']['vocal_activity']['first_word']
        result['acoustic_anchor_preservation'] = {
            'policy': vocal_anchor_policy,
            'original_first_word_source_span_frames': [word['start_frame'], word['end_frame']],
            'original_first_word_output_span_frames': [len(prefix)+word['start_frame']-cue, len(prefix)+word['end_frame']-cue],
            'acoustic_onset_source_frame': selection['cue_selection']['vocal_onset_frame'],
            'bar_cue_source_frame': cue, 'word_span_preroll_frames': word_preroll,
            'source_preroll_start_frame': preroll_source_start,
            'source_pickup_head_fade_frames': junction['source_pickup_head_fade_frames'],
            'protected_tail_frames': melody_entry.get('protected_tail_frames', 0),
            'first_word_span_trimmed_or_shifted': False,
            'pre_roll_voice_presence_or_absence_established': False,
            'limitations': ['Span preservation is a conservative source mapping, not verified first phonation or lexical timing.',
                            'The protected source contribution can overlap donor/effect audio in the final bar; its output is not isolated PCM.']}

    if vocal_anchor_policy == 'acoustic_phrase_start_v2':
        span, protected_frames = _voice_span_v2(selection, cue, width)
        result['acoustic_voice_anchor_preservation_v2'] = {
            'schema': 'acoustic-voice-span-preservation-v2', 'policy': vocal_anchor_policy,
            'protected_source_span_frames': span,
            'protected_output_span_frames': [len(prefix)+span[0]-cue, len(prefix)+span[1]-cue],
            'acoustic_onset_source_frame': selection['cue_selection']['vocal_onset_frame'],
            'bar_cue_source_frame': cue, 'protected_span_preroll_frames': protected_frames,
            'source_preroll_start_frame': preroll_source_start,
            'source_pickup_head_fade_frames': junction['source_pickup_head_fade_frames'],
            'protected_tail_frames': melody_entry.get('protected_tail_frames', 0),
            'protected_span_trimmed_or_shifted': False, 'first_phonation_or_lead_vocal_qualified': False}

    if vocal_anchor_policy == 'first_sustained_phrase_v1':
        span, protected_frames = _sustained_span(selection, cue, width)
        grouping = selection['cue_selection']['vocal_activity']['voice_grouping']
        result['sustained_phrase_preservation_v1'] = {
            'schema': 'sustained-phrase-span-preservation-v1', 'policy': vocal_anchor_policy,
            'protected_source_span_frames': span,
            'protected_output_span_frames': [len(prefix)+span[0]-cue, len(prefix)+span[1]-cue],
            'selected_group_index': grouping['selected_group_index'],
            'omitted_prefix_group_indices': grouping['omitted_prefix_group_indices'],
            'acoustic_onset_source_frame': selection['cue_selection']['vocal_onset_frame'],
            'bar_cue_source_frame': cue, 'protected_span_preroll_frames': protected_frames,
            'source_preroll_start_frame': preroll_source_start,
            'source_pickup_head_fade_frames': junction['source_pickup_head_fade_frames'],
            'protected_tail_frames': melody_entry.get('protected_tail_frames', 0),
            'protected_span_trimmed_or_shifted': False, 'earlier_voice_classified_as_effects': False,
            'first_phonation_or_lead_vocal_qualified': False}

    if vocal_anchor_policy == 'first_sustained_context_v1':
        span, protected_frames = _context_span(selection, cue, width)
        grouping = selection['cue_selection']['vocal_activity']['voice_grouping']
        result['sustained_context_preservation_v1'] = {
            'schema': 'sustained-context-span-preservation-v1', 'policy': vocal_anchor_policy,
            'protected_source_span_frames': span,
            'protected_output_span_frames': [len(prefix)+span[0]-cue, len(prefix)+span[1]-cue],
            'selected_group_index': grouping['selected_group_index'],
            'omitted_prefix_group_indices': grouping['omitted_prefix_group_indices'],
            'acoustic_onset_source_frame': selection['cue_selection']['vocal_onset_frame'],
            'bar_cue_source_frame': cue, 'protected_span_preroll_frames': protected_frames,
            'source_preroll_start_frame': preroll_source_start,
            'source_pickup_head_fade_frames': junction['source_pickup_head_fade_frames'],
            'protected_tail_frames': melody_entry.get('protected_tail_frames', 0),
            'protected_span_trimmed_or_shifted': False, 'earlier_voice_classified_as_effects': False,
            'first_phonation_or_lead_vocal_qualified': False}

    output_gain = 1.
    uniform_report = None
    if uniform:
        prefix, output_gain, uniform_report = _uniform_headroom(prefix, canonical, reference, info)
        junction['prefix_peak_before_uniform_gain'] = junction['prefix_peak']
        junction['prefix_peak'] = float(np.max(np.abs(prefix)))
        junction['post_cue_gain'] = output_gain
        junction['base_before_final_bar_identity_before_uniform_gain'] = junction.pop('base_before_final_bar_sample_identity')
        junction['base_before_final_bar_constant_gain_equivalence'] = True
        construction['level_matching'].update(
            final_output_gain_db=uniform_report['applied_gain_db'], body_gain=output_gain,
            body_modified=output_gain != 1.,
            final_matched_intro=uniform_report['gained_intro_phrase'],
            final_source_reference=uniform_report['gained_reference'],
            matched_reference_delta_lu=uniform_report['matched_reference_delta_lu'])
        construction['candidate_level_review']['limitations'] = [
            'The selected donor passes relative levels; saved-output headroom remains pending.',
            'The complete intro and source body receive only one recorded constant output attenuation.',
            'No clipping, limiting, compression, source-file mutation or musical qualification is implied.']
        junction['level_review']['limitations'] = [
            'This records private pre-trim geometry and local continuity review.',
            'Complete saved output requires separate peak and continuity validation after common gain.',
            'Local M/S checks do not establish groove or professional musical judgment.']
    if not np.isfinite(prefix).all() or not final_peak and float(np.max(np.abs(prefix))) >= 1:
        raise ValueError('Intro/pickup overlap lacks supported sample headroom; original body cannot be normalized.')
    _verify(dependencies)
    destination.mkdir(parents=True, exist_ok=False)
    full, intro, preview = (destination/name for name in ('prepared-song.wav', 'intro.wav', 'preview.wav'))
    scratch = None
    expected_body = hashlib.sha256()
    original_body = hashlib.sha256()
    try:
        if final_peak:
            scratch = tempfile.TemporaryDirectory(prefix='.intro-peak-', dir=destination)
            full = Path(scratch.name)/'assembled.wav'
        else:
            sf.write(intro, prefix, info.samplerate, subtype='FLOAT')
        with sf.SoundFile(full, 'x', samplerate=info.samplerate, channels=2, subtype='FLOAT', format='WAV') as writer:
            writer.write(prefix)
            with sf.SoundFile(canonical) as reader:
                reader.seek(cue)
                for chunk in reader.blocks(blocksize=16384, dtype='float32', always_2d=True):
                    if not np.isfinite(chunk).all():
                        raise ValueError('Original source body contains nonfinite audio.')
                    original_body.update(chunk.astype('<f4', copy=False).tobytes())
                    gained = apply_uniform_output_gain(chunk, output_gain) if uniform else chunk
                    expected_body.update(gained.astype('<f4', copy=False).tobytes())
                    writer.write(gained)
        mp3 = None
        if final_peak:
            full, intro, preview, mp3, peak_report = _final_peak_outputs(
                full, destination, len(prefix), info, export_mp3=export_mp3)
            output_gain = peak_report['mastering']['applied_gain_linear']
            expected_body = hashlib.sha256()
            with sf.SoundFile(canonical) as reader:
                reader.seek(cue)
                for chunk in reader.blocks(blocksize=16384, dtype='float32', always_2d=True):
                    expected_body.update(apply_uniform_output_gain(chunk, output_gain).astype('<f4', copy=False).tobytes())
            result['final_peak'] = peak_report
            junction.update(post_cue_gain=output_gain, prefix_peak_before_final_gain=junction['prefix_peak'],
                            prefix_peak=float(np.max(np.abs(apply_uniform_output_gain(prefix, output_gain)))))
            junction['base_before_final_bar_identity_before_final_gain'] = junction.pop('base_before_final_bar_sample_identity')
            junction['base_before_final_bar_constant_gain_equivalence'] = True
            construction['level_matching'].update(final_output_gain_db=peak_report['mastering']['applied_gain_db'],
                                                  body_gain=output_gain, body_modified=output_gain != 1.,
                                                  status='matched_with_verified_final_peak_minus3')
        actual_body = hashlib.sha256()
        with sf.SoundFile(full) as reader:
            if reader.frames != len(prefix)+info.frames-cue:
                raise ValueError('Saved intro timeline differs from original body mapping.')
            reader.seek(len(prefix))
            for chunk in reader.blocks(blocksize=16384, dtype='float32', always_2d=True):
                actual_body.update(chunk.astype('<f4', copy=False).tobytes())
            if not final_peak:
                reader.seek(0)
                sf.write(preview, reader.read(min(reader.frames, info.samplerate*60), dtype='float32', always_2d=True),
                         info.samplerate, subtype='FLOAT')
        if actual_body.hexdigest() != expected_body.hexdigest():
            raise ValueError('Saved source body PCM differs from its declared constant-gain transform.')
        handoff_levels = audit_intro_handoff(full, len(prefix))
        measured_output = handoff_levels['meter']['summary']
        peak = measured_output.get('true_peak_dbfs')
        output_peak_ceiling = -3. if final_peak else -1.15 if uniform else -1.1
        if type(peak) not in (int, float) or not math.isfinite(peak) or peak > output_peak_ceiling:
            raise ValueError(f'Saved output true peak is unavailable or exceeds {output_peak_ceiling}dBTP; qualified mastering is required.')
        if handoff_levels['status'] != 'passed_engineering_policy':
            raise ValueError('Saved handoff loudness requires revision: '+handoff_levels.get('reason', 'unavailable evidence'))
        if uniform_report is not None:
            uniform_report.update(status='passed_complete_saved_output_peak_and_continuity',
                                  saved_output_true_peak_dbfs=peak,
                                  saved_output_sha256=file_hash(full))
            result['uniform_output_headroom'] = uniform_report
            construction['level_matching']['status'] = 'matched_with_verified_uniform_output_headroom'
            construction['candidate_level_review']['saved_output_headroom_verified'] = True
            junction['level_review']['final_saved_output_validation'] = {
                'status': handoff_levels['status'], 'true_peak_dbfs': peak,
                'momentary_delta_lu': handoff_levels['momentary_delta_lu'],
                'short_term_delta_lu': handoff_levels['short_term_delta_lu'],
                'source_sha256': file_hash(full)}
        _verify(dependencies)
        result.update(preparation_status='prepared_experimental', sample_rate_hz=info.samplerate,
                      cue_source_frame=cue, cue_output_frame=len(prefix), construction=construction,
                      junction=junction, output_loudness=measured_output, handoff_levels=handoff_levels,
                      audio={'full': str(full), 'intro': str(intro), 'preview': str(preview)},
                      output_sha256={p.name: file_hash(p) for p in (full, intro, preview)},
                      verification={'original_decode_matches_canonical_pcm': True,
                                    'body_float32_pcm_identity': original_body.hexdigest() == actual_body.hexdigest(),
                                    'body_uniform_gain_equivalence': expected_body.hexdigest() == actual_body.hexdigest(),
                                    'body_gain_linear': output_gain,
                                    'source_body_pcm_sha256': original_body.hexdigest(),
                                    'expected_gained_body_pcm_sha256': expected_body.hexdigest(),
                                    'saved_body_pcm_sha256': actual_body.hexdigest(), 'inserted_gap_frames': 0})
        if mp3 is not None:
            result['audio']['mp3'] = str(mp3)
            result['output_sha256'][mp3.name] = file_hash(mp3)
        verify_intro_publication(result, destination, source)
        atomic_json(destination/'intro.json', result)
        _verify(dependencies)
        return result
    except Exception as error:
        failure = {'status': 'failed', 'preparation_status': 'failed', 'type': type(error).__name__,
                   'error': str(error), 'published': False}
        atomic_json(destination/'failure.json', failure)
        atomic_json(destination/'intro.json', failure)
        raise
    finally:
        if scratch is not None:
            try:
                scratch.cleanup()
            except Exception as error:
                revoke_intro_publication(destination, error)
                raise


def prepare_intro(source, output_root, *, separation_path=None, grid_path=None, cue_policy='first_vocal',
                  vocal_evidence_path=None, language=None, vocal_pickup_policy='preserve_bounded_pickup',
                  headroom_policy='final_peak_minus3_v1', export_mp3=False,
                  vocal_anchor_policy='corroborated_word_timestamp'):
    """Public command: reuse evidence or invoke explicitly installed local models."""
    from .jobs import run_worker
    source, output_root = Path(source).resolve(strict=True), Path(output_root).absolute()
    if cue_policy == 'first_sustained_phrase':
        if vocal_anchor_policy not in ('first_sustained_phrase_v1', 'first_sustained_context_v1'):
            raise ValueError('Sustained phrase cue requires its separate explicit anchor policy.')
    elif (vocal_anchor_policy not in ('corroborated_word_timestamp', 'acoustic_phrase_start_v1', 'acoustic_phrase_start_v2')
            or vocal_anchor_policy != 'corroborated_word_timestamp' and cue_policy != 'first_vocal'):
        raise ValueError('Unsupported vocal anchor policy for the requested cue.')
    if cue_policy != 'first_sustained_phrase' and cue_policy not in {'first_vocal', 'opening'}:
        raise ValueError('Unsupported intro source cue policy.')
    if vocal_pickup_policy not in {'preserve_bounded_pickup', 'containing_bar', 'preserve_half_beat_pickup'}:
        raise ValueError('Unsupported intro vocal pickup policy.')
    if headroom_policy not in {'preserve_source_pcm', 'uniform_output_gain', 'final_peak_minus3_v1'}:
        raise ValueError('Unsupported intro headroom policy.')
    if type(export_mp3) is not bool or export_mp3 and headroom_policy != 'final_peak_minus3_v1':
        raise ValueError('MP3 export requires the versioned final peak policy.')
    deadline = time.monotonic()+1800
    def remaining(maximum):
        seconds = min(maximum, deadline-time.monotonic())
        if seconds < 1:
            raise ValueError('Intro request exceeded its complete 1800-second allowance.')
        return seconds
    if grid_path is None:
        from .models import installed_model
        if installed_model() is None:
            raise ValueError('Installed rhythm model is required before automatic intro preparation.')
    if separation_path is None:
        from .stem_model import installed_stem_model
        if installed_stem_model() is None:
            raise ValueError('Installed stem model is required before automatic intro preparation.')
    needs_vocal_model = cue_policy in ('first_vocal', 'first_sustained_phrase') and vocal_evidence_path is None
    if needs_vocal_model:
        from .intro_worker import installed_vocal_entry_models
        installed_vocal_entry_models()
    if separation_path is None or grid_path is None or needs_vocal_model:
        import psutil
        if psutil.virtual_memory().available < 1536*1024**2:
            raise ValueError('Automatic model preparation requires at least 1536 MiB available RAM.')
    if separation_path is None:
        from .separation import separate
        separation_path = Path(separate(source, output_root/'analysis', timeout_seconds=remaining(1200))['result_path'])
    if grid_path is None:
        grid = _automatic_rhythm_grid(source, separation_path, output_root, remaining)
        folder = output_root/('intro-grid-'+uuid.uuid4().hex)
        folder.mkdir(parents=True, exist_ok=False)
        grid_path = folder/'grid.json'
        atomic_json(grid_path, grid)
    if needs_vocal_model:
        evidence = run_worker(source, output_root/'analysis', module='djai.intro_worker',
                              result_name='intro.json', parameters={
                                  'mode': 'vocal_evidence', 'language': language,
                                   **({'word_context_policy': vocal_anchor_policy} if vocal_anchor_policy == 'first_sustained_context_v1' else {}),
                                  'separation_path': str(Path(separation_path).resolve(strict=True)),
                                  'grid_path': str(Path(grid_path).resolve(strict=True)),
                                  'separation_sha256': file_hash(Path(separation_path)),
                                  'grid_sha256': file_hash(Path(grid_path))},
                              timeout_seconds=remaining(900), memory_mib=3072)
        vocal_evidence_path = Path(evidence['result_path'])
    parameters = {'cue_policy': cue_policy, 'vocal_pickup_policy': vocal_pickup_policy,
                  'separation_path': str(Path(separation_path).resolve(strict=True)),
                  'grid_path': str(Path(grid_path).resolve(strict=True)),
                  'separation_sha256': file_hash(Path(separation_path)), 'grid_sha256': file_hash(Path(grid_path))}
    if vocal_anchor_policy != 'corroborated_word_timestamp':
        parameters['vocal_anchor_policy'] = vocal_anchor_policy
    if headroom_policy != 'preserve_source_pcm':
        parameters['headroom_policy'] = headroom_policy
    if export_mp3:
        parameters['export_mp3'] = True
    if vocal_evidence_path is not None:
        parameters.update(vocal_evidence_path=str(Path(vocal_evidence_path).resolve(strict=True)),
                          vocal_evidence_sha256=file_hash(Path(vocal_evidence_path)))
    return run_worker(source, output_root, module='djai.intro_worker', result_name='intro.json',
                      parameters=parameters, timeout_seconds=remaining(600), memory_mib=512)



def _context_report_projection(report, context, canonical):
    """Replay the additional raw decoder; never trust saved accepted/context words."""
    from .intro_selection import phrase_context_window
    from .lyrics_worker import inspect_decoded_segments
    if (report.get('schema') != 'phrase-context-word-timing-v1'
            or report.get('word_context_policy') != 'first_sustained_context_v1'
            or report.get('source_sha256') != context['source_sha256']
            or report.get('source_timeline') != context['native_source_timeline']
            or report.get('model') != context['word_model'] or report.get('backend') != 'turbo-int8'
            or report.get('canonical') != canonical or report.get('time_origin_seconds') != 0
            or report.get('global_opening_report_replaced') is not False
            or report.get('decoder_parameters') != {'language': None, 'task': 'transcribe',
                'word_timestamps': True, 'temperature': 0, 'beam_size': 3,
                'condition_on_previous_text': False, 'vad_filter': False}):
        raise ValueError('Context decoder/source/model/canonical association differs.')
    if context['grouping'].get('status') == 'unsupported':
        if (report.get('status') != 'unsupported' or report.get('reason') != context['grouping']['reason']
                or report.get('additional_context_calls') != 0):
            raise ValueError('Unsupported context grouping was relabeled.')
        return {'schema': 'validated-phrase-context-v1', 'status': 'unsupported', 'reason': report['reason']}
    geometry = phrase_context_window(context['grouping'], context['sample_rate_hz'], context['frames'], canonical['frames'])
    window = report.get('window')
    if report.get('status') != 'complete' or report.get('additional_context_calls') != 1 or window != geometry or not isinstance(report.get('decoded_segments'), list) or len(report['decoded_segments']) > 1024:
        raise ValueError('Context raw window offset/group/native geometry differs.')
    accepted, _ = inspect_decoded_segments(report['decoded_segments'], geometry['start_seconds'], geometry['end_seconds']-geometry['start_seconds'])
    if accepted != report.get('segments'):
        raise ValueError('Context accepted words differ from the raw decoder.')
    detected = report.get('detected_language')
    if not isinstance(detected, dict) or not isinstance(detected.get('code'), (str, type(None))):
        raise ValueError('Context language provenance is missing.')
    rate = context['sample_rate_hz']; words = []
    for segment in accepted:
        for word in segment['words']:
            first, last = round(word['start_seconds']*rate), round(word['end_seconds']*rate)
            if not 0 <= first < last <= context['frames'] or not word['text'].strip():
                raise ValueError('Context raw word lies outside the native source.')
            words.append({'start_frame': first, 'end_frame': last, 'text': word['text'],
                'score': word['score'], 'language': detected['code'], 'segment_text': segment['text']})
    return {'schema': 'validated-phrase-context-v1', 'status': 'complete',
        'source_sha256': context['source_sha256'], 'canonical_frames_16k': canonical['frames'],
        'window': geometry, 'words': words, 'grid_reference': report['grid_reference']}


def _context_vocal_projection(result, root, source):
    """Validate original complete reports first, then the genuinely additional report."""
    if result.get('_report_path_rebindings'):
        raise ValueError('Context policy currently requires original owned evidence, not rebound context paths.')
    if (result.get('word_context_policy') != 'first_sustained_context_v1'
            or set(result.get('reports', {})) != {'voice', 'words', 'phrase_context'}):
        raise ValueError('Additional context report is missing or another policy was supplied.')
    record = result['reports']['phrase_context']; exports = result['evidence_exports_sha256']
    if not isinstance(record, dict) or set(record) != {'path', 'sha256'}:
        raise ValueError('Typed context report reference differs.')
    path = Path(record['path']).absolute()
    if (Path(root) not in path.parents or path.resolve(strict=True) != path
            or exports.get(str(path)) != record['sha256'] or file_hash(path) != record['sha256']):
        raise ValueError('Additional context report changed or escaped its original owner.')
    base = dict(result, reports={k: result['reports'][k] for k in ('voice', 'words')},
                evidence_exports_sha256={k: v for k, v in exports.items() if k != str(path)})
    original_exports, context = _vocal_report_projection(base, root, source, include_sustained_context=True)
    report = _read(path); words = _read(result['reports']['words']['path'])
    if words.get('language') is not None:
        raise ValueError('Context policy cannot inherit a global decoder language hint.')
    phrase = _context_report_projection(report, context, words['canonical'])
    grid_record = report.get('grid_reference')
    if not isinstance(grid_record, dict) or set(grid_record) != {'path', 'sha256'}:
        raise ValueError('Context needs its original observed grid proof.')
    grid_path = Path(grid_record['path']).absolute()
    if (grid_path.resolve(strict=True) != grid_path
            or result['dependencies_sha256'].get(str(grid_path)) != grid_record['sha256']
            or file_hash(grid_path) != grid_record['sha256'] or _read(grid_path).get('source_sha256') != result['source_sha256']):
        raise ValueError('Context observed grid belongs to another original source or owner.')
    if set(exports) != set(original_exports)|{str(path)}:
        raise ValueError('Exactly the old four exports plus one real context report are required.')
    phrase.update(report_path=str(path), report_sha256=record['sha256'])
    _verify(exports)
    _verify(result['dependencies_sha256'])
    return exports, context, phrase

def _replay_context_activity(activity):
    """Bind group replay to the original validated report, never saved labels."""
    from .intro_worker import voice_intervals
    from .intro_selection import sustained_phrase_groups, context_phrase_record, _same_sustained_record
    if (activity.get('schema') != 'first-sustained-context-anchor-v1'
            or activity.get('evidence_kind') != 'first_sustained_context_phrase'
            or activity.get('vocal_anchor_policy') != 'first_sustained_context_v1'):
        raise ValueError('Sustained phrase evidence needs its own unmodified schema and policy.')
    context = activity.get('raw_voice_context', {})
    path = Path(context.get('voice_report_path', '')).absolute()
    if path.resolve(strict=True) != path or file_hash(path) != context.get('voice_report_sha256'):
        raise ValueError('Sustained phrase raw voice report changed or became an alias.')
    voice = _read(path)
    rate, frames, end = context.get('sample_rate_hz'), context.get('frames'), context.get('coverage_end_frame')
    if (voice.get('source_sha256') != context.get('source_sha256')
            or voice.get('model') != context.get('model')
            or voice.get('source_timeline') != context.get('native_source_timeline')
            or voice.get('configuration', {}).get('diagnostic_threshold') != .51
            or voice.get('configuration', {}).get('comparison') != 'strictly_greater'):
        raise ValueError('Sustained phrase report/source/model configuration association differs.')
    events = voice_intervals(voice, rate, frames, end, retain_short_positive=True)
    if (not _same_sustained_record(events, context.get('all_positive_intervals'))
            or not _same_sustained_record(sustained_phrase_groups(events, rate, frames, end), context.get('grouping'))):
        raise ValueError('Sustained phrase events or group membership differ from the actual raw report.')
    word_path = Path(context.get('words_report_path', '')).absolute()
    if word_path.resolve(strict=True) != word_path or file_hash(word_path) != context.get('words_report_sha256'):
        raise ValueError('Sustained phrase original ASR report changed.')
    words = _read(word_path)
    if (words.get('source_sha256') != context.get('source_sha256')
            or words.get('model') != context.get('word_model')
            or words.get('source_timeline') != voice.get('source_timeline')
            or words.get('time_origin_seconds') != 0):
        raise ValueError('Sustained phrase ASR/report source-clock association changed.')
    from .lyrics_worker import inspect_decoded_segments
    projected, offset = [], 0.
    for window in words.get('windows', []):
        finish = min(offset+30., end/rate)
        if window.get('start_seconds') != offset or abs(window.get('end_seconds', -1)-finish) > 1/16000:
            raise ValueError('Sustained phrase original ASR coverage has a gap or changed boundary.')
        accepted, _ = inspect_decoded_segments(window.get('decoded_segments'), offset, finish-offset)
        if accepted != window.get('segments'):
            raise ValueError('Sustained phrase ASR accepted words differ from the raw decoder.')
        for segment in accepted:
            for word in segment['words']:
                first, last = round(word['start_seconds']*rate), round(word['end_seconds']*rate)
                if 0 <= first < last <= end and word['text'].strip():
                    projected.append({'start_frame': first, 'end_frame': last, 'text': word['text'],
                        'score': word['score'], 'language': window['detected_language']['code'], 'segment_text': segment['text']})
        offset = finish
    transcript = activity.get('original_transcription', {})
    if abs(offset-end/rate) > 1/16000 or transcript.get('words') != projected:
        raise ValueError('Sustained phrase original transcription was erased or changed.')
    supplied = activity.get('phrase_context', {})
    report_path = Path(supplied.get('report_path', '')).absolute()
    if report_path.resolve(strict=True) != report_path or file_hash(report_path) != supplied.get('report_sha256'):
        raise ValueError('Original context report changed.')
    report = _read(report_path)
    phrase = _context_report_projection(report, context, words['canonical'])
    phrase.update(report_path=str(report_path), report_sha256=supplied['report_sha256'])
    if not _same_sustained_record(phrase, supplied):
        raise ValueError('Context word projection or source/window association changed.')
    grid_record = report['grid_reference']; grid_path = Path(grid_record['path']).absolute()
    if grid_path.resolve(strict=True) != grid_path or file_hash(grid_path) != grid_record['sha256']:
        raise ValueError('Original context grid changed.')
    replay = context_phrase_record(context, transcript, phrase, _read(grid_path), activity.get('pickup_policy'))
    if not _same_sustained_record(activity, dict(replay, method=activity.get('method'), vocals_sha256=activity.get('vocals_sha256'))):
        raise ValueError('Context entry group, active cut, original words or protected span changed.')
    if file_hash(report_path) != supplied['report_sha256'] or file_hash(grid_path) != grid_record['sha256']:
        raise ValueError('Original context report/grid changed during replay.')
    return replay

def _context_span(selection, cue, width):
    entry = selection.get('cue_selection', {}); activity = entry.get('vocal_activity', {})
    replay = _replay_context_activity(activity)
    span, onset = replay['protected_source_span_frames'], replay['onset_frame']
    if (selection.get('cue_policy') != 'first_sustained_phrase'
            or any(type(x) is not int for x in [*span, onset, cue, width])
            or not 0 <= span[0] <= onset < span[1] or width <= 0):
        raise ValueError('A separate sustained phrase cue and native protected span are required.')
    preroll = max(0, cue-span[0]); start = max(0, cue-width)
    head = min(128, cue-start) if cue-start > 1 else 0
    if (preroll and span[0] < start+head
            or entry.get('protected_span_preroll_frames') != preroll
            or entry.get('protected_vocal_source_span_frames') != span):
        raise ValueError('Selected sustained phrase or original lexical pickup cannot be trimmed or head-faded.')
    return span, preroll

def _verify_context_anchor(result):
    cue, output = result.get('cue_source_frame'), result.get('cue_output_frame')
    final_bar = result.get('construction', {}).get('final_bar_start_frame')
    if any(type(v) is not int for v in (cue, output, final_bar)):
        raise ValueError('Sustained phrase publication lacks native integer cue geometry.')
    selection = result.get('selection', {}); entry = selection.get('cue_selection', {})
    activity = entry.get('vocal_activity', {}); context = activity.get('raw_voice_context', {})
    span, preroll = _context_span(selection, cue, output-final_bar)
    proof = result.get('sustained_context_preservation_v1', {}); junction = result['junction']
    onset = activity['onset_frame']
    if (proof.get('schema') != 'sustained-context-span-preservation-v1'
            or proof.get('policy') != 'first_sustained_context_v1'
            or 'acoustic_anchor_preservation' in result or 'acoustic_voice_anchor_preservation_v2' in result
            or context.get('source_sha256') != result.get('source_sha256')
            or result.get('dependencies_sha256', {}).get(context.get('voice_report_path')) != context.get('voice_report_sha256')
            or result.get('dependencies_sha256', {}).get(context.get('words_report_path')) != context.get('words_report_sha256')
            or not result.get('verification', {}).get('body_uniform_gain_equivalence')
            or 'sustained_phrase_preservation_v1' in result
            or result.get('dependencies_sha256', {}).get(activity['phrase_context']['report_path']) != activity['phrase_context']['report_sha256']
            or result.get('dependencies_sha256', {}).get(activity['phrase_context']['grid_reference']['path']) != activity['phrase_context']['grid_reference']['sha256']
            or entry.get('vocal_onset_frame') != onset or entry.get('source_frame') != cue
            or selection.get('cue_source_frame') != cue
            or proof.get('protected_source_span_frames') != span
            or proof.get('protected_output_span_frames') != [output+span[0]-cue, output+span[1]-cue]
            or proof.get('selected_group_index') != activity['voice_grouping']['selected_group_index']
            or proof.get('omitted_prefix_group_indices') != activity['voice_grouping']['omitted_prefix_group_indices']
            or proof.get('acoustic_onset_source_frame') != onset or proof.get('bar_cue_source_frame') != cue
            or proof.get('protected_span_preroll_frames') != preroll
            or proof.get('source_preroll_start_frame') != max(0, cue-(output-final_bar))
            or junction.get('source_preroll_start_frame') != proof.get('source_preroll_start_frame')
            or proof.get('source_pickup_head_fade_frames') != junction.get('source_pickup_head_fade_frames')
            or proof.get('protected_tail_frames') != junction.get('melody_entry', {}).get('protected_tail_frames', 0)
            or proof.get('protected_tail_frames', 0) < preroll or junction.get('trimmed_preroll_frames') != 0
            or proof.get('protected_span_trimmed_or_shifted') is not False
            or proof.get('earlier_voice_classified_as_effects') is not False
            or proof.get('first_phonation_or_lead_vocal_qualified') is not False):
        raise ValueError('Sustained phrase publication or permitted-prefix mapping is inconsistent.')
