"""Inactive fixed six-recipe detector diagnostic; root dispatch only.

Source preparation never imports this module. No threshold fitting, separation,
new acquisition, alternate references, retry or vocal-absence decision.
"""
import time
STARTED = time.monotonic()
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import traceback

ROOT = Path('/workspaces/djai-engine')
HERE = Path(__file__).resolve().parent
OUTPUT = Path('/tmp/djai-residual-six-fc04eeee74b64617882a50dd8788725a')
RATE = 44100
FRAMES = 352800
CASE_IDS = ('C1_guitar_only', 'C2_singing_only', 'C3_equal_RMS_singing',
            'C4_minus20dB_singing', 'C5_damaged_accompaniment_same_voice',
            'C6_minus20dB_Arabic_speech')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def parents(path):
    rows = []
    for p in Path(path).parents:
        s = p.lstat()
        if p.resolve(strict=True) != p or not stat.S_ISDIR(s.st_mode):
            raise ValueError('Original calibration ancestor changed or is indirect.')
        rows.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return tuple(rows)


def fields(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def score_summary(artifact):
    """Recorded score-bin coverage only; never vocal-duration ground truth."""
    count = artifact['frame_count']
    if (count != 561 or artifact['frame_centers_seconds'] != [i/70 for i in range(count)]
            or artifact['source_duration_seconds'] != 8
            or artifact['configuration']['diagnostic_threshold'] != .51
            or artifact['configuration']['comparison'] != 'strictly_greater'
            or artifact['configuration']['silence_shortcut'] is not False):
        raise ValueError('Original detector timeline or operating policy differs.')
    result = {}
    for key in ('raw_scores', 'author_smoothed_scores'):
        scores = artifact[key]
        if len(scores) != count or any(not math.isfinite(v) or not 0 <= v <= 1 for v in scores):
            raise ValueError('Incomplete/nonfinite detector score record.')
        passing = [i for i, v in enumerate(scores) if v > .51]
        # The terminal center at8s contributes zero source-bin length.
        covered = sum(max(0., min(8., (i+1)/70)-i/70) for i in passing)
        result[key] = {'maximum': max(scores), 'strict_author_threshold_pass': bool(passing),
                       'passing_score_frames': len(passing), 'all_score_frames': count,
                       'unweighted_fraction': len(passing)/count,
                       'positive_length_score_bin_seconds': covered,
                       'not_vocal_duration_or_frame_accuracy': True}
    if len(artifact['raw_logits']) != count or any(not math.isfinite(v) for v in artifact['raw_logits']):
        raise ValueError('Incomplete/nonfinite raw logits.')
    result['synthetic_context'] = {
        'raw_nominal_support_canonical_samples': [-18467, 18466],
        'smoothed_nominal_support_canonical_samples': [-27287, 26971],
        'canonical_rate': 22050,
        'raw_frames_touching_padding': sum(i*315-18467 < 0 or i*315+18466 >= 176400 for i in range(count)),
        'smoothed_frames_touching_padding': sum(i*315-27287 < 0 or i*315+26971 >= 176400 for i in range(count)),
        'edge_counts_are_descriptive_not_label_exclusion': True,
        'resampling_boundary_influence_not_independently_measured': True}
    return result


def main():
    if Path.cwd() != ROOT or sys.version_info[:2] != (3, 11):
        raise ValueError('Use the fixed original cloud root and Python3.11.')
    if any(os.environ.get(k) != '2' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')):
        raise ValueError('Original CPU2 policy is required.')
    from djai.automatic_analysis import _queue_file_identity, _queue_publish
    from djai.mix_execution import ExecutionContext
    from djai.jobs import run_worker
    from djai.veracity_model import installed_veracity_model
    import psutil
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    from reference_metrics import measure_full, self_check

    process = psutil.Process(); birth = process.create_time(); known = {process.pid: birth}
    def resource_guard():
        root = psutil.Process(process.pid)
        if root.create_time() != birth or not root.is_running():
            raise RuntimeError('Original diagnostic process owner changed.')
        for child in [root, *root.children(recursive=True)]:
            try: known.setdefault(child.pid, child.create_time())
            except psutil.NoSuchProcess: pass
        rss = 0
        for pid, original in known.items():
            try:
                child = psutil.Process(pid)
                if child.create_time() == original and child.is_running(): rss += child.memory_info().rss
            except psutil.NoSuchProcess: pass
        if rss > 3072*1024**2 or psutil.virtual_memory().available < 256*1024**2:
            raise RuntimeError('Original process-tree memory/floor exceeded.')
    context = ExecutionContext(started_monotonic=STARTED, deadline_monotonic=STARTED+600,
        supervisor_guard=resource_guard, memory_mib=3072, available_floor_mib=256)
    budget = context.analysis_budget()
    if budget.reserve_render != 90 or budget.reserve_baseline != 10:
        raise ValueError('Original analysis/render reserve differs.')
    context_identity = (context.started, context.deadline, context.clock, context._supervisor_guard,
                        context.memory_mib, context.available_floor_mib, budget.deadline,
                        budget.clock, budget.supervisor_guard, budget.reserve_render, budget.reserve_baseline,
                        budget.memory_mib)
    proofs = {}; views = []; frozen_members = None
    def retain(path, reference=None):
        path = Path(path)
        if path in proofs:
            continuity()
        else:
            proofs[path] = _queue_file_identity(path)
        original = proofs[path]
        if reference is not None and (str(path), original[0][4], original[2]) != (
                reference['path'], reference['bytes'], reference['sha256']):
            raise ValueError('Declared original calibration identity differs.')
        return {'path': str(path), 'bytes': original[0][4], 'sha256': original[2]}
    def continuity():
        if context_identity != (context.started, context.deadline, context.clock, context._supervisor_guard,
                context.memory_mib, context.available_floor_mib, budget.deadline,
                budget.clock, budget.supervisor_guard, budget.reserve_render, budget.reserve_baseline,
                budget.memory_mib):
            raise ValueError('Original context changed; no deadline reset is admitted.')
        if context._launch is not None or context._closures:
            raise ValueError('Calibration cannot reuse a customer launch or closure.')
        if frozen_members is not None and sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) != frozen_members:
            raise ValueError('Current source membership changed.')
        for path, original in proofs.items():
            if (path.resolve(strict=True) != path or path.is_symlink()
                    or fields(path.lstat()) != original[0] or parents(path) != original[1]):
                raise ValueError('Original calibration leaf or ancestor changed.')
        for value, original in views:
            if encoded(value) != original: raise ValueError('Original calibration metadata changed.')
    def guard():
        context.guard(); budget.guard_analysis(); continuity()
    def read_json(path, reference=None):
        ref = retain(path, reference)
        if ref['bytes'] > 16*1024**2: raise ValueError('Metadata exceeds16MiB.')
        raw = Path(path).read_bytes()
        if len(raw) != ref['bytes'] or hashlib.sha256(raw).hexdigest() != ref['sha256']:
            raise ValueError('Original JSON body changed.')
        value = json.loads(raw); views.append((value, encoded(value))); continuity()
        return value
    freeze_path = HERE/'SOURCE-FREEZE.json'
    # The original outer operator pins this whole freeze and all code before launch.
    freeze = read_json(freeze_path)
    if freeze['schema'] != 'natural-residual-six-calibration-source-v1': raise ValueError('Wrong source freeze.')
    if freeze['candidate_root']!=str(HERE) or freeze['output_root']!=str(OUTPUT):
        raise ValueError('Only the two literal original TMP roots are admitted.')
    for row in freeze['owned_files']:
        path = HERE/row['path']; retain(path, {**row, 'path': str(path)})
    for row in freeze['external_files']:
        path = ROOT/row['path']; retain(path, {**row, 'path': str(path)})
    frozen_members = freeze['production_members']
    if len(frozen_members) != 116: raise ValueError('Expected original116 code epoch.')
    protocol = read_json(HERE/'PROTOCOL.json')
    if (protocol['schema'] != 'natural-residual-six-calibration-protocol-v1'
            or tuple(c['id'] for c in protocol['cases']) != CASE_IDS):
        raise ValueError('Fixed six cases changed.')
    for row in protocol['sources']: retain(row['path'], row)
    for row in freeze['model_asset_references']: retain(row['path'], row)
    model = installed_veracity_model()
    if model != freeze['expected_model_manifest']: raise ValueError('Original acquired model differs.')
    views.append((model, encoded(model))); guard()
    if OUTPUT.parent != Path('/tmp') or os.path.lexists(OUTPUT): raise ValueError('Use the unused fixed TMP output.')
    OUTPUT.mkdir(exist_ok=False); output_parents = parents(OUTPUT/'uncreated')
    result = {'schema':'natural-residual-six-calibration-result-v1', 'status':'not_complete',
        'started_monotonic':STARTED, 'deadline_monotonic':STARTED+600, 'analysis_deadline_monotonic':STARTED+510,
        'case_order':list(CASE_IDS), 'cases':[{'id':n,'status':'unattempted'} for n in CASE_IDS],
        'natural_acceptance':False,'vocal_absence_certified':False,'entry_eligible':False,'production_activation':False,
        'separation_calls':0,'source_references':deepcopy(protocol['sources'])}
    def write_wave(path, samples):
        owner = None; ancestry = parents(path)
        try:
            with path.open('xb') as raw:
                owner = fields(os.fstat(raw.fileno()))[:4]
                if fields(path.lstat())[:4] != owner or parents(path) != ancestry: raise ValueError('New writer changed.')
                with sf.SoundFile(raw, mode='w', samplerate=RATE, channels=2, format='WAV', subtype='FLOAT', closefd=False) as writer:
                    writer.write(samples)
                raw.flush(); os.fsync(raw.fileno()); final_fd = fields(os.fstat(raw.fileno()))
                if final_fd[:4] != owner: raise ValueError('Original writer changed.')
            proof = _queue_file_identity(path)
            if proof[0][:6] != final_fd[:6] or proof[1] != ancestry: raise ValueError('Writer/path identity differs.')
            proofs[path] = proof
            return {'path':str(path),'bytes':proof[0][4],'sha256':proof[2]}
        except BaseException as primary:
            try:
                if owner is not None and os.path.lexists(path) and fields(path.lstat())[:4] == owner and parents(path) == ancestry: path.unlink()
            except BaseException as secondary: primary.add_note('Own derivative cleanup failed: '+repr(secondary))
            raise
    completed = 0
    result['attempted_model_calls'] = 0
    try:
        result['reference_metric_controls'] = self_check(); guard()
        unit = {}; raw_rms = {}
        for row in protocol['sources']:
            with sf.SoundFile(row['path']) as stream:
                if (stream.frames,stream.samplerate,stream.channels) != (row['native_frames'],row['native_rate'],1):
                    raise ValueError('Original reference native geometry differs.')
                block = stream.read(8*row['native_rate'], dtype='float64', always_2d=True)[:,0]
            continuity()
            if len(block) != 8*row['native_rate'] or not np.isfinite(block).all(): raise ValueError('Incomplete original excerpt.')
            if row['id'] == 'S': block = resample_poly(block,441,160,window=('kaiser',5.0),padtype='constant')
            if block.shape != (FRAMES,) or not np.isfinite(block).all(): raise ValueError('Fixed canonical excerpt differs.')
            rms = float(np.sqrt(np.mean(block*block,dtype=np.float64)))
            if not math.isfinite(rms) or rms <= 0: raise ValueError('Unusable original reference; no alternate selection.')
            unit[row['id']] = np.repeat((block/rms)[:,None],2,axis=1); raw_rms[row['id']] = rms
        mixtures = [c['accompaniment_coefficient']*unit['A']+c['voice_coefficient']*unit[c['voice_reference']] for c in protocol['cases']]
        maximum = max(float(np.max(np.abs(x))) for x in mixtures)
        gain = min(1.,.9/maximum)
        result['construction'] = {'raw_RMS':raw_rms,'unit_RMS_multipliers':{k:1/v for k,v in raw_rms.items()},
            'common_gain_all_six':gain,'maximum_before_common_gain':maximum,'no_postscore_gain_or_threshold_selection':True}
        for index,(case,samples) in enumerate(zip(protocol['cases'],mixtures)):
            guard(); y = np.asarray(gain*samples,dtype=np.float32)
            if y.shape != (FRAMES,2) or not np.isfinite(y).all() or float(np.max(np.abs(y)))>1:
                raise ValueError('Nonfinite or clipping derivative; no repair.')
            ref = write_wave(OUTPUT/(case['id']+'.wav'),y)
            info = sf.info(ref['path']); continuity()
            if (info.frames,info.samplerate,info.channels,info.subtype)!=(FRAMES,RATE,2,'FLOAT'):
                raise ValueError('Saved original recipe geometry differs before inference.')
            a = gain*unit['A']; v = gain*unit[case['voice_reference']]
            metrics = measure_full(a,v,np.asarray(a+v,dtype=np.float32),y,sample_rate_hz=RATE)
            row = {'id':case['id'],'status':'prepared','source_reference':ref,'recipe':deepcopy(case),
                'reference_measurements':metrics,'actual_RMS':float(np.sqrt(np.mean(y.astype(np.float64)**2))),
                'actual_peak':float(np.max(np.abs(y))),'coverage_is_conditional_dataset_role':True,
                'derived_clock':{'frames':FRAMES,'sample_rate_hz':RATE,'channels':2,'duration_rational':[FRAMES,RATE],'subtype':'FLOAT'},
                'known_inserted_component_energy':float(np.sum((case['voice_coefficient']*v)**2,dtype=np.float64)),
                'known_accompaniment_energy':float(np.sum((case['accompaniment_coefficient']*a)**2,dtype=np.float64)),
                'samplewise_vocal_activity_labels_available':False}
            result['cases'][index] = row; guard()
        # All six exact originals/recipes/derived clocks are fixed before any model call.
        sealed={'schema':'natural-residual-six-recipes-original-seal-v1',
                'status':'all_six_recipes_saved_before_first_inference','cases':deepcopy(result['cases']),
                'construction':deepcopy(result['construction']),'source_references':deepcopy(protocol['sources']),
                'model_manifest':deepcopy(model),'protocol_reference':retain(HERE/'PROTOCOL.json'),
                'started_monotonic':STARTED,'deadline_monotonic':STARTED+600}
        guard()
        seal_path=OUTPUT/'RECIPES-SEALED.json';seal_proof=_queue_publish(seal_path,sealed)
        proofs[seal_path]=seal_proof;views.append((sealed,encoded(sealed)));continuity()
        result['recipes_seal_reference']={'path':str(seal_path),'bytes':seal_proof[0][4],'sha256':seal_proof[2]}
        for index,row in enumerate(result['cases']):
            guard();ref=row['source_reference'];case=row['recipe']
            grant = budget.allowance(context.deadline-90,6-index)
            started = time.monotonic(); continuity(); grant = max(0.,grant-(time.monotonic()-started))
            row['grant_seconds'] = grant
            if grant < 5:
                row.update(status='deferred_budget',reason='Original minimum voice grant5s unavailable.');continue
            row['status']='attempted'
            result['attempted_model_calls']+=1
            artifact = run_worker(Path(ref['path']),OUTPUT/case['id'],module='djai.veracity_activity_worker',
                result_name='voice-activity.json',parameters={},timeout_seconds=grant,memory_mib=3072)
            # Retain returned artifact/canonical/job records before any resource/clock callback.
            artifact_ref = retain(artifact['result_path']); saved = read_json(artifact['result_path'],artifact_ref)
            canonical = artifact['canonical'];canonical_ref=retain(canonical['path'])
            if canonical_ref['sha256']!=canonical['sha256'] or (canonical['frames'],canonical['sample_rate_hz'],canonical['channels'])!=(176400,22050,1):
                raise ValueError('Original detector canonical bytes or complete clock differs.')
            jobdir = Path(artifact['result_path']).parent
            job = read_json(jobdir/'job.json'); status = read_json(jobdir/'job-status.json')
            if (artifact != saved or artifact['source_sha256'] != ref['sha256'] or artifact['model'] != model
                    or status['status']!='complete' or status['returncode']!=0 or status['cleanup_complete'] is not True
                    or status['result_sha256']!=artifact_ref['sha256'] or job['source_sha256']!=ref['sha256']
                    or job['source']!=ref['path'] or status['request_sha256']!=proofs[jobdir/'job.json'][2]
                    or artifact['supervision']['cleanup_complete'] is not True
                    or artifact['supervision']['request_sha256']!=status['request_sha256']):
                raise ValueError('Original worker/source/model/cleanup association differs.')
            row.update(status='complete_diagnostic_only',artifact_reference=artifact_ref,summary=score_summary(artifact),
                worker_records={leaf:retain(jobdir/leaf) for leaf in ('job.json','job-status.json')},
                worker_resources=deepcopy(artifact['resources']),raw_logits_and_scores_retained=True)
            completed += 1; guard()
        if completed==6:
            summaries={row['id']:row['summary'] for row in result['cases']}
            result['fixed_clip_level_comparisons']=[
                {'left':left,'right':right,'score_maximum_change_right_minus_left':{
                    key:summaries[right][key]['maximum']-summaries[left][key]['maximum']
                    for key in ('raw_scores','author_smoothed_scores')},
                 'not_interval_accuracy_or_absence_truth':True}
                for left,right in ((CASE_IDS[0],CASE_IDS[2]),(CASE_IDS[2],CASE_IDS[3]),
                                   (CASE_IDS[3],CASE_IDS[4]),(CASE_IDS[0],CASE_IDS[5]))]
        result['status']='complete_six_diagnostic_observations_only' if completed==6 else 'incomplete_diagnostic'
        result['completed_model_calls']=completed
        # Last observer before one terminal full-byte proof. Do not reset elapsed time.
        guard(); native=time.monotonic(); sampled=context.clock(); continuity()
        for path,original in proofs.items():
            if _queue_file_identity(path)!=original: raise ValueError('Terminal original bytes/owner changed.')
        continuity()
        if sampled+(time.monotonic()-native)>=context.deadline-90: raise TimeoutError('Original analysis allowance exhausted during proof.')
        result['final_full_source_model_input_reproof']=True
    except BaseException as primary:
        result.update(status='failed_diagnostic',completed_model_calls=completed,
            error={'type':type(primary).__name__,'message':str(primary),'traceback':traceback.format_exc()[-16000:]})
    path=OUTPUT/'RESULT.json';published=None
    try:
        if result['status']=='complete_six_diagnostic_observations_only':views.append((result,encoded(result)))
        published=_queue_publish(path,result);proofs[path]=published
        if result['status']=='complete_six_diagnostic_observations_only':
            continuity()
            if parents(OUTPUT/'uncreated')!=output_parents or sampled+(time.monotonic()-native)>=context.deadline-90:
                raise TimeoutError('Original final publication boundary changed or expired.')
        print(json.dumps({'result_path':str(path),'bytes':published[0][4],'sha256':published[2],'status':result['status']}),flush=True)
        if result['status']=='complete_six_diagnostic_observations_only':
            continuity()
            if sampled+(time.monotonic()-native)>=context.deadline-90:
                raise TimeoutError('Original analysis allowance expired after terminal stdout.')
    except BaseException as primary:
        try:
            if published is not None and _queue_file_identity(path)==published:path.unlink()
        except BaseException as secondary:primary.add_note('Own final result cleanup failed: '+repr(secondary))
        raise
    return 0 if result['status']=='complete_six_diagnostic_observations_only' else 1


if __name__=='__main__':raise SystemExit(main())
