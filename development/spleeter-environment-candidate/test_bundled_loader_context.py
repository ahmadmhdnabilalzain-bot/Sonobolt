"""Frozen RED: wheel-owned bundled loader context; no real ldd/model execution.

Targets and every ELF sibling are genuine tiny physical files. Only the
read-only subprocess boundary is replaced. Existing TF tests are unchanged.
"""
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('_inventory_bundled_loader',
        HERE/'prepare_spleeter_runtime_inventory.py')
    subject = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(subject)
    prefix = tmp_path/'owned-runtime'
    folder = prefix/'lib/python3.11/site-packages/scipy.libs'
    folder.mkdir(parents=True)
    target = folder/'libgfortran-fixed.so.5.0.0'
    sibling = folder/'libquadmath-fixed.so.0.0.0'
    unused = folder/'libunused-fixed.so.1'
    for index,path in enumerate((target,sibling,unused)):
        path.write_bytes(b'\x7fELFsynthetic bounded shared object '+bytes([index]))
    (folder/'LICENSE.txt').write_text('Synthetic notice; inventory retains it separately.')
    monkeypatch.setattr(subject,'PREFIX',prefix)
    context = {'directory':str(folder),'target':subject.identity(target),
        'libraries':[subject.identity(path) for path in sorted((target,sibling,unused))]}
    calls,observed = [],[]
    original_identity = subject.identity
    def observe(path,expected=None):
        result = original_identity(path,expected)
        observed.append((str(path),deepcopy(expected),deepcopy(result)))
        return result
    monkeypatch.setattr(subject,'identity',observe)
    monkeypatch.setenv('LD_LIBRARY_PATH','/ambient/unreviewed:/other/global')
    ambient = os.environ['LD_LIBRARY_PATH']
    def run(arguments,**kwargs):
        calls.append((deepcopy(arguments),dict(kwargs['env'])))
        accepted = str(folder) in kwargs['env'].get('LD_LIBRARY_PATH','').split(':')
        text = ('libquadmath-fixed.so.0.0.0 => '+str(sibling)+' (0xabc)\n'
            if accepted else 'libquadmath-fixed.so.0.0.0 => not found\n')
        kwargs['stdout'].write(text.encode())
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(subject.subprocess,'run',run)
    return SimpleNamespace(subject=subject,prefix=prefix,folder=folder,target=target,
        sibling=sibling,unused=unused,context=context,calls=calls,observed=observed,
        run=run,monkeypatch=monkeypatch,ambient=ambient,tmp=tmp_path)


def query(h,context=None,arguments=None,**kwargs):
    return h.subject.command(arguments or ['/usr/bin/ldd',str(h.target)],
        bundled_context=h.context if context is None else context,**kwargs)


def test_target_derivation_freezes_every_original_elf_sibling(bundle):
    h=bundle
    actual=h.subject.bundled_loader_context(h.target)
    assert actual==h.context
    assert {Path(row['path']).name for row in actual['libraries']}=={
        h.target.name,h.sibling.name,h.unused.name}
    assert all(set(row)=={'path','bytes','sha256'} for row in actual['libraries'])
    assert os.environ['LD_LIBRARY_PATH']==h.ambient and not h.calls


def test_bundled_ldd_resolves_owned_sibling_without_ambient_or_global_change(bundle):
    h=bundle
    code,text=query(h)
    assert code==0 and 'not found' not in text and str(h.sibling) in text
    assert h.calls[0][1]['LD_LIBRARY_PATH']==str(h.folder)
    assert '/ambient/' not in repr(h.calls[0][1])
    assert os.environ['LD_LIBRARY_PATH']==h.ambient


def test_target_all_context_libraries_and_ldd_tool_checked_before_and_after(bundle):
    h=bundle
    query(h)
    for path in [h.target,h.sibling,h.unused,Path('/usr/bin/ldd').resolve()]:
        rows=[row for row in h.observed if Path(row[0])==path]
        assert rows,'original authority was not authenticated: '+str(path)
        assert any(row[1] is not None and row[1]['sha256']==row[2]['sha256'] for row in rows),(
            'authority lacks original post-query verification: '+str(path))


def test_bundled_and_framework_context_remain_two_exact_owned_directories(bundle):
    h=bundle
    tf=h.prefix/'lib/python3.11/site-packages/tensorflow';tf.mkdir()
    framework=tf/'libtensorflow_framework.so.2';framework.write_bytes(b'\x7fELFfixed synthetic framework')
    context={'directory':str(tf),'framework':h.subject.identity(framework)}
    code,text=query(h,library_context=context)
    assert code==0 and 'not found' not in text
    paths=h.calls[0][1]['LD_LIBRARY_PATH'].split(':')
    assert len(paths)==2 and set(paths)=={str(h.folder),str(tf)}
    assert os.environ['LD_LIBRARY_PATH']==h.ambient


