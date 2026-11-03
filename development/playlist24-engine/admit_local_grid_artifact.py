"""Cloud-only admission of fixed prior failed-run metadata, never audio."""
import argparse,hashlib,importlib.util,json,os,stat,zipfile
from pathlib import Path,PurePosixPath

RUN=38808454280
HEAD='628820b8106033b82f057b243a390f57d4ac76ae'
FIXED={
    'compact':(12007943237,'playlist24-local-compact-38808454280-1',1518342,
        'f97d86b8fed62081dbd5ed5223f2221101521a373847bc7bcb8386c132fc0646'),
}


def run(kind,root):
    artifact,name,size,digest=FIXED[kind]
    spec=importlib.util.spec_from_file_location('local_grid_fixed_transport',Path(__file__).with_name('admit_artifact.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    # Reuse the exact strict Github/NoRedirect/Azure range protocol in a fresh
    # module. This fixed table is the only authority; no caller URL or identity.
    m.RUN,m.HEAD,m.ARTIFACT,m.NAME,m.SIZE,m.DIGEST=RUN,HEAD,artifact,name,size,digest
    root=Path(root).absolute();root.mkdir(mode=0o700,parents=True,exist_ok=False)
    state=m.TransferState()
    try:
        actual=m.bounded_call(lambda:m.api('actions/runs/'+str(RUN),state),state)
        assert actual['status']=='completed' and actual['conclusion']=='failure'
        assert actual['head_sha']==HEAD and actual['run_attempt']==1
        row=m.bounded_call(lambda:m.api('actions/artifacts/'+str(artifact),state),state)
        assert (row['id']==artifact and row['name']==name and row['expired'] is False
            and row['size_in_bytes']==size and row['digest']=='sha256:'+digest
            and row['workflow_run']['id']==RUN and row['workflow_run']['head_sha']==HEAD)
        archive=m.transfer_archive(root,m.bounded_call(lambda:m.resolve_storage(state),state),state)
        output=root/'extracted';output.mkdir(mode=0o700)
        selected=[];seen=set()
        with zipfile.ZipFile(archive) as bundle:
            members=bundle.infolist();assert 1<=len(members)<=1000
            assert sum(x.file_size for x in members)<=64*1024**2
            for info in members:
                text=info.filename;parts=PurePosixPath(text).parts;mode=info.external_attr>>16
                assert (text and info.orig_filename==text and not text.startswith('/')
                    and '\\' not in text and ':' not in text and '\x00' not in text
                    and not any(x in ('.','..') for x in text.rstrip('/').split('/'))
                    and parts and text not in seen and not stat.S_ISLNK(mode)
                    and (stat.S_IFMT(mode)==0 or stat.S_ISREG(mode) or stat.S_ISDIR(mode)))
                seen.add(text)
                assert (output/text).resolve().is_relative_to(output.resolve())
                assert info.file_size<=16*1024**2 and (text.endswith(('.json','.xml','.txt')) or info.is_dir())
                selected.append(info)
            assert bundle.testzip() is None
            for info in selected:bundle.extract(info,output)
        result={'schema':'playlist24-fixed-local-grid-artifact-v1','kind':kind,'run':RUN,'head':HEAD,
            'artifact_id':artifact,'archive_bytes':size,'archive_sha256':digest,
            'all_members_CRC_verified':True,'members':len(members),'extracted_members':len(selected),
            'source_GitHub_artifact_preserved':True,'prior_run_expected_failure_not_acceptance':True,'transport':state.snapshot('complete')}
        with (root/'ADMISSION.json').open('x',encoding='utf8') as stream:json.dump(result,stream,indent=2)
        archive.unlink()
        print(json.dumps(result));return result
    except Exception as error:
        failure=state.snapshot('local_grid_artifact_admission_failed')
        failure['reason_code']=(error.args[0] if type(error) is m.TransportError
            and len(error.args)==1 and type(error.args[0]) is str
            and error.args[0] in m.SAFE_REASONS else 'artifact_admission_refused')
        with (root/'ADMISSION-FAILED.json').open('x',encoding='utf8') as stream:
            json.dump(failure,stream,indent=2)
        print(json.dumps(failure));raise ValueError('local_grid_artifact_admission_failed') from None
    finally:state.stop.set()

def main():
    p=argparse.ArgumentParser();p.add_argument('--kind',choices=tuple(FIXED),required=True)
    p.add_argument('--work-root',type=Path,required=True);a=p.parse_args()
    try:
        run(a.kind,a.work_root);return 0
    except Exception:
        print(json.dumps({'status':'local_grid_artifact_admission_failed'}));return 2

if __name__=='__main__':raise SystemExit(main())
