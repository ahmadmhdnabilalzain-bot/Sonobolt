"""Source/stdlib-only assembly; never imports or executes candidate modules."""
import ast, hashlib, json, pathlib, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
OUT=pathlib.Path(__file__).resolve().parent
FAMILY=ROOT/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor'
OLD=ROOT/'.runtime/customer-readiness-next-step/prepared-connected-range-refusal-integration/dispatch_once.py'
ATTEMPT='1649de3b076a40448c32f102c3b0cb84'
HERE='/tmp/djai-pulse-natural-union-'+ATTEMPT
REMOTE='/tmp/pulse-natural-seventeen-source-'+ATTEMPT+'.zip'
SELF='/tmp/dispatch_pulse_natural_seventeen_once_'+ATTEMPT+'.py'
LINUX='/workspaces/djai-engine'
def enc(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(path):
    raw=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(path,raw):
    with path.open('xb') as out:out.write(raw)
    assert path.read_bytes()==raw
template=json.loads((OUT/'UNION-GUARD-TEMPLATE.json').read_bytes())
cases=[{'classname':'tests.test_pulse_lattice','name':name} for name in template['pulse']['case_names']]
cases += [{'classname':'tests.test_natural_execution','name':'test_software_calibrated_natural_execution_full_set_pcm['+str(b)+']'} for b in (5,6,7)]
cases += [{'classname':'tests.test_natural_execution','name':'test_unqualified_score_and_outside_applicability_cannot_admit'},
          {'classname':'tests.test_natural_default_refusal','name':'test_genuine_default_refuses_without_optional_workers_or_master'}]
child=[LINUX+'/.venv/bin/python','-B','-m','pytest','-q','-vv','-c',HERE+'/pytest.ini','--rootdir='+HERE,
       HERE+'/tests/test_pulse_lattice.py',HERE+'/tests/test_natural_execution.py',HERE+'/tests/test_natural_default_refusal.py',
       '--import-mode=importlib','-p','no:cacheprovider','--basetemp='+HERE+'/pytest-temp','--junitxml='+HERE+'/tests.xml']
command=[LINUX+'/.venv/bin/python','-I','-B',LINUX+'/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--wait-headroom-seconds','0','--',*child]
plan={'schema':'pulse-natural-seventeen-command-v1','attempt':ATTEMPT,'candidate_root':HERE,
      'expected_count':17,'expected_cases':cases,'guard_argv':command,'child_argv':child,
      'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},
      'environment':{'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','PYTHONUTF8':'1',
           'PYTHONDONTWRITEBYTECODE':'1','PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1','PYTHONPATH':HERE+'/src','TMPDIR':HERE+'/temporary'},
      'maximum_final_renders':3,'maximum_create_mix_calls':4,'maximum_optional_model_calls':0,'duration_seconds':75,
      'sources_per_create_mix':3,'canonical_activation':False,'natural_calibration_or_acceptance':False,
      'source_scope':{'candidate_python':137,'canonical_source':116,'canonical_tests':126,'canonical_scripts':53,
                      'author_owned_rows':143,'author_external_rows':295,'author_archive_members':144},
      'source_freeze_reference':ref(FAMILY/'packet/SOURCE-FREEZE.json'),'author_archive_reference':ref(FAMILY/'SOURCE-PACKET.zip'),
      'source_peer_reference':ref(ROOT/'.runtime/natural-production-kernels-first-independent/SOURCE-REVIEW.json'),
      'boot_id_required':'8613840e-17e3-453e-bc87-31c051cc2165',
      'runtime_admission':'Fresh root116/126/53 bytes and original owners, selected interpreter/three system tools and installed metadata. No old TMP outputs required; no full third-party-code inventory claim.',
      'scope':'Three fake-software-calibration genuine create_mix/component/clock/render positives; genuine empty application catalogue refusal; twelve pure pulse-consistency controls. No learned producer, natural calibration, parent-positive or production acceptance.',
      'metadata_bounds':{'members':64,'leaf_bytes':4*1024**2,'total_bytes':32*1024**2,'media_or_models':False}}
manifest=OUT/'COMMAND-MANIFEST.json';save(manifest,enc(plan))
author=zipfile.ZipFile(FAMILY/'SOURCE-PACKET.zip');assert len(author.namelist())==144 and author.testzip() is None
freeze=json.loads(author.read('SOURCE-FREEZE.json'))
prefix=FAMILY.relative_to(ROOT).as_posix()+'/packet/'
rows={r['path'][len(prefix):]:r for r in freeze['owned_files']}
assert all(r['path'].startswith(prefix) for r in freeze['owned_files'])
for name,row in rows.items():
    body=author.read(name);assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
    assert body==(ROOT/row['path']).read_bytes()
for row in freeze['canonical_external_files']:
    body=(ROOT/row['path']).read_bytes();assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
archive=OUT/'SOURCE145.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
    for name in author.namelist():out.writestr(name,author.read(name))
    out.writestr('COMMAND-MANIFEST.json',manifest.read_bytes())
with zipfile.ZipFile(archive) as out:
    names=out.namelist();assert names==author.namelist()+['COMMAND-MANIFEST.json'] and out.testzip() is None
    assert all(out.read(name)==author.read(name) for name in author.namelist())
source=OLD.read_text(encoding='utf-8');start=source.index('def parents(');end=source.index('\ndef main():')
helpers=source[start:end]
fr=ref(FAMILY/'packet/SOURCE-FREEZE.json');mr=ref(manifest);ar=ref(archive)
header='"""One fresh union17 guard; root alone invokes; no natural calibration claim."""\nimport argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile\nfrom pathlib import Path, PurePosixPath\n'
constants={'ROOT':('Path',LINUX),'HERE':('Path',HERE),'SELF':('Path',SELF),'ARCHIVE':('Path',REMOTE),'ATTEMPT':ATTEMPT,
 'LOCAL_PACKET_PREFIX':prefix,'EXPECTED_BOOT':plan['boot_id_required'],'FREEZE_BYTES':fr['bytes'],'FREEZE_SHA':fr['sha256'],
 'MANIFEST_BYTES':mr['bytes'],'MANIFEST_SHA':mr['sha256'],'ARCHIVE_BYTES':ar['bytes'],'ARCHIVE_SHA':ar['sha256'],
 'GUARD_BYTES':5784,'GUARD_SHA':'3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd',
 'RUBBERBAND_SHA':'b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf',
 'ZIP_NAMES':names,'EXPECTED_CASES':cases}
for key,value in constants.items():
    header+=key+'='+('Path('+repr(value[1])+')' if isinstance(value,tuple) else repr(value))+'\n'
operator=OUT/'dispatch_once.py';save(operator,(header+'\n'+helpers+'\n'+(OUT/'main-source.txt').read_text(encoding='utf-8')).encode())
oldtree=ast.parse(OLD.read_bytes());newtree=ast.parse(operator.read_bytes());compile(newtree,str(operator),'exec')
functions=lambda tree:{n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
oh=functions(oldtree);nh=functions(newtree);keys=['parents','read','physical','fields','hold','capture','prove','publish','encode','members']
assert all(oh[k]==nh[k] for k in keys)
# Bind the exact already sealed case ASTs, without collecting/importing tests.
pulse=ast.parse((FAMILY/'packet/tests/test_pulse_lattice.py').read_bytes())
assert [n.name for n in pulse.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]==template['pulse']['case_names']
opref=ref(operator)
invocation=[LINUX+'/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',REMOTE,'--operator-bytes',str(opref['bytes']),'--operator-sha256',opref['sha256']]
wrapper='import os,runpy,sys;os.chdir('+repr(LINUX)+');sys.argv='+repr(invocation[3:])+';runpy.run_path(sys.argv[0],run_name="__main__")'
proposal={'schema':'pulse-natural-seventeen-root-operator-source-proposal-v1','status':'source_only_not_invoked',
 'operator_reference':opref,'manifest_reference':mr,'archive_reference':ar,'author_source_proposal_reference':ref(FAMILY/'SOURCE-PROPOSAL.json'),
 'source_peer_reference':plan['source_peer_reference'],'original_operator_reference':ref(OLD),
 'helper_ASTs_exact':keys,'author_144_payloads_byte_exact':True,'packet_145_names_order_CRC_body_checked':True,
 'source_ast_only':True,'target_imports_or_tests_or_cloud_actions':False,'attempt':ATTEMPT,
 'transport':{'operator_remote':SELF,'archive_remote':REMOTE,'candidate_root':HERE,'files':[opref,ar]},
 'root_invocation_from_ROOT':invocation,'root_invocation_cwd_independent':[LINUX+'/.venv/bin/python','-I','-B','-c',wrapper],
 'guard_source_prerequisite':{'path':LINUX+'/.runtime/run_guarded_check_tmp.py','bytes':5784,'sha256':constants['GUARD_SHA']},
 'frame':{'begin':'PULSE_NATURAL_SEVENTEEN_METADATA_BEGIN','end':'PULSE_NATURAL_SEVENTEEN_METADATA_END'},
 'source_scope':plan['source_scope'],'expected_cases':cases,'scope':plan['scope'],
 'runtime':'Fresh expected boot, original ROOT source and runtime metadata before candidate writes and again before child/final footer; missing prerequisites refuse. No old TMP original-owner restoration.',
 'collection':'Finite core4 result/request/maps/prepared natural-result or refusal; os.walk skips symlink dirs; original guard3/JUnit/operator metadata, maximum64/4MiB/32MiB; no audio/model body.',
 'finality':'Exclusive candidate/reservation and original10 helper publication semantics; terminal cleanup encloses collection/footer; original retained source/metadata reproof after stream before matching END.'}
save(OUT/'SOURCE-PROPOSAL.json',enc(proposal))
print(json.dumps({'operator':opref,'manifest':mr,'archive':ar,'proposal':ref(OUT/'SOURCE-PROPOSAL.json')},indent=2))