@pytest.mark.parametrize('damage',[
    'target_hash','target_size','sibling_hash','unused_hash','missing_unused',
    'duplicate_sibling','wrong_directory','outside_directory','extra_schema',
    'target_not_member'])
def test_forged_or_incomplete_bundled_authority_denied_before_ldd(bundle,damage):
    h=bundle;context=deepcopy(h.context)
    if damage=='target_hash':context['target']['sha256']='0'*64
    elif damage=='target_size':context['target']['bytes']+=1
    elif damage in ('sibling_hash','unused_hash'):
        name=h.sibling.name if damage=='sibling_hash' else h.unused.name
        next(row for row in context['libraries'] if Path(row['path']).name==name)['sha256']='0'*64
    elif damage=='missing_unused':
        context['libraries']=[row for row in context['libraries'] if Path(row['path'])!=h.unused]
    elif damage=='duplicate_sibling':context['libraries'].append(deepcopy(context['libraries'][0]))
    elif damage=='wrong_directory':context['directory']=str(h.prefix)
    elif damage=='outside_directory':context['directory']=str(h.tmp/'scipy.libs')
    elif damage=='extra_schema':context['ambient_directory']='/ambient/unreviewed'
    else:context['target']=deepcopy(next(row for row in context['libraries'] if Path(row['path'])==h.sibling))
    with pytest.raises(ValueError):query(h,context)
    assert not h.calls and os.environ['LD_LIBRARY_PATH']==h.ambient


@pytest.mark.parametrize('arguments',[
    ['/usr/local/bin/python3.11','-c','pass'],
    ['/bin/echo','not-a-loader-query'],
    ['/usr/bin/ldd','--version'],
])
def test_context_cannot_be_used_for_runtime_or_unrelated_tool(bundle,arguments):
    h=bundle
    with pytest.raises(ValueError):query(h,arguments=arguments)
    assert not h.calls


@pytest.mark.parametrize('which',['target','sibling','unused'])
def test_original_context_file_mutation_during_ldd_fails_closed(bundle,which):
    h=bundle;target=getattr(h,which)
    def mutate(arguments,**kwargs):
        value=h.run(arguments,**kwargs)
        target.write_bytes(target.read_bytes()+b'changed during tool query')
        return value
    h.monkeypatch.setattr(h.subject.subprocess,'run',mutate)
    with pytest.raises(ValueError):query(h)
    assert len(h.calls)==1 and os.environ['LD_LIBRARY_PATH']==h.ambient


def test_tool_callback_cannot_rebase_original_bundled_expectations(bundle):
    h=bundle
    def rebase(arguments,**kwargs):
        value=h.run(arguments,**kwargs)
        h.unused.write_bytes(b'\x7fELFnew unreferenced authority')
        next(row for row in h.context['libraries'] if Path(row['path'])==h.unused).update(
            h.subject.identity(h.unused))
        return value
    h.monkeypatch.setattr(h.subject.subprocess,'run',rebase)
    with pytest.raises(ValueError):query(h)
    assert len(h.calls)==1


def test_new_elf_sibling_after_query_cannot_escape_closed_context_inventory(bundle):
    h=bundle
    def add(arguments,**kwargs):
        value=h.run(arguments,**kwargs)
        (h.folder/'libsurprise.so.1').write_bytes(b'\x7fELFunreviewed new member')
        return value
    h.monkeypatch.setattr(h.subject.subprocess,'run',add)
    with pytest.raises(ValueError):query(h)
    assert len(h.calls)==1


def test_linked_context_member_is_denied_before_readonly_tool(bundle):
    h=bundle
    (h.folder/'linked.so.1').symlink_to(h.unused)
    with pytest.raises(ValueError):query(h)
    assert not h.calls


def test_linked_selected_prefix_ancestor_is_denied(bundle):
    h=bundle;alias=h.tmp/'alias-runtime';alias.symlink_to(h.prefix,target_is_directory=True)
    h.subject.PREFIX=alias
    with pytest.raises(ValueError):query(h)
    assert not h.calls


def test_bounded_context_rejects_more_than_64_elf_files_before_tool(bundle):
    h=bundle
    for index in range(62):
        (h.folder/('libextra'+str(index)+'.so.1')).write_bytes(b'\x7fELFbounded count control')
    context=deepcopy(h.context)
    context['libraries']=[h.subject.identity(path) for path in sorted(h.folder.iterdir())
        if '.so' in path.name]
    assert len(context['libraries'])==65
    with pytest.raises(ValueError):query(h,context)
    assert not h.calls


def test_target_outside_selected_wheel_libs_gets_no_bundled_context(bundle):
    h=bundle;target=h.prefix/'bin/not-a-wheel-plugin.so';target.parent.mkdir()
    target.write_bytes(b'\x7fELFother selected prefix binary')
    assert h.subject.bundled_loader_context(target) is None
    assert not h.calls
