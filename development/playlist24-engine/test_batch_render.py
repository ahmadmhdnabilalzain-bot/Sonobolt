"""Metadata/orchestration controls only; execute in the cloud, never audio proof."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


spec=importlib.util.spec_from_file_location('playlist24_batch_render_controls',Path(__file__).with_name('batch_render.py'))
B=importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


def prepare(tmp_path,monkeypatch):
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):
        monkeypatch.delenv(name,raising=False)
    monkeypatch.setattr(B.shutil,'disk_usage',lambda path:SimpleNamespace(free=8*1024**3))
    artifact=tmp_path/'artifact';artifact.mkdir()
    original=artifact/'original.mp3';original.write_bytes(b'synthetic original, not an audio recording')
    pins=tmp_path/'EXPECTED-SOURCES.json'
    rows=[dict(order=n,bytes=n+100,sha256=f'{n:064x}') for n in range(1,31)]
    pins.write_text(json.dumps({'files':rows}),encoding='utf8')
    return artifact,original,pins,rows


def argument(arguments,name):
    return arguments[arguments.index(name)+1]


def write_synthetic_render(arguments, *, bad_flag=False, altered_export=False):
    root=Path(argument(arguments,'--work-root'));export=root/'export';export.mkdir(parents=True)
    for name in ('full.wav','full.mp3'):
        (export/name).write_bytes(('synthetic software seam '+name).encode())
    report=dict(status='rendered_engineering_candidate',musical_acceptance=bad_flag,
        professional_audio_review_passed=False,review_policy='reference_engineering',
        reference_handoff=dict(accepted=True,status='passed_reference_engineering_contract'),
        exports={name:B.identity(export/name) for name in ('full.wav','full.mp3')})
    (export/'RESULT.json').write_text(json.dumps(report),encoding='utf8')
    if altered_export:(export/'full.mp3').write_bytes(b'mutated synthetic export')
    return export


def test_analysis_refusal_never_starts_render_or_publishes_verified_candidates(tmp_path,monkeypatch):
    artifact,original,pins,rows=prepare(tmp_path,monkeypatch)
    before=B.identity(original);calls=[]
    def refuse(arguments):
        calls.append(arguments)
        assert arguments[0]=='development/playlist24-engine/launch.py'
        assert argument(arguments,'--artifact-root')==str(artifact)
        assert argument(arguments,'--source-sha256')==rows[0]['sha256']
        assert argument(arguments,'--source-bytes')==str(rows[0]['bytes'])
        return 2
    monkeypatch.setattr(B,'guarded',refuse)
    root=tmp_path/'refused';result=B.run(artifact,pins,root,1)
    assert len(calls)==1
    assert result['engineering_candidates']==0 and result['refused_tracks']==1
    assert result['cases'][0]['failed_phase']=='saved_stem_recovery_and_normalized_rhythm'
    assert result['cases'][0]['analysis_guard_exit']==2
    assert result['cases'][0]['status']=='refused_or_failed'
    assert result['provider_submissions']==0
    assert result['musical_acceptance'] is result['professional_qualified'] is False
    assert not (root/'verified-candidates').exists() and not (root/'01/render').exists()
    assert json.loads((root/'01/CASE-RESULT.json').read_text())==result['cases'][0]
    assert B.identity(original)==before


def test_success_requires_reference_candidate_and_exact_atomic_export_copies(tmp_path,monkeypatch):
    artifact,original,pins,rows=prepare(tmp_path,monkeypatch)
    before=B.identity(original);calls=[];mode={'name':'success'}
    def fake_guard(arguments):
        calls.append(arguments)
        if arguments[0].endswith('/launch.py'):
            analysis=Path(argument(arguments,'--work-root'));analysis.mkdir()
            (analysis/'PRIVATE-ANALYZED-RENDER-JOB.json').write_text('{}',encoding='utf8')
            return 0
        assert arguments[0]=='development/playlist24-engine/runner.py'
        assert argument(arguments,'--review-policy')=='reference_engineering'
        assert Path(argument(arguments,'--job')).name=='PRIVATE-ANALYZED-RENDER-JOB.json'
        write_synthetic_render(arguments,bad_flag=mode['name']=='expert_claim',
            altered_export=mode['name']=='changed_export')
        return 0
    monkeypatch.setattr(B,'guarded',fake_guard)
    root=tmp_path/'success';result=B.run(artifact,pins,root,1)
    assert len(calls)==2 and result['engineering_candidates']==1 and result['refused_tracks']==0
    assert result['status']=='all_selected_engineering_candidates_saved'
    case=result['cases'][0]
    assert case['status']=='saved_reference_engineering_candidate'
    assert case['original_source_identity']=={key:rows[0][key] for key in ('bytes','sha256')}
    assert result['musical_acceptance'] is result['professional_qualified'] is False
    assert case['musical_acceptance'] is case['professional_qualified'] is False
    published=root/'verified-candidates/01';source=root/'01/render/export'
    assert {p.name for p in published.iterdir()}=={'full.wav','full.mp3','RESULT.json'}
    for name in ('full.wav','full.mp3','RESULT.json'):
        assert B.identity(published/name)==B.identity(source/name)
        assert (published/name).stat().st_dev==(source/name).stat().st_dev
        assert (published/name).stat().st_ino==(source/name).stat().st_ino
    assert case['publication_method']=='same_filesystem_immutable_hardlinks'
    assert case['published_file_identities']=={name:B.identity(published/name)
        for name in ('full.wav','full.mp3','RESULT.json')}
    assert case['result_identity']==B.identity(published/'RESULT.json')
    assert case['exports']=={name:B.identity(published/name) for name in ('full.wav','full.mp3')}
    assert not (root/'01/verified-export-pending').exists()
    link=B.os.link
    def incomplete_link(source,destination,**kwargs):
        if Path(destination).name=='full.mp3':raise OSError('synthetic link failure')
        return link(source,destination,**kwargs)
    for name in ('expert_claim','changed_export','link_failure'):
        mode['name']=name
        monkeypatch.setattr(B.os,'link',incomplete_link if name=='link_failure' else link)
        badroot=tmp_path/name;bad=B.run(artifact,pins,badroot,1)
        assert bad['engineering_candidates']==0 and bad['refused_tracks']==1
        assert bad['cases'][0]['status']=='refused_or_failed'
        assert not (badroot/'verified-candidates/01').exists()
    assert B.identity(original)==before


def test_cleanup_is_explicit_replayable_allowlist_and_refuses_symlink_escape(tmp_path):
    case=tmp_path/'case';case.mkdir()
    owned=[case/'analysis/common'/(role+'.wav') for role in
        ('source','vocals','bass','drums','guitar','piano','other')]
    owned+=[case/'render/unmastered.wav',case/'render/master/mastered.wav',case/'render/master/mastered.mp3']
    preserved=[case/'analysis/restored/source.mp3',case/'analysis/restored/drums.mp3',
        case/'render/export/full.wav',case/'render/export/full.mp3',case/'render/export/RESULT.json',
        case/'analysis/common/unrelated.wav',case/'render/master/unrelated.wav',
        tmp_path/'artifact/source.mp3']
    for path in owned+preserved:
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(('synthetic '+path.name).encode())
    before={str(path):B.identity(path) for path in preserved}
    removed=B.cleanup_owned_intermediates(case)
    assert {row['relative_path'] for row in removed}=={p.relative_to(case).as_posix() for p in owned}
    assert len(removed)==10 and all(not p.exists() for p in owned)
    assert before=={str(path):B.identity(path) for path in preserved}
    assert B.cleanup_owned_intermediates(case)==[]
    outside=tmp_path/'outside';outside.mkdir();target=outside/'source.wav';target.write_bytes(b'external sentinel')
    before=B.identity(target)
    direct=case/'analysis/common/source.wav';direct.symlink_to(target)
    with pytest.raises(ValueError,match='owned_buffer_must_not_be_symlink'):
        B.cleanup_owned_intermediates(case)
    assert B.identity(target)==before;direct.unlink()
    escaped=tmp_path/'escaped';(escaped/'analysis').mkdir(parents=True)
    (escaped/'analysis/common').symlink_to(outside,target_is_directory=True)
    with pytest.raises(ValueError,match='owned_buffer_escape'):
        B.cleanup_owned_intermediates(escaped)
    assert B.identity(target)==before
