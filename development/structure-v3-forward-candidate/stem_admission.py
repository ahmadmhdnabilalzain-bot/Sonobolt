"""Bounded admission of original supervised-v3 metadata; no asset/model imports."""
import hashlib
import json
import math
from pathlib import PurePosixPath
import re
PROJECT_ROOT='/workspaces/djai-engine'
DIAGNOSTIC=PROJECT_ROOT+'/benchmarks/spleeter-stem-only-evaluation-v3/diagnostic-c61f358089ba41cc9fcf49420d8d5a67'
WORKER=DIAGNOSTIC+'/worker/job-b930b59c6dab41808a072fb1ac2448bb'
RECEIPT_PATHS={
    'guard':PROJECT_ROOT+'/.runtime/verification/guarded-b535539914e24ed1b5a44d95663bb9c5/result.json',
    'summary':DIAGNOSTIC+'/results.json','separation':WORKER+'/separation.json',
    'request':WORKER+'/job.json','status':WORKER+'/job-status.json'}
RECEIPT_PINS={
    'guard':{'bytes':14971,'sha256':'a0ff817f7b95665a5de65da7bc29bc1bc3238d13911c495c119182232cce6d46'},
    'summary':{'bytes':8380330,'sha256':'90fafe7262d79964e7e62eeec0b06438598ae098b4229f3031ea03a4bb1fbd47'},
    'separation':{'bytes':10011681,'sha256':'c7e5ea9e7458cdd9aa025adeb3af15e85670ecf8ddd8dbd4a0830d20f44dd662'},
    'request':{'bytes':10158242,'sha256':'1812632e30577e78dc78cf35fd6c912ba36f90d138f81a5f62066bac07b8eefc'},
    'status':{'bytes':16607,'sha256':'3983506bcd21b5cc8e8178e51c74d435ea80f42585d1f3f9e47131e2f1f8f068'}}
