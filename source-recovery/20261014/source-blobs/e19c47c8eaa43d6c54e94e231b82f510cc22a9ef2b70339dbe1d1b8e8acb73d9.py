"""Reuse original stream helpers and the existing finite anchor JSON/text intake."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[2]
OWN=Path(__file__).resolve().parent
BASE=ROOT/'.runtime/prepared-whole-bar-range-preparation/dispatch_green_once.py'
raw=BASE.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(21651,'df3ccd02b07ad433036dec77bcebd471a1fe89a117f5e69c83d1197487ee042f')
s=raw.decode();plan=json.loads((OWN/'packet/CONTROL-MANIFEST.json').read_bytes())
def ref(path):
    b=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def replace(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
s=s.replace('Root-only private whole-bar5/6/7 GREEN controls','Root-only original variable-clock single waveform case')
s=s.replace('djai-prepared-whole-bars-green-3c2b63ca58b24482a6c8a3e5074c964a',
    'djai-natural-variable-clock-ae7af5d98c9445db8d6c319c34e721fb')
s=s.replace('dispatch_prepared_whole_bars_green_once_3c2b63ca58b24482a6c8a3e5074c964a',
    'dispatch_natural_variable_clock_once_ae7af5d98c9445db8d6c319c34e721fb')
s=s.replace('prepared-whole-bars-green-source-3c2b63ca58b24482a6c8a3e5074c964a',
    'natural-variable-clock-source-ae7af5d98c9445db8d6c319c34e721fb')
s=s.replace('prepared-whole-bars-green-','natural-variable-clock-')
s=s.replace('PREPARED_WHOLE_BARS_GREEN_METADATA','NATURAL_VARIABLE_CLOCK_METADATA')
s=s.replace('COMMAND-MANIFEST.json','CONTROL-MANIFEST.json')
for prefix,path,old_size,old_sha in (
    ('FREEZE',OWN/'packet/SOURCE-FREEZE.json',103592,'0c357e7eab69a587ba8f3bc901d3cb8217f84aac66ca172cc5fa1422abf60aec'),
    ('MANIFEST',OWN/'packet/CONTROL-MANIFEST.json',3491,'f94f01476344503f572d737b6cb4b3350b9088bf8b371e9a7c44156ba92d67e0'),
    ('ARCHIVE',OWN/'SOURCE25.zip',200051,'92ca5f814bb2e0caad19fbfd0a970b23c868d24789d849154f1c7489917a41f5')):
    r=ref(path);replace(prefix+'_BYTES='+str(old_size),prefix+'_BYTES='+str(r['bytes']));replace(old_sha,r['sha256'])
replace("freeze['schema']=='prepared-whole-bar-range-green-source-freeze-v1'","freeze['schema']=='current-variable-clock-private-source-freeze-v1'")
replace("freeze['row_count']==357 and len(freeze['owned_files'])==43 and len(freeze['external_files'])==314",
    "freeze['row_count']==474 and len(freeze['owned_files'])==24 and len(freeze['external_files'])==450")
replace("        assert len(freeze['prospective_production_members'])==128\n",'')
replace("len(rows)==44 and len({row['path'] for row in rows})==44","len(rows)==25 and len({row['path'] for row in rows})==25")
with zipfile.ZipFile(OWN/'SOURCE25.zip') as z:names=z.namelist()
lines=s.splitlines(keepends=True)
idx=[i for i,line in enumerate(lines) if line.startswith('        expected_zip_names=')];assert len(idx)==1
lines[idx[0]]='        expected_zip_names='+repr(names)+'\n';s=''.join(lines)
replace('len(expected_zip_names)==44','len(expected_zip_names)==25');replace('len(z.infolist())==44','len(z.infolist())==25')
replace("plan['schema']=='prepared-whole-bar-range-green-command-v1' and plan['expected_count']==3",
    "plan['schema']=='current-variable-clock-original-case-command-v1' and plan['expected_case_count']==1")
replace("plan['canonical_activation'] is False and plan['natural_or_product_acceptance'] is False",
    "plan['activation'] is False and plan['merge_clearance'] is False")
start=s.index("    assert plan['maximum_create_mix_calls']");end=s.index("    for row in freeze['external_files']:",start)
s=s[:start]+"    assert plan['expected_failures']==[]\n    assert plan['expected_cases']=="+repr(plan['expected_cases'])+'\n'+s[end:]
replace("        assert members(ROOT,'scripts')==freeze['script_members'] and len(freeze['script_members'])==53\n",'')
replace("command=plan['guard_argv']","command=plan['command']");replace("child=plan['child_argv']","child=plan['child_command']")
start=s.index("    assert child[4:]==");end=s.index('    for arg in child:',start)
s=s[:start]+'    assert child=='+repr(plan['child_command'])+'\n'+s[end:]
assert s.count("'rows':357")==2;s=s.replace("'rows':357","'rows':474")
assert s.count(",'script_members':53")==2;s=s.replace(",'script_members':53",",'exact_guard_script_references':2")
replace('assert name not in metadata and len(metadata)<32','assert name not in metadata and len(metadata)<512')
replace('\n        proof=capture(path,4*1024**2)','\n        proof=capture(path,16*1024**2)')
start=s.index('    # Only the declared reached bass observation files')
end=s.index("    collection={'schema':",start)
block="""    # Reuse the earlier anchor-public collector's exact bounded case scope:
    # original JSON/text leaves only, <=500 leaves, <=16MiB each, no media/model.
    case_paths=sorted(path for path in basetemp.rglob('*')
        if path.is_file() and path.suffix in ('.json','.txt')) if os.path.lexists(basetemp) else []
    assert len(case_paths)<=500
    for path in case_paths:
        assert path.is_relative_to(basetemp)
        retain_metadata(path,'case/'+path.relative_to(basetemp).as_posix())
    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):
        retain_metadata(runroot/leaf,'operator/'+leaf)
