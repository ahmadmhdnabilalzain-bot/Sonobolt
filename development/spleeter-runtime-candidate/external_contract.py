"""Verified-file extension seam for the isolated runtime manifest.

Explicit external files enlarge the verified dependency scope without claiming
that all operating-system or dynamically loaded dependencies were discovered.
"""
from copy import deepcopy
import importlib.util
from pathlib import Path

SCOPE = 'explicit-reviewed-files; operating-system-dependencies-not-exhaustive'
ROLES = ('base-interpreter', 'stdlib', 'native-library')


def validate_external_assets(runtime, *, runtime_root, model_root,
                             file_identity=None, path_check=None, canonical_json=None):
    """Return frozen physical identities for the declared external files.

The legacy v1 manifest with none of the new closure fields stays compatible.
An enlarged manifest must retain all its external fields, exact scope and three
roles, absolute unaliased regular files outside both owned trees, unique paths
and physical file identities, original integer bytes and SHA-256. Only declared
stdlib files may have zero bytes; interpreters/native libraries remain nonempty.
No filesystem mutation, imports from the runtime, or process launch is allowed.
"""
    # Reuse the original standard-library identity helpers; neither route imports
    # project audio or code from the selected external runtime.
    if file_identity is None or path_check is None or canonical_json is None:
        spec = importlib.util.spec_from_file_location('_spleeter_external_identity_helpers',
            Path(__file__).with_name('runtime_candidate.py'))
        helpers = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helpers)
        file_identity, path_check, canonical_json = helpers._file, helpers._path, helpers._json
    try:
        if not isinstance(runtime,dict):
            raise ValueError('Runtime manifest must be an object.')
        original = canonical_json(runtime)
        frozen = deepcopy(runtime)
        fields = {'external_assets','external_scope','wheel_provenance'}
        present = fields.intersection(frozen)
        if not present:
            return []
        if present != fields or frozen['external_scope'] != SCOPE:
            raise ValueError('Extended runtime has an incomplete or unsupported dependency scope.')
        provenance = frozen['wheel_provenance']
        if (not isinstance(provenance,dict)
                or provenance.get('schema') != 'djai.spleeter-wheelhouse.v1'
                or provenance.get('packages') != frozen.get('packages')
                or not isinstance(provenance.get('wheels'),dict) or not provenance['wheels']):
            raise ValueError('Extended runtime lacks retained wheel provenance.')
        # This receipt is already verified by the environment producer. Retain
        # its origin and hash structure; do not infer wheel authenticity here.
        import re
        def digest(value):
            if not isinstance(value,str) or re.fullmatch('[0-9a-f]{64}',value) is None:
                raise ValueError('Invalid original SHA-256 dependency identity.')
        digest(provenance.get('report_sha256'))
        for name,row in provenance['wheels'].items():
            if (not isinstance(name,str) or '/' in name or '\\' in name or not name.endswith('.whl')
                    or not isinstance(row,dict) or type(row.get('bytes')) is not int or row['bytes'] <= 0
                    or not isinstance(row.get('name'),str) or not row['name']
                    or not isinstance(row.get('version'),str) or not row['version']
                    or not isinstance(row.get('url'),str) or not row['url'].startswith('https://files.pythonhosted.org/')):
                raise ValueError('Retained wheel origin/identity structure is invalid.')
            digest(row.get('sha256'))
        roots = (path_check(runtime_root,directory=True),path_check(model_root,directory=True))
        assets = frozen['external_assets']
        if not isinstance(assets,list) or not assets:
            raise ValueError('Declared external dependency inventory is absent.')
        paths,physical,roles,identities = set(),set(),set(),[]
        for row in assets:
            if (not isinstance(row,dict) or row.get('role') not in ROLES
                    or not isinstance(row.get('path'),str) or not Path(row['path']).is_absolute()
                    or type(row.get('bytes')) is not int or row['bytes'] < 0
                    or row['bytes'] == 0 and row['role'] != 'stdlib'):
                raise ValueError('External dependency row has an invalid path, role or byte count.')
            digest(row.get('sha256'))
            path = path_check(row['path'])
            if (str(path) != row['path'] or path in paths
                    or any(path.is_relative_to(root) for root in roots)):
                raise ValueError('External dependency is aliased, duplicated or inside an owned tree.')
            stat = path.stat()
            key = (stat.st_dev,stat.st_ino)
            if key in physical:
                raise ValueError('External dependency inventory aliases the same physical file.')
            identities.append(file_identity(path,row))
            paths.add(path); physical.add(key); roles.add(row['role'])
        if roles != set(ROLES):
            raise ValueError('Declared external dependency categories are incomplete.')
        if canonical_json(runtime) != original:
            raise ValueError('Runtime dependency expectations changed during verification.')
        for row in identities:
            file_identity(row['path'],row)
        return identities
    except (OSError,TypeError,KeyError) as error:
        raise ValueError('Cannot verify original external runtime dependencies: '+str(error)) from error
