"""Acquire only already approved original model types into a fresh Ubi checkout."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
import time
import urllib.request
import zipfile


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    root = Path(__file__).resolve().parents[2]
    here = Path(__file__).parent
    provenance = json.loads((here/'provenance.json').read_bytes())
    if provenance.get('status') != 'sealed_current_source':
        raise ValueError('Unsealed model setup proposal cannot run')
    for name,version in provenance['model_setup']['runtime_versions'].items():
        if importlib.metadata.version(name) != version:
            raise ValueError('Installed runtime differs from the probed approved version: '+name)
    models = root/'models'
    if models.exists():
        raise FileExistsError('This setup is only for a fresh checkout without existing model assets')
    started = time.monotonic()
    models.mkdir()
    receipt = {'status':'preparing','scope':'fresh acquisition; historical witnesses are reused provenance only',
               'models':{},'inference_or_audio_processing':False,'new_model_types':False}
    target = root/'.runtime/natural-corpus-model-setup.json'
    target.parent.mkdir(parents=True,exist_ok=True)
    def save():
        target.write_text(json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
    save()
    try:
        sys.path.insert(0,str(root/'src'))
        from djai.models import install_model, installed_model
        from djai.stem_model import install_stem_model, installed_stem_model
        from djai.turbo_int8_model import install_turbo_int8_model, installed_turbo_int8_model
        from djai.structure_model import install_structure_model, installed_structure_model
        for name,install,check,filename in [
            ('beat-this-small0',install_model,installed_model,'small0.ckpt'),
            ('hdemucs-musdb',install_stem_model,installed_stem_model,'checkpoint.pt'),
            ('whisper-large-v3-turbo-int8',install_turbo_int8_model,installed_turbo_int8_model,'model.bin'),
            ('allinone-fold0',install_structure_model,installed_structure_model,'harmonix-fold0-0vra4ys2.pth')]:
            if time.monotonic()-started > 1800:
                raise TimeoutError('Existing 1800-second acquisition allowance exceeded')
            install()
            path = models/name/filename
            pin = provenance['model_setup']['checkpoint_pins'][name]
            if path.stat().st_size != pin['bytes'] or sha(path) != pin['sha256']:
                raise ValueError('New-host asset differs from the approved original checkpoint: '+name)
            record = check()
            receipt['models'][name] = {'checkpoint':pin,'new_host_manifest':record[1] if isinstance(record,tuple) else record}
            save()
        witness = here/'veracity-historical-witnesses.zip'
        expected = provenance['veracity_historical_witnesses']
        if witness.stat().st_size != expected['bytes'] or sha(witness) != expected['sha256']:
            raise ValueError('Historical Veracity provenance ZIP changed')
        folder = models/'veracity-svd-audit'; folder.mkdir()
        with zipfile.ZipFile(witness) as z:
            members = ['acquisition-manifest.json', 'metadata/git-commit.json',
                       'metadata/acquisition-attempt-1.json', 'metadata/git-tree.json']
            if z.testzip() is not None or z.namelist() != members or expected['members'] != members:
                raise ValueError('Historical Veracity witness membership/CRC differs')
            audit = json.loads(z.read('acquisition-manifest.json'))
            if hashlib.sha256(z.read('acquisition-manifest.json')).hexdigest() != 'e3f1c95d85b8524a574240c2f86862f5587dbdf3f604cc8e144e78074952220f':
                raise ValueError('Original acquisition manifest differs')
            if len(audit['files']) != 18 or sum(r['bytes'] for r in audit['files']+audit['metadata']) > 16*1024**2:
                raise ValueError('Original Veracity asset cardinality/byte budget differs')
            for name in z.namelist():
                path = folder/name
                path.parent.mkdir(parents=True,exist_ok=True)
                with path.open('xb') as stream: stream.write(z.read(name))
        fetched = []
        for row in audit['files']:
            relative = Path(row['path'])
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Unexpected audited Veracity asset path')
            url = row['source_url']
            prefix = 'https://raw.githubusercontent.com/CPJKU/veracity/0983900f136173015f3c5d0b116be014edd33905/'
            if url != prefix+relative.as_posix() or row['bytes'] > 8*1024**2:
                raise ValueError('Unexpected audited Veracity source/size')
            path = folder/relative; path.parent.mkdir(parents=True,exist_ok=True)
            deadline = min(started+1800,time.monotonic()+120)
            with urllib.request.urlopen(url,timeout=30) as response,path.open('xb') as output:
                count = 0
                while block := response.read(65536):
                    count += len(block)
                    if count > row['bytes'] or time.monotonic()>deadline:
                        raise ValueError('Audited Veracity download exceeded size/deadline')
                    output.write(block)
            if count != row['bytes'] or sha(path) != row['sha256']:
                raise ValueError('Audited Veracity asset differs: '+relative.as_posix())
            fetched.append({'path':relative.as_posix(),'bytes':count,'sha256':sha(path),'url':url})
        from djai.veracity_model import installed_veracity_model
        record = installed_veracity_model()
        if record is None or time.monotonic()-started > 1800:
            raise ValueError('Fresh Veracity admission unavailable or acquisition exceeded deadline')
        receipt['models']['veracity-svd-audit'] = {'new_downloads':fetched,'current_verified_manifest':record,
              'historical_acquisition_manifest_reused':True,'new_installation_receipt':str(target)}
        receipt.update(status='complete',elapsed_seconds=time.monotonic()-started)
        save()
    except BaseException as error:
        receipt.update(status='failed',error={'type':type(error).__name__,'message':str(error)},
                       elapsed_seconds=time.monotonic()-started)
        save()
        raise


if __name__=='__main__':
    main()