"""
s=s[:start]+block+s[end:]
replace('assert sum(map(len,metadata.values()))<=16*1024**2','assert sum(map(len,metadata.values()))<=32*1024**2')
replace('packed=buffer.getvalue();assert len(packed)<=16*1024**2','packed=buffer.getvalue();assert len(packed)<=32*1024**2')
new=s.encode();ast.parse(new)
func=lambda b:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
a,b=func(raw),func(new);helpers=sorted(k for k in a if k!='main')
assert len(helpers)==10 and all(a[k]==b[k] for k in helpers)
out=OWN/'dispatch_once.py'
with out.open('xb') as f:f.write(new)
operator=ref(out)
proposal={'schema':'current-variable-clock-stream-operator-proposal-v1','status':'source_only_inactive_peer_required',
    'operator_reference':operator,'original_stream_operator_reference':ref(BASE),
    'original_case_collector_reference':ref(ROOT/'.runtime/collect_anchor_public_metadata.py'),
    'source_packet_reference':ref(OWN/'SOURCE25.zip'),'source_freeze_reference':ref(OWN/'packet/SOURCE-FREEZE.json'),
    'command_manifest_reference':ref(OWN/'packet/CONTROL-MANIFEST.json'),
    'root_command':['/workspaces/djai-engine/.venv/bin/python','-B',
        '/tmp/dispatch_natural_variable_clock_once_ae7af5d98c9445db8d6c319c34e721fb.py','--no-jobs-asserted',
        '--archive','/tmp/natural-variable-clock-source-ae7af5d98c9445db8d6c319c34e721fb.zip',
        '--operator-bytes',str(operator['bytes']),'--operator-sha256',operator['sha256']],
    'cwd':'/workspaces/djai-engine','unchanged_original_helper_ASTs':helpers,'original_limits':plan['limits'],
    'CPU_threads':2,'source_rows':474,'source_packet_members':25,'current_source_members':116,'current_permanent_tests':126,
    'script_authority_scope':'Both original guard script and unchangedTMP guard pinned; this derivative does not assert all53 script bodies.',
    'expected_cases':plan['expected_cases'],'maximum_final30_second_renders':1,
    'metadata_caps':{'total_leaves':512,'case_json_text_leaves':500,'leaf_bytes':16777216,'total_bytes':33554432},
    'collection_scope':'Existing finite original anchor-public JSON/text500/16MiB/32MiB domain; same-connectionguard/JUnit/operator metadata adds at most9 leaves within512. No general graph or media/model body collection.',
    'stream_markers':['NATURAL_VARIABLE_CLOCK_METADATA_BEGIN','NATURAL_VARIABLE_CLOCK_METADATA_END'],
    'root_preflight':'Before the sole numerical invocation, root verifies exact existing native descriptor executable/runtime14, original2uploads and original qualification endpoints exist with their held hashes. Payload admission remains unchanged and independently rechecks them.',
    'counts_not_inferred':True,'qualification_claimed':False,'invoked':False,'canonical_activation':False,'natural_acceptance':False}
p=OWN/'OPERATOR-PROPOSAL.json'
with p.open('xb') as f:f.write((json.dumps(proposal,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({'operator':operator,'proposal':ref(p)},indent=2))
