"""Load byte-pinned existing private algorithms without copying their pipeline."""
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'src/djai/__init__.py').is_file())
_LOADED = None
_BOUND = None


def load():
    global _LOADED, _BOUND
    value = json.loads((HERE/'REUSE-PINS.json').read_bytes())
    rows = value['files']
    payloads = {}
    for row in rows:
        path = ROOT/row['path']
        if path.resolve() != path or path.is_symlink():
            raise ValueError('Pinned private source path is indirect.')
        with path.open('rb') as stream:
            raw = stream.read(row['bytes']+1)
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('Pinned private algorithm changed.')
        payloads[path.name] = (path, raw)
    if _LOADED is None:
        package = '_generated_intro_public_reuse'
        if any(n == package or n.startswith(package+'.') for n in sys.modules):
            raise ValueError('Private reuse namespace is already occupied.')
        for name in (package, package+'.next_engine'):
            shell = ModuleType(name); shell.__path__ = []
            sys.modules[name] = shell
        loaded = {}
        leaves = ('intro_contract','tempo_clock','generated_intro',
                  'next_engine.clock_plan','next_engine.component_deck',
                  'next_engine.render_pair','next_engine.customer_mix')
        try:
            for leaf in leaves:
                path, raw = payloads[leaf.rsplit('.',1)[-1]+'.py']
                module = ModuleType(package+'.'+leaf)
                module.__file__ = str(path)
                module.__package__ = module.__name__.rpartition('.')[0]
                sys.modules[module.__name__] = module
                exec(compile(raw,str(path),'exec'), module.__dict__)
                loaded[leaf.rsplit('.',1)[-1]] = module
        except BaseException:
            for name in list(sys.modules):
                if name == package or name.startswith(package+'.'):
                    del sys.modules[name]
            raise
        _LOADED = loaded
        _BOUND = _bindings(loaded)
    if _bindings(_LOADED) != _BOUND:
        raise ValueError('Pinned private numerical/helper bindings changed.')
    return _LOADED


def _bindings(modules):
    return tuple(getattr(modules[leaf],name) for leaf,name in (
        ('intro_contract','resolve_intro_window'),('intro_contract','_proof'),
        ('intro_contract','_verify'),('generated_intro','prepare_generated_intro'),
        ('clock_plan','build_connected_pair_clock'),('clock_plan','resolve_original_entry_window'),
        ('component_deck','pack_intro_components'),('component_deck','prepare_clock_asset'),
        ('render_pair','render_pair'),('customer_mix','_publish'),('customer_mix','_context_files')))
