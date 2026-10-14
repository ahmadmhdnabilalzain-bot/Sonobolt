"""Inactive two-recipe separation and residual diagnostic; root dispatch only.

Source preparation never imports this module. No threshold fitting, new reference audio,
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
OUTPUT = Path('/tmp/djai-constructed-separation-73e1bea75cf2457787f7890612cff9e9')
RATE = 44100
FRAMES = 352800
CASE_IDS = ('C3_equal_RMS_singing', 'C6_minus20dB_Arabic_speech')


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
    from djai.stem_model import installed_stem_model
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
    if freeze['schema'] != 'constructed-separation-quality-source-v1': raise ValueError('Wrong source freeze.')
    if freeze['candidate_root']!=str(HERE) or freeze['output_root']!=str(OUTPUT):
        raise ValueError('Only the two literal original TMP roots are admitted.')
    for row in freeze['owned_files']:
        path = HERE/row['path']; retain(path, {**row, 'path': str(path)})
    for row in freeze['external_files']:
        path = ROOT/row['path']; retain(path, {**row, 'path': str(path)})
    frozen_members = freeze['production_members']
    if len(frozen_members) != 116: raise ValueError('Expected original116 code epoch.')
    protocol = read_json(HERE/'PROTOCOL.json')
    if (protocol['schema'] != 'constructed-separation-quality-protocol-v1'
            or tuple(c['id'] for c in protocol['cases']) != CASE_IDS):
        raise ValueError('Fixed six cases changed.')
    for row in protocol['sources']: retain(row['path'], row)
    for row in freeze['model_asset_references']: retain(row['path'], row)
    model = installed_veracity_model()
    if model != freeze['expected_model_manifest']: raise ValueError('Original acquired model differs.')
    views.append((model, encoded(model))); guard()
    if OUTPUT.parent != Path('/tmp') or os.path.lexists(OUTPUT): raise ValueError('Use the unused fixed TMP output.')
    OUTPUT.mkdir(exist_ok=False); output_parents = parents(OUTPUT/'uncreated')
    result = {'schema':'constructed-separation-quality-result-v1', 'status':'not_complete',
        'started_monotonic':STARTED, 'deadline_monotonic':STARTED+600, 'analysis_deadline_monotonic':STARTED+510,
        'case_order':list(CASE_IDS), 'cases':[{'id':n,'status':'unattempted'} for n in CASE_IDS],
        'natural_acceptance':False,'vocal_absence_certified':False,'entry_eligible':False,'production_activation':False,
        'source_references':deepcopy(protocol['sources']),'render_calls':0,'new_fixture_generation':False}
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
    result['separation_calls'] = 0
    result['residual_voice_calls'] = 0
    try:
        result['reference_metric_controls'] = self_check(); guard()
        sealed = read_json(protocol['recipes_seal_reference']['path'], protocol['recipes_seal_reference'])
        original_result = read_json(protocol['calibration_result_reference']['path'], protocol['calibration_result_reference'])
        if (sealed['status'] != 'all_six_recipes_saved_before_first_inference'
                or original_result['status'] != 'complete_six_diagnostic_observations_only'
                or sealed['construction'] != protocol['construction']
                or original_result['construction'] != protocol['construction']
                or sealed['source_references'] != protocol['sources']
                or original_result['source_references'] != protocol['sources']):
            raise ValueError('Original sealed recipe/reference association changed.')
        stem_manifest = read_json(freeze['stem_manifest_reference']['path'], freeze['stem_manifest_reference'])
        installed = installed_stem_model(); continuity()
        if (installed is None or str(installed[0]) != freeze['stem_checkpoint_reference']['path']
                or installed[1] != stem_manifest
                or stem_manifest['sha256'] != freeze['stem_checkpoint_reference']['sha256']
                or stem_manifest['bytes'] != freeze['stem_checkpoint_reference']['bytes']
                or stem_manifest['name'] != 'HDEMUCS_HIGH_MUSDB'
                or stem_manifest['sample_rate_hz'] != RATE or stem_manifest['channels'] != 2
                or stem_manifest['sources'] != ['drums','bass','other','vocals']):
            raise ValueError('Only the exact already installed HDEMUCS checkpoint is admitted.')
        views.append((stem_manifest,encoded(stem_manifest)))
        # Reconstruct reference views in memory; never recreate or alter saved mixtures.
        unit = {}
        for row in protocol['sources']:
            with sf.SoundFile(row['path']) as stream:
                if (stream.frames,stream.samplerate,stream.channels) != (row['native_frames'],row['native_rate'],1):
                    raise ValueError('Original natural component native geometry differs.')
                block = stream.read(8*row['native_rate'], dtype='float64', always_2d=True)[:,0]
            continuity()
            if len(block) != 8*row['native_rate'] or not np.isfinite(block).all():
                raise ValueError('Incomplete original reference excerpt.')
            if row['id'] == 'S':
                block = resample_poly(block,441,160,window=('kaiser',5.0),padtype='constant')
            if block.shape != (FRAMES,) or not np.isfinite(block).all():
                raise ValueError('Original declared reference frame mapping differs.')
            rms = float(np.sqrt(np.mean(block*block,dtype=np.float64)))
            if rms != protocol['construction']['raw_RMS'][row['id']] or rms <= 0:
                raise ValueError('Original RMS does not exactly reproduce; no adjusted normalization.')
            unit[row['id']] = np.repeat((block/rms)[:,None],2,axis=1)
        gain = protocol['construction']['common_gain_all_six']
        references = {}
        def audio(path):
            retain(path)
            with sf.SoundFile(path) as stream:
                if (stream.frames,stream.samplerate,stream.channels,stream.subtype) != (FRAMES,RATE,2,'FLOAT'):
                    raise ValueError('Full original eight-second stereo FLOAT geometry required.')
                value = stream.read(dtype='float32',always_2d=True)
            continuity()
            if value.shape != (FRAMES,2) or not np.isfinite(value).all():
                raise ValueError('Incomplete/nonfinite aligned PCM; no trim/pad/repair.')
            return value
        for index,case in enumerate(protocol['cases']):
            cid=case['id'];recipe=case['recipe'];source=case['source_reference']
            old_seal=next(v for v in sealed['cases'] if v['id']==cid)
            old_result=next(v for v in original_result['cases'] if v['id']==cid)
            for key in ('recipe','source_reference','derived_clock'):
                if case[key]!=old_seal[key] or case[key]!=old_result[key]:
                    raise ValueError('Saved original recipe or derived clock changed.')
            if (case['artifact_reference']!=old_result['artifact_reference']
                    or case['worker_records']!=old_result['worker_records']
                    or case['summary']!=old_result['summary']):
                raise ValueError('Original baseline detector association changed.')
            retain(source['path'],source);x=audio(source['path'])
            base_a=gain*unit['A'];base_v=gain*unit[recipe['voice_reference']]
            a=recipe['accompaniment_coefficient']*base_a
            v=recipe['voice_coefficient']*base_v
            # Match original arithmetic ordering and float32 rounding, not a tolerance.
            original_order=np.asarray(gain*(recipe['accompaniment_coefficient']*unit['A']+
                recipe['voice_coefficient']*unit[recipe['voice_reference']]),dtype=np.float32)
            if not np.array_equal(x.view(np.uint32),original_order.view(np.uint32)):
                raise ValueError('Saved mixture is not bit-identical to the original sealed recipe.')
            baseline=read_json(case['artifact_reference']['path'],case['artifact_reference'])
            for ref in case['worker_records'].values():read_json(ref['path'],ref)
            if (baseline['source_sha256']!=source['sha256'] or baseline['model']!=model
                    or score_summary(baseline)!=case['summary']):
                raise ValueError('Original detector evidence differs; no baseline inference rerun.')
            references[cid]=(a,v,x)
            result['cases'][index]={'id':cid,'status':'prepared_originals_verified',
                'recipe':deepcopy(recipe),'source_reference':deepcopy(source),'derived_clock':deepcopy(case['derived_clock']),
                'baseline_voice_artifact':deepcopy(case['artifact_reference']),
                'baseline_voice_summary':deepcopy(case['summary']),
                'reference_baselines':{'noop':measure_full(a,v,x,x,sample_rate_hz=RATE),
                    'zero':measure_full(a,v,x,np.zeros_like(x),sample_rate_hz=RATE),
                    'ideal_accompaniment':measure_full(a,v,x,a,sample_rate_hz=RATE)},
                'known_original_recipe_bit_identity':True,'new_audio_fixture_generation':False}
            guard()
        before={'schema':'constructed-separation-quality-original-input-seal-v1',
            'status':'both_original_mixtures_and_reference_views_admitted_before_first_new_model_call',
            'cases':deepcopy(result['cases']),'protocol_reference':retain(HERE/'PROTOCOL.json'),
            'original_recipes_reference':deepcopy(protocol['recipes_seal_reference']),
            'stem_model':deepcopy(stem_manifest),'voice_model':deepcopy(model),
            'original_started_monotonic':STARTED,'original_deadline_monotonic':STARTED+600}
        guard();before_path=OUTPUT/'INPUTS-SEALED.json';proofs[before_path]=_queue_publish(before_path,before)
        views.append((before,encoded(before)));continuity()
        result['input_seal_reference']=retain(before_path)
        def admit_job(artifact, source, result_name, parameters):
            result_ref=retain(artifact['result_path'])
            saved=read_json(artifact['result_path'],result_ref)
            directory=Path(artifact['result_path']).parent
            if directory.parent.parent != OUTPUT or Path(artifact['result_path']).name != result_name:
                raise ValueError('Worker result is outside the exact new job roots.')
            job=read_json(directory/'job.json');status=read_json(directory/'job-status.json')
            if (artifact!=saved or artifact['source_sha256']!=source['sha256']
                    or status['status']!='complete' or status['cleanup_complete'] is not True
                    or status['result_sha256']!=result_ref['sha256']
                    or status['implementation_hashes']!={str(ROOT/r['path']):r['sha256'] for r in freeze['external_files'] if r['path'] in frozen_members}
                    or job['source']!=source['path'] or job['source_sha256']!=source['sha256']
                    or any(job.get(k)!=val for k,val in parameters.items())
                    or status['request_sha256']!=proofs[directory/'job.json'][2]
                    or artifact['supervision']['cleanup_complete'] is not True
                    or artifact['supervision']['request_sha256']!=status['request_sha256']):
                raise ValueError('Original worker/source/request/result/cleanup association differs.')
            views.append((artifact,encoded(artifact)))
            return result_ref,{leaf:retain(directory/leaf) for leaf in ('job.json','job-status.json')}
        # Both objective separation measurements precede optional residual observations.
        for index,row in enumerate(result['cases']):
            guard();grant=budget.allowance(context.deadline-90,4-index)
            row['separation_grant_seconds']=grant
            if grant<25:
                row.update(status='deferred_separation_budget',reason='Original minimum separation grant25s unavailable.')
                continue
            source=row['source_reference'];row['status']='separation_attempted'
            result['attempted_model_calls']+=1;result['separation_calls']+=1
            artifact=run_worker(Path(source['path']),OUTPUT/(row['id']+'-separation'),
                module='djai.stems_worker',result_name='separation.json',
                parameters={'segment_seconds':2,'overlap':.25},timeout_seconds=grant,memory_mib=3072)
            # Hold original returned leaves before any resource/clock callback.
            artifact_ref,job_refs=admit_job(artifact,source,'separation.json',{'segment_seconds':2,'overlap':.25})
            canonical_ref=retain(artifact['canonical_path'])
            if (canonical_ref['sha256']!=artifact['canonical_sha256'] or artifact['canonical_frames']!=FRAMES
                    or artifact['duration_seconds']!=8 or artifact['model']!=stem_manifest
                    or artifact['configuration']!={'segment_seconds':2,'overlap':.25,'device':'cpu','threads':2,
                        'weighting':'Hann with 0.001 floor, normalized overlap/add'}
                    or [s['name'] for s in artifact['stems']]!=['drums','bass','other','vocals']):
                raise ValueError('Original HDEMUCS settings, complete clock or model differs.')
            for stem in artifact['stems']:
                ref=retain(stem['path'])
                if (ref['sha256']!=stem['sha256'] or Path(stem['path']).parent!=Path(artifact['result_path']).parent
                        or Path(stem['path']).name!=stem['name']+'.wav'
                        or (stem['frames'],stem['sample_rate_hz'],stem['channels'],stem['time_origin_seconds'])!=(FRAMES,RATE,2,0)
                        or stem['normalization_applied'] is not False):
                    raise ValueError('Original same-source aligned stem reference differs.')
            a,v,x=references[row['id']]
            canonical=audio(artifact['canonical_path'])
            if not np.array_equal(canonical.view(np.uint32),x.view(np.uint32)):
                raise ValueError('Canonical decoder changed original mixture samples; no fitted alignment.')
            stems=[audio(s['path']) for s in artifact['stems']]
            accompaniment=np.asarray(stems[0].astype(np.float64)+stems[1].astype(np.float64)+stems[2].astype(np.float64),dtype=np.float32)
            if not np.isfinite(accompaniment).all():raise ValueError('Nonfinite accompaniment sum.')
            accompaniment_ref=write_wave(OUTPUT/(row['id']+'-accompaniment.wav'),accompaniment)
            saved_accompaniment=audio(accompaniment_ref['path'])
            if not np.array_equal(saved_accompaniment.view(np.uint32),accompaniment.view(np.uint32)):
                raise ValueError('Saved accompaniment samples changed.')
            row.update(status='objective_separation_measured',separation_artifact=artifact_ref,
                separation_worker_records=job_refs,separation_worker_resources=deepcopy(artifact['resources']),
                canonical_reference=canonical_ref,stem_references=[retain(s['path']) for s in artifact['stems']],
                accompaniment_reference=accompaniment_ref,
                accompaniment_peak=float(np.max(np.abs(accompaniment))),
                reference_measurements=measure_full(a,v,x,saved_accompaniment,sample_rate_hz=RATE),
                no_gain_normalization_or_time_fit=True,
                reconstructed_source_sample_identity=True)
            completed+=1;guard()
        for index,row in enumerate(result['cases']):
            if row['status']!='objective_separation_measured':continue
            guard();grant=budget.allowance(context.deadline-90,2-index)
            row['voice_grant_seconds']=grant
            if grant<5:
                row['residual_observation_status']='deferred_budget';continue
            source=row['accompaniment_reference'];row['residual_observation_status']='attempted'
            result['attempted_model_calls']+=1;result['residual_voice_calls']+=1
            artifact=run_worker(Path(source['path']),OUTPUT/(row['id']+'-residual'),
                module='djai.veracity_activity_worker',result_name='voice-activity.json',parameters={},
                timeout_seconds=grant,memory_mib=3072)
            artifact_ref,job_refs=admit_job(artifact,source,'voice-activity.json',{})
            canonical=artifact['canonical'];canonical_ref=retain(canonical['path'])
            if (canonical_ref['sha256']!=canonical['sha256'] or artifact['model']!=model
                    or (canonical['frames'],canonical['sample_rate_hz'],canonical['channels'])!=(176400,22050,1)):
                raise ValueError('Residual worker model or full output clock differs.')
            summary=score_summary(artifact)
            row.update(residual_observation_status='complete_diagnostic_only',residual_artifact=artifact_ref,
                residual_worker_records=job_refs,residual_worker_resources=deepcopy(artifact['resources']),
                residual_summary=summary,
                detector_maximum_change={key:summary[key]['maximum']-row['baseline_voice_summary'][key]['maximum']
                    for key in ('raw_scores','author_smoothed_scores')},
                detector_change_not_quality_gate=True)
            guard()
        result['completed_separations']=completed
        result['completed_residual_observations']=sum(row.get('residual_observation_status')=='complete_diagnostic_only' for row in result['cases'])
        result['status']='complete_two_case_diagnostic_only' if completed==2 and result['completed_residual_observations']==2 else 'incomplete_diagnostic'
        # Last observer precedes exactly one terminal full original-byte proof.
        guard();native=time.monotonic();sampled=context.clock();continuity()
        for path,original in proofs.items():
            if _queue_file_identity(path)!=original:raise ValueError('Terminal original bytes/owner changed.')
        continuity()
        if sampled+(time.monotonic()-native)>=context.deadline-90:
            raise TimeoutError('Original analysis allowance exhausted during proof.')
        result['final_full_source_model_input_reproof']=True
    except BaseException as primary:
        result.update(status='failed_diagnostic',completed_separations=completed,
            error={'type':type(primary).__name__,'message':str(primary),'traceback':traceback.format_exc()[-16000:]})
    path=OUTPUT/'RESULT.json';published=None
    try:
        if result['status']=='complete_two_case_diagnostic_only':views.append((result,encoded(result)))
        published=_queue_publish(path,result);proofs[path]=published
        if result['status']=='complete_two_case_diagnostic_only':
            continuity()
            if parents(OUTPUT/'uncreated')!=output_parents or sampled+(time.monotonic()-native)>=context.deadline-90:
                raise TimeoutError('Original final publication boundary changed or expired.')
        print(json.dumps({'result_path':str(path),'bytes':published[0][4],'sha256':published[2],'status':result['status']}),flush=True)
        if result['status']=='complete_two_case_diagnostic_only':
            continuity()
            if sampled+(time.monotonic()-native)>=context.deadline-90:
                raise TimeoutError('Original analysis allowance expired after terminal stdout.')
    except BaseException as primary:
        try:
            if published is not None and _queue_file_identity(path)==published:path.unlink()
        except BaseException as secondary:primary.add_note('Own final result cleanup failed: '+repr(secondary))
        raise
    return 0 if result['status']=='complete_two_case_diagnostic_only' else 1


if __name__=='__main__':raise SystemExit(main())
