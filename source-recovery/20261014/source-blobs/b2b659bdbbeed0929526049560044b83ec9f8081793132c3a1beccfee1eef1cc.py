"""Derive a bounded three-case RED stream operator; stdlib source preparation."""
import ast
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OWN=Path(__file__).resolve().parent
BASE=ROOT/'.runtime/prepared-entry-public-seven-controls-stream-successor/dispatch_once.py'
raw=BASE.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(18506,'9392d54fbd90d1297a0642e22f043db2e2a4b80cdd4be24281a74eef8fcc64d4')
s=raw.decode();plan=json.loads((OWN/'packet/COMMAND-MANIFEST.json').read_bytes())
def ref(path):
    b=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def replace(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)

replace('Root-only private prepared-entry7 controls','Root-only private whole-bar5/6/7 RED controls')
s=s.replace('djai-prepared-public-route-4f264bf91436416c9da4afed088eee0b','djai-prepared-whole-bars-red-ef792f027e1b4d49aa0b3ce572f9a685')
s=s.replace('dispatch_prepared_public7_stream_once_4f264bf91436416c9da4afed088eee0b','dispatch_prepared_whole_bars_red_once_ef792f027e1b4d49aa0b3ce572f9a685')
s=s.replace('prepared-public7-','prepared-whole-bars-red-').replace('PREPARED_PUBLIC7_METADATA','PREPARED_WHOLE_BARS_RED_METADATA')
for prefix,path,old_size,old_hash in (
    ('FREEZE',OWN/'packet/SOURCE-FREEZE.json',104190,'38012486ac6eb8efbffc52ed2eeb334424691acd3d9958e7cd6025c597205419'),
    ('MANIFEST',OWN/'packet/COMMAND-MANIFEST.json',3713,'e25e49116f0e30878cdab13e8bf3982bd55e9989255326c1ea7b3f3d844a3317'),
    ('ARCHIVE',OWN/'SOURCE44.zip',198067,'80ed233e3cc17febd411fde09053ca38a7c2916b53b1f3042ae8bc5fbb9d17b3')):
    r=ref(path);replace(prefix+'_BYTES='+str(old_size),prefix+'_BYTES='+str(r['bytes']));replace(old_hash,r['sha256'])
replace("assert args.archive.is_absolute() and args.archive.parent==Path('/tmp')",
    "assert args.archive==Path('/tmp/prepared-whole-bars-red-source-ef792f027e1b4d49aa0b3ce572f9a685.zip')")
replace("freeze['schema']=='prepared-public-source-freeze-package-successor-v2'","freeze['schema']=='prepared-whole-bar-range-red-source-freeze-v1'")
replace("freeze['row_count']==356 and len(freeze['owned_files'])==42","freeze['row_count']==357 and len(freeze['owned_files'])==43")
replace("assert len(rows)==43 and len({row['path'] for row in rows})==43",
    "rows.sort(key=lambda row:row['path'])\n        assert len(rows)==44 and len({row['path'] for row in rows})==44")
replace("len(z.infolist())==43","len(z.infolist())==44")
replace("plan['schema']=='prepared-public-seven-controls-command-v2' and plan['expected_count']==7",
    "plan['schema']=='prepared-whole-bar-range-red-command-v1' and plan['expected_count']==3")
