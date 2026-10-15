"""Admit one immutable existing private artifact; no provider or audio API."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import zipfile

REPOSITORY='ahmadmhdnabilalzain-bot/djai-engine'
RUN=38772293354
HEAD='4fbadbc578d4dd3dac94c277a1604d7602d1de66'
ARTIFACT=11994365596
NAME='playlist24-acquisition-private-38772293354-1'
SIZE=1788794083
DIGEST='98c5c7e17f96e8bb10b0f846f1984c3d9d2faf8b1815c12e5294f5bebd9bbbc9'


def api(suffix):
    return json.loads(subprocess.check_output(['gh','api','repos/'+REPOSITORY+'/'+suffix]))


def main():
    root=Path(sys.argv[1]).absolute();root.mkdir(parents=True,exist_ok=False)
    run=api('actions/runs/'+str(RUN))
    assert (run['status']=='completed' and run['conclusion']=='success'
            and run['head_sha']==HEAD and run['run_attempt']==1)
    row=api('actions/artifacts/'+str(ARTIFACT))
    assert (row['id']==ARTIFACT and row['name']==NAME and row['expired'] is False
            and row['size_in_bytes']==SIZE and row['digest']=='sha256:'+DIGEST
            and row['workflow_run']['id']==RUN and row['workflow_run']['head_sha']==HEAD)
    archive=root/'native-acquisition.zip'
    with archive.open('xb') as stream:
        subprocess.run(['gh','api','repos/'+REPOSITORY+'/actions/artifacts/'+str(ARTIFACT)+'/zip'],
                       stdout=stream,check=True,timeout=900)
    with archive.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
    assert archive.stat().st_size==SIZE and actual==DIGEST
    output=root/'extracted';output.mkdir(mode=0o700)
    with zipfile.ZipFile(archive) as bundle:
        members=bundle.infolist();assert 1<=len(members)<=5000
        assert sum(info.file_size for info in members)<=6*1024**3
        seen=set()
        for info in members:
            name=info.filename;parts=PurePosixPath(name).parts;mode=info.external_attr>>16
            assert (name and info.orig_filename==name and not name.startswith('/')
                    and '\\' not in name and ':' not in name and '\x00' not in name
                    and not any(part in ('.','..') for part in name.rstrip('/').split('/'))
                    and parts and name not in seen and info.file_size<=32*1024**2
                    and not stat.S_ISLNK(mode)
                    and (stat.S_IFMT(mode)==0 or stat.S_ISREG(mode) or stat.S_ISDIR(mode)))
            seen.add(name)
            assert (output/name).resolve().is_relative_to(output.resolve())
        assert bundle.testzip() is None
        bundle.extractall(output)
    result={'schema':'playlist24-private-artifact-admission-v1','run':RUN,'head':HEAD,
            'artifact_id':ARTIFACT,'artifact_bytes':SIZE,'archive_sha256':actual,
            'all_members_CRC_verified':True,'members':len(members),'symlinks_and_path_escapes_refused':True,
            'original_acquisition_artifact_preserved_on_GitHub':True,'audio_processing_performed':False}
    (root/'ARTIFACT-ADMISSION.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    archive.unlink()
    print(json.dumps(result))


if __name__=='__main__':main()
