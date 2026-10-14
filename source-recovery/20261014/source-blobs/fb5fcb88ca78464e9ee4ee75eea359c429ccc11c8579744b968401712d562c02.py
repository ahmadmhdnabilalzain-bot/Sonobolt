"""Experimental admission around unchanged source-bound PCM/timemap kernels."""
from copy import deepcopy
import math
from pathlib import Path
import subprocess
import time

from demo_plan import RATE, digest, grid, stable_windows


def check_deadline(deadline):
    if not math.isfinite(deadline) or time.monotonic() >= deadline:
        raise TimeoutError('Original enclosing demo stage deadline expired.')


def load_track(row, C, component, proofs, deadline):
    cue, proof = C._read(row['cue_reference']); proofs.append(proof)
    if (cue.get('schema') != 'demo-second-chorus-handoff-estimate-v1'
            or cue.get('original_body_ingress_frame') != 0
            or cue.get('canonical_source_reference') != row['canonical_source_reference']):
        raise ValueError('Frozen automatic resolver does not match the original canonical source.')
    semantic = deepcopy(cue); claimed = semantic.pop('result_semantic_sha256',None)
    if C._digest(semantic) != claimed:
        raise ValueError('Frozen resolver semantic digest differs.')
    for dependency in cue['frozen_dependencies']:
        path=Path(dependency['path']);before=path.lstat()
        original=dependency['physical_owner']
        def owner(item):
            return [item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns]
        if owner(before)!=original:raise ValueError('Original resolver dependency owner changed.')
        declared=C._proof(dependency)
        if owner(path.lstat())!=original:raise ValueError('Original resolver dependency changed while admitting.')
        proofs.append(declared)
        check_deadline(deadline)
    source = deepcopy(cue['canonical_source_reference'])
    proofs.append(C._source(source))
    if (source['sample_rate_hz'], source['channels']) != (RATE, 2):
        raise ValueError('Demo canonical audio must be actual stereo44100 PCM.')
    for name in ('semantic_artifact_reference', 'rhythm_artifact_reference','separation_stage_reference'):
        _, declared = C._read(cue[name]); proofs.append(declared)
    separation, declared = C._read(cue['separation_reference']); proofs.append(declared)
    # The worker leaf, rather than caller-minted stem rows, owns this lineage.
    if (separation.get('status') != 'complete' or separation.get('canonical_path') != source['path']
            or separation.get('canonical_sha256') != source['sha256']
            or separation.get('canonical_frames') != source['frames']
            or separation.get('source_sha256') != cue['source_sha256']):
        raise ValueError('Actual original separation leaf does not own the canonical source.')
    stems = {}
    for entry in separation['stems']:
        name = entry['name']
        if name in stems or name not in ('drums','bass','other','vocals'):
            raise ValueError('Actual separation has unexpected or repeated components.')
        path = Path(entry['path'])
        stem = {**deepcopy(entry), 'bytes': path.stat().st_size}
        if (stem['frames'],stem['sample_rate_hz'],stem['channels']) != (source['frames'],RATE,2):
            raise ValueError('Actual stem header clock differs from canonical source.')
        if stem.get('time_origin_seconds') != 0 or stem.get('normalization_applied') is not False:
            raise ValueError('Actual stems lack unchanged full-source clock lineage.')
        proofs.append(C._source(stem)); stems[name] = stem
    if set(stems) != {'drums','bass','other','vocals'}:
        raise ValueError('All genuine stems, including excluded vocals, are required.')
    estimate = cue['second_chorus_estimate']
    if (not isinstance(estimate,dict) or estimate.get('estimated') is not True
            or type(estimate.get('protected_end_frame')) is not int
            or not 0 < estimate['protected_end_frame'] < source['frames']
            or estimate['protected_end_frame'] < estimate['end_frame']):
        raise ValueError('Frozen automatic second-chorus candidate unavailable.')
    track = {'track_id':row['track_id'], 'source_reference':source,
             'beat_frames':deepcopy(cue['beat_frames']), 'bar_beat_indices':deepcopy(cue['bar_beat_indices']),
             'native_bpm':cue['estimated_native_bpm'],
             'estimated_second_chorus_end_frame':estimate['protected_end_frame'],
             'cue_status':estimate['ordinal_status'], 'frozen_cue':deepcopy(cue), 'stems':stems,
             'cue_reference':deepcopy(row['cue_reference'])}
    grid(track)
    check_deadline(deadline)
    return track


