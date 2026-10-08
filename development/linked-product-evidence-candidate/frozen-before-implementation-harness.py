"""Metadata-only fixture and byte-exact private real consumer modules.

Opaque small leaf files are byte authorities, not decoded/model audio. Core-only
cases generate two-second PCM silence solely for genuine public source headers;
analysis and render numerical boundaries are controlled. No runtime/model load.
"""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from types import ModuleType
import uuid
import wave

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    return reference(path)


def reference_bytes(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference(path):
    raw=path.read_bytes()
    return {'reference_schema':'bound-json-reference-v1','path':str(path.resolve()),
            'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'semantic_sha256':digest(json.loads(raw))}


def leaf(path,role):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(('opaque metadata fixture '+role).encode())
    raw=path.read_bytes()
    return {'path':str(path.resolve()),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'role':role}


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module


subject=load('_linked_evidence_red_subject',HERE/'linked_evidence.py')


def private_consumers(tmp):
    folder=tmp/'private';folder.mkdir()
    for name in ['automatic_analysis.py','mix_execution.py','mix_job.py','mix_controller.py']:
        shutil.copyfile(HERE/('original-'+name),folder/name)
    shutil.copyfile(HERE/'linked_evidence.py',folder/'linked_evidence.py')
    name='djai._linked_red_'+uuid.uuid4().hex
    package=ModuleType(name);package.__path__=[str(folder)];sys.modules[name]=package
    package.__version__=importlib.import_module('djai').__version__
    for item in ['audio','cache','contracts','jobs','engine','mix_instructions','mix_request',
                 'scheduled_render','set_planner','performance_contract','technique_selection','fusion']:
        sys.modules[name+'.'+item]=importlib.import_module('djai.'+item)
    automatic=load(name+'.automatic_analysis',folder/'automatic_analysis.py')
    context=load(name+'.mix_execution',folder/'mix_execution.py')
    core=load(name+'.mix_job',folder/'mix_job.py')
    controller=load(name+'.mix_controller',folder/'mix_controller.py')
    return automatic,context,core,controller


def fixture(root, *, number=37, source_path=None):
    root.mkdir(parents=True,exist_ok=True)
    source=root/'source.wav' if source_path is None else Path(source_path).resolve()
    if source_path is None:
        with wave.open(str(source),'wb') as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0'*(16000*4))
    source_sha=hashlib.sha256(source.read_bytes()).hexdigest()
    rows=[leaf(root/'leaves'/f'leaf-{i:05d}.bin','selected-'+str(i)) for i in range(number)]
    selection={'selection_schema':'synthetic-installed-fixture-v1','model':{'name':'synthetic-metadata-boundary','sha256':'a'*64},
               'runtime':{'files':{str(i):{'bytes':row['bytes'],'sha256':row['sha256']} for i,row in enumerate(rows)}},
               'local_assets':rows}
    selection_ref=write(root/'selection.json',selection)
    stem_rows=[]
    for role in ['drums','bass','other','vocals']:
        identity=leaf(root/(role+'.wav'),role)
        stem_rows.append({**identity,'name':role,'frames':88200,'sample_rate_hz':44100,'channels':2,
                          'time_origin_seconds':0,'normalization_applied':False})
    canonical=leaf(root/'canonical.wav','canonical')
    record={'status':'complete','source':str(source.resolve()),'source_sha256':source_sha,'duration_seconds':2.,
        'source_geometry':{'sha256':source_sha,'bytes':source.stat().st_size,'frames':16000,'channels':2,
                           'sample_rate_hz':8000,'expected_canonical_frames':88200},
        'canonical_frames':88200,'canonical_path':canonical['path'],'canonical_sha256':canonical['sha256'],
        'stems':stem_rows,'configuration':{'independent_normalization':False,'sample_rate_hz':44100,
            'model_band_ceiling_hz':11025,'outside_model_band':'unknown'},'outside_model_band':'unknown',
        'model':selection['model'],'runtime':selection['runtime'],'result_path':str((root/'separation.json').resolve()),
        'implementation_fingerprint':'b'*64,'isolated_execution':{'separation_accuracy_verified':False,
            'dependencies':[ *rows,canonical,*stem_rows ]},'limitations':['Synthetic metadata only; no audio or model qualification.']}
    artifact_ref=write(root/'separation.json',record)
    # Independent expected linked form. No unimplemented subject runs in the
    # real consumer tests: they must reach today's real closure/context gates.
    chunks=[]
    for start in range(0,len(rows),7):
        chunks.append(write(root/'chunks'/f'{start:05d}.json',rows[start:start+7]))
    index={'index_schema':'dependency-index-v1','row_count':len(rows),'rows_sha256':digest(rows),'chunks':chunks}
    index_ref=write(root/'dependency-index.json',index)
    return {'root':root,'source':source,'source_sha256':source_sha,'rows':rows,'selection':selection,
            'selection_ref':selection_ref,'record':record,'artifact_ref':artifact_ref,'index_ref':index_ref}


def saved_map(c,root,automatic):
    root.mkdir(parents=True,exist_ok=True)
    branch={'name':'stems','argument':'separation','status':'complete','uncertainty':'uncalibrated_model',
            'selection':{'selection':'linked-spleeter-candidate','model':c['record']['model'],
                         'selection_reference':c['selection_ref']},
            'result_path':c['record']['result_path'],'artifact_sha256':c['artifact_ref']['sha256'],
            'artifact_semantic_sha256':digest(c['record'])}
    branch['selection_sha256']=digest(branch['selection'])
    report={'schema_version':'0.2.0','source':{'sha256':c['source_sha256'],'duration_seconds':2.},
            'analysis':{'rhythm':{'status':'estimated','bpm':360.,'beats_seconds':[i/6 for i in range(12)]},
                        'structure':{'boundary_candidates':[],'repetition':{'pairs':[]}},'timbre':{'frames':[]}},
            'processing':{'implementation_fingerprint':'d'*64,'automatic_policy':automatic.POLICY,
                          'automatic_branches':[branch],'automatic_manifest_path':str((root/'result.json').resolve()),
                          'full_music_understanding':False,'linked_evidence_policy':'linked-product-evidence-v1','linked_dependency_indexes':[c['index_ref']]},
            'warnings':[],'capabilities':[],'evidence':[]}
    source_view={key:c['record'][key] for key in ['source_sha256','source_geometry','duration_seconds',
        'canonical_frames','canonical_path','canonical_sha256','stems','configuration','model','outside_model_band']}
    source_view.update(source_view_schema='linked-sources-v1',artifact_reference=c['artifact_ref'],
                       selection_reference=c['selection_ref'],separation_accuracy_verified=False)
    report['analysis']['sources']=source_view
    map_ref=write(root/'analysis.json',report)
    receipt={'policy_version':automatic.POLICY,'status':'partial','source_path':str(c['source'].resolve()),
             'source_sha256':c['source_sha256'],'full_music_understanding':False,
             'manifest_path':str((root/'result.json').resolve()),'branches':[branch],
             'map_path':map_ref['path'],'map_sha256':map_ref['sha256'],'map_semantic_sha256':digest(report),
             'linked_dependency_indexes':[c['index_ref']]}
    write(root/'result.json',receipt)
    return report
