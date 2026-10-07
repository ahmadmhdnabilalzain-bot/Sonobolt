"""Frozen serial PJS source-sentence development comparison; --run is explicit."""
from pathlib import Path
import argparse,collections,hashlib,json,time,uuid
import soundfile as sf
from djai.cache import file_hash,atomic_json
from djai.lyric_model import installed_lyric_model
from djai.fast_lyric_model import installed_fast_model
from djai.tag_model import installed_tag_model
ROOT=Path(__file__).resolve().parents[1]
PILOT=ROOT/'benchmarks/pjs-pilot'
PROTOCOL=PILOT/'lyrics-protocol-v2.json'

def identities():
    files=[Path(__file__).resolve(),*[ROOT/'src/djai'/n for n in ('lyrics.py','lyrics_worker.py','lyric_model.py','fast_lyric_model.py','vocal_worker.py','sound_tags.py','tag_model.py','jobs.py','text_evaluation.py','audio.py','cache.py')]]
    return {str(p.relative_to(ROOT)):file_hash(p) for p in files}

def preflight(reference):
    data=json.loads(reference.read_text(encoding='utf-8'))
    if len(data['items'])!=6:raise ValueError('Expected six sentence groups')
    frozen=json.loads((PILOT/'selection-frozen.json').read_text())
    if [i['id'] for i in data['items']]!=frozen['sentence_ids']:raise ValueError('Sentence selection identity')
    source=PILOT/'original-text/balance_sentences.txt'
    if file_hash(source)!=data['text_source_sha256']:raise ValueError('Original reference text changed')
    import csv
    sentences={r['sentence_id']:r['sentence'] for r in csv.DictReader(source.open(encoding='utf-8-sig'),delimiter='\t')}
    cases=[]
    for item in data['items']:
        if sentences[item['sentence_id']]!=item['original_script_text']:raise ValueError('Text mapping mismatch')
        labels={k:{'path':v['path'],'sha256':file_hash(Path(v['path'])),'issues':v['issues']} for k,v in item['annotations'].items()}
        for kind in ('song','speech'):
            a=item['audio'][kind];path=Path(a['audio_path']);info=sf.info(path)
            if file_hash(path)!=a['sha256'] or info.frames!=a['frames'] or info.samplerate!=a['sample_rate'] or abs(info.duration-a['duration_seconds'])>1e-9:raise ValueError('Audio identity/duration changed')
            cases.append({'id':item['id']+'-'+kind,'pair_id':item['id'],'kind':kind,'source':str(path),'source_sha256':a['sha256'],'duration_seconds':a['duration_seconds'],
                'reference':item['original_script_text'],'reference_sha256':hashlib.sha256(item['original_script_text'].encode()).hexdigest(),'annotation_identities':labels})
    return cases

def freeze():
    if PROTOCOL.exists():raise ValueError('Refuse to overwrite frozen protocol')
    reference=PILOT/'text-reference.json';cases=preflight(reference)
    models={'base':installed_lyric_model(),'small-int8':installed_fast_model(),'vocal':installed_tag_model()}
    if any(x is None for x in models.values()):raise ValueError('Required installed model missing; no automatic installation')
    protocol={'version':'pjs-source-sentence-2','supersedes':{'path':'lyrics-protocol.json','sha256':file_hash(PILOT/'lyrics-protocol.json'),'reason':'Preprediction review adds progress output, result hashes and repeated/final frozen-input checks. No predictions informed this revision.'},'status':'frozen_no_predictions','reference_file_sha256':file_hash(reference),'cases':cases,'models':models,'code_hashes':identities(),
        'backends':['base','small-int8'],'language':None,'reference_prompt':None,'vocal_worker_parameters':{},
        'vocal_policy':'One fresh default Cnn6 vocal job per audio, shared by both backends through vocal_evidence_path; production gates unchanged.',
        'scoring':{'method':'score_text_detailed','word_policy':'none','hypothesis':'Concatenate accepted segment text in window/segment order with no added separator; retain model whitespace.','empty_complete_result':'Score empty accepted text while separately reporting gated/unattempted windows. Worker failure has no CER.'},
        'resources':{'serial':True,'memory_mib':3072,'timeout_seconds_per_job':600,'available_memory_floor_mib':256},
        'cost_basis':{'jobs':{'vocal':12,'transcription':24},'local_observations':'Build03 generated ~8s speech completed in12s at1265MiB. Cnn6 fourteen10s-context development jobs totaled46.736s. Different inputs/context limit transfer.',
          'rough_base_component_seconds':144,'basis':'12base jobs times historical12s; not measured for these inputs. Small backend total unknown; no promised total runtime.','maximum_serial_job_deadline_seconds':21600},
        'limits':['Six paired sentence groups, one singer; not24 independent samples.','References are original source sentences, not human verification of every sung omission/repetition.','No word timing evaluation; pjs030 original phoneme timing invalid.','No Japanese language hint or reference prompt; automatic language hypotheses retained.','Raw/normalized Unicode codepoint CER, repetitions/diacritics retained; no whitespace Japanese WER.','No default promotion; model training overlap unresolved.']}
    atomic_json(PROTOCOL,protocol)
    return protocol

