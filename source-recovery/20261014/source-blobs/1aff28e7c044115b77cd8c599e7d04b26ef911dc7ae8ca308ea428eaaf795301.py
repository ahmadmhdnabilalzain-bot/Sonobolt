"""Author finite inactive116/126 CI proposal metadata; never install or import targets.

The root-supplied input receipt must pin final projected296 rows and three strict28
setup buffers. Output is one fresh owned proposal directory. Historical fields
are copied literally; only explicitly active row collections are refreshed.
"""
import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / 'development/ci-current116126-association-candidate'
CI = 'development/pyin-production-ci-candidate/'
PRIVATE = 'development/pyin-production-integration-candidate/'
LIB = 'development/adjacent-tempo-set-performance-candidate/'
BRIDGE = 'development/adjacent-tempo-set-performance-subprocess-candidate/'
TWENTY = 'development/adjacent-tempo-set-twenty-subprocess-candidate/'
ARABIC = 'development/ci-arabic-stems25-current-candidate/'
CONNECTED = 'development/ci-connected-stems25-current-candidate/'
SELECTOR = 'development/ci-selector-stems25-current-candidate/'
PARENT = 'development/technique-integration-candidate/test_parent_publication.py'
held = {}
produced = {}
original_refs = {}


def require(value, message):
    if not value:
        raise ValueError(message)


