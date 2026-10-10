import hashlib,json
from pathlib import Path
import pytest
from djai import turbo_int8_model as m

@pytest.fixture
def tiny(tmp_path,monkeypatch):
    root=tmp_path/'model';root.mkdir()
    monkeypatch.setattr(m,'MODEL_ROOT',root)
    data=b'known'
    monkeypatch.setattr(m,'ASSETS',{'model.bin':(len(data),hashlib.sha256(data).hexdigest(),'lfs')})
    return root,data

def test_absent_offline_never_downloads(tiny,monkeypatch):
    monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:pytest.fail('network'))
    assert m.installed_turbo_int8_model() is None
    with pytest.raises(FileNotFoundError):m.load_turbo_int8_model()

def test_changed_partial_refused(tiny):
    root,data=tiny;(root/'model.bin').write_bytes(b'wrong')
    with pytest.raises(ValueError):m.install_turbo_int8_model()
    assert (root/'model.bin').read_bytes()==b'wrong'

def test_unexpected_asset_refused(tiny):
    root,_=tiny;(root/'other').write_text('x')
    with pytest.raises(ValueError):m.installed_turbo_int8_model()

def test_digest_and_git_identity(tiny,monkeypatch):
    root,data=tiny;p=root/'model.bin';p.write_bytes(data)
    assert m._verify(p,'model.bin')['sha256']==hashlib.sha256(data).hexdigest()
    monkeypatch.setattr(m,'ASSETS',{'model.bin':(len(data),hashlib.sha1(b'blob 5\0'+data).hexdigest(),'git')})
    assert m._verify(p,'model.bin')['publisher_identity_kind']=='git'

def test_disk_reservation(tiny,monkeypatch):
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p:type('Disk',(),{'free':4*1024**3-1})())
    with pytest.raises(ValueError,match='4GiB'):m.install_turbo_int8_model()

def test_deadline(tiny):
    root,_=tiny
    with pytest.raises(TimeoutError):m._download('model.bin',root/'x',m.time.monotonic()-m.DEADLINE_SECONDS-1)

def test_oversized_stream(tiny,monkeypatch):
    import io
    class Response(io.BytesIO):headers={}
    root,_=tiny
    monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:Response(b'oversize'))
    with pytest.raises(ValueError,match='Oversized'):m._download('model.bin',root/'x',m.time.monotonic())

def test_language_semantics(tmp_path):
    values={'config.json':{'lang_ids':[0,1]},'preprocessor_config.json':{'sampling_rate':16000,'feature_size':128,'hop_length':160,'n_fft':400},'tokenizer.json':{'model':{'vocab':{'<|ar|>':0,'<|ja|>':1}}},'vocabulary.json':['<|ar|>','<|ja|>']}
    (tmp_path/'README.md').write_text('---\nlicense: mit\n---')
    for name,value in values.items():(tmp_path/name).write_text(json.dumps(value))
    assert m._semantics(tmp_path)['language_token_count']==2
    (tmp_path/'vocabulary.json').write_text('["wrong","<|ja|>"]')
    with pytest.raises(ValueError,match='mismatch'):m._semantics(tmp_path)


def test_loader_local_cpu_contract(monkeypatch):
    import sys,types
    manifest={'verified':True};calls=[];model=object()
    monkeypatch.setattr(m,'installed_turbo_int8_model',lambda:manifest)
    def fake(*args,**kwargs):calls.append((args,kwargs));return model
    monkeypatch.setitem(sys.modules,'faster_whisper',types.SimpleNamespace(WhisperModel=fake))
    assert m.load_turbo_int8_model()==(model,manifest)
    assert calls[0][1]=={'device':'cpu','compute_type':'int8','cpu_threads':2,'num_workers':1,'local_files_only':True}

def test_install_preserves_known_good_and_manifest(tiny,monkeypatch):
    root,data=tiny;(root/'model.bin').write_bytes(data)
    monkeypatch.setattr(m,'_semantics',lambda p:{'language_token_count':2})
    monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:pytest.fail('network'))
    first=m.install_turbo_int8_model();raw=(root/'manifest.json').read_bytes()
    assert m.install_turbo_int8_model()==first
    assert (root/'manifest.json').read_bytes()==raw
    assert (root/'model.bin').read_bytes()==data
    altered=dict(first);altered['revision']='changed'
    (root/'manifest.json').write_text(json.dumps(altered))
    with pytest.raises(ValueError,match='identity'):m.install_turbo_int8_model()

