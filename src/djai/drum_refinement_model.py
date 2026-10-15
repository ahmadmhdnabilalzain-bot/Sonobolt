"""Explicit two-asset installation and offline, source-pinned DrumSep loading.

The administrator must install the exact reviewed mdxnet-infer package first.
No checkout, registry model resolver or package installer is used at inference.
Weight commercial licensing has not been established.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import gc
import importlib.metadata
import importlib.util
import inspect
from pathlib import Path
import tempfile
import urllib.request

from .cache import atomic_json
from .drum_refinement import _hold, _json_sha, _read_json, _regular, _reprove, _sha

MDX_REVISION = 'cb4779eedeca4f55ba498df8e234e2b5f4b90aaf'
MODEL_NAME = 'drumsep-5stem'
HEADS = ('kick', 'snare', 'toms', 'hh', 'cymbals')
MDX_PACKAGE_FILES = {'__about__.py': '13f13269dac23568c008a92bf88a51a148955055b2121913cae8427fa7d08559',
 '__init__.py': 'bafb14e094a5b830bbd744063a92d336fb80d1fd504e5635f375d3acbf92e29d',
 'checkpoint_catalog.py': '0cacf95382397c3d95ec132c7cfab74de1909fe8ac26967d27f53ff05df98524',
 'clean_api.py': 'c7a3dca9e9d9cf60e7b0fef437fce0335deacaa77376b9e1666e5079f0271877',
 'cli.py': 'f28187a6840fb09221156bd0060ea0655bb48157e4600bb23f9b10fcecc29831',
 'config.py': 'bfec12b0f68b0dce3cb460f45dd2ac17f96b276e374103ed0b938ffa17b6d3ea',
 'config/checkpoints.toml': 'f723b0ca2d2099cdc79a0dbdd3a7a06303fbba8da9dfcafb9882ac834d888799',
 'inference.py': 'ce32583ed13d09175e63c56e763efd4009f90b5eb6e56a75a4955947cc7fe789',
 'model.py': 'e7a71fe5c3291e8907cc7ac72a0ff78fe970330bb3a2cca90f34dee75c72a1c3',
 'utils/__init__.py': 'f654309b841371e5a9d1c62358c3781a485d894cfc732dfd40dd65f872aaf56a',
 'utils/cache.py': 'b831e6c9375170a10a305f5bb393dead0a81a62fdbc29713b0587e2ef55f2ef6',
 'utils/checkpoint.py': 'e37204f7b0098b29c3424aa0db304de3d7b7f33badf4ba33f2f962accf95836e',
 'utils/download.py': '587033c43ae3761559c2bd615c0236743a5c61b469be799a558bf2324c947db2',
 'utils/stems.py': '46240b937f23e6961092352f2034ab24786c7ab5f241183bd61ffcbc4d5c8840'}

FIVE_ASSETS = {'checkpoint': {'bytes': 437648758,
                'filename': 'drumsep_5stems_mdx23c_jarredou.ckpt',
                'sha256': '1f8e636fb674b88a52c8399fde9a4ebe2b72b065ca07eed4e03ab1c9f0bfb2e0',
                'url': 'https://huggingface.co/xavriley/source_separation_mirror/resolve/da6dc5af5458a296e04cbf52b97babced90eb908/drumsep_5stems_mdx23c_jarredou.ckpt'},
 'config': {'bytes': 1284,
            'filename': 'config_mdx23c_drumsep2025.yaml',
            'sha256': 'd2962f43d6682e8ea84e77fb50a2680e4641ba1749ee95f8ea6e96bba3278944',
            'url': 'https://huggingface.co/xavriley/source_separation_mirror/resolve/da6dc5af5458a296e04cbf52b97babced90eb908/config_mdx23c_drumsep2025.yaml'}}

FIVE_CONFIG = {'audio': {'chunk_size': 523776,
           'dim_f': 1024,
           'dim_t': 1024,
           'hop_length': 512,
           'min_mean_abs': 0.0,
           'n_fft': 2048,
           'num_channels': 2,
           'sample_rate': 44100},
 'inference': {'batch_size': 2,
               'dim_t': 512,
               'extension': 'flac',
               'normalize': False,
               'num_overlap': 4},
 'instruments': ['kick', 'snare', 'toms', 'hh', 'cymbals'],
 'model': {'act': 'gelu',
           'bottleneck_factor': 4,
           'growth': 128,
           'norm': 'InstanceNorm',
           'num_blocks_per_scale': 2,
           'num_channels': 128,
           'num_scales': 5,
           'num_subbands': 4,
           'scale': [2, 2]}}


def default_model_root():
    return Path.home()/'.cache'/'djai'/'models'/'drum-refinement-five-v1'


def installed_mdx_inventory():
    spec = importlib.util.find_spec('mdxnet_infer')
    if spec is None or spec.origin is None:
        raise ValueError('Install the reviewed mdxnet-infer cb4779 package administratively first.')
    root = Path(spec.origin).resolve(strict=True).parent
    files = {p.relative_to(root).as_posix(): p for p in root.rglob('*')
             if p.is_file() and p.suffix in ('.py', '.toml')}
    if set(files) != set(MDX_PACKAGE_FILES):
        raise ValueError('Installed MDX package must contain exactly the reviewed fourteen source leaves.')
    proofs = []
    for name, path in sorted(files.items()):
        proof = _hold(path)
        if proof['sha256'] != MDX_PACKAGE_FILES[name]:
            raise ValueError('Installed MDX source differs from reviewed cb4779 bytes: '+name)
        proofs.append(proof)
    return {'revision': MDX_REVISION, 'root': str(root),
            'installed_package_file_sha256': dict(MDX_PACKAGE_FILES), 'proofs': proofs}


def validate_config(document):
    if (not isinstance(document, dict)
            or document.get('audio') != FIVE_CONFIG['audio']
            or document.get('model') != FIVE_CONFIG['model']
            or document.get('inference') != FIVE_CONFIG['inference']
            or document.get('training', {}).get('instruments') != list(HEADS)
            or document['training'].get('target_instrument') is not None):
        raise ValueError('Exact paired five-head configuration and order are required.')
    return document


def tensor_state(package, is_tensor):
    if isinstance(package, dict) and 'state_dict' in package:
        package = package['state_dict']
    elif isinstance(package, dict) and 'model_state_dict' in package:
        package = package['model_state_dict']
    if (not isinstance(package, dict) or not package
            or not all(type(k) is str and is_tensor(v) for k, v in package.items())):
        raise ValueError('Only a safe tensor-only state dictionary is supported.')
    return package


def _runtime_versions():
    try:
        versions = {name: importlib.metadata.version(name)
                    for name in ('torch', 'numpy', 'PyYAML')}
    except importlib.metadata.PackageNotFoundError as error:
        raise ValueError('Explicitly install the reviewed CPU runtime before model installation.') from error
    if (versions['torch'] not in ('2.8.0', '2.8.0+cpu')
            or versions['numpy'] != '2.2.6' or versions['PyYAML'] != '6.0.2'):
        raise ValueError('Refinement supports the reviewed Torch2.8 CPU/NumPy2.2.6/PyYAML6.0.2 runtime.')
    return versions


def installed_drum_refinement_model(model_root=None):
    root = default_model_root() if model_root is None else Path(model_root).expanduser().absolute()
    if not (root/'manifest.json').exists():
        return None
    if root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError('Installed model directory is aliased.')
    manifest, manifest_proof = _read_json(root/'manifest.json')
    inventory = installed_mdx_inventory()
    versions = _runtime_versions()
    if (manifest.get('schema') != 'installed-drum-refinement-model-v1'
            or manifest.get('name') != MODEL_NAME or manifest.get('assets') != FIVE_ASSETS
            or manifest.get('configuration') != FIVE_CONFIG
            or manifest.get('mdx_revision') != MDX_REVISION
            or manifest.get('installed_MDX_source_sha256') != MDX_PACKAGE_FILES
            or manifest.get('commercial_weight_rights_established') is not False
            or manifest.get('runtime') != versions):
        raise ValueError('Installed refinement manifest differs from the fixed model contract.')
    proofs = [manifest_proof, *inventory['proofs']]
    for expected in FIVE_ASSETS.values():
        path = _regular(root/expected['filename'])
        proof = _hold(path)
        if proof['physical'][2] != expected['bytes'] or proof['sha256'] != expected['sha256']:
            raise ValueError('Installed paired model asset differs; inference never repairs it.')
        proofs.append(proof)
    import yaml
    validate_config(yaml.safe_load((root/FIVE_ASSETS['config']['filename']).read_bytes()))
    for proof in proofs:
        _reprove(proof)
    return {'schema': 'offline-drum-refinement-admission-v1', 'model_root': str(root),
            'manifest': manifest, 'manifest_sha256': manifest_proof['sha256'],
            'installed_mdx': inventory, 'files': proofs,
            'recipe': {'sample_rate_hz': 44100, 'channels': 2, 'head_order': list(HEADS),
                       'device': 'cpu', 'dtype': 'float32', 'CPU_threads': 2,
                       'batch_size': 1, 'overlap': 4, 'normalization': False,
                       'paired_config_batch_size': 2, 'unsafe_pickle_fallback': False},
            'commercial_weight_rights_established': False}


def verify_model_admission(admission):
    for proof in admission['files']:
        _reprove(proof)
    if installed_drum_refinement_model(admission['model_root']) != admission:
        raise ValueError('Offline model/source/runtime admission changed.')


def install_drum_refinement_model(model_root=None):
    """Explicit install only: two fixed assets, no package/model registry fallback."""
    root = default_model_root() if model_root is None else Path(model_root).expanduser().absolute()
    inventory = installed_mdx_inventory()
    versions = _runtime_versions()
    try:
        existing = installed_drum_refinement_model(root)
    except (OSError, ValueError):
        existing = None
    if existing is not None:
        return existing['manifest']
    root.mkdir(parents=True, exist_ok=True)
    if root.resolve(strict=True) != root:
        raise ValueError('Refuse installation through an aliased model directory.')
    for item in FIVE_ASSETS.values():
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=root, suffix='.download', delete=False) as stream:
                temporary = Path(stream.name)
                count = 0
                with urllib.request.urlopen(item['url'], timeout=120) as response:
                    for chunk in iter(lambda: response.read(1024*1024), b''):
                        count += len(chunk)
                        if count > item['bytes']:
                            raise ValueError('Fixed refinement asset exceeds its exact byte bound.')
                        stream.write(chunk)
            if count != item['bytes'] or _sha(temporary) != item['sha256']:
                raise ValueError('Fixed refinement asset length or SHA256 differs.')
            temporary.replace(root/item['filename'])
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
    import yaml
    validate_config(yaml.safe_load((root/FIVE_ASSETS['config']['filename']).read_bytes()))
    current_inventory = installed_mdx_inventory()
    if current_inventory != inventory:
        raise ValueError('MDX installation changed during explicit model acquisition.')
    manifest = {'schema': 'installed-drum-refinement-model-v1', 'name': MODEL_NAME,
                'assets': FIVE_ASSETS, 'configuration': FIVE_CONFIG,
                'mdx_revision': MDX_REVISION, 'installed_MDX_source_sha256': MDX_PACKAGE_FILES,
                'runtime': versions, 'installed_at': datetime.now(timezone.utc).isoformat(),
                'weight_license': 'Not established; research use does not grant commercial rights.',
                'commercial_weight_rights_established': False}
    atomic_json(root/'manifest.json', manifest)
    installed_drum_refinement_model(root)
    return manifest


@contextmanager
def load_drum_refinement_model(model_root=None):
    """Yield one ready CPU FP32 session with a strict, offline two-asset load."""
    admission = installed_drum_refinement_model(model_root)
    if admission is None:
        raise ValueError('Run install-drum-refinement-model explicitly; inference never downloads.')
    import torch
    import yaml
    from mdxnet_infer import MDX23CInference, MDXNetSession
    from mdxnet_infer.config import MDX23CConfig
    package_root = Path(admission['installed_mdx']['root'])
    for cls in (MDX23CInference, MDXNetSession, MDX23CConfig):
        if not Path(inspect.getfile(cls)).resolve().is_relative_to(package_root):
            raise ValueError('Actual imported MDX class is outside the reviewed installation.')
    root = Path(admission['model_root'])
    config = MDX23CConfig.from_mapping(validate_config(
        yaml.safe_load((root/FIVE_ASSETS['config']['filename']).read_bytes())))
    engine = MDX23CInference(config=config, device='cpu', model_name=MODEL_NAME)
    session = None
    try:
        torch.set_num_threads(2)
        package = torch.load(root/FIVE_ASSETS['checkpoint']['filename'], map_location='cpu',
                             weights_only=True, mmap=True)
        state = tensor_state(package, lambda value: isinstance(value, torch.Tensor))
        engine.model.load_state_dict(state, strict=True)
        del state, package
        gc.collect()
        engine.model.float().cpu().eval()
        if (tuple(engine.stem_names) != HEADS
                or any(p.device.type != 'cpu' or p.dtype != torch.float32
                       for p in engine.model.parameters())):
            raise ValueError('Loaded model must be exact five-head CPU FP32.')
        session = MDXNetSession(model=engine, model_name=MODEL_NAME, device='cpu', progress=False)
        session.load()
        if session.status != 'ready' or session.model_name != MODEL_NAME:
            raise ValueError('The exact offline five-head session is not ready.')
        verify_model_admission(admission)
        yield session, admission
    finally:
        if session is not None:
            session.close()
        del session, engine
        gc.collect()
    verify_model_admission(admission)
