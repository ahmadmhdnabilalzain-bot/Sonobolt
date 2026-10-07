import hashlib,io,json
from types import SimpleNamespace
import pytest
from djai import clap_model as cm

@pytest.fixture
def fake(tmp_path,monkeypatch):
    payload={'README.md':b'---\nlicense: apache-2.0\n---\nmodel', 'config.json':json.dumps({'model_type':'clap','architectures':['ClapModel']}).encode(),'preprocessor_config.json':json.dumps({'sampling_rate':48000,'max_length_s':10}).encode(),'pytorch_model.bin':b'not-a-real-model'}
    specs={n:(len(b),hashlib.sha256(b).hexdigest() if n.endswith('.bin') else hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest(),'lfs' if n.endswith('.bin') else 'git') for n,b in payload.items()}
    monkeypatch.setattr(cm,'MODEL_ROOT',tmp_path/'model');monkeypatch.setattr(cm,'ASSETS',specs)
    monkeypatch.setattr(cm.shutil,'disk_usage',lambda p:SimpleNamespace(free=2*1024**3))
    calls=[]
    def fetch(url,timeout):
        name=url.rsplit('/',1)[1];calls.append(name);response=io.BytesIO(payload[name]);response.headers={'Content-Length':str(len(payload[name]))};return response
    monkeypatch.setattr(cm.urllib.request,'urlopen',fetch)
    return payload,calls

def test_offline_missing_and_explicit_integrity(fake):
    payload,calls=fake
    assert cm.installed_clap_model() is None and calls==[]
    manifest=cm.install_clap_model();assert set(manifest['assets'])==set(payload)
    before=len(calls);assert cm.installed_clap_model()==manifest;assert cm.install_clap_model()==manifest;assert len(calls)==before
    (cm.MODEL_ROOT/'config.json').write_bytes(b'x'*len(payload['config.json']))
    with pytest.raises(ValueError,match='digest'):cm.install_clap_model()
    assert len(calls)==before

def test_failed_download_preserves_good_existing_asset(fake,monkeypatch):
    payload,calls=fake;cm.MODEL_ROOT.mkdir();existing=cm.MODEL_ROOT/'README.md';existing.write_bytes(payload['README.md'])
    original=cm.urllib.request.urlopen
    def broken(url,timeout):
        if url.endswith('pytorch_model.bin'):
            response=io.BytesIO(b'oversized'+payload['pytorch_model.bin']);response.headers={};return response
        return original(url,timeout)
    monkeypatch.setattr(cm.urllib.request,'urlopen',broken)
    with pytest.raises(ValueError,match='Oversized'):cm.install_clap_model()
    assert existing.read_bytes()==payload['README.md'] and not (cm.MODEL_ROOT/'manifest.json').exists()
    assert list(cm.MODEL_ROOT.parent.glob('clap-staging-*'))==[]

def test_changed_partial_and_unexpected_file_rejected(fake):
    cm.MODEL_ROOT.mkdir();(cm.MODEL_ROOT/'config.json').write_bytes(b'invalid')
    with pytest.raises(ValueError):cm.installed_clap_model()
    (cm.MODEL_ROOT/'extra.py').write_text('unexpected')
    with pytest.raises(ValueError,match='Unexpected'):cm.install_clap_model()

def test_space_and_deadline_guards(fake,monkeypatch,tmp_path):
    monkeypatch.setattr(cm.shutil,'disk_usage',lambda p:SimpleNamespace(free=100))
    with pytest.raises(ValueError,match='1GiB'):cm.install_clap_model()
    assert fake[1]==[]
    monkeypatch.setattr(cm.time,'monotonic',lambda:2000)
    with pytest.raises(TimeoutError):cm._download('README.md',tmp_path/'x',0)
    assert fake[1]==[]

def test_manifest_digest_tampering(fake):
    cm.install_clap_model();p=cm.MODEL_ROOT/'manifest.json';m=json.loads(p.read_text());m['assets']['README.md']['sha256']='a'*64;p.write_text(json.dumps(m))
    with pytest.raises(ValueError,match='manifest digest'):cm.installed_clap_model()

def test_official_pin_constants():
    assert cm.REVISION=='8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a'
    assert cm.ASSETS['pytorch_model.bin']==(614525833,'1cd3c601bc4afe0fa87be3de4c13dd2cfadd249fac1e29acf74a9b296c3219bb','lfs')
