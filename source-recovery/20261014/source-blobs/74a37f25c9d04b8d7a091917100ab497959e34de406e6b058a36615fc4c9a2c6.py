"""Root-only saved native logits, fixed decoder, then unchanged eight-window score."""
import time
STARTED = time.monotonic()
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import sys
import traceback
from copy import deepcopy

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspaces/djai-engine')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def main():
    from djai.automatic_analysis import _queue_file_identity, _queue_publish
    from djai.mix_execution import ExecutionContext
    from official_decoder import decode_official
    from assessment_controls import run_controls
    from assess_saved import score_reference
    import psutil
    process = psutil.Process(); birth = process.create_time()
    def resource_guard():
        node = psutil.Process(process.pid)
        if node.create_time() != birth or not node.is_running():
            raise RuntimeError('Original diagnostic process changed.')
        children = node.children(recursive=True)
        if children:
            raise RuntimeError('Saved-logit diagnostic may not start child workers.')
        if node.memory_info().rss > 3072*1024**2 or psutil.virtual_memory().available < 256*1024**2:
            raise RuntimeError('Original resource limits exceeded.')
    context = ExecutionContext(started_monotonic=STARTED, deadline_monotonic=STARTED+600,
        supervisor_guard=resource_guard, memory_mib=3072, available_floor_mib=256)
    budget = context.analysis_budget()
    original_context = (context.started, context.deadline, context.clock, context._supervisor_guard,
        context.memory_mib, context.available_floor_mib, budget.deadline, budget.clock, budget.supervisor_guard,
        budget.reserve_render, budget.reserve_baseline, budget.memory_mib)
    if original_context[9:] != (90, 10, 3072):
        raise ValueError('Original analysis resource policy changed.')
    proofs = {}; semantic = []; freeze = None; decoded = []; original_artifacts = []
    def retain(path, reference=None):
        path = Path(path)
        if path in proofs:
            proof = proofs[path]
            if _queue_file_identity(path) != proof:
                raise ValueError('Original owner changed; no recapture.')
        else:
            proof = _queue_file_identity(path); proofs[path] = proof
        if reference and (proof[0][4], proof[2]) != (reference['bytes'], reference['sha256']):
            raise ValueError('Original referenced bytes differ.')
        return {'path': str(path), 'bytes': proof[0][4], 'sha256': proof[2]}
    def pure(full=False):
        current = (context.started, context.deadline, context.clock, context._supervisor_guard,
            context.memory_mib, context.available_floor_mib, budget.deadline, budget.clock, budget.supervisor_guard,
            budget.reserve_render, budget.reserve_baseline, budget.memory_mib)
        if current != original_context or context._launch is not None or context._closures:
            raise ValueError('Original diagnostic context changed.')
        if any(encoded(value) != raw for value, raw in semantic):
            raise ValueError('Admitted metadata changed.')
        if freeze:
            for prefix, key, count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
                members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))
                if members != freeze[key] or len(members) != count:
                    raise ValueError('Whole source membership changed.')
        for path, proof in proofs.items():
            if full:
                if _queue_file_identity(path) != proof:
                    raise ValueError('Original bytes or physical owner changed.')
            else:
                s = path.lstat(); fields = (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
                parents = []
                for parent in path.parents:
                    st = parent.lstat()
                    if not stat.S_ISDIR(st.st_mode) or parent.resolve(strict=True) != parent:
                        raise ValueError('Original direct ancestor changed.')
                    parents.append((str(parent),st.st_dev,st.st_ino,st.st_mode))
                if fields != proof[0] or tuple(parents) != proof[1] or path.resolve(strict=True) != path:
                    raise ValueError('Original physical continuity changed.')
    def guard():
        context.guard(); budget.guard_analysis(); pure()
    def record(path, reference=None):
        ref = retain(path, reference)
        if ref['bytes'] > 16*1024**2:
            raise ValueError('Metadata bound exceeded.')
        raw = Path(path).read_bytes()
        if (len(raw),hashlib.sha256(raw).hexdigest()) != (ref['bytes'],ref['sha256']):
            raise ValueError('Metadata changed during read.')
        pure(); value = json.loads(raw); semantic.append((value,encoded(value))); return value
    def publish(path, value):
        raw = encoded(value)
        if len(raw) > 16*1024**2:
            raise ValueError('Output metadata bound exceeded.')
        proof = _queue_publish(path, value); proofs[path] = proof
        semantic.append((value,raw))
        return {'path':str(path),'bytes':proof[0][4],'sha256':proof[2]}
    outcome = {'schema':'official-native-logit-runner-v1','status':'not_complete',
        'started_monotonic':STARTED,'deadline_monotonic':STARTED+600,'analysis_deadline_monotonic':STARTED+510,
        'model_calls':0,'audio_calls':0,'renders':0,'natural_acceptance':False,'production_activation':False}
    completion = None; seal_ref = None
    try:
        guard(); freeze = record(HERE/'SOURCE-FREEZE.json'); protocol = record(HERE/'PROTOCOL.json')
        if freeze['schema'] != 'official-native-logit-source-freeze-v1' or len(freeze['external_files']) != 296:
            raise ValueError('Fixed current source packet required.')
        for row in freeze['owned_files']:retain(HERE/row['path'],row)
        for row in freeze['external_files']:retain(ROOT/row['path'],row)
        if len(protocol['cases']) != 2 or protocol['measurement']['bars'] != 8:
            raise ValueError('Exact two development recordings/eight-cycle assessor required.')
        retain(HERE/'ORIGINAL-QUALIFIED.json')
        for i, row in enumerate(protocol['cases']):
            retain(row['logits']['path'],row['logits'])
            # Hash original reference bytes now, parse timing only after BOTH
            # decoder outcomes have been saved with original owners.
            retain(ROOT/row['annotation']['path'],row['annotation'])
            artifact = record(HERE/row['artifact_copy'], row['artifact_original_reference'])
            if (artifact['status'] != 'complete' or artifact['frontend'] != 'native-soxr'
                    or artifact['source_sha256'] != row['audio']['sha256']
                    or artifact['raw_logits']['path'] != row['logits']['path']
                    or artifact['raw_logits']['sha256'] != row['logits']['sha256']
                    or artifact['configuration']['input_samples'] != row['native_header']['frames']
                    or artifact['configuration']['input_sample_rate_hz'] != row['native_header']['sample_rate_hz']):
                raise ValueError('Original native prediction/logit/source join differs.')
            original_artifacts.append(artifact)
        runtime=record(HERE/'RUNTIME.json',protocol['runtime_reference'])
        runtime_by_path={r['path']:r for r in runtime['required_files']}
        for row in runtime['required_files']:retain(row['path'],row)
        from importlib import metadata
        actual_versions={name:metadata.version(name) for name in runtime['versions']}
        if actual_versions!=runtime['versions']:raise ValueError('Original installed release versions differ.')
        def imported_runtime():
            rows=[]
            for name,module in sorted(sys.modules.items()):
                if not any(name==p or name.startswith(p+'.') for p in runtime['module_prefixes']):continue
                path=getattr(module,'__file__',None)
                if path is None:continue
                if path not in runtime_by_path:raise ValueError('Unexpected official runtime module path: '+name)
                retain(path,runtime_by_path[path]);rows.append({'module':name,'reference':runtime_by_path[path]})
            return rows
        guard(); outcome['software_controls'] = run_controls()
        guard()
        import numpy as np
        outcome['runtime_versions']=actual_versions
        if outcome['software_controls']['passed'] != 5:
            raise ValueError('All five exact decoder controls required before natural decoding.')
        for row in protocol['cases']:
            guard(); raw = Path(row['logits']['path']).read_bytes()
            if (len(raw),hashlib.sha256(raw).hexdigest()) != (row['logits']['bytes'],row['logits']['sha256']):
                raise ValueError('Original saved logits changed.')
            pure()
            with np.load(io.BytesIO(raw), allow_pickle=False) as z:
                if sorted(z.files) != ['beat','downbeat']:
                    raise ValueError('Original two-channel NPZ required.')
                beat, down = z['beat'], z['downbeat']
                if (beat.shape != (1117,) or down.shape != (1117,) or beat.dtype != np.dtype('float32')
                        or down.dtype != np.dtype('float32') or not np.isfinite(beat).all() or not np.isfinite(down).all()):
                    raise ValueError('Whole original1117-frame float32 model heads required.')
                prediction = decode_official(beat,down,guard)
                prediction['official_imported_modules']=imported_runtime()
            prediction['source_sha256'] = row['audio']['sha256']
            prediction['original_logit_reference'] = deepcopy(row['logits'])
            prediction['original_native_header'] = deepcopy(row['native_header'])
            prediction['not_a_new_model_worker_artifact'] = True
            decoded.append(prediction)
        guard()
        seal = {'schema':'official-native-logit-both-methods-sealed-v1','status':'saved_before_reference_timing_read',
            'cases':decoded,'reference_timing_read_before_seal':False,
            'scoring_primary_rule':'Both fixed official methods reported; no reference-selected winner',
            'no_reference_selection_or_offset':True}
        seal_ref = publish(HERE/'PREDICTIONS-SEALED.json',seal); pure()
        # The historical qualification includes reference scores. Parse it only
        # after both new prediction sets are irrevocably sealed, like the JAMS.
        original_q = record(HERE/'ORIGINAL-QUALIFIED.json')
        for i, row in enumerate(protocol['cases']):
            original_q_row = original_q['per_source'][i]
            if (original_q_row['id'] != row['id'] or original_q_row['artifact_reference'] != row['artifact_original_reference']
                    or original_q_row['source_reference'] != row['audio'] or original_q_row['native_header'] != row['native_header']
                    or original_q_row['annotation_reference'] != row['annotation']):
                raise ValueError('Original independently qualified artifact/header/source association differs.')
        scores = []
        for i, row in enumerate(protocol['cases']):
            guard(); reference = record(ROOT/row['annotation']['path'],row['annotation'])
            methods={}
            for method in ('minimal','dbn'):
                view=deepcopy(original_artifacts[i]);view['prediction']=deepcopy(decoded[i]['methods'][method])
                score=score_reference(reference,view,row['native_header'],protocol['measurement'])
                if score['window_denominator']!=4:raise ValueError('Exact four original reference windows per source required.')
                methods[method]=score
            baseline=score_reference(reference,original_artifacts[i],row['native_header'],protocol['measurement'])
            minimal_equal=all(decoded[i]['methods']['minimal'][key]==original_artifacts[i]['prediction'][key]
                for key in ('beats_seconds','downbeats_seconds'))
            scores.append({'id':row['id'],'source_reference':row['audio'],'logits_reference':row['logits'],
                'methods':methods,'original_minimal_baseline_scores':baseline,
                'official_minimal_equals_original_predictions':minimal_equal})
        outcome.update(status='complete_development_assessment_only',assessments=scores,
            prediction_seal_reference=seal_ref,reference_timing_read_before_prediction_seal=False,
            windows_passing_by_method={method:sum(v['methods'][method]['development_windows_passing'] for v in scores) for method in ('minimal','dbn')},
            window_denominator=8,heldout_generalization=False,entry_eligible=False,
            official_runtime_modules=imported_runtime(),runtime_scope=runtime['scope'])
        observed = budget.clock(); native = time.monotonic(); pure(full=True)
        if not math.isfinite(observed) or observed+time.monotonic()-native >= STARTED+510:
            raise TimeoutError('Original analysis deadline expired during full proof.')
        path = HERE/'ASSESSMENT-RESULT.json'; publish(path,outcome); completion = (path,proofs[path])
        pure()
        if observed+time.monotonic()-native >= STARTED+510:
            raise TimeoutError('Original analysis deadline expired during publication.')
        print(json.dumps({'result_path':str(path),'bytes':proofs[path][0][4],'sha256':proofs[path][2]}),flush=True)
        pure()
        if observed+time.monotonic()-native >= STARTED+510:
            raise TimeoutError('Original analysis deadline expired after stdout.')
        return 0
    except BaseException as primary:
        if completion:
            try:
                path, proof = completion
                if _queue_file_identity(path) == proof:path.unlink()
            except BaseException as secondary:
                primary.add_note('Completion original-owner cleanup failed: '+repr(secondary))
        outcome.update(status='failed_development_assessment',prediction_seal_reference=seal_ref,
            decoded_source_count=len(decoded),error={'type':type(primary).__name__,'message':str(primary),
                'traceback':traceback.format_exc()[-16000:]})
        path = HERE/'ASSESSMENT-ERROR.json'; publish(path,outcome)
        print(json.dumps({'result_path':str(path),'status':outcome['status']}),flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