def select_window(track, deadline):
    """Actual drum energy ranks only supported complete predicted eight-bar windows."""
    import numpy as np
    import soundfile as sf
    candidates = stable_windows(track)
    with sf.SoundFile(track['stems']['drums']['path']) as drums:
        for window in candidates:
            drums.seek(window['source_start_frame'])
            remaining = window['source_end_frame']-window['source_start_frame']
            energy = 0.; frames = 0
            while remaining:
                check_deadline(deadline)
                block = drums.read(min(16384,remaining),dtype='float64',always_2d=True)
                if block.shape[1] != 2 or not len(block) or not np.isfinite(block).all():
                    raise ValueError('Actual drum window is incomplete/nonfinite.')
                energy += float(np.sum(block*block)); frames += len(block); remaining -= len(block)
            window['actual_drum_rms'] = math.sqrt(energy/(frames*2))
    available = [w for w in candidates if w['actual_drum_rms'] > 1e-5]
    if not available:
        raise ValueError('Supported predicted bars contain no measurable drum signal.')
    # Real signal ranking; this does not certify meter, beat phase or stem quality.
    selected = max(available,key=lambda w:w['actual_drum_rms']/(1+10*w['interval_cv']))
    selected.update(source_reference=deepcopy(track['source_reference']),
                    method='actual_drum_RMS_rank_among_predicted_4_4_eight_bar_windows',
                    meter_status='estimated_unqualified', vocal_residual_status='unknown')
    selected['window_sha256'] = digest(selected)
    return selected


def pack(track, window, destination, C, component, proofs, deadline):
    check_deadline(deadline)
    rows = [deepcopy(track['stems'][name]) for name in ('drums','bass','other')]
    generated = {'window':deepcopy(window)}
    authority = {'track_id':track['track_id'],'cue_reference':track['cue_reference'],'window':window}
    packed = component._pack_components(authority,str(destination),generated=generated,rows=rows,
        proofs=deepcopy(proofs),publication_schema='experimental-djai-demo-component-pack-v1',
        publication_status='complete_estimated_demo_components',lineage_reference=track['cue_reference'],
        vocal_quality_status='excluded_model_vocal_stem_residual_leakage_unknown')
    manifest, proof = C._read(packed['component_manifest_reference'])
    proofs.append(proof)
    from djai.prepared_set.decision_authority import unique_original_proofs
    originals = unique_original_proofs(manifest['retained_dependencies'])
    expected = [p for p in originals if p['path'] == packed['path']]
    if len(expected) != 1:
        raise ValueError('Packed asset lacks original kernel output owner proof.')
    C._verify(originals)
    proofs.extend(originals)
    check_deadline(deadline)
    return packed


def admit_backend(reference, C, proofs, deadline):
    proof = C._proof(reference); proofs.append(proof)
    if reference.get('version') != '3.1.2' or reference.get('capability') != 'rubberband_offline_timemap':
        raise ValueError('Demo requires explicitly observed RubberBand3.1.2 offline timemap capability.')
    if (type(reference.get('version_returncode')) is not int
            or type(reference.get('help_returncode')) is not int
            or (reference['version_returncode'],reference['help_returncode'])!=(0,2)):
        raise ValueError('Native capability return convention differs from observed version0/help2.')
    import hashlib
    observed = {}
    for flag, key, code_key in (('--version','version_output_sha256','version_returncode'),
                               ('--help','help_output_sha256','help_returncode')):
        check_deadline(deadline)
        result = subprocess.run([proof['path'],flag],capture_output=True,timeout=deadline-time.monotonic(),check=False)
        if result.returncode != reference[code_key] or len(result.stdout)+len(result.stderr)>1024*1024:
            raise ValueError('Native backend capability observation failed.')
        payload = result.stdout+result.stderr
        if flag=='--version' and payload.strip()!=b'3.1.2':
            raise ValueError('Actual native version bytes differ from3.1.2.')
        observed[key] = hashlib.sha256(payload).hexdigest()
        observed[code_key] = result.returncode
        if observed[key] != reference.get(key):
            raise ValueError('Native backend version/help differs from frozen observation.')
        if flag == '--help' and not all(token in payload for token in (b'--timemap',b'--pitch',b'--fine')):
            raise ValueError('Actual backend help lacks required native timemap/pitch/R3 capability.')
    C._verify([proof]);check_deadline(deadline)
    return observed


def execute(plan, tracks, packs, folder, backend, proofs, deadline, C, component):
    from djai.prepared_set.decision_authority import unique_original_proofs
    lookup = {t['track_id']:t for t in tracks}
    assets = []
    for event in plan['prepared_events']:
        check_deadline(deadline)
        reference = packs[event['logical_track_id']] if event['asset_kind']=='generated_intro' else lookup[event['logical_track_id']]['source_reference']
        originals = unique_original_proofs(proofs)
        matches = [p for p in originals if p['path']==reference['path']]
        if len(matches)!=1:
            raise ValueError('Occurrence lacks original admission/pack source proof.')
        C._verify(originals)
        asset = component._execute_clock_asset(reference,str(folder/(event['event_id']+'.wav')),
            event=event,backend_reference=backend,source_proof=matches[0],proofs=deepcopy(originals),
            deadline=deadline,original=C._buffer([reference,event,backend]))
        assets.append(asset)
    return assets
