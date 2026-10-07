"""Frozen OpenMIC/PANN mapping and optional explicitly launched pilot evaluator."""
import argparse,csv,json,uuid
from pathlib import Path
import numpy as np
from djai.audio import ROOT,probe
from djai.cache import atomic_json,file_hash
from djai.tag_model import Cnn6Inference,installed_tag_model,MODEL_ROOT
from djai.sound_tags import sound_groups
from djai.jobs import run_worker
from djai.instrument_evaluation import evaluate_instruments

DEST=ROOT/'benchmarks/openmic-pilot'
MAPPING={
'accordion':['Accordion'],'banjo':['Banjo'],'bass':['Bass guitar','Double bass'],
'cello':['Cello'],'clarinet':['Clarinet'],'cymbals':['Cymbal','Hi-hat'],
'drums':['Drum kit','Drum machine','Drum','Snare drum','Rimshot','Drum roll','Bass drum','Timpani','Tabla'],
'flute':['Flute'],'guitar':['Guitar','Electric guitar','Acoustic guitar','Steel guitar, slide guitar'],
'mallet_percussion':['Mallet percussion','Marimba, xylophone','Glockenspiel','Vibraphone'],
'mandolin':['Mandolin'],'organ':['Organ','Electronic organ','Hammond organ'],
'piano':['Piano','Electric piano'],'saxophone':['Saxophone'],'synthesizer':['Synthesizer'],
 'trombone':['Trombone'],'trumpet':['Trumpet'],'ukulele':['Ukulele'],'violin':['Violin, fiddle']}

def read(path):return json.loads(path.read_text(encoding='utf-8'))

def protocol():
    manifest=installed_tag_model()
    if manifest is None:raise ValueError('Installed Cnn6 required')
    model=object.__new__(Cnn6Inference)
    with (MODEL_ROOT/'labels.csv').open(encoding='utf-8') as stream:model.labels=list(csv.DictReader(stream))
    model.ontology={r['id']:r for r in read(MODEL_ROOT/'ontology.json')}
    classmap=read(DEST/'class-map.json');names=sorted(classmap,key=classmap.get)
    if len(names)!=20 or [classmap[n] for n in names]!=list(range(20)):raise ValueError('Publisher class order mismatch')
    mapping={}
    for name in names:
        indices=sound_groups(model)[0] if name=='voice' else [i for i,r in enumerate(model.labels) if r['display_name'] in MAPPING[name]]
        if not indices or name!='voice' and len(indices)!=len(MAPPING[name]):raise ValueError('Unresolved PANN label mapping')
        mapping[name]=[{'index':i,'mid':model.labels[i]['mid'],'label':model.labels[i]['display_name']} for i in indices]
    return {'frozen_before_predictions':True,'class_names':names,'class_map_sha256':file_hash(DEST/'class-map.json'),'model':manifest,'model_name':'cnn6','window_seconds':10,
        'mapping':mapping,'aggregation':'Per interval maximum over mapped PANN indices, then whole-clip duration-weighted mean. Actual last-window duration weights its zero-padded inference. No max over time.',
        'threshold':.5,'score_kind':'uncalibrated model score; unknown reference cells excluded from metrics',
        'source_implementation_sha256':{n:file_hash(ROOT/'src/djai'/n) for n in ['tag_model.py','sound_tags.py','vocal_worker.py']},
        'taxonomy_mismatches':['Bass uses Bass guitar and Double bass only; generic low-frequency sound is not mapped.',
            'Guitar excludes Bass guitar score explicitly, but Guitar/Electric guitar parent outputs can still respond to bass; score sets do not create independent taxonomy concepts.',
            'Cymbals and drums have disjoint score indices, but Drum kit includes cymbals conceptually. Timpani/Tabla/Drum machine may exceed publisher drums interpretation.',
            'Piano includes electric piano; synthesizer excludes sampler/theremin and may omit publisher-positive electronic sources.',
            'Mallet percussion maps the broad parent and marimba/xylophone/glockenspiel/vibraphone; coverage is not exhaustive.',
            'Voice uses current human-voice/singing/vocal-music descendant union, including speech and other human vocalizations; it is broader than singing alone.',
            'Other mapped PANN names are vocabulary correspondences, not a validated equivalence to annotator concepts.'],
        'limits':['No threshold fitting or default promotion. Frozen development pilot, not complete benchmark.',
            'Scores come from original mixture, not independent stem labels. Training overlap unknown.',
            'Reference known_mask is authoritative; unknown cells are not negatives.',
            'Recording-group metadata retained; related clips do not constitute independent examples.'],
        'resource_limits':{'memory_mib':3072,'timeout_seconds':600,'available_memory_floor_mib':256,'max_audio_seconds':30}}