def test_distinct_pinned_artifact():
    from djai import turbo_lyric_model as original
    assert m.MODEL_ROOT!=original.MODEL_ROOT
    assert m.REVISION=='13adbbd86e0ad62c910282db9cfbc49c1378239d'
    assert m.ASSETS['model.bin']==(814054531,'7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418','lfs')
    assert len(m.ASSETS)==6
    assert sum(asset[0] for asset in m.ASSETS.values())==817839047


@pytest.fixture
def complete_offline_assets(tmp_path,monkeypatch):
    root=tmp_path/'complete-model';root.mkdir()
    values={
        'README.md':b'---\nlicense: mit\n---\n',
        'config.json':json.dumps({'lang_ids':[0,1]}).encode(),
        'preprocessor_config.json':json.dumps({'sampling_rate':16000,'feature_size':128,'hop_length':160,'n_fft':400}).encode(),
        'tokenizer.json':json.dumps({'model':{'vocab':{'<|ar|>':0,'<|ja|>':1}}}).encode(),
        'vocabulary.json':json.dumps(['<|ar|>','<|ja|>']).encode(),
        'model.bin':b'known-complete-checkpoint',
    }
    assets={}
    for name,data in values.items():
        kind='lfs' if name=='model.bin' else 'git'
        identity=hashlib.sha256(data).hexdigest() if kind=='lfs' else hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
        assets[name]=(len(data),identity,kind)
        (root/name).write_bytes(data)
    monkeypatch.setattr(m,'MODEL_ROOT',root)
    monkeypatch.setattr(m,'ASSETS',assets)
    return root,values


def test_complete_assets_low_disk_restore_offline(complete_offline_assets,monkeypatch):
    root,values=complete_offline_assets
    before={name:(root/name).stat().st_ino for name in values}
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p:type('Disk',(),{'free':4096})())
    monkeypatch.setattr(m,'_download',lambda *a,**k:pytest.fail('offline restore attempted a download'))
    monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:pytest.fail('offline restore attempted network access'))
    manifest=m.install_turbo_int8_model()
    assert manifest['repository']==m.REPOSITORY and manifest['revision']==m.REVISION
    assert manifest['license']=='MIT'
    assert manifest['semantics']['language_codes']==['ar','ja']
    assert manifest['semantics']['language_token_count']==2
    assert set(manifest['assets'])==set(values)
    for name,data in values.items():
        assert (root/name).read_bytes()==data
        assert (root/name).stat().st_ino==before[name]
        assert manifest['assets'][name]['sha256']==hashlib.sha256(data).hexdigest()
    raw=(root/'manifest.json').read_bytes()
    assert json.loads(raw)==manifest
    assert m.installed_turbo_int8_model()==manifest
    assert m.install_turbo_int8_model()==manifest
    assert (root/'manifest.json').read_bytes()==raw
    assert list(root.parent.glob('turbo*staging-*'))==[]


def test_missing_assets_low_disk_refuses_before_network(complete_offline_assets,monkeypatch):
    root,values=complete_offline_assets
    (root/'model.bin').unlink()
    before={p.name:(p.read_bytes(),p.stat().st_ino) for p in root.iterdir()}
    monkeypatch.setattr(m.shutil,'disk_usage',lambda p:type('Disk',(),{'free':4*1024**3-1})())
    monkeypatch.setattr(m,'_download',lambda *a,**k:pytest.fail('low disk reached a download'))
    monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:pytest.fail('low disk reached network access'))
    with pytest.raises(ValueError,match='4GiB'):m.install_turbo_int8_model()
    assert {p.name:(p.read_bytes(),p.stat().st_ino) for p in root.iterdir()}==before
    assert not (root/'manifest.json').exists()
    assert not (root/'model.bin').exists()
    assert list(root.parent.glob('turbo*staging-*'))==[]
