"""Pinned all-set implementation with one original-owner return derivative."""
from copy import deepcopy
import hashlib
from importlib import import_module
import json
from pathlib import Path
import sys
from types import ModuleType
from . import authority as a

_MODULES=None
_BOUND=None


def load():
    global _MODULES,_BOUND
    pins,proof=a.read(a.reference(a.HERE/'CURRENT-LIBRARY-PINS.json'))
    for row in pins['files']:
        a.prove({**row,'path':str(a.ROOT/row['path'])})
    if _MODULES is None:
        name='_adjacent_set_bridge_library'
        if any(k==name or k.startswith(name+'.') for k in sys.modules):
            raise ValueError('All-set bridge library namespace occupied.')
        path=a.ROOT/'development/adjacent-tempo-set-performance-candidate'
        package=ModuleType(name);package.__path__=[str(a.HERE),str(path)];sys.modules[name]=package
        original=import_module(name+'.reuse')
        modules=dict(original.load())
        for key in ('set_clock','component_deck','render_set'):
            modules[key]=import_module(name+'.next_engine.'+key)
        modules['word_clock']=import_module(name+'.word_clock')
        source=a.HERE/'library_pipeline.py';body=source.read_bytes()
        pipeline=ModuleType(name+'.pipeline');pipeline.__file__=str(source);pipeline.__package__=name
        sys.modules[pipeline.__name__]=pipeline
        exec(compile(body,str(source),'exec'),pipeline.__dict__)
        modules['pipeline']=pipeline;_MODULES=modules;_BOUND=_bindings(modules)
    if _bindings(_MODULES)!=_BOUND:raise ValueError('Original all-set bridge callable changed.')
    a.prove(proof)
    return _MODULES


def _bindings(modules):
    return tuple(getattr(modules[role],name) for role,name in (
        ('pipeline','create_set_mix'),('set_clock','build_set_clock'),
        ('component_deck','prepare_clock_asset'),('render_set','render_set'),
        ('word_clock','observe'),('word_clock','require_safe')))


def create_set_mix(*args,**kwargs):
    if kwargs.pop('_return_transport_owners',False) is not True:
        raise ValueError('Private worker requires original publication owners.')
    result,wave,journal=load()['pipeline'].create_set_mix(*args,**kwargs,_return_transport_owners=True)
    original=journal['physical']
    manifest={'path':journal['path'],'identity':deepcopy(original[:3]),
        'nlink':original[3],'parents':deepcopy(original[-1])}
    return result,deepcopy(wave),manifest


def observe(*args,**kwargs):return load()['word_clock'].observe(*args,**kwargs)
def require_safe(value):return load()['word_clock'].require_safe(value)