def aggregate(analysis,duration,p):
    scores=np.zeros(20);previous=0.
    for row in analysis['intervals']:
        start=row['start_seconds'];end=row['end_seconds'];raw=np.asarray(row['class_scores'],dtype=float)
        if raw.shape!=(527,) or not np.isfinite(raw).all() or np.any((raw<0)|(raw>1)) or abs(start-previous)>1e-6 or not start<end<=duration+1e-6:raise ValueError('Invalid class score timeline')
        scores+=(end-start)/duration*np.array([raw[[r['index'] for r in p['mapping'][n]]].max() for n in p['class_names']]);previous=end
    if abs(previous-duration)>1e-6:raise ValueError('Incomplete whole-clip score coverage')
    return scores.tolist()

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--selection',type=Path);parser.add_argument('--run',action='store_true');args=parser.parse_args()
    p=protocol();path=DEST/'panns-protocol.json'
    if path.exists():
        if read(path)!=p:raise ValueError('Frozen protocol changed')
    else:atomic_json(path,p)
    if not args.run:print(path);return
    if args.selection is None:raise ValueError('Explicit frozen selection required')
    selection=read(args.selection)
    if selection['class_names']!=p['class_names']:raise ValueError('Reference class order differs')
    items=selection['items']
    if not isinstance(items,list) or not 1<=len(items)<=100 or len({r['id'] for r in items})!=len(items):raise ValueError('Invalid pilot size or duplicate IDs')
    for item in items:
        if file_hash(Path(item['audio_path']))!=item['source_sha256']:raise ValueError('Source identity mismatch')
        if not 0<probe(Path(item['audio_path']))['duration_seconds']<=30:raise ValueError('Audio duration budget')
    # Validate every reference before any model predictions.
    evaluate_instruments([r['labels'] for r in items],np.zeros((len(items),20)),[r['known_mask'] for r in items],class_names=p['class_names'])
    folder=DEST/('panns-evaluation-'+uuid.uuid4().hex);folder.mkdir()
    record={'status':'running','protocol_sha256':file_hash(path),'selection_path':str(args.selection),'selection_sha256':file_hash(args.selection),'script_sha256':file_hash(Path(__file__)),'results':[],'limits':p['limits']}
    atomic_json(folder/'results.json',record)
    for item in items:
        row={'id':item['id'],'source_sha256':item['source_sha256'],'reference':item}
        try:
            if file_hash(Path(item['audio_path']))!=item['source_sha256']:raise ValueError('Source changed after preflight')
            if any(file_hash(ROOT/'src/djai'/n)!=h for n,h in p['source_implementation_sha256'].items()):raise ValueError('Implementation changed')
            result=run_worker(Path(item['audio_path']),folder,module='djai.vocal_worker',result_name='sound-evidence.json',parameters={'model':'cnn6','window_seconds':10},timeout_seconds=600,memory_mib=3072)
            if result['source_sha256']!=item['source_sha256'] or result['analysis']['model']!=p['model'] or result['analysis']['window_seconds']!=10:raise ValueError('Output identity/configuration mismatch')
            row.update(status='complete',scores=aggregate(result['analysis'],result['duration_seconds'],p),resources=result['resources'],prediction_path=result['result_path'],prediction_sha256=file_hash(Path(result['result_path'])))
        except (ValueError,OSError,KeyError,RuntimeError,ImportError) as error:row.update(status='failed',error=str(error))
        record['results'].append(row);atomic_json(folder/'results.json',record);print(item['id'],row['status'],flush=True)
    valid=[r for r in record['results'] if r['status']=='complete']
    record['attempted_count']=len(items);record['completed_count']=len(valid)
    record['failed_count']=len(items)-len(valid)
    record['metric_scope']='Completed predictions only; failures remain explicit and are not imputed as negative scores.'
    record['metrics']=evaluate_instruments([r['reference']['labels'] for r in valid],[r['scores'] for r in valid],[r['reference']['known_mask'] for r in valid],class_names=p['class_names'],threshold=p['threshold']) if valid else None
    record['status']='complete' if len(valid)==len(items) else 'partial';atomic_json(folder/'results.json',record);print(folder/'results.json')
if __name__=='__main__':main()
