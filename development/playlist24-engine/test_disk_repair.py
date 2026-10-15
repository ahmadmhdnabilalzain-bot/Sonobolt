"""Independent exact scratch cleanup controls; fake bytes, cloud execution only."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


spec=importlib.util.spec_from_file_location('existing_batch_controls_disk_repair',
    Path(__file__).with_name('test_batch_render.py'))
T=importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)
B=T.B
GIB=1024**3
COMMON=('source','vocals','bass','drums','guitar','piano','other')
DECODED=('source','drums','bass','other','vocals')


def scratch(case):
    return ([case/'analysis/common'/(role+'.wav') for role in COMMON]
        +[case/'render'/(role+'-decoded.wav') for role in DECODED]
        +[case/'render/unmastered.wav',case/'render/master/mastered.wav',
          case/'render/master/mastered.mp3'])


def write(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(content)


def test_cleanup_removes_exact_fifteen_buffers_preserving_native_artifact_reports_and_verified_audio(tmp_path):
    case=tmp_path/'01';case.mkdir()
    owned=scratch(case)
    kept=([case/'analysis'/(role+'.mp3') for role in COMMON]
        +[case/'analysis/RAW-PRIVATE-LOCAL-STEMS.json',case/'analysis/RAW-LEDGER/DONE.json',
          case/'analysis/PRIVATE-LOCAL-STEMS.json',case/'analysis/PRIVATE-ANALYZED-RENDER-JOB.json',
          case/'analysis/common/NORMALIZATION-RESULT.json',case/'analysis/rhythm/job-owned/intro-rhythm.json',
          case/'render/master/mastering.json',case/'render/FAILED.json',
          case/'render/export/full.wav',case/'render/export/full.mp3',case/'render/export/RESULT.json',
          case/'render/unlisted-decoded.wav',case/'analysis/common/unrelated.wav',
          tmp_path/'artifact/stems/01/source.mp3',tmp_path/'artifact/provider/01/DONE.json',
          tmp_path/'verified-candidates/01/full.wav',tmp_path/'verified-candidates/01/full.mp3',
          tmp_path/'verified-candidates/01/RESULT.json'])
    for index,path in enumerate(owned+kept):
        write(path,('synthetic non-audio sentinel '+str(index)).encode())
    before={path:B.identity(path) for path in kept}
    expected={path.relative_to(case).as_posix():B.identity(path) for path in owned}
    removed=B.cleanup_owned_intermediates(case)
    assert len(removed)==15 and {row['relative_path'] for row in removed}==set(expected)
    for row in removed:
        assert {key:row[key] for key in ('bytes','sha256')}==expected[row['relative_path']]
    plan=case/'CLEANUP-PLAN.json'
    retained=json.loads(plan.read_text(encoding='utf-8'))
    assert retained['files']==removed
    assert retained['native_inputs_reports_exports_or_candidates_in_plan'] is False
    plan_identity=B.identity(plan)
    assert all(not path.exists() for path in owned)
    assert before=={path:B.identity(path) for path in kept}
    assert B.cleanup_owned_intermediates(case)==[]
    assert B.identity(plan)==plan_identity


def test_new_generic_decoded_leaf_and_parent_symlink_escapes_preserve_external_bytes(tmp_path):
    outside=tmp_path/'outside';outside.mkdir()
    target=outside/'source-decoded.wav';target.write_bytes(b'external protected sentinel')
    expected=B.identity(target)
    direct=tmp_path/'direct';(direct/'render').mkdir(parents=True)
    earlier=direct/'analysis/common/drums.wav';write(earlier,b'earlier scratch not yet approved for deletion')
    earlier_identity=B.identity(earlier)
    leaf=direct/'render/source-decoded.wav';leaf.symlink_to(target)
    with pytest.raises(ValueError,match='owned_buffer_must_not_be_symlink'):
        B.cleanup_owned_intermediates(direct)
    assert leaf.is_symlink() and B.identity(target)==expected
    assert B.identity(earlier)==earlier_identity and not (direct/'CLEANUP-PLAN.json').exists()
    escaped=tmp_path/'escaped';escaped.mkdir()
    (escaped/'render').symlink_to(outside,target_is_directory=True)
    with pytest.raises(ValueError,match='owned_buffer_escape'):
        B.cleanup_owned_intermediates(escaped)
    assert (escaped/'render').is_symlink() and B.identity(target)==expected


def test_failed_render_cleans_all_buffers_before_next_case_and_records_disk_samples_without_lowering_floor(tmp_path,monkeypatch):
    artifact,original,pins,rows=T.prepare(tmp_path,monkeypatch)
    before_original=B.identity(original)
    root=tmp_path/'serial'
    free=[3*GIB,1*GIB,4*GIB,3*GIB-1,3*GIB-1,4*GIB]
    sampled=[];calls=[];owned_identities={}
    def disk_usage(path):
        if len(sampled)==3:
            assert all(not item.exists() for item in scratch(root/'01'))
            assert (root/'01/render/FAILED.json').exists()
            assert (root/'01/analysis/source.mp3').exists()
        value=free[len(sampled)];sampled.append(value)
        return SimpleNamespace(free=value)
    monkeypatch.setattr(B.shutil,'disk_usage',disk_usage)
    def fail_render(arguments):
        calls.append(arguments)
        target=Path(T.argument(arguments,'--work-root'))
        case=target.parent
        if arguments[0].endswith('/launch.py'):
            for role in COMMON:
                write(case/'analysis'/(role+'.mp3'),('native saved '+role).encode())
                write(case/'analysis/common'/(role+'.wav'),('common scratch '+role).encode())
            write(case/'analysis/PRIVATE-ANALYZED-RENDER-JOB.json',b'{}')
            return 0
        assert arguments[0].endswith('/runner.py')
        for path in scratch(case):
            if not path.exists():write(path,('generic render scratch '+path.name).encode())
            owned_identities[path.relative_to(case).as_posix()]=B.identity(path)
        write(case/'render/FAILED.json',b'{"status":"failed","reason_code":"synthetic_only"}')
        return 2
    monkeypatch.setattr(B,'guarded',fail_render)
    result=B.run(artifact,pins,root,2)
    assert len(calls)==2 and len(sampled)==6
    first,second=result['cases']
    assert first['failed_phase']=='intro_outro_reference_render'
    assert second['failed_phase']=='disk_admission'
    assert first['disk_space']=={'minimum_free_bytes_required':3*GIB,
        'free_bytes_before_case':3*GIB,'free_bytes_before_cleanup':1*GIB,
        'free_bytes_after_cleanup':4*GIB,
        'removed_replayable_file_bytes':sum(row['bytes'] for row in owned_identities.values())}
    assert second['disk_space']=={'minimum_free_bytes_required':3*GIB,
        'free_bytes_before_case':3*GIB-1,'free_bytes_before_cleanup':3*GIB-1,
        'free_bytes_after_cleanup':4*GIB,'removed_replayable_file_bytes':0}
    assert len(first['removed_replayable_intermediates'])==15
    assert second['removed_replayable_intermediates']==[]
    assert result['engineering_candidates']==0 and result['refused_tracks']==2
    assert result['musical_acceptance'] is result['professional_qualified'] is False
    assert not (root/'verified-candidates').exists()
    assert B.identity(original)==before_original
    assert json.loads((root/'01/CASE-RESULT.json').read_text())==first
    assert json.loads((root/'02/CASE-RESULT.json').read_text())==second
