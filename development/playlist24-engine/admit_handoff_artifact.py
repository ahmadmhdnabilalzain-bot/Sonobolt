"""Cloud-only admission of two fixed prior-render evidence artifacts."""
import argparse,hashlib,importlib.util,json,os,stat,zipfile
from pathlib import Path,PurePosixPath

RUN=38802527073
HEAD='ad489b46e825d0baebffc8a7e26176ffa6761702'
FIXED={
    'compact':(12006135152,'playlist24-ending-pulse-compact-38802527073-1',1600762,
        'd23b0356f7b70241bc53c7a991fe35e5d2fd19b1c518e053f8ba667ea219e34a'),
    'media':(12005022683,'playlist24-ending-pulse-candidates-38802527073-1',529664336,
        '90c105ee538588362b6df347adb3e3f1f63bcfad07369bc6731fb955aa1d0d9e'),
}

def run(kind,root):
    artifact,name,size,digest=FIXED[kind]
    spec=importlib.util.spec_from_file_location('handoff_fixed_transport',Path(__file__).with_name('admit_artifact.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    # Reuse the exact strict Github/NoRedirect/Azure range protocol in a fresh
    # module. This fixed table is the only authority; no caller URL or identity.
    m.RUN,m.HEAD,m.ARTIFACT,m.NAME,m.SIZE,m.DIGEST=RUN,HEAD,artifact,name,size,digest
    root=Path(root).absolute();root.mkdir(mode=0o700,parents=True,exist_ok=False)
    state=m.TransferState()
    try:
        actual=m.bounded_call(lambda:m.api('actions/runs/'+str(RUN),state),state)
        assert actual['status']=='completed' and actual['conclusion']=='success'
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
            assert sum(x.file_size for x in members)<=(64*1024**2 if kind=='compact' else 2*1024**3)
            for info in members:
                text=info.filename;parts=PurePosixPath(text).parts;mode=info.external_attr>>16
                assert (text and info.orig_filename==text and not text.startswith('/')
                    and '\\' not in text and ':' not in text and '\x00' not in text
                    and not any(x in ('.','..') for x in text.rstrip('/').split('/'))
                    and parts and text not in seen and not stat.S_ISLNK(mode)
                    and (stat.S_IFMT(mode)==0 or stat.S_ISREG(mode) or stat.S_ISDIR(mode)))
                seen.add(text)
                assert (output/text).resolve().is_relative_to(output.resolve())
                if kind=='compact':
                    assert info.file_size<=16*1024**2 and (text.endswith(('.json','.xml','.txt')) or info.is_dir())
                    selected.append(info)
                else:
                    assert info.file_size<=256*1024**2 and (text.endswith(('.json','.wav','.mp3')) or info.is_dir())
                    if len(parts)==2 and parts[0] in ('15','20') and parts[1] in ('full.wav','full.mp3','RESULT.json'):
                        selected.append(info)
            if kind=='media':assert len(selected)==6
            assert bundle.testzip() is None
            for info in selected:bundle.extract(info,output)
        result={'schema':'playlist24-fixed-handoff-artifact-v1','kind':kind,'run':RUN,'head':HEAD,
            'artifact_id':artifact,'archive_bytes':size,'archive_sha256':digest,
            'all_members_CRC_verified':True,'members':len(members),'extracted_members':len(selected),
            'source_GitHub_artifact_preserved':True,'transport':state.snapshot('complete')}
        with (root/'ADMISSION.json').open('x',encoding='utf8') as stream:json.dump(result,stream,indent=2)
        archive.unlink()
        print(json.dumps(result));return result
    except Exception as error:
        failure=state.snapshot('handoff_artifact_admission_failed')
        failure['reason_code']=(error.args[0] if type(error) is m.TransportError
            and len(error.args)==1 and type(error.args[0]) is str
            and error.args[0] in m.SAFE_REASONS else 'artifact_admission_refused')
        with (root/'ADMISSION-FAILED.json').open('x',encoding='utf8') as stream:
            json.dump(failure,stream,indent=2)
        print(json.dumps(failure));raise ValueError('handoff_artifact_admission_failed') from None
    finally:state.stop.set()

def main():
    p=argparse.ArgumentParser();p.add_argument('--kind',choices=tuple(FIXED),required=True)
    p.add_argument('--work-root',type=Path,required=True);a=p.parse_args()
    try:
        run(a.kind,a.work_root);return 0
    except Exception:
        print(json.dumps({'status':'handoff_artifact_admission_failed'}));return 2

if __name__=='__main__':raise SystemExit(main())