def physical(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def parents(path):
    values=[]
    for p in path.parents:
        s=p.lstat()
        require(stat.S_ISDIR(s.st_mode) and not p.is_symlink(), 'Indirect input ancestor')
        values.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return tuple(values)


def identity(path,raw):
    return {'path':path,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def read(path, expected=None):
    p=ROOT/path
    require(not Path(path).is_absolute() and '..' not in Path(path).parts, 'Unsafe source spelling')
    before=physical(p.lstat()); ancestor=parents(p)
    require(stat.S_ISREG(before[2]) and before[3]==1 and before[4]<=8*1024**2, 'Unbounded input')
    with p.open('rb') as f:
        require(physical(os.fstat(f.fileno()))[:6]==before[:6], 'Original descriptor differs')
        raw=f.read(8*1024**2+1)
        require(physical(os.fstat(f.fileno()))[:6]==before[:6], 'Input descriptor changed')
    require(len(raw)==before[4] and physical(p.lstat())==before and parents(p)==ancestor, 'Input replaced during read')
    record=identity(path,raw)
    if expected is not None:
        require(record==expected, 'Pinned source differs: '+path)
    old=held.get(path)
    require(old is None or old==(before,ancestor,raw), 'Original input changed')
    held[path]=(before,ancestor,raw)
    return raw


def prove():
    for path,(before,ancestor,raw) in held.items():
        p=ROOT/path
        require(physical(p.lstat())==before and parents(p)==ancestor, 'Original input replaced')
        require(p.read_bytes()==raw and physical(p.lstat())==before and parents(p)==ancestor, 'Original bytes changed')


def encode(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def original(path):
    archive=(CANDIDATE/'originals'/Path(path+'.txt')).relative_to(ROOT).as_posix()
    expected=original_refs[path]
    return json.loads(read(archive,dict(expected,path=archive)))


def ref(path):
    if path in produced:
        return identity(path,produced[path])
    return identity(path,read(path))


def add(path,raw):
    require(path not in produced,'Duplicate proposed target')
    produced[path]=raw
    return identity(path,raw)


def put(path,value):
    return add(path,encode(value))


def active_row(row, replacements):
    path=row['path']
    return dict(replacements.get(path,row))


def refresh_files(value,replacements,extra=()):
    result=copy.deepcopy(value)
    old=result['files']
    if isinstance(old,list):
        require(len({r['path'] for r in old})==len(old),'Duplicate origin row')
        rows={r['path']:active_row(r,replacements) for r in old}
        for r in extra:rows[r['path']]=r
        result['files']=[rows[p] for p in sorted(rows)]
    else:
        require(isinstance(old,dict),'Unknown source mapping')
        rows={p:{k:v for k,v in replacements.get(p,dict(row,path=p)).items() if k!='path'} for p,row in old.items()}
        for r in extra:rows[r['path']]={k:v for k,v in r.items() if k!='path'}
        result['files']={p:rows[p] for p in sorted(rows)}
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--inputs',required=True)
    parser.add_argument('--inputs-bytes',required=True,type=int)
    parser.add_argument('--inputs-sha256',required=True)
    parser.add_argument('--output-name',required=True)
    args=parser.parse_args()
    require(args.output_name.startswith('populated-') and len(args.output_name)<80
            and all(c.isalnum() or c=='-' for c in args.output_name),'Fixed fresh output name required')
    inputs=json.loads(read(args.inputs,{'path':args.inputs,'bytes':args.inputs_bytes,'sha256':args.inputs_sha256}))
    require(inputs['schema']=='ci-current126-final-projected-inputs-v1','Wrong final input schema')
    template_path='development/ci-current116126-association-candidate/ORIGINAL-METADATA-TEMPLATES.json'
    template_manifest=json.loads(read(template_path,{'path':template_path,'bytes':6461,'sha256':'f10954d5ca596412c7b79a1871b8ab091c3285c8245dfe50c5e4afb469cd0df6'}))
    original_refs.update({row['path']:{k:row[k] for k in ['path','bytes','sha256']} for row in template_manifest['files']})
    epoch=json.loads(read(inputs['epoch_reference']['path'],inputs['epoch_reference']))
    require(epoch['row_count']==296 and epoch['counts']=={'source':116,'permanent_tests':126,'scripts':53,'pyproject':1},'Final296 epoch differs')
    current={r['path']:r for r in epoch['rows']}
    require(len(current)==296,'Duplicate canonical rows')
    sources=epoch['production_members'];tests=epoch['permanent_test_members']
    require(len(sources)==len(set(sources))==116 and len(tests)==len(set(tests))==126,'Membership differs')
    require(set(sources+tests+epoch['script_members']+['pyproject.toml'])==set(current),'Canonical closure omitted')
    # Final installed canonical epoch must be exact before any proposal population.
    for row in current.values():read(row['path'],row)
    setup_paths={PRIVATE+'tests/conftest.py',PRIVATE+'tests/test_pyin_implementation_closure.py',PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json'}
    require(set(inputs['setup_sources'])==setup_paths,'Exact three setup buffers required')
    for path,row in inputs['setup_sources'].items():
        add(path,read(row['path'],row))
        current[path]=ref(path)
    setup=json.loads(produced[PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json'])
    require(setup['production_epochs']['integrated']['members']==sources
            and setup['permanent_test_epochs']['integrated']['members']==tests,'Strict28 membership differs')
    require(setup['production_epochs']['integrated']['files']=={p:current[p] for p in sources}
            and setup['permanent_test_epochs']['integrated']['files']=={p:current[p] for p in tests},'Strict28 projected bytes differ')
    # All reviewed source slices are literal inputs, except two final count constants.
    slice_paths=[p.relative_to(CANDIDATE/'proposed').as_posix() for p in (CANDIDATE/'proposed').rglob('*') if p.is_file()]
    require(len(slice_paths)==11 and set(inputs['slice_sources'])==set(slice_paths),'Reviewed eleven source slices required')
    for path in sorted(slice_paths):
        raw=read((CANDIDATE/'proposed'/path).relative_to(ROOT).as_posix(),inputs['slice_sources'][path])
        if path!=CI+'prepare_current_ci.py':
            add(path,raw);current[path]=ref(path)
    templates=original(CI+'PUBLICATION-MANIFEST.json')
    # Unique path membership is decided before the helper contributes its hash.
    code_paths=[r['path'] for r in templates['code_files']]+[PARENT]
    packet_paths=[r['path'] for r in templates['packet_files']]+[PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json']
    closure_paths=set(code_paths+tests+[r['path'] for r in templates['published_metadata']]+packet_paths
                      +[r['path'] for r in templates['literal_metadata']])
    require(len(code_paths)==len(set(code_paths))==326,'Exact code326 closure differs')
    require(len(closure_paths)==523,'Exact current523 closure differs')
    helper_path=CI+'prepare_current_ci.py'
    raw=read((CANDIDATE/'proposed'/helper_path).relative_to(ROOT).as_posix(),inputs['slice_sources'][helper_path])
    require(raw.count(b'CURRENT_CLOSURE_COUNT = None')==raw.count(b'CURRENT_CODE_FILES_COUNT = None')==1,'Inactive helper constants missing')
    raw=raw.replace(b'CURRENT_CLOSURE_COUNT = None',b'CURRENT_CLOSURE_COUNT = 523').replace(b'CURRENT_CODE_FILES_COUNT = None',b'CURRENT_CODE_FILES_COUNT = 326')
    add(helper_path,raw);current[helper_path]=ref(helper_path)
    new_test=current['tests/test_analysis_obligation_queue.py']
    # Metadata DAG: only files/current-member fields are transformed. Other
    # historical qualifications/freezes retain their original dictionaries.
    def current_origin(path,extra=()):
        value=refresh_files(original(path),current,(new_test,*extra))
        for key in ['production_source_members','production_members']:
            if key in value:value[key]=sources
        value['permanent_test_members']=tests
        if 'scope' in value:value['scope']=value['scope'].replace('116/125','116/126').replace('permanent125','permanent126')
        put(path,value);current[path]=ref(path)
    current_origin(LIB+'CURRENT-SOURCE-ORIGIN.json')
    pinpath=BRIDGE+'CURRENT-LIBRARY-PINS.json'
    put(pinpath,refresh_files(original(pinpath),current));current[pinpath]=ref(pinpath)
    current_origin(BRIDGE+'CURRENT-SOURCE-ORIGIN.json')
    prepath=TWENTY+'CURRENT-PREREQUISITE.json';value=original(prepath)
    value['helper_sources']={k:active_row(row,current) for k,row in value['helper_sources'].items()}
    value['controller_source']=active_row(value['controller_source'],current)
    put(prepath,value);current[prepath]=ref(prepath)
    current_origin(TWENTY+'CURRENT-SOURCE-ORIGIN.json')
    current_origin(ARABIC+'CURRENT-SOURCE-ORIGIN.json')
    for path in [CONNECTED+'publisher-reference-CURRENT-SOURCE-PINS.json',CONNECTED+'transition-diagnostic-CURRENT-SOURCE-PINS.json']:
        put(path,refresh_files(original(path),current));current[path]=ref(path)
    current_origin(CONNECTED+'CURRENT-SOURCE-ORIGIN.json')
    path=SELECTOR+'CURRENT-SOURCE-ORIGIN.json';value=refresh_files(original(path),current,(new_test,current[PARENT]))
    value['production_members']=sources;value['permanent_test_members']=tests
    value['required_fixture_leaves'].insert(1,PARENT)
    value['scope']=value['scope'].replace('permanent125','permanent126')
    require(len(value['files'])==247,'Selector247 membership differs')
    put(path,value);current[path]=ref(path)
    origin_path=CI+'CONTROL-SOURCE-ORIGIN.json';value=original(origin_path)
    value['production_source_members']=sources;value['permanent_test_members']=tests
    controlpaths=sorted(sources+tests+[CI+'qualify.py',helper_path,CI+'test_current_gate_controls.py',PARENT])
    require(len(controlpaths)==len(set(controlpaths))==246,'Control246 membership differs')
    value['files']=[current[p] for p in controlpaths]
    put(origin_path,value);current[origin_path]=ref(origin_path)
    path=CI+'CURRENT-SOURCE-ASSOCIATION.json';value=original(path)
    value['production_files']=[current[p] for p in sources];value['permanent_test_files']=[current[p] for p in tests]
    value['pyin_control_files']=[active_row(r,current) for r in value['pyin_control_files']]
    value['setup_current_source_association_reference']=current[PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json']
    put(path,value);current[path]=ref(path)
    manifest=copy.deepcopy(templates)
    for section in ['code_files','packet_files','published_metadata']:
        manifest[section]=[active_row(r,current) for r in manifest[section]]
    manifest['code_files'].append(current[PARENT]);manifest['code_files'].sort(key=lambda r:r['path'])
    manifest['packet_files'].append(current[PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json']);manifest['packet_files'].sort(key=lambda r:r['path'])
    manifest['production_members']=sources;manifest['permanent_test_members']=tests
    manifest['test_files']=[current[p] for p in tests]
    rows={}
    for section in ['code_files','test_files','published_metadata','packet_files']:
        for row in manifest[section]:
            require(row['path'] not in rows or rows[row['path']]==row,'Conflicting active section identities')
            rows[row['path']]=row
    for row in manifest['literal_metadata']:
        r={'path':row['path'],'bytes':row['bytes'],'sha256':row['sha256']}
        require(r['path'] not in rows or rows[r['path']]==r,'Replay conflicting active identity')
        rows[r['path']]=r
    require(set(rows)==closure_paths and len(rows)==523,'Member-derived523 closure differs')
    for row in rows.values():
        if row['path'] not in produced:read(row['path'],row)
    manifest['current_closure']=[rows[p] for p in sorted(rows)];manifest['current_closure_count']=523
    for k in ['historical_original_closure','historical_manifest_reference','historical_original_closure_count','literal_metadata','replay_targets','native_backend','scopes','actual_twenty_extension']:
        require(manifest[k]==templates[k],'Historical or scope field changed: '+k)
    put(CI+'PUBLICATION-MANIFEST.json',manifest)
    policy=original(CI+'POLICY.json')
    policy['permanent_test_count']=126
    policy['adjacent_current_shape'].update(permanent_test_count=126,current_closure_count=523,code_files_count=326)
    policy['adjacent_scope_semantics']=policy['adjacent_scope_semantics'].replace('116/125','116/126')
    policy['adjacent_publication_manifest']=ref(CI+'PUBLICATION-MANIFEST.json')
    pyin=policy['pyin_production']
    pyin['test_files']=[active_row(row,current) for row in pyin['test_files']]
    pyin['current_source_association_reference']=current[CI+'CURRENT-SOURCE-ASSOCIATION.json']
    pyin['setup_current_source_association_reference']=current[PRIVATE+'CURRENT-SOURCE-ASSOCIATION.json']
    software=policy['current_ci_software_controls'];software['test_files']=[current[CI+'test_current_gate_controls.py']]
    software['source_origin_reference']=current[origin_path]
    policy['current_fixture_source_admissions']['references']=[active_row(r,current) for r in policy['current_fixture_source_admissions']['references']]
    # Exact prospective selected count supplied only after root-source count audit.
    count=inputs['base_case_count'];require(type(count)is int and count>0,'Explicit prospective Base count required')
    policy['case_counts']['base']=count;policy['count_provenance']=inputs['count_provenance']
    put(CI+'POLICY.json',policy)
    path=CI+'discover_and_qualify.py';archive=(CANDIDATE/'originals'/Path(path+'.txt')).relative_to(ROOT).as_posix();raw=read(archive,dict(original_refs[path],path=archive))
    oldpolicy=original(CI+'POLICY.json');oldqual_path=(CANDIDATE/'originals'/Path(CI+'qualify.py.txt')).relative_to(ROOT).as_posix()
    oldqual=read(oldqual_path,{'path':oldqual_path,'bytes':55787,'sha256':'d61afaceed89779bebe78434fe4031c16ca20e11a590406086abceb3aa8b8dbd'})
    for before,after in [(hashlib.sha256(oldqual).hexdigest(),current[CI+'qualify.py']['sha256']),(original_refs[CI+'POLICY.json']['sha256'],ref(CI+'POLICY.json')['sha256'])]:
        require(raw.count(before.encode())==1,'Bootstrap exact original pin missing');raw=raw.replace(before.encode(),after.encode(),1)
    add(path,raw)
    path='.github/workflows/verify.yml';archive=(CANDIDATE/'originals'/Path(path+'.txt')).relative_to(ROOT).as_posix();raw=read(archive,dict(original_refs[path],path=archive))
    old=original_refs[CI+'PUBLICATION-MANIFEST.json']['sha256'];require(raw.count(old.encode())==1,'Workflow original manifest pin missing')
    add(path,raw.replace(old.encode(),ref(CI+'PUBLICATION-MANIFEST.json')['sha256'].encode(),1))
    for path,raw in produced.items():
        if path.endswith('.py'):compile(ast.parse(raw),path,'exec')
    prove()
    output=CANDIDATE/args.output_name;output.mkdir(exist_ok=False)
    for path,raw in produced.items():
        p=output/path;p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(raw)
        require(p.read_bytes()==raw,'Own proposal readback differs')
    prove()
    receipt={'schema':'ci-current116126-populated-source-proposal-v1','status':'inactive_reviewable_not_installed_not_executed','inputs':identity(args.inputs,held[args.inputs][2]),'counts':{'production':116,'permanent_tests':126,'code_files':326,'current_closure':523,'control_origin':246,'selected_base_prospective':count},'targets':[{'target':p,'source':identity((output/p).relative_to(ROOT).as_posix(),raw),'before':identity(p,read(p)) if (ROOT/p).exists() else None} for p,raw in sorted(produced.items())],'original_input_references':[identity(p,v[2]) for p,v in sorted(held.items())],'original_physical_inputs':[{'path':p,'physical':v[0],'parents':v[1]} for p,v in sorted(held.items())],'history':'Old341/22replay/native/scopes/old125/private original epochs and actual failed outcomes remain literal. New126 admission is source-only; no old result inheritance.','claims':{'installed':False,'tests_executed':False,'CI_success':False,'clock_activation':False,'merge_clearance':False}}
    prove();p=output/'SOURCE-PROPOSAL.json'
    with p.open('xb') as f:f.write(encode(receipt))
    prove()
    print(json.dumps({'proposal':identity(p.relative_to(ROOT).as_posix(),p.read_bytes()),'targets':len(produced),'counts':receipt['counts']},sort_keys=True))

if __name__=='__main__':
    main()
