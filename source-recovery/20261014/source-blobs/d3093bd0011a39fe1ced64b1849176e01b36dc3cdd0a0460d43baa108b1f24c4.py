"""Metadata source peer only; no FFmpeg/target/model/audio execution."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
OUT=ROOT/'.runtime/three-song-second-chorus-demo/analysis_driver/review'
checks=[
    ('EXPORT-SOURCE-REVIEW.json','.runtime/three-song-second-chorus-demo/export_driver/export_listening_mp3.py',12458,'c4a3386a3ad85c57a9e2109ec1d3b1729438e0cad229b8aba2270933e2d593f1'),
    ('QA-SOURCE-REVIEW.json','.runtime/three-song-second-chorus-demo/qa_driver/check_intro_signal.py',16097,'787c20d40fc2b6dbcd02b5b7f7f527b825a9a165d2fff91837c4b87a6b5f9e5b')]
for name,rel,size,digest in checks:
    path=ROOT/rel;body=path.read_bytes()
    assert len(body)==size and hashlib.sha256(body).hexdigest()==digest
    ast.parse(body)
    if name.startswith('EXPORT'):
        findings=['Listening derivative exports admit only the completed experimental render, its three native edits and optional two genuine inter-song clips.',
                  'Original retained WAV owner proofs use the same serialized physical stamp shape as the reused kernel, with source/result/code/tool hashes reverified.',
                  'Fresh output MP3s are reserved exclusively; FFmpeg encode and complete decode must return0 and emit no error diagnostics. Explicit320k, stereo MP3, protocol whitelist and CPU2 are used.',
                  'No trim, pad or target-duration filter is introduced. Container encoder delay/padding is observed and bounded; WAV remains waveform authority.',
                  'CC BY attribution and explicit experimental modification metadata are embedded. This is local listening export, not publication or release.',
                  'One570-second allowance remains inside the existing enclosing guard; source and diagnostic proofs are checked after all exports.']
    else:
        tests=ROOT/'.runtime/three-song-second-chorus-demo/qa_driver/test_observations.py'
        testbody=tests.read_bytes()
        assert len(testbody)==4102
        assert hashlib.sha256(testbody).hexdigest()=='cea2992af5fef6f623af36b150c3de23ebf1c37935db4cb513ae081d87af5de9'
        ast.parse(testbody)
        findings=['Full actual native eight-bar component pack is summed in declared drums/bass/other order, without normalization; clipcount exactly equals window end-start and is bounded to30seconds.',
                  'Selected model registry manifest/assets alone resolve the disclosed TMP-model link to physical existing ROOT assets. Flat filename and physical-registry containment, original declared asset SHA/bytes and parsed manifest equality remain checked.',
                  'Strict C proof checks, render-held pack/manifest/cue owners and original source/window lineage remain unchanged. General render/media aliases are not admitted.',
                  'Genuine existing supervised CNN6 and Turbo run serially under the same original allowance; raw worker/pipeline/journal identities and source clip hashes are retained.',
                  'CNN6 positive observations are possible residual blockers; accepted ASR can add a recognizable residual blocker only when4-token text recurs in the genuine original-vocal transcript within the copied source window.',
                  'Low classifier scores or missing/unmatched ASR always leave vocal absence unknown. Native transient offsets/drift are diagnostics and do not certify executed mix phase.']
    receipt={'status':'CLEAR_SOURCE_FOR_ROOT_BOUNDED_EXPERIMENTAL_STAGE_ONLY',
             'source':{'path':rel,'bytes':size,'sha256':digest},'findings':findings,
             'checks':{'exact_source_size_SHA_AST':'exit 0','reviewer_native_target_audio_model_or_cloud_execution':0},
             'unverified':['Actual stage execution, output and native model/tool behavior','Waveform quality, phase or complete vocal absence','Full engine/CI/merge readiness']}
    destination=OUT/name
    destination.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    data=destination.read_bytes()
    print(json.dumps({'path':str(destination),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}))
