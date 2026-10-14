"""Metadata-only inactive source pack; never imports project/DSP modules or media."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[2]
BASE=Path(__file__).parent
PREP=BASE/'executable-preparation'
PAYLOAD=PREP/'payload'
ATTEMPT='fc04eeee74b64617882a50dd8788725a'
REMOTE='/tmp/djai-residual-six-source-'+ATTEMPT
OUTPUT='/tmp/djai-residual-six-'+ATTEMPT

def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()

def row(path,relative):
    b=path.read_bytes()
    return {'path':relative,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def write(path,raw):
    with path.open('xb') as f:f.write(raw)

def main():
    PREP.mkdir(exist_ok=False);PAYLOAD.mkdir(exist_ok=False)
    for name in ('PROTOCOL.json','REFERENCE-EVIDENCE.json','reference_metrics.py','run_calibration.py'):
        b=(BASE/name).read_bytes()
        if name.endswith('.py'):ast.parse(b,filename=name)
        else:json.loads(b)
        write(PAYLOAD/name,b)
    protocol=json.loads((PAYLOAD/'PROTOCOL.json').read_bytes())
    python='/workspaces/djai-engine/.venv/bin/python'
    child=[python,'-B',REMOTE+'/run_calibration.py']
    manifest={'schema':'natural-residual-six-calibration-command-v1','status':'source_only_requires_independent_peer',
      'attempt':ATTEMPT,'candidate_metadata_root':REMOTE,'diagnostic_output_root':OUTPUT,
      'child_argv':child,'guard_argv':[python,'-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--',*child],
      'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},
      'environment':{'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1',
        'PYTHONPATH':REMOTE+':/workspaces/djai-engine/src','TMPDIR':'/tmp/djai-guarded-temp'},
      'expected_case_ids':[c['id'] for c in protocol['cases']],
      'maximum_model_calls':6,'maximum_beat_calls':0,'maximum_voice_calls':6,'separation_calls':0,'renders':0,
      'reference_arithmetic_controls':'unchanged reference_metrics.self_check before any model calls',
      'metadata_bounds':{'leaf_bytes':16*1024**2,'members':48,'total_bytes':32*1024**2},
      'vocal_absence_certified':False,'natural_acceptance':False,'production_activation':False,
      'required_runtime_preflight':'All three fixed original recordings and acquired model refs present with exact bytes; no fallback/download/substitute.',
      'protocol': 'Six dependent development recipes from three recordings; no frame-level activity labels, accuracy calibration, singing-language generalization or natural entry eligibility.'}
    write(PAYLOAD/'COMMAND-MANIFEST.json',encode(manifest))
    members={key:sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))
      for key,prefix in (('production_members','src/djai'),('permanent_test_members','tests'),('script_members','scripts'))}
    assert [len(members[k]) for k in members]==[116,126,53]
    names=members['production_members']+members['permanent_test_members']+members['script_members']+['.runtime/run_guarded_check_tmp.py']
    evidence=json.loads((PAYLOAD/'REFERENCE-EVIDENCE.json').read_bytes())
    extra={r['path']:r for r in evidence['metadata_references']}
    for name,expected in extra.items():assert row(ROOT/name,name)==expected
    names=sorted(set(names)|set(extra))
    external=[row(ROOT/name,name) for name in names]
    audit_path=ROOT/'models/veracity-svd-audit/acquisition-manifest.json';audit=json.loads(audit_path.read_bytes())
    assert audit['revision']=='0983900f136173015f3c5d0b116be014edd33905' and audit['status']=='complete'
    entries=audit['files']+audit['metadata'];assert len(entries)==21
    model_rows=[{k:r[k] for k in ('path','bytes','sha256')} for r in entries]
    model_rows=[{**r,'path':'/workspaces/djai-engine/models/veracity-svd-audit/'+r['path']} for r in model_rows]
    assets={r['path']:{'sha256':r['sha256'],'bytes':r['bytes']} for r in entries}
    expected_model={'name':'CPJKU veracity model_log_0mean','revision':audit['revision'],
      'acquisition_manifest_sha256':'e3f1c95d85b8524a574240c2f86862f5587dbdf3f604cc8e144e78074952220f',
      'assets':assets,'configuration_path':'dataset/jamendo/models/model_log_0mean/model.vars',
      'license':'MIT repository; no separate checkpoint declaration supplied.',
      'coverage':'Experimental music voice detector; annotation policy and local accuracy require evaluation.',
      'training_overlap':'Checkpoint-specific recording overlap with local references unknown.'}
    owned=[row(p,p.name) for p in sorted(PAYLOAD.iterdir())]
    freeze={'schema':'natural-residual-six-calibration-source-v1','candidate_root':REMOTE,'output_root':OUTPUT,
      'owned_files':owned,'external_files':external,'row_count':len(owned)+len(external),**members,
      'model_asset_references':model_rows,'expected_model_manifest':expected_model,
      'model_rows_scope':'Exact retained acquisition-metadata references; model bodies not read locally during preparation. Runtime original full admission/reproof required.',
      'scope':'Inactive six-recipe diagnostic; original source/test/script code untouched. No model/media transport or inference during preparation.'}
    write(PAYLOAD/'SOURCE-FREEZE.json',encode(freeze))
    with zipfile.ZipFile(PREP/'SOURCE6.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for r in owned+[row(PAYLOAD/'SOURCE-FREEZE.json','SOURCE-FREEZE.json')]:z.writestr(r['path'],(PAYLOAD/r['path']).read_bytes())
    with zipfile.ZipFile(PREP/'SOURCE6.zip') as z:
        assert len(z.infolist())==6 and z.testzip() is None
        for name in z.namelist():assert z.read(name)==(PAYLOAD/name).read_bytes()
    print(json.dumps({'freeze':row(PAYLOAD/'SOURCE-FREEZE.json','SOURCE-FREEZE.json'),
      'manifest':row(PAYLOAD/'COMMAND-MANIFEST.json','COMMAND-MANIFEST.json'),'packet':row(PREP/'SOURCE6.zip','SOURCE6.zip'),
      'owned':len(owned),'external':len(external),'rows':freeze['row_count']}))

if __name__=='__main__':main()
