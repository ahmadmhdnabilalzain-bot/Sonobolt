import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
paths = [
 'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json',
 'development/pyin-production-ci-candidate/CURRENT-SOURCE-ASSOCIATION.json',
 'development/pyin-production-ci-candidate/CONTROL-SOURCE-ORIGIN.json',
 'development/pyin-production-ci-candidate/POLICY.json',
 'development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json',
 'development/automatic-discovery-proof-reuse-canonical-controls/SOURCE-FREEZE.json',
 'development/discovery-current-ci-candidate/CANONICAL-EPOCH-TEMPLATE.json',
 'development/ci-connected-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json',
 'development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json',
]
for path in paths:
    value = json.loads((ROOT/path).read_bytes())
    print(path)
    for key, item in value.items():
        if isinstance(item, list):
            print(' ', key, 'list', len(item), 'first=', str(item[:1])[:260])
        elif isinstance(item, dict):
            print(' ', key, 'dict', len(item), 'keys=', str(list(item))[:240])
        else:
            print(' ', key, str(item)[:300])
    if path.endswith('/PUBLICATION-MANIFEST.json'):
        for name in ('packet_files', 'published_metadata'):
            print(name, [r['path'] for r in value[name]])
