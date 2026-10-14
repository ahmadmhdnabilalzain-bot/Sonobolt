"""Final source metadata checks only; no target import or numerical execution."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[2]
BASE=Path(__file__).parent
PREP=BASE/'executable-preparation'

def stamp(p):
    s=p.lstat()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def ref(p):
    b=p.read_bytes()
    return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    f=json.loads((PREP/'payload/SOURCE-FREEZE.json').read_bytes());holds={}
    for group,parent in [('owned_files',PREP/'payload'),('external_files',ROOT)]:
        for r in f[group]:
            p=parent/r['path'];before=stamp(p);raw=p.read_bytes();assert stamp(p)==before
            assert (len(raw),hashlib.sha256(raw).hexdigest())==(r['bytes'],r['sha256']);holds[p]=(before,raw)
    for p in (PREP/'dispatch_once.py',PREP/'payload/run_calibration.py',PREP/'payload/reference_metrics.py'):
        ast.parse(p.read_bytes(),filename=str(p))
    with zipfile.ZipFile(PREP/'SOURCE6.zip') as z:
        assert z.namelist()==[r['path'] for r in f['owned_files']]+['SOURCE-FREEZE.json'] and z.testzip() is None
        assert all(z.read(n)==(PREP/'payload'/n).read_bytes() for n in z.namelist())
    for p,(before,raw) in holds.items():assert stamp(p)==before and p.read_bytes()==raw and stamp(p)==before
    op=ref(PREP/'dispatch_once.py')
    proposal={
      'schema':'natural-residual-six-executable-source-proposal-v1',
      'status':'held_inactive_source_only_requires_independent_peer_and_root_current_inputs',
      'source_freeze_reference':ref(PREP/'payload/SOURCE-FREEZE.json'),
      'command_manifest_reference':ref(PREP/'payload/COMMAND-MANIFEST.json'),
      'source_packet_reference':ref(PREP/'SOURCE6.zip'),'operator_reference':op,
      'operator_delta_reference':ref(PREP/'OPERATOR-DELTA.json'),
      'runner_reference':ref(PREP/'payload/run_calibration.py'),
      'protocol_reference':ref(PREP/'payload/PROTOCOL.json'),
      'reference_evidence_reference':ref(PREP/'payload/REFERENCE-EVIDENCE.json'),
      'unchanged_reference_metrics':ref(PREP/'payload/reference_metrics.py'),
      'closure':{'rows':312,'owned':5,'external_metadata_code':307,'production':116,'permanent_tests':126,'scripts':53,
        'model_asset_references_separate':21,'model_asset_bodies_read_by_author':False,
        'exact_media_references_separate':3,'media_bodies_read_by_author':False},
      'local_static_checks':{'AST_and_JSON_parse_only':True,'all312_rows_hashes_pre_post_equal':True,
        'ZIP6_order_bytes_CRC_exact':True,'original10_operator_helpers_AST_exact':True,
        'exact_reverse_operator_to_GuitarSet_predecessor':True,'target_imports_tests_models_DSP_cloud':False,
        'earlier_metadata_checker_attempt':'An initial full stat_result comparison included access-time and failed before proposal creation. Corrected checker retains only the original seven identity fields; no subject/code/model execution occurred.'},
      'truth_scope':[
        'Six dependent constructed recipes from three exact retained recordings; development and outcome-informed, not heldout.',
        'GuitarSet performance role is conditionally instrumental, not certified absence of breathing or background vocals.',
        'VocalSet/FLEURS can contain pauses, breaths and noise. No source-frame or detector-frame activity labels are invented.',
        'Known inserted coefficients/energy and deliberate accompaniment attenuation are measured separately from raw/smoothed clip-level scores. No interval false-negative or universal accuracy claim.',
        'Egyptian Arabic speech is not Arabic singing/maqam coverage. None of the six establishes arbitrary eight-bar instrumental eligibility.',
        'Author strict>.51 threshold/smoothing stays unchanged; no postscore clip/gain/threshold fitting.'],
      'execution':[
        'One600 diagnostic context begins before cold imports/preflight. Original90s reserve/3072MiB/256floor/1536launch/CPU2.',
        'Prepare and original-owner seal all six recipe WAVs and exact source/derived clocks before first model. Genuine unchanged Veracity worker once each, max6,0separation/0render.',
        'Original byte admission then physical/ancestor/semantic continuity at callbacks; terminal full-content reproof before completion publication. Complete stdout remains within original-owner cleanup/reproof/deadline boundary.',
        'Failed/incomplete/deferred states stay literal. Failed workers are not retried or reported complete.',
        'Fixed JSON/text/log metadata only: at most48members,16MiBleaf/32MiBtotal. Matching same-connection framedZIP footer required; no media/model export.'],
      'runtime_barriers':[
        'Root must establish exact current three media refs and existing acquired model metadata/assets. Missing input fails before model; no replacement/download.',
        'Independent peer must review held runner/packet/operator before root dispatch.',
        'No actual calibration scores, speed, product activation or natural-vocal absence result exists.'],
      'preservation':{'draft_hold':ref(BASE/'DRAFT-HOLD.json'),'original_four_buffers':'frozen-unexecuted-v1/; original bytes retained','active_canonical_mutations':False},
      'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',
        '/tmp/dispatch_residual_six_once_fc04eeee74b64617882a50dd8788725a.py','--no-jobs-asserted','--archive',
        '/tmp/residual-six-source-fc04eeee74b64617882a50dd8788725a.zip','--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']],
      'transport':{'operator_remote':'/tmp/dispatch_residual_six_once_fc04eeee74b64617882a50dd8788725a.py',
        'archive_remote':'/tmp/residual-six-source-fc04eeee74b64617882a50dd8788725a.zip','cwd':'/workspaces/djai-engine',
        'stream_frame':'RESIDUAL_SIX_METADATA_BEGIN/END bytes sha256'}}
    raw=(json.dumps(proposal,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    p=PREP/'SOURCE-PROPOSAL.json'
    with p.open('xb') as out:out.write(raw)
    print(json.dumps({'proposal':ref(p),'runner':proposal['runner_reference'],'protocol':proposal['protocol_reference'],
      'operator':op,'freeze':proposal['source_freeze_reference'],'packet':proposal['source_packet_reference']}))

if __name__=='__main__':main()