replace("plan['positive_renders']==2","plan['positive_renders']==0 and plan['maximum_potential_renders']==3")
first=s.index('    names=[');last=s.index("    for row in freeze['external_files']:",first)
s=s[:first]+"    assert plan['expected_cases']=="+repr(plan['expected_cases'])+"\n    assert plan['expected_red']=="+repr(plan['expected_red'])+"\n"+s[last:]
replace("str(HERE/'tests/test_prepared_public_route.py')","str(HERE/'tests/test_whole_bar_range.py')")
replace("'--basetemp=/tmp/djai-guarded-temp/prepared-public-'","'--basetemp=/tmp/djai-guarded-temp/whole-bars-'")
replace("'--junitxml=/tmp/djai-guarded-temp/prepared-public-'","'--junitxml=/tmp/djai-guarded-temp/whole-bars-'")
assert s.count("'rows':356")==2;s=s.replace("'rows':356","'rows':357")
replace('assert len(bass)<=8','assert len(bass)<=6')
marker="    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):\n        retain_metadata(runroot/leaf,'operator/'+leaf)"
replacement="""    # Only three original per-case refusal envelopes and reached finite PCM
    # observations. No media, model body or general dependency graph is read.
    observed=sorted(basetemp.rglob('WHOLE-BAR-OBSERVED.json')) if os.path.lexists(basetemp) else []
    assert len(observed)<=3
    observed_bars=set()
    for i,path in enumerate(observed):
        assert path.is_relative_to(basetemp)
        name='observations/whole-bar-observed-'+str(i)+'.json'
        retain_metadata(path,name)
        value=json.loads(metadata[name]);bars=value['mix_bars']
        assert type(bars) is int and bars in (5,6,7) and bars not in observed_bars
        observed_bars.add(bars)
        actual=value['result'];folder=Path(actual['output_directory'])
        assert folder.is_absolute() and folder.is_relative_to(basetemp)
        for leaf in ('result.json','request.json'):
            original=folder/leaf
            if os.path.lexists(original):retain_metadata(original,'case-'+str(bars)+'/'+leaf)
            else:omissions.append({'path':str(original),'reason':'original_case_did_not_publish_leaf'})
    reached=sorted(basetemp.rglob('WHOLE-BAR-PCM-CHECKS.json')) if os.path.lexists(basetemp) else []
    assert len(reached)<=3
    for i,path in enumerate(reached):
        assert path.is_relative_to(basetemp)
        retain_metadata(path,'observations/whole-bar-pcm-checks-'+str(i)+'.json')
    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):
        retain_metadata(runroot/leaf,'operator/'+leaf)"""
replace(marker,replacement)
new=s.encode();ast.parse(new)
funcs=lambda b:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
a=funcs(raw);b=funcs(new);helpers=sorted(k for k in a if k!='main')
assert len(helpers)==10 and all(a[k]==b[k] for k in helpers)
out=OWN/'dispatch_red_once.py'
with out.open('xb') as f:f.write(new)
operator=ref(out)
proposal={'schema':'prepared-whole-bars-red-stream-operator-proposal-v1','status':'source_only_inactive_peer_required',
    'operator_reference':operator,'original_operator_reference':ref(BASE),
    'source_packet_reference':ref(OWN/'SOURCE44.zip'),'source_freeze_reference':ref(OWN/'packet/SOURCE-FREEZE.json'),
    'command_manifest_reference':ref(OWN/'packet/COMMAND-MANIFEST.json'),
    'root_command':['/workspaces/djai-engine/.venv/bin/python','-B',
        '/tmp/dispatch_prepared_whole_bars_red_once_ef792f027e1b4d49aa0b3ce572f9a685.py','--no-jobs-asserted',
        '--archive','/tmp/prepared-whole-bars-red-source-ef792f027e1b4d49aa0b3ce572f9a685.zip',
        '--operator-bytes',str(operator['bytes']),'--operator-sha256',operator['sha256']],
    'cwd':'/workspaces/djai-engine','unchanged_original_helper_ASTs':helpers,'original_limits':plan['limits'],
    'CPU_threads':2,'source_rows':357,'source_packet_members':44,'expected_cases':plan['expected_cases'],
    'expected_red':plan['expected_red'],'maximum_create_mix_calls':3,'expected_final_mix_renders':0,
    'metadata_caps':{'leaves':32,'leaf_bytes':4194304,'total_bytes':16777216,'bass_records':6,
        'case_refusal_envelopes':3,'case_results':3,'case_requests':3,'reached_pcm_checks':3},
    'stream_markers':['PREPARED_WHOLE_BARS_RED_METADATA_BEGIN','PREPARED_WHOLE_BARS_RED_METADATA_END'],
    'scope':'Collect original failed guard and case metadata literally; source postflight is attributed to this operator, not a failed-guard success promise.',
    'counts_not_inferred':True,'qualification_claimed':False,'invoked':False,
    'canonical_activation':False,'natural_acceptance':False,'implementation_fix_prepared':False}
p=OWN/'OPERATOR-PROPOSAL.json'
with p.open('xb') as f:f.write((json.dumps(proposal,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({'operator':operator,'proposal':ref(p)},indent=2))
