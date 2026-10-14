import importlib.metadata as m,json
expected={'beat-this': '1.1.0', 'torch': '2.8.0+cpu', 'torchaudio': '2.8.0+cpu', 'numpy': '2.2.6', 'scipy': '1.15.3', 'librosa': '0.11.0', 'soundfile': '0.13.1', 'psutil': '7.2.2', 'soxr': '1.1.0', 'einops': '0.8.2', 'rotary-embedding-torch': '0.9.1', 'packaging': '26.3', 'filelock': '3.32.3', 'typing-extensions': '4.16.0', 'sympy': '1.14.0', 'networkx': '3.6.1', 'jinja2': '3.1.6', 'fsspec': '2026.7.0', 'audioread': '3.1.0', 'numba': '0.68.0', 'scikit-learn': '1.9.1', 'joblib': '1.6.0', 'decorator': '5.3.1', 'pooch': '1.9.0', 'lazy-loader': '0.6', 'msgpack': '1.2.3', 'cffi': '2.1.1', 'mpmath': '1.3.0', 'markupsafe': '3.0.3', 'llvmlite': '0.50.0', 'narwhals': '2.26.0', 'threadpoolctl': '3.7.0', 'cloudpickle': '3.1.2', 'platformdirs': '4.12.3', 'requests': '2.34.2', 'pycparser': '3.0', 'charset-normalizer': '3.5.2', 'idna': '3.20', 'urllib3': '2.8.0', 'certifi': '2026.7.22'}
actual={}
for name in expected:
 try:actual[name]=m.version(name)
 except m.PackageNotFoundError:actual[name]=None
print(json.dumps({'schema':'selected-forty-version-recheck-v1','expected':expected,'actual':actual,'mismatches':[name for name in expected if expected[name]!=actual[name]],'scope':'Version metadata only; no package import/build/install or full-file runtime admission.'},sort_keys=True))
