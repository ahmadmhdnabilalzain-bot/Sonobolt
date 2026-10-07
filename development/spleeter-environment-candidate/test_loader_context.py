"""Inventory loader context only; the read-only subprocess boundary is fake.

No TensorFlow/package imports, real ldd invocation, downloads or inference.
"""
from copy import deepcopy
import hashlib
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def inventory(tmp_path,monkeypatch):
    path = ROOT/'development/spleeter-environment-candidate/prepare_spleeter_runtime_inventory.py'
    spec = importlib.util.spec_from_file_location('_inventory_loader_context_tests',path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    prefix = tmp_path/'runtime'; prefix.mkdir()
    folder = prefix/'lib/python3.11/site-packages/tensorflow'; folder.mkdir(parents=True)
    framework = folder/'libtensorflow_framework.so.2'
    framework.write_bytes(b'\x7fELFexplicit synthetic framework bytes')
    context = {'directory':str(folder),'framework':module.identity(framework)}
    monkeypatch.setattr(module,'PREFIX',prefix)
    calls = []
    def fake(arguments,**kwargs):
        calls.append((arguments,kwargs['env'].copy()))
        actual = kwargs['env'].get('LD_LIBRARY_PATH')
        text = ('libtensorflow_framework.so.2 => '+str(framework)+' (0xabc)\n'
                if actual == str(folder) else 'libtensorflow_framework.so.2 => not found\n')
        kwargs['stdout'].write(text.encode())
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(module.subprocess,'run',fake)
    monkeypatch.setenv('LD_LIBRARY_PATH','/ambient/unreviewed:/another/directory')
    return SimpleNamespace(module=module,context=context,framework=framework,calls=calls,
        fake=fake,monkeypatch=monkeypatch,tmp=tmp_path)


def test_plain_readonly_query_keeps_ambient_loader_path_excluded(inventory):
    h = inventory
    code,text = h.module.command(['/usr/bin/ldd','/synthetic/plugin.so'])
    assert code == 0 and 'not found' in text
    assert 'LD_LIBRARY_PATH' not in h.calls[0][1]
    assert os.environ['LD_LIBRARY_PATH'] == '/ambient/unreviewed:/another/directory'


def test_explicit_framework_context_resolves_plugin_without_global_env_change(inventory):
    h = inventory
    code,text = h.module.command(['/usr/bin/ldd','/synthetic/plugin.so'],library_context=h.context)
    assert code == 0 and 'not found' not in text
    assert str(h.framework) in text
    assert h.calls[0][1]['LD_LIBRARY_PATH'] == h.context['directory']
    assert os.environ['LD_LIBRARY_PATH'] == '/ambient/unreviewed:/another/directory'


@pytest.mark.parametrize('damage',['wrong_hash','wrong_size','wrong_directory','wrong_filename'])
def test_damaged_framework_authority_rejected_before_readonly_launch(inventory,damage):
    h = inventory; context = deepcopy(h.context)
    if damage == 'wrong_hash': context['framework']['sha256'] = '0'*64
    elif damage == 'wrong_size': context['framework']['bytes'] += 1
    elif damage == 'wrong_directory': context['directory'] = str(h.tmp)
    else: context['framework']['path'] = str(h.framework.parent/'libother.so')
    with pytest.raises(ValueError):
        h.module.command(['/usr/bin/ldd','/synthetic/plugin.so'],library_context=context)
    assert not h.calls


def test_loader_context_cannot_be_attached_to_python_or_arbitrary_tool(inventory):
    h = inventory
    with pytest.raises(ValueError):
        h.module.command(['/usr/local/bin/python3.11','-c','pass'],library_context=h.context)
    assert not h.calls


def test_framework_mutation_during_query_is_rejected_after_observation(inventory):
    h = inventory
    def mutate(arguments,**kwargs):
        result = h.fake(arguments,**kwargs)
        h.framework.write_bytes(b'\x7fELFreplaced framework')
        return result
    h.monkeypatch.setattr(h.module.subprocess,'run',mutate)
    with pytest.raises(ValueError):
        h.module.command(['/usr/bin/ldd','/synthetic/plugin.so'],library_context=h.context)
    assert len(h.calls) == 1


def test_framework_expectations_cannot_be_rebased_by_tool_callback(inventory):
    h = inventory
    def rebase(arguments,**kwargs):
        result = h.fake(arguments,**kwargs)
        h.framework.write_bytes(b'\x7fELFreplaced framework and rebased authority')
        h.context['framework'].update(h.module.identity(h.framework))
        return result
    h.monkeypatch.setattr(h.module.subprocess,'run',rebase)
    with pytest.raises(ValueError):
        h.module.command(['/usr/bin/ldd','/synthetic/plugin.so'],library_context=h.context)
    assert len(h.calls) == 1
