"""Root-only two whole-source GuitarSet calls then blinded development assessment."""
import time
STARTED=time.monotonic()
import hashlib,json,math,os,stat,sys,traceback,wave
from copy import deepcopy
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=Path('/workspaces/djai-engine')


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def parents(path):
    result=[]
    for p in path.parents:
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or p.resolve(strict=True)!=p:raise ValueError('Original parent alias changed.')
        result.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return tuple(result)


def main():
    from djai.automatic_analysis import _queue_file_identity,_queue_publish
    from djai.mix_execution import ExecutionContext
    from djai.jobs import run_worker
    import psutil
    from assess_saved import score_reference
    from assessment_controls import run_controls
    pid=psutil.Process();birth=pid.create_time();known={pid.pid:birth}
    def resource_guard():
        current=psutil.Process(pid.pid)
        if current.create_time()!=birth or not current.is_running():raise RuntimeError('Original process changed.')
        for node in [current,*current.children(recursive=True)]:
            try:known.setdefault(node.pid,node.create_time())
            except psutil.NoSuchProcess:pass
        rss=0
        for number,owner in known.items():
            try:
                node=psutil.Process(number)
                if node.create_time()==owner and node.is_running():rss+=node.memory_info().rss
            except psutil.NoSuchProcess:pass
        if rss>3072*1024**2 or psutil.virtual_memory().available<256*1024**2:raise RuntimeError('Original resource policy breached.')
    context=ExecutionContext(started_monotonic=STARTED,deadline_monotonic=STARTED+600,
      supervisor_guard=resource_guard,memory_mib=3072,available_floor_mib=256)
    budget=context.analysis_budget();identity=(context.started,context.deadline,context.clock,context._supervisor_guard,
      context.memory_mib,context.available_floor_mib,budget.deadline,budget.clock,budget.supervisor_guard,
      budget.reserve_render,budget.reserve_baseline,budget.memory_mib)
    if identity[9:12]!=(90,10,3072):raise ValueError('Original budget policy changed.')
    proofs={};documents=[];semantic_seals=[];freeze=None;headers=[];cases=[];artifacts=[];seal_ref=None
    def retain(path,ref=None):
        path=Path(path)
        if path in proofs:
            if _queue_file_identity(path)!=proofs[path]:raise ValueError('Original owner changed; no recapture.')
            proof=proofs[path]
        else:proof=_queue_file_identity(path)
        if ref and (proof[2]!=ref['sha256'] or ('bytes' in ref and proof[0][4]!=ref['bytes'])):raise ValueError('Declared original bytes differ.')
        proofs[path]=proof
        return {'path':str(path),'bytes':proof[0][4],'sha256':proof[2]}
    def pure(*,full=False):
        if (context.started,context.deadline,context.clock,context._supervisor_guard,context.memory_mib,
          context.available_floor_mib,budget.deadline,budget.clock,budget.supervisor_guard,budget.reserve_render,
          budget.reserve_baseline,budget.memory_mib)!=identity:raise ValueError('Original context identity changed.')
        if context._launch is not None or context._closures:raise ValueError('Only a new diagnostic context is admitted.')
        if [encoded(v) for v in documents]!=semantic_seals:raise ValueError('Original admitted semantics changed.')
        if freeze is not None:
            for prefix,key,count in (('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)):
                actual=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))
                if actual!=freeze[key] or len(actual)!=count:raise ValueError('Whole source epoch membership changed.')
        for path,proof in proofs.items():
            if full:
                if _queue_file_identity(path)!=proof:raise ValueError('Original byte/owner proof changed.')
            else:
                s=path.lstat();stamp=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
                if stamp!=proof[0] or parents(path)!=proof[1] or path.resolve(strict=True)!=path:raise ValueError('Original physical continuity changed.')
    def guard():
        context.guard();budget.guard_analysis();pure()
    def record(path,ref=None):
        actual=retain(path,ref)
        if actual['bytes']>16*1024**2:raise ValueError('Metadata exceeds16MiB.')
        raw=Path(path).read_bytes()
        if (len(raw),hashlib.sha256(raw).hexdigest())!=(actual['bytes'],actual['sha256']):raise ValueError('Metadata changed during read.')
        pure();value=json.loads(raw);documents.append(value);semantic_seals.append(encoded(value));return value
    def publish(path,value):
        proof=_queue_publish(path,value);proofs[path]=proof
        documents.append(value);semantic_seals.append(encoded(value))
        return {'path':str(path),'bytes':proof[0][4],'sha256':proof[2]}
    completion_path=None;completion_proof=None
    outcome={'schema':'whole-guitarset-eight-bar-assessment-runner-v1','status':'not_complete',
      'started_monotonic':STARTED,'deadline_monotonic':STARTED+600,'analysis_deadline_monotonic':STARTED+510,
      'natural_acceptance':False,'production_activation':False,'renders':0,'model_calls':0}
    try:
        guard();freeze=record(HERE/'SOURCE-FREEZE.json');protocol=record(HERE/'PROTOCOL.json')
        if freeze['schema']!='guitarset-eight-bar-executable-source-freeze-v1' or len(freeze['external_files'])!=296:raise ValueError('Fixed source packet required.')
        for row in freeze['owned_files']:retain(HERE/row['path'],row)
        for row in freeze['external_files']:retain(ROOT/row['path'],row)
        retain(ROOT/protocol['corpus_manifest_reference']['path'],protocol['corpus_manifest_reference'])
        checkpoint=protocol['checkpoint_reference'];retain(checkpoint['path'],checkpoint)
        if len(protocol['cases'])!=2:raise ValueError('Exactly two fixed original cases required.')
        for row in protocol['cases']:
            path=ROOT/row['audio']['path'];retain(path,row['audio']);retain(ROOT/row['annotation']['path'],row['annotation'])
            with wave.open(str(path),'rb') as w:
                header={'channels':w.getnchannels(),'sample_rate_hz':w.getframerate(),'sample_width_bytes':w.getsampwidth(),
                  'frames':w.getnframes(),'compression':w.getcomptype()}
            if header!=row['native_header'] or header!={'channels':1,'sample_rate_hz':44100,'sample_width_bytes':2,'frames':984506,'compression':'NONE'}:
                raise ValueError('Exact full-source native WAV geometry differs.')
            headers.append(header)
        # Real annotation bytes are hashed above only; no reference JSON/timing parsed.
        guard();controls=run_controls();outcome['arithmetic_controls']=controls
        if controls['passed']!=5:raise ValueError('All five arithmetic controls must pass before model calls.')
        for index,row in enumerate(protocol['cases']):
            guard();allowance=budget.allowance(budget.deadline-90,2-index)
            proof_start=time.monotonic();pure();allowance=max(0.,allowance-(time.monotonic()-proof_start))
            if allowance<5:raise TimeoutError('Existing5s beat startup floor unavailable; no model retry.')
            outcome['model_calls']+=1
            artifact=run_worker(ROOT/row['audio']['path'],HERE/('worker-'+str(index)),
              module='djai.beat_frontend_worker',result_name='beat-frontends.json',
              parameters={'frontend':'native-soxr','max_source_seconds':30,'checkpoint_path':checkpoint['path'],
                'checkpoint_sha256':checkpoint['sha256']},timeout_seconds=allowance,memory_mib=3072)
            artifact_ref=retain(artifact['result_path']);saved=record(artifact['result_path'],artifact_ref)
            if saved!=artifact or saved['status']!='complete' or saved['source_sha256']!=row['audio']['sha256']:
                raise ValueError('Original returned/saved complete prediction/source differs.')
            config=saved['configuration']
            if (config['input_samples']!=984506 or config['input_sample_rate_hz']!=44100
              or config['frontend']!='native-soxr' or config['checkpoint_sha256']!=checkpoint['sha256']
              or config['threads']!=2 or config['device']!='cpu' or config['float16'] is not False or config['dbn'] is not False):
                raise ValueError('Original whole-input BeatThis configuration differs.')
            for key in ('prepared_audio','log_mel','raw_logits'):retain(saved[key]['path'],saved[key])
            for path,digest in config['code_sha256'].items():
                # config keys name code roles; supervision holds exact actual paths.
                if not isinstance(digest,str) or len(digest)!=64:raise ValueError('Invalid original code hash.')
            for path,digest in saved['supervision']['implementation_hashes'].items():
                retain(path,{'bytes':Path(path).stat().st_size,'sha256':digest})
            folder=Path(artifact['result_path']).parent
            request_ref=retain(folder/'job.json');status_ref=retain(folder/'job-status.json')
            request=record(folder/'job.json',request_ref);status=record(folder/'job-status.json',status_ref)
            if (request['source']!=str(ROOT/row['audio']['path']) or request['source_sha256']!=row['audio']['sha256']
              or status['status']!='complete' or status['cleanup_complete'] is not True
              or status['result_sha256']!=artifact_ref['sha256'] or status['request_sha256']!=request_ref['sha256']):
                raise ValueError('Original worker/request/status association differs.')
            artifacts.append(saved);cases.append({'id':row['id'],'source_reference':row['audio'],'native_header':headers[index],
              'artifact_reference':artifact_ref,'job_request_reference':request_ref,'job_status_reference':status_ref,
              'grant_seconds':allowance,'pending_at_grant':2-index,'cleanup_complete':True})
        # Save BOTH predictions and retained producer refs before any real annotation parse.
        guard();pure(full=True)
        seal={'schema':'guitarset-both-predictions-original-seal-v1','status':'both_complete_predictions_saved_before_reference_read',
          'cases':deepcopy(cases),'original_artifact_semantic_sha256':[hashlib.sha256(encoded(x)).hexdigest() for x in artifacts],
          'reference_timing_read_before_seal':False,'source_members':[116,126,53],
          'started_monotonic':STARTED,'deadline_monotonic':STARTED+600}
        seal_ref=publish(HERE/'PREDICTIONS-SEALED.json',seal);guard();pure(full=True)
        measured=[]
        for index,row in enumerate(protocol['cases']):
            guard();pure();reference=record(ROOT/row['annotation']['path'],row['annotation'])
            scores=score_reference(reference,artifacts[index],headers[index],protocol['measurement'])
            measured.append({'id':row['id'],'annotation_reference':row['annotation'],'prediction_seal_reference':seal_ref,'scores':scores})
        outcome.update(status='complete_development_assessment_only',cases=cases,assessments=measured,
          prediction_seal_reference=seal_ref,reference_timing_read_before_prediction_seal=False,
          heldout_generalization=False,phrase_intro_voice_and_render_eligibility=False)
        # Last callback precedes terminal original full-content proof and publication.
        observed=budget.clock();native=time.monotonic();pure(full=True)
        if not math.isfinite(observed) or observed+time.monotonic()-native>=STARTED+510:raise TimeoutError('Analysis reserve expired at terminal proof.')
        result_path=HERE/'ASSESSMENT-RESULT.json';proof=_queue_publish(result_path,outcome);proofs[result_path]=proof
        completion_path=result_path;completion_proof=proof
        pure()
        if observed+time.monotonic()-native>=STARTED+510:raise TimeoutError('Analysis reserve expired during terminal publication.')
        documents.append(outcome);semantic_seals.append(encoded(outcome))
        print(json.dumps({'result_path':str(result_path),'bytes':proof[0][4],'sha256':proof[2],'status':outcome['status']}),flush=True)
        pure()
        if observed+time.monotonic()-native>=STARTED+510:raise TimeoutError('Analysis reserve expired after terminal stdout.')
    except BaseException as primary:
        if completion_proof is not None:
            try:
                if _queue_file_identity(completion_path)==completion_proof:completion_path.unlink()
            except BaseException as secondary:primary.add_note('Owned completion cleanup failed: '+repr(secondary))
        outcome.update(status='failed_assessment',error={'type':type(primary).__name__,'message':str(primary),
          'traceback':traceback.format_exc()[-16000:]},reached_cases=cases,prediction_seal_reference=seal_ref)
        result_path=HERE/'ASSESSMENT-ERROR.json';proof=_queue_publish(result_path,outcome)
        print(json.dumps({'result_path':str(result_path),'bytes':proof[0][4],'sha256':proof[2],'status':outcome['status']}),flush=True)
    return 0 if outcome['status']=='complete_development_assessment_only' else 1

if __name__=='__main__':raise SystemExit(main())