SOURCE_PIN={'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
NOTICE_PIN={'bytes':2358,'sha256':'97ae7aa710f64565e90a3be5eaaab0cfb57912d655a37455743220cca01f0345'}
GEOMETRY={'frames':531692,'sample_rate_hz':48000,'channels':1,'bits_per_sample':24,
    'format_tag':1,'expected_canonical_frames':488493,**SOURCE_PIN}
CONFIGURATION={'sample_rate_hz':44100,'channels':2,'frame_length':4096,'frame_step':1024,
    'F':1024,'MWF':False,'multiprocess':False,'device':'cpu','threads':2,
    'mask_extension':'zeros','model_band_ceiling_hz':11025,'outside_model_band':'unknown',
    'independent_normalization':False}
MAX_METADATA_BYTES=16*1024**2


def _json(value):
    raw=json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    if len(raw)>MAX_METADATA_BYTES:raise ValueError('Admitted metadata exceeds its fixed bound.')
    return raw


def _sha(value):
    if not isinstance(value,str) or re.fullmatch('[0-9a-f]{64}',value) is None:
        raise ValueError('Original SHA256 identity is invalid.')
    return value


def _path(value):
    if (not isinstance(value,str) or not value.startswith('/') or '\\' in value
            or str(PurePosixPath(value))!=value or '..' in PurePosixPath(value).parts):
        raise ValueError('Original metadata path is noncanonical or aliased.')
    return value


def _rows(items):
    if not isinstance(items,list) or not items:raise ValueError('Original dependency inventory is empty.')
    result={}
    for item in items:
        path=_path(item['path']);size=item['bytes'];sha=_sha(item['sha256'])
        if type(size) is not int or size<0 or path in result:
            raise ValueError('Original dependency inventory contains a duplicate or invalid size.')
        result[path]={'path':path,'bytes':size,'sha256':sha}
    return result


def admit_stem_metadata(payloads, expected_pins=RECEIPT_PINS):
    """Return immutable admitted-view/selection/proof JSON from five bound buffers.

    This checks metadata, not remote files or audio. The prospective forward
    main must separately read original files and retain genuine selected-context
    and derivative/receipt/helper proofs at every existing audit boundary.
    """
    try:
        if (not isinstance(payloads,dict) or not isinstance(expected_pins,dict)
                or set(payloads)!=set(RECEIPT_PATHS) or set(expected_pins)!=set(RECEIPT_PATHS)):
            raise ValueError('Admission requires exactly the five original metadata roles.')
        expected_buffer=_json(expected_pins);values={};receipt_rows=[]
        def pairs(items):
            result={}
            for key,value in items:
                if key in result:raise ValueError('Duplicate metadata JSON member.')
                result[key]=value
            return result
        def invalid(value):raise ValueError('Nonfinite metadata JSON: '+value)
        for role in RECEIPT_PATHS:
            raw=payloads[role];expected=json.loads(expected_buffer)[role]
            if (type(raw) is not bytes or len(raw)>MAX_METADATA_BYTES
                    or type(expected['bytes']) is not int
                    or len(raw)!=expected['bytes'] or hashlib.sha256(raw).hexdigest()!=_sha(expected['sha256'])):
                raise ValueError('Actual parsed buffer differs from its original byte/hash authority.')
            values[role]=json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
            if not isinstance(values[role],dict):raise ValueError('Original metadata must be an object.')
            _json(values[role])
            receipt_rows.append({'path':RECEIPT_PATHS[role],'bytes':len(raw),'sha256':expected['sha256']})
        g,s,r,q,t=(values[name] for name in ('guard','summary','separation','request','status'))
        p=r['supervision'];x=r['isolated_execution'];selection=q['selection']
        source={'path':PROJECT_ROOT+'/benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav',**SOURCE_PIN}
        notice={'path':PROJECT_ROOT+'/benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/README.md',**NOTICE_PIN}
        if (g['status']!='complete' or type(g['returncode']) is not int or g['returncode']!=0
                or g['source_inventory_unchanged'] is not True
                or g['limits']['deadline_seconds']!=600 or g['limits']['process_tree_mib']!=3072
                or g['limits']['available_floor_mib']!=256
                or g['command']!=['.venv/bin/python','-B','development/spleeter-stem-loader-candidate/bootstrap_candidate.py','--run']):
            raise ValueError('Original successful fixed guard authority differs.')
        if (s['status']!='complete_technical_execution_only' or r['status']!='complete'
                or s['separation_accuracy_verified'] is not False or x['separation_accuracy_verified'] is not False
                or s['separation']!=r or s['summary_path']!=RECEIPT_PATHS['summary']
                or r['result_path']!=RECEIPT_PATHS['separation']
                or s['source_identity']!=source or s['source_notice']!=notice
                or any(item!=GEOMETRY for item in (s['source_geometry'],r['source_geometry'],x['source_geometry']))):
            raise ValueError('Original summary, source, notice or full geometry differs.')
        if (set(q)!={'selection','configuration','source','source_sha256','destination'}
                or q['source']!=source['path'] or r['source']!=source['path']
                or q['source_sha256']!=SOURCE_PIN['sha256'] or r['source_sha256']!=SOURCE_PIN['sha256']
                or q['destination']!=WORKER or selection['runtime_root']!=PROJECT_ROOT+'/.runtime/spleeter-runtime-v3'
                or selection['model_root']!=PROJECT_ROOT+'/.runtime/spleeter-4stems-verified'
                or selection['model']!=r['model'] or selection['runtime']!=r['runtime']
                or r['runtime']['device']!='cpu' or r['runtime']['schema_version']!='spleeter-isolated-runtime-v1'
                or q['configuration']!=CONFIGURATION or r['configuration']!=CONFIGURATION
                or any(item!='unknown' for item in (s['outside_model_band'],r['outside_model_band'],x['outside_model_band']))):
            raise ValueError('Original source-bound CPU selection/configuration differs.')
        if (r['model']['sha256']!='3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8'
                or r['model']['bytes']!=146308147 or r['canonical_frames']!=488493
                or r['canonical_path']!=WORKER+'/canonical.wav'
                or x['policy_version']!='direct-installed-spleeter-v1'):
            raise ValueError('Original model or complete derivative policy differs.')
        if (p['cleanup_complete'] is not True or t['cleanup_complete'] is not True or t['status']!='complete'
                or p['containment_mode']!='observed_pid_birth' or t['containment_mode']!='observed_pid_birth'
                or p['unobserved_descendants_excluded'] is not True or t['unobserved_descendants_excluded'] is not True):
            raise ValueError('Original observed-identity cleanup is not complete.')
        request_sha=hashlib.sha256(payloads['request']).hexdigest()
        result_sha=hashlib.sha256(payloads['separation']).hexdigest()
        if (p['request_sha256']!=request_sha or t['request_sha256']!=request_sha
                or t['result_sha256']!=result_sha or t['source_sha256']!=SOURCE_PIN['sha256']
                or hashlib.sha256(payloads['summary']+b'\n').hexdigest()!=g['stdout_sha256']
                or hashlib.sha256(_json(selection)).hexdigest()!=x['selection_sha256']):
            raise ValueError('Original raw and parsed publication authorities disagree.')
        worker=_json({name:item for name,item in r.items()
                      if name not in {'isolated_execution','resources','supervision'}})
        worker_identity={'bytes':len(worker),'sha256':hashlib.sha256(worker).hexdigest()}
        if (worker_identity['sha256']!=p['worker_result_sha256_before_supervisor_fields']
                or worker_identity['sha256']!=t['worker_result_sha256_before_supervisor_fields']):
            raise ValueError('Derived original worker result differs from its recorded byte authority.')
        selected=_rows(selection['local_assets']);actual=_rows(x['dependencies'])
        expected=dict(selected)
        if source['path'] in expected:raise ValueError('Source overlaps the selected runtime authority.')
        expected[source['path']]=source
        names={'drums','bass','other','vocals'}
        if not isinstance(r['stems'],list) or len(r['stems'])!=4 or {row['name'] for row in r['stems']}!=names:
            raise ValueError('Original four named stems differ.')
        stems=[]
        for stem in r['stems']:
            path=WORKER+'/'+stem['name']+'.wav'
            if (stem['path']!=path or stem['frames']!=488493 or stem['channels']!=2
                    or stem['sample_rate_hz']!=44100 or stem['time_origin_seconds']!=0
                    or stem['normalization_applied'] is not False
                    or isinstance(stem['sample_peak'],bool) or not math.isfinite(stem['sample_peak'])
                    or stem['sample_peak']<0 or path in expected):
                raise ValueError('Original full-source stem geometry/gain differs.')
            identity={'path':path,'bytes':488493*8+44,'sha256':_sha(stem['sha256'])}
            expected[path]=identity;stems.append({**stem,'identity':identity})
        canonical={'path':r['canonical_path'],'bytes':488493*8+44,'sha256':_sha(r['canonical_sha256'])}
        if canonical['path'] in expected:raise ValueError('Canonical derivative overlaps another authority.')
        expected[canonical['path']]=canonical
        if actual!=expected:raise ValueError('Exact original selected/source/derivative closure differs.')
        implementations=p['implementation_hashes']
        if not isinstance(implementations,dict) or implementations!=t['implementation_hashes']:
            raise ValueError('Historical supervisor implementation maps disagree.')
        for path,sha in implementations.items():_path(path);_sha(sha)
        for path,sha in g['source_hashes_at_launch'].items():
            if implementations.get(path)!=sha:raise ValueError('Historical producer source inventories disagree.')
        for row in [notice,*receipt_rows]:
            if row['path'] in expected:raise ValueError('Metadata proof overlaps the selected derivative inventory.')
            expected[row['path']]=row
        result={'schema':'djai.structure-v3-stem-admission.v1','source_identity':source,
            'source_notice':notice,'source_geometry':GEOMETRY,'selection':selection,
            'canonical':{'identity':canonical,'frames':488493,'channels':2,'sample_rate_hz':44100},
            'stems':stems,'proof_rows':list(expected.values()),'implementation_hashes':implementations,
            'derived_worker_result_identity':worker_identity,'outside_model_band':'unknown',
            'separation_accuracy_verified':False}
        if _json(expected_pins)!=expected_buffer:raise ValueError('Original admission expectations changed.')
        return _json(result)
    except (KeyError,TypeError,IndexError,OverflowError) as error:
        raise ValueError('Original supervised-v3 metadata is malformed: '+str(error)) from error
