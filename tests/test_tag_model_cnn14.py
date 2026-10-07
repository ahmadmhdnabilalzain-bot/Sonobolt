import json
from types import SimpleNamespace
import numpy as np
import pytest
import torch
from djai import tag_model_cnn14 as model
from djai.cache import file_hash


def test_missing_model_does_not_acquire(monkeypatch,tmp_path):
    monkeypatch.setattr(model,'MODEL_ROOT',tmp_path)
    monkeypatch.setattr(model.urllib.request,'urlopen',lambda *a,**k:pytest.fail('implicit network'))
    assert model.installed_tag_model_cnn14() is None
    with pytest.raises(ValueError,match='explicitly'):model.Cnn14Inference()


def test_asset_tampering_rejected(tmp_path,monkeypatch):
    monkeypatch.setattr(model,'MODEL_ROOT',tmp_path)
    monkeypatch.setattr(model,'BYTES',3)
    assets={}
    for name in model.ASSETS:
        path=tmp_path/name;path.write_bytes(b'abc')
        assets[name]={'bytes':3,'sha256':file_hash(path)}
    (tmp_path/'manifest.json').write_text(json.dumps({'checkpoint_publisher_md5':model.MD5,'classes':527,'assets':assets}))
    assert model.installed_tag_model_cnn14()
    (tmp_path/'labels.csv').write_bytes(b'xyz')
    with pytest.raises(ValueError,match='integrity'):model.installed_tag_model_cnn14()


def test_layout_requires_all_six_double_blocks():
    class Auto(dict):
        def __contains__(self,key):return True
        def __getitem__(self,key):
            if key=='spectrogram_extractor.stft.conv_real.weight' or key=='spectrogram_extractor.stft.conv_imag.weight':shape=(513,1,1024)
            elif key=='logmel_extractor.melW':shape=(513,64)
            elif key.startswith('fc1'):shape=(2048,2048) if key.endswith('weight') else (2048,)
            elif key.startswith('fc_audioset'):shape=(527,2048) if key.endswith('weight') else (527,)
            elif key.startswith('bn0'):shape=(64,)
            else:
                index=int(key[len('conv_block')]);width=2**(index+5)
                if '.conv' in key:shape=(width,1 if index==1 and '.conv1' in key else width//2 if '.conv1' in key else width,3,3)
                else:shape=(width,)
            return SimpleNamespace(shape=shape)
    expected=model.validate_state(Auto())
    assert expected['conv_block6.conv2.weight']==(2048,2048,3,3)
    broken={k:SimpleNamespace(shape=s) for k,s in expected.items()}
    broken['fc1.weight']=SimpleNamespace(shape=(512,512))
    with pytest.raises(ValueError,match='fc1'):model.validate_state(broken)
    del broken['fc1.weight']
    with pytest.raises(ValueError):model.validate_state(broken)


def test_functional_block_matches_eval_modules():
    torch.manual_seed(71)
    a=torch.nn.Conv2d(1,3,3,padding=1,bias=False)
    b=torch.nn.BatchNorm2d(3)
    c=torch.nn.Conv2d(3,3,3,padding=1,bias=False)
    d=torch.nn.BatchNorm2d(3)
    b.eval();d.eval()
    state={}
    for prefix,module in [('conv1',a),('bn1',b),('conv2',c),('bn2',d)]:
        state.update({'block.'+prefix+'.'+key:value for key,value in module.state_dict().items()})
    x=torch.randn(1,1,12,10)
    for pool in (1,2):
        expected=torch.nn.functional.avg_pool2d(torch.relu(d(c(torch.relu(b(a(x)))))),pool)
        torch.testing.assert_close(model.conv_block(x,state,'block',pool),expected)


@pytest.mark.parametrize('audio',[np.zeros(1024),np.zeros(320001),np.zeros((32000,2)),np.full(32000,np.nan)])
def test_invalid_waveform_no_fallback(audio):
    instance=object.__new__(model.Cnn14Inference);instance.state={}
    with pytest.raises(ValueError,match='finite mono'):instance(audio)
