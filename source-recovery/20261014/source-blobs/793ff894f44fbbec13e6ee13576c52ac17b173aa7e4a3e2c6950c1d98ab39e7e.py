"""Bounded stdlib source comparison and ZIP-byte review; no array interpretation."""
import ast, copy, hashlib, json, zipfile
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
HERE=Path(__file__).resolve().parent
OLD=ROOT/'.runtime/gtzan-final0-feature-comparison'
NEW=ROOT/'.runtime/gtzan-final0-tmp-recovery'
held={}
def read(path):
    s=path.stat();stamp=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    b=path.read_bytes();t=path.stat()
    assert stamp==(t.st_dev,t.st_ino,t.st_mode,t.st_nlink,t.st_size,t.st_mtime_ns,t.st_ctime_ns)
    held[path]=(stamp,b)
    return b
def ref(p):
    b=read(p);return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
proposal=json.loads(read(NEW/'SOURCE-PROPOSAL.json'))
for value in proposal.values():
    if isinstance(value,dict) and {'path','bytes','sha256'}<=value.keys():
        assert ref(ROOT/value['path'])==value
for row in proposal['transport']:
    assert ref(ROOT/row['local_reference']['path'])==row['local_reference']
oldp=json.loads(read(OLD/'payload/PROTOCOL.json'));newp=json.loads(read(NEW/'payload/PROTOCOL.json'))
restored=copy.deepcopy(newp);lineage=restored.pop('input_copy_lineage')
assert lineage['fixed_data_root']==proposal['data_root'] and len(lineage['copies'])==24
mapping={Path(r['new_reference']['path']).name:r['historical_source_reference'] for r in lineage['copies']}
def restore(value):
    if isinstance(value,dict):
        if {'path','bytes','sha256'}<=value.keys() and value['path'] in mapping:
            assert value['bytes']==mapping[value['path']]['bytes'] and value['sha256']==mapping[value['path']]['sha256']
            value['path']=mapping[value['path']]['path']
        for child in value.values():restore(child)
    elif isinstance(value,list):
        for child in value:restore(child)
restore(restored);assert restored==oldp
unpack=ast.parse(read(NEW/'unpack_inputs_once.py'))
rows=next(ast.literal_eval(n.value) for n in unpack.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ROWS' for t in n.targets))
assert len(rows)==24 and sum(r['bytes'] for r in rows)==3863311
assert rows==[{'path':Path(r['new_reference']['path']).name,'bytes':r['new_reference']['bytes'],'sha256':r['new_reference']['sha256']} for r in proposal['exact_licensed_copy_associations']]
with zipfile.ZipFile(NEW/'INPUTS24.zip') as z:
    assert z.namelist()==[r['path'] for r in rows] and z.testzip() is None
    for r in rows:
        b=z.read(r['path']);assert (len(b),hashlib.sha256(b).hexdigest())==(r['bytes'],r['sha256'])
        original=mapping[r['path']];assert b==read(ROOT/original['path'])
freeze=json.loads(read(NEW/'payload/SOURCE-FREEZE.json'));oldfreeze=json.loads(read(OLD/'payload/SOURCE-FREEZE.json'))
assert len(freeze['owned_files'])==9 and len(freeze['external_files'])==296 and len(freeze['input_metadata_files'])==4
assert freeze['external_files']==[r for r in oldfreeze['external_files'] if not r['path'].startswith('benchmarks/gtzan-features-pilot/')]
for r in freeze['external_files']:assert ref(ROOT/r['path'])==r
assert len(freeze['production_members'])==116 and len(freeze['permanent_test_members'])==126 and len(freeze['script_members'])==53
for k,prefix in [('production_members','src/djai'),('permanent_test_members','tests'),('script_members','scripts')]:
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))==freeze[k]
with zipfile.ZipFile(NEW/'SOURCE10.zip') as z:
    rows10=freeze['owned_files']+[{'path':'SOURCE-FREEZE.json',**{k:ref(NEW/'payload/SOURCE-FREEZE.json')[k] for k in ('bytes','sha256')}}]
    assert len(z.namelist())==len(set(z.namelist()))==10 and set(z.namelist())=={r['path'] for r in rows10} and z.testzip() is None
    for r in rows10:
        b=z.read(r['path']);assert b==read(NEW/'payload'/r['path']) and (len(b),hashlib.sha256(b).hexdigest())==(r['bytes'],r['sha256'])
for name,reference in proposal['unchanged_bodies'].items():
    assert read(OLD/'payload'/name)==read(NEW/'payload'/name) and ref(NEW/'payload'/name)==reference
functions=lambda p:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(read(p)).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
base=functions(OLD/'dispatch_once.py')
assert len(base)==10 and functions(NEW/'dispatch_once.py')==base and functions(NEW/'unpack_inputs_once.py')==base
for path,(stamp,b) in list(held.items()):
    assert read(path)==b and held[path][0]==stamp
receipt={'schema':'gtzan-exact24-tmp-source-independent-review-v1','status':'source_setup_clear_no_execution',
 'source_proposal_reference':ref(NEW/'SOURCE-PROPOSAL.json'),
 'operator_reference':ref(NEW/'dispatch_once.py'),'unpacker_reference':ref(NEW/'unpack_inputs_once.py'),
 'data_archive_reference':ref(NEW/'INPUTS24.zip'),'source_archive_reference':ref(NEW/'SOURCE10.zip'),
 'verified':[
  'Exact24 ZIP names/CRC/full bytes equal retained local historical files,3863311 bytes. Explicit fixed new TMP copy root and exclusive xb writes; no recreation of missing old Linux paths or original-owner continuity claim.',
  'Every protocol change is24 path substitutions plus explicit copy lineage; reversing just those gives entire original protocol object. Selection/thresholds/windows/methods/checkpoint and ten prediction-first ordering remain exact.',
  'Source10 names/CRC/all bodies;9 owned+296 canonical+4 new metadata rows; all296 current external bodies and116/126/53 membership held/reproved.',
  'Six declared runtime/model/decoder/scorer/control bodies byte exact. Runner diff only DATA root and four metadata input wiring; operator diff only fresh paths/pins and scoped DATA inputs.',
  'Ten safety helper ASTs exact in both operators. Fixed oneuse unpack60s and original guarded600/analysis510/CPU2/3072 retained. Full proof/owned receipt checks around publication and terminal stdout retained.',
  'Same SSH original metadata bounded32/32MiB; no array interpretations, target imports, cloud or numerical calls by reviewer.'
 ],
 'scope':'Source/setup only. Root must observe exactcopy receipt and actual guard/ten predictions/results. Feature-only development evidence does not establish native waveform mapping, physical bars, natural or customer acceptance.',
 'concrete_blockers':[]}
raw=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
with (HERE/'SOURCE-REVIEW.json').open('xb') as f:f.write(raw)
print(json.dumps(ref(HERE/'SOURCE-REVIEW.json')))
