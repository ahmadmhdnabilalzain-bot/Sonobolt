"""Upload one reviewed source-only ZIP to the existing private draft, then read it back."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

REPO='ahmadmhdnabilalzain-bot/djai-engine'
RELEASE=415087261
TAG='djai-claude-handover-20261016'
BASE=Path(__file__).resolve().parent

def api(suffix):
    return json.loads(subprocess.check_output(['gh','api','repos/'+REPO+suffix],timeout=120))

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def private_draft():
    assert api('')['private'] is True
    r=api('/releases/'+str(RELEASE))
    assert r['draft'] is True and r['tag_name']==TAG
    return r

def main():
    source=Path(sys.argv[1]).resolve(strict=True)
    expected=sys.argv[2]
    size=int(sys.argv[3])
    assert source.name=='djai-source-recovery.zip' and size==source.stat().st_size
    assert len(expected)==64 and sha(source)==expected
    output=BASE/'SOURCE-ARCHIVE-IDENTITY.json'
    readback=BASE/'source-archive-readback.zip'
    assert not output.exists() and not readback.exists()
    release=private_draft()
    matches=[r for r in release['assets'] if r['name']==source.name]
    assert len(matches)<=1
    if not matches:
        subprocess.run(['gh','release','upload',TAG,str(source),'--repo',REPO],check=True,timeout=600)
    release=private_draft()
    rows=[r for r in release['assets'] if r['name']==source.name]
    assert len(rows)==1
    row=rows[0]
    assert row['state']=='uploaded' and row['size']==size and row['digest']=='sha256:'+expected
    with readback.open('xb') as stream:
        subprocess.run(['gh','api','-H','Accept: application/octet-stream',
            'repos/'+REPO+'/releases/assets/'+str(row['id'])],stdout=stream,check=True,timeout=600)
    assert readback.stat().st_size==size and sha(readback)==expected
    private_draft()
    identity={'release_id':RELEASE,'release_tag':TAG,
        'source_archive':{'asset_id':row['id'],'name':source.name,'bytes':size,'sha256':expected},
        'root_source_only_remote_download_sha256':sha(readback),
        'recordings_or_model_weights_in_this_transfer':False}
    with output.open('x',encoding='utf8') as stream:json.dump(identity,stream,indent=2);stream.write('\n')
    print(json.dumps({'identity_path':str(output),'identity_sha256':sha(output),'asset':identity['source_archive'],
        'remote_source_readback_passed':True,'application_execution':False}))

if __name__=='__main__':main()
