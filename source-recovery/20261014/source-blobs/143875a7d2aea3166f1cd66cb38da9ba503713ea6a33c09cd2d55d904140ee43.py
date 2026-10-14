"""Literal v3 dependencies in an isolated namespace; no canonical rebinding."""
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
_LOADED=None
_BOUND=None


def load():
    global _LOADED,_BOUND
    pins=json.loads((HERE/'REUSE-PINS.json').read_bytes())['files']
    payloads={}
    for row in pins:
        path=ROOT/row['path'];body=path.read_bytes()
        if path.resolve()!=path or path.is_symlink() or (len(body),hashlib.sha256(body).hexdigest())!=(row['bytes'],row['sha256']):
            raise ValueError('Original reusable v3 source changed.')
        payloads[row['role']]=(path,body)
    if _LOADED is None:
        package='_adjacent_set_literal_v3'
        if any(k==package or k.startswith(package+'.') for k in sys.modules):
            raise ValueError('Set literal namespace already occupied.')
        for name in (package,package+'.next_engine'):
            shell=ModuleType(name);shell.__path__=[];sys.modules[name]=shell
        result={}
        try:
            for role,leaf in [('intro_contract','intro_contract'),('tempo_clock','tempo_clock'),
                    ('generated_intro','generated_intro'),('base_clock','next_engine.clock_plan'),
                    ('authority','authority')]:
                path,body=payloads[role];module=ModuleType(package+'.'+leaf)
                module.__file__=str(path);module.__package__=module.__name__.rpartition('.')[0]
                sys.modules[module.__name__]=module
                exec(compile(body,str(path),'exec'),module.__dict__);result[role]=module
            # The component derivative's unchanged relative dependencies resolve
            # to these exact original module objects, never canonical objects.
            own=__package__
            for role in ('intro_contract','tempo_clock','generated_intro'):
                if own+'.'+role in sys.modules:raise ValueError('Set dependency alias occupied.')
                sys.modules[own+'.'+role]=result[role]
            _LOADED=result;_BOUND=_bindings(result)
        except BaseException:
            for key in list(sys.modules):
                if key==package or key.startswith(package+'.'):sys.modules.pop(key,None)
            raise
    if _bindings(_LOADED)!=_BOUND:raise ValueError('Original v3 callable bindings changed.')
    return _LOADED


def _bindings(modules):
    return tuple(getattr(modules[role],name) for role,name in [
        ('intro_contract','resolve_intro_window'),('intro_contract','_proof'),
        ('tempo_clock','_clock_profile'),('tempo_clock','_ramp'),('tempo_clock','_event'),
        ('generated_intro','prepare_generated_intro'),('base_clock','resolve_original_entry_window'),
        ('base_clock','_qualified_outgoing'),('authority','publish'),('authority','prove')])


def source_epoch():
    a=load()['authority'];value,origin=a.read(a.reference(HERE/'CURRENT-SOURCE-ORIGIN.json'))
    actual=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    tests=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    if (value.get('schema')!='adjacent-current-source-origin-v1'
            or value.get('status')!='admitted_current_source_only'
            or value.get('production_activation') is not False
            or len(actual)!=128 or actual!=value['production_source_members']
            or len(tests)!=127 or tests!=value['permanent_test_members']):
        raise ValueError('Set current whole source/test membership changed.')
    rows=value['files'];seen=set();proofs=[origin]
    for r in rows:
        spelling=r['path'];relative=Path(spelling)
        if (type(r) is not dict or set(r)!={'path','bytes','sha256'}
                or type(spelling) is not str or relative.is_absolute() or relative.drive
                or '..' in relative.parts or relative.as_posix()!=spelling or spelling in seen):
            raise ValueError('Set current source row is not one repository-relative original.')
        seen.add(spelling);proofs.append(a.prove({**r,'path':str(ROOT/relative)}))
    if not set(actual+tests)<=seen:raise ValueError('Set current whole epoch omits a source/test leaf.')
    a.verify(proofs)
    if (actual!=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
            or tests!=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))):
        raise ValueError('Set current membership changed during admission.')
    return proofs
