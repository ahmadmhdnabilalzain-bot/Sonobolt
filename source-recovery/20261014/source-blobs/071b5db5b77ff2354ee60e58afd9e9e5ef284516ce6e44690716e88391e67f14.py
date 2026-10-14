"""Root-only ten publisher features, current final0, then fixed feature-clock assessment."""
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
DATA = Path('/tmp/djai-gtzan-existing-feature-inputs-c514b9c041c044b2b763f1df54db0ddd')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def main():
    from djai.automatic_analysis import _queue_file_identity, _queue_publish
    from djai.mix_execution import ExecutionContext
    from official_decoder import decode_official
    from feature_controls import run_controls
    from feature_assessor import parse_reference, score_feature_reference
    from feature_model import load_existing_model
    import psutil
    process = psutil.Process(); birth = process.create_time()
    def resource_guard():
        node = psutil.Process(process.pid)
        if node.create_time() != birth or not node.is_running():
            raise RuntimeError('Original diagnostic process changed.')
        children = node.children(recursive=True)
        if children:
            raise RuntimeError('Feature diagnostic may not start child workers.')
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
    proofs = {}; semantic = []; freeze = None; decoded = []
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
    outcome = {'schema':'gtzan-final0-feature-runner-v1','status':'not_complete',
        'started_monotonic':STARTED,'deadline_monotonic':STARTED+600,'analysis_deadline_monotonic':STARTED+510,
        'model_calls':0,'model_completed_calls':0,'model_loads':0,'model_load_attempts':0,'audio_calls':0,'download_calls':0,'renders':0,'natural_acceptance':False,'production_activation':False}
    completion = None; seal_ref = None
    try:
        guard(); freeze = record(HERE/'SOURCE-FREEZE.json'); protocol = record(HERE/'PROTOCOL.json')
        if freeze['schema'] != 'gtzan-final0-feature-source-freeze-v1' or len(freeze['external_files']) != 296 or len(freeze['input_metadata_files']) != 4:
            raise ValueError('Fixed current source packet required.')
        for row in freeze['owned_files']:retain(HERE/row['path'],row)
        for row in freeze['external_files']:retain(ROOT/row['path'],row)
        if freeze['input_data_root'] != str(DATA) or protocol['input_copy_lineage']['fixed_data_root'] != str(DATA):
            raise ValueError('Exact fresh licensed-input owner root required.')
        for row in freeze['input_metadata_files']:retain(DATA/row['path'],row)
        if len(protocol['cases']) != 10 or protocol['measurement']['cycles'] != 8:
            raise ValueError('Exact ten original entries/eight position cycles required.')
        source_manifest=record(DATA/protocol['feature_manifest_reference']['path'],protocol['feature_manifest_reference'])
        selection=record(DATA/protocol['selection_reference']['path'],protocol['selection_reference'])
        if [row['id'] for row in protocol['cases']]!=selection['ids']:
            raise ValueError('Original fixed ten selection differs.')
        for row,item in zip(protocol['cases'],source_manifest['items']):
            if (row['id']!=item['id'] or row['feature']['sha256']!=item['feature_sha256']
                    or row['annotation']['sha256']!=item['annotation_sha256']
                    or row['feature_shape']!=item['feature_shape'] or row['feature_dtype']!=item['feature_dtype']):
                raise ValueError('Original publisher member/source identity differs.')
            retain(DATA/row['feature']['path'],row['feature'])
            # Retain original reference bytes without parsing their timings.
            retain(DATA/row['annotation']['path'],row['annotation'])
        checkpoint_path=Path(protocol['checkpoint']['path'])
        checkpoint_reference=retain(checkpoint_path,protocol['checkpoint'])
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
            raise ValueError('All five adapter arithmetic controls required before model loading.')
        outcome['model_load_attempts']=1
        frontend,load_record=load_existing_model(checkpoint_path,proofs[checkpoint_path][0],pure,guard)
        outcome['model_loads']=1; outcome['model_loading']=load_record
        # Validate only exact loaded package paths; no source rebaseline.
        outcome['runtime_imports_before_features']=imported_runtime()
        for row in protocol['cases']:
            guard(); feature_path=DATA/row['feature']['path']; raw=feature_path.read_bytes()
            if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['feature']['bytes'],row['feature']['sha256']):
                raise ValueError('Original feature bytes changed.')
            pure()
            values=np.load(io.BytesIO(raw),allow_pickle=False)
            if (list(values.shape)!=row['feature_shape'] or values.ndim!=2 or values.shape[1]!=128
                    or not 1<=len(values)<=1600 or values.dtype!=np.dtype('float16') or not np.isfinite(values).all()):
                raise ValueError('Exact publisher float16 T x128 full feature member required.')
            import torch
            guard(); outcome['model_calls']+=1
            beat,down=frontend(torch.as_tensor(values.astype(np.float32)))
            outcome['model_completed_calls']+=1
            guard()
            if any(v.shape!=(len(values),) or v.dtype!=torch.float32 or not torch.isfinite(v).all() for v in (beat,down)):
                raise ValueError('Original complete float32 model heads required.')
            a=beat.numpy(); b=down.numpy()
            prediction=decode_official(a,b,guard)
            prediction.update(id=row['id'],feature_reference=deepcopy(row['feature']),
                feature_frames=len(values),feature_fps=50,
                full_logits={'beat':a.tolist(),'downbeat':b.tolist(),'dtype':'float32',
                    'beat_raw_sha256':hashlib.sha256(a.tobytes()).hexdigest(),
                    'downbeat_raw_sha256':hashlib.sha256(b.tobytes()).hexdigest()},
                model_reference=deepcopy(checkpoint_reference))
            decoded.append(prediction)
            del values,raw,beat,down,a,b
        guard()
        if outcome['model_calls']!=10 or outcome['model_completed_calls']!=10 or outcome['model_loads']!=1 or outcome['model_load_attempts']!=1:
            raise ValueError('Exactly one model load and ten whole feature predictions required.')
        seal={'schema':'gtzan-final0-feature-ten-predictions-sealed-v1','status':'saved_before_reference_timing_read',
            'cases':decoded,'model_loading':load_record,'checkpoint_reference':checkpoint_reference,
            'reference_timing_read_before_seal':False,'both_fixed_official_methods':True,
            'scoring_primary_rule':'Report both official minimal and DBN; no label-selected winner'}
        seal_ref=publish(HERE/'PREDICTIONS-SEALED.json',seal); pure()
        scores=[]
        for i,row in enumerate(protocol['cases']):
            guard(); path=DATA/row['annotation']['path']; raw=path.read_bytes()
            if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['annotation']['bytes'],row['annotation']['sha256']):
                raise ValueError('Original timing annotation changed.')
            pure(); reference=parse_reference(raw)
            methods={method:score_feature_reference(reference,decoded[i]['methods'][method],row['feature_shape'][0],protocol['measurement'])
                for method in ('minimal','dbn')}
            for value in methods.values():
                if value['window_denominator']!=protocol['expected_reference_windows_by_id'][row['id']]:
                    raise ValueError('Original reference-only cycle denominator differs; no subset change.')
            scores.append({'id':row['id'],'feature_reference':row['feature'],'annotation_reference':row['annotation'],
                'methods':methods,'native_audio_header':None,'old_small0_results_inherited':False})
        outcome.update(status='complete_development_assessment_only',assessments=scores,
            prediction_seal_reference=seal_ref,reference_timing_read_before_prediction_seal=False,
            windows_passing_by_method={method:sum(v['methods'][method]['development_windows_passing'] for v in scores) for method in ('minimal','dbn')},
            window_denominator=51,all_ten_event_metrics=True,heldout_generalization=False,entry_eligible=False,
            feature_only=True,native_frontend_validated=False,meter_unit_qualified_bars=False,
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