def verify_freeze(protocol):
    if identities()!=protocol['code_hashes']:raise ValueError('Code changed since freeze')
    reference=PILOT/'text-reference.json'
    if file_hash(reference)!=protocol['reference_file_sha256'] or preflight(reference)!=protocol['cases']:raise ValueError('Source/reference/annotation freeze changed')
    current={'base':installed_lyric_model(),'small-int8':installed_fast_model(),'vocal':installed_tag_model()}
    if current!=protocol['models']:raise ValueError('Installed model changed since freeze')
    if json.loads(PROTOCOL.read_text(encoding='utf-8'))!=protocol:raise ValueError('Protocol changed during evaluation')


def run(protocol):
    from djai.jobs import run_worker
    from djai.lyrics import transcribe
    from djai.text_evaluation import score_text_detailed
    verify_freeze(protocol)
    destination=PILOT/('lyrics-evaluation-'+uuid.uuid4().hex);destination.mkdir()
    result={'protocol_sha256':file_hash(PROTOCOL),'status':'running','cases':[],'limits':protocol['limits']}
    started=time.monotonic()
    for case in protocol['cases']:
        verify_freeze(protocol)
        print('Case starting: '+case['id'],flush=True)
        item={'id':case['id'],'pair_id':case['pair_id'],'kind':case['kind'],'source_sha256':case['source_sha256'],'backends':{}}
        try:
            vocal=run_worker(Path(case['source']),destination,module='djai.vocal_worker',result_name='sound-evidence.json',parameters={},timeout_seconds=600,memory_mib=3072)
            item['vocal']={'status':'complete','result_path':vocal['result_path'],'result_sha256':file_hash(Path(vocal['result_path'])),'resources':vocal.get('resources')}
            print('Vocal completed: '+case['id'],flush=True)
        except Exception as error:
            print('Vocal failed: '+case['id']+' '+str(error),flush=True)
            item['vocal']={'status':'failed','error':str(error)}
            for backend in protocol['backends']:item['backends'][backend]={'status':'not_run_vocal_job_failed','error':str(error)}
            result['cases'].append(item);atomic_json(destination/'results.json',result);continue
        for backend in protocol['backends']:
            verify_freeze(protocol)
            if file_hash(Path(vocal['result_path']))!=item['vocal']['result_sha256']:raise ValueError('Shared vocal result changed')
            try:
                prediction=transcribe(Path(case['source']),destination,language=None,backend=backend,timeout_seconds=600,memory_mib=3072,vocal_evidence_path=vocal['result_path'])
                if prediction['source_sha256']!=case['source_sha256'] or abs(prediction['duration_seconds']-case['duration_seconds'])>.001 or file_hash(Path(case['source']))!=case['source_sha256']:raise ValueError('Prediction source/timeline mismatch')
                windows=prediction['windows'];text=''.join(segment['text'] for w in windows for segment in w['segments'])
                counts=dict(collections.Counter(w['status'] for w in windows))
                item['backends'][backend]={'status':'complete','result_path':prediction['result_path'],'result_sha256':file_hash(Path(prediction['result_path'])),'resources':prediction.get('resources'),'text':text,
                    'metrics':score_text_detailed(case['reference'],text,word_policy='none'),'window_status_counts':counts,
                    'windows':[{'start_seconds':w['start_seconds'],'end_seconds':w['end_seconds'],'status':w['status'],'language_hypotheses':w['language_hypotheses']} for w in windows]}
            except Exception as error:item['backends'][backend]={'status':'failed','error':str(error)}
            print('Backend completed: '+case['id']+' '+backend+' '+item['backends'][backend]['status'],flush=True)
        result['cases'].append(item);atomic_json(destination/'results.json',result)
        print('Case completed: '+case['id'],flush=True)
    verify_freeze(protocol)
    for case_result in result['cases']:
        for evidence in [case_result.get('vocal',{}),*case_result['backends'].values()]:
            if 'result_sha256' in evidence and file_hash(Path(evidence['result_path']))!=evidence['result_sha256']:raise ValueError('Result file changed before final publication')
    result['final_freeze_verified']=True
    result['status']='complete_with_failures' if any(b['status']!='complete' for c in result['cases'] for b in c['backends'].values()) else 'complete'
    result['elapsed_seconds']=time.monotonic()-started
    result['summary']={backend:{kind:dict(collections.Counter(c['backends'][backend]['status'] for c in result['cases'] if c['kind']==kind)) for kind in ('song','speech')} for backend in protocol['backends']}
    atomic_json(destination/'results.json',result)
    print(destination/'results.json')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--freeze',action='store_true');parser.add_argument('--run',action='store_true');args=parser.parse_args()
    if args.freeze and args.run:parser.error('Freeze and run must be separate operations')
    if args.freeze:freeze();print(PROTOCOL)
    elif args.run:run(json.loads(PROTOCOL.read_text(encoding='utf-8')))
    else:preflight(PILOT/'text-reference.json');print('Light source/reference preflight passed; no inference')
