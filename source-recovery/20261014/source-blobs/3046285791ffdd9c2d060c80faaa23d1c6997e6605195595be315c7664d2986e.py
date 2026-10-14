"""Read-only source/JSON/ZIP audit; never imports or executes the subjects."""
import ast
import hashlib
import io
import json
from pathlib import Path
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PREP = ROOT/'.runtime/guitarset-eight-bar-development-preparation/executable-preparation'
OUT = Path(__file__).parent/'SOURCE-REVIEW.json'
held = {}

def stamp(path):
    s=path.lstat()
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def read(path, row=None):
    if path in held:
        before,raw=held[path]
        assert stamp(path)==before and path.read_bytes()==raw and stamp(path)==before
    else:
        before=stamp(path);raw=path.read_bytes();assert stamp(path)==before
        held[path]=(before,raw)
    if row:
        assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
    return raw

def ref(path):
    raw=read(path)
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def funcs(raw):
    tree=ast.parse(raw)
    return {n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}

def main():
    proposal=json.loads(read(PREP/'EXECUTABLE-SOURCE-PROPOSAL.json'))
    for key in ('operator_reference','source_freeze_reference','source_packet_reference','command_manifest_reference'):
        row=proposal[key];read(ROOT/row['path'],row)
    op=read(ROOT/proposal['operator_reference']['path'])
    freeze=json.loads(read(ROOT/proposal['source_freeze_reference']['path']))
    plan=json.loads(read(ROOT/proposal['command_manifest_reference']['path']))
    protocol=json.loads(read(PREP/'payload/PROTOCOL.json'))
    assert freeze['row_count']==303 and len(freeze['owned_files'])==7 and len(freeze['external_files'])==296
    for row in freeze['owned_files']:read(PREP/'payload'/row['path'],row)
    for row in freeze['external_files']:read(ROOT/row['path'],row)
    for prefix,key,count in (('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)):
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))==freeze[key]
        assert len(freeze[key])==count
    rows=freeze['owned_files']+[dict(proposal['source_freeze_reference'],path='SOURCE-FREEZE.json')]
    with zipfile.ZipFile(io.BytesIO(read(ROOT/proposal['source_packet_reference']['path']))) as z:
        assert z.namelist()==[r['path'] for r in rows] and len(rows)==len({r['path'] for r in rows})==8
        assert z.testzip() is None
        for row in rows:
            info=z.getinfo(row['path']);assert not info.flag_bits&1
            assert z.read(info)==read(PREP/'payload'/row['path'],row)
    constants={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(op).body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and isinstance(n.value,ast.Constant)}
    for prefix,key in (('FREEZE','source_freeze_reference'),('MANIFEST','command_manifest_reference'),('ARCHIVE','source_packet_reference')):
        assert (constants[prefix+'_BYTES'],constants[prefix+'_SHA'])==(proposal[key]['bytes'],proposal[key]['sha256'])
    assert constants['GUARD_BYTES']==5784 and constants['GUARD_SHA']=='3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'
    old=read(ROOT/'.runtime/natural-entry-provider-preparation/stream-preparation/dispatch_once.py')
    helpers=('parents','read','physical','fields','hold','capture','prove','publish','encode','members')
    assert all(funcs(op)[name]==funcs(old)[name] for name in helpers)
    assert b"len({row['path'] for row in rows})==8" in op and b"('.py','.json','.md')" in op
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert (plan['expected_arithmetic_controls'],plan['maximum_model_calls'],plan['renders'])==(5,2,0)
    assert plan['guard_argv'][1:7]==['-B','/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py','--minimum-launch-mib','1536','--','/workspaces/djai-engine/.venv/bin/python']
    assert plan['guard_argv'][6:]==plan['child_argv']
    assert all(plan['environment'][x]=='2' for x in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'))
    assert plan['candidate_metadata_root']==freeze['candidate_root']
    assert len(protocol['cases'])==2 and protocol['measurement']['bars']==8
    runner=read(PREP/'payload/run_assessment.py');controls=read(PREP/'payload/assessment_controls.py');scorer=read(PREP/'payload/assess_saved.py')
    for raw in (op,runner,controls,scorer):ast.parse(raw)
    assert runner==read(PREP.parent/'run_assessment.py')
    assert controls==read(PREP.parent/'assessment_controls.py') and scorer==read(PREP.parent/'assess_saved.py')
    old_runner=read(PREP.parent/'frozen-unexecuted-run_assessment-v2.py.txt')
    assert set(funcs(runner))==set(funcs(old_runner))
    assert all(funcs(runner)[n]==funcs(old_runner)[n] for n in funcs(runner) if n!='main')
    assert b"Analysis reserve expired after terminal stdout." in runner
    for path in list(held):read(path)
    receipt={
      'schema':'guitarset-eight-bar-independent-source-review-v1',
      'status':'source_setup_clear_only_no_execution',
      'subjects':{k:proposal[k] for k in ('operator_reference','source_freeze_reference','source_packet_reference','command_manifest_reference')},
      'proposal_reference':ref(PREP/'EXECUTABLE-SOURCE-PROPOSAL.json'),
      'checks':{'all_source_rows':303,'owned':7,'external':296,'zip_members':8,'zip_order_crc_exact_bytes':True,
        'current_production_members':116,'current_permanent_test_members':126,'current_script_members':53,
        'all_read_metadata_source_buffers_pre_post_unchanged':True,'exact_inherited_operator_helper_ASTs':list(helpers),
        'subject_AST_parse_only':True,'subject_imports':False,'tests_or_model_or_scoring_execution':False,
        'audio_model_or_NPZ_bodies_read_locally':False},
      'closed_findings':[
        {'id':'G1','problem':'Inherited operator demanded thirteen unique names from eight payloads and excluded the pinned README suffix.','resolution':'Exact8 unique rows plus pinned .md allowance; original draft retained.'},
        {'id':'G2','problem':'Runner successful final stdout was outside its original-owned completion cleanup/proof boundary.','resolution':'Success stdout now remains within try; subsequent semantic/physical continuity and original510s deadline checks precede return; cleanup preserves foreign replacements and primary failure.'}],
      'source_reasoning':[
        'Five independently composed arithmetic controls cover varied-meter exact cycles, eight-pulse insufficiency, missing ninth boundary, missing reference position and extra interior prediction; no actual control pass inferred.',
        'Two entire native mono44100/984506-frame sources go to the genuine unchanged beat_frontend_worker native-soxr path. No crop, silence extension, alternate recording, separation or render.',
        'Both actual returned and saved artifacts, original source/header/config/request/status and derivative hashes are retained before PREDICTIONS-SEALED; actual JAMS timing parsing follows that original-owner seal. Existing corpus structure was inspected during development; this is not a heldout blind evaluation.',
        'Assessor considers every eight-cycle window with nine explicit position1 endpoints, complete original positions and per-cycle meter. Both beat and downbeat mappings must be complete consecutive one-to-one matches within fixed70ms; no interpolated final endpoint or fitted offset.',
        'Single STARTED-beforeimports600 diagnostic clock, original90s render reserve and two pending fair grants. Final complete publication and stdout consume remaining original510s analysis allowance.',
        'Fixed source epoch and original stream FDs remain held through terminal/source proof; collector accepts only fixed JSON/text/log records and at most32 members/32MiB total/16MiB leaf. No media, checkpoint, NPZ or source bodies streamed.',
        'Matching same-connection begin/end footer plus base64 digest, ordered ZIP/CRC, original metadata and source postflight are required before any future actual qualification.'
      ],
      'scope_limits':[
        'No numerical run, actual model response, performance result, musical pass or cloud presence assertion is earned here.',
        'Both GuitarSet recordings share composition and overlap final0 training: development measurement only, no independent generalization.',
        'Phrase/intro boundary truth, vocal absence, Arabic coverage, source clock/render accuracy and product activation remain unmeasured.',
        'Installed BeatThis module versions/code hashes are worker-reported diagnostics, not independently pre-pinned external-library physical authority.'
      ],'remaining_blockers':[]}
    raw=(json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode()
    with OUT.open('xb') as f:f.write(raw)
    print(json.dumps({'path':str(OUT),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}))

if __name__=='__main__':main()
