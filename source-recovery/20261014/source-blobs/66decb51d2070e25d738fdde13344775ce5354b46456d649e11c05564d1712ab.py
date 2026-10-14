"""Read-only compact receipt inspection; no project imports."""
from pathlib import Path
import json
import xml.etree.ElementTree as ET
import sys

for argument in sys.argv[1:]:
    target = Path(argument)
    paths = sorted(target.rglob('*')) if target.is_dir() else [target]
    for path in paths:
        if not path.is_file():
            continue
        if path.suffix == '.xml':
            root = ET.fromstring(path.read_bytes())
            cases = list(root.iter('testcase'))
            counts = {kind: sum(case.find(kind) is not None for case in cases)
                      for kind in ('failure', 'error', 'skipped')}
            times = [item.attrib.get('time') for item in root.iter('testsuite')]
            print(json.dumps({'path': str(path), 'cases': len(cases),
                              'outcomes': counts, 'suite_times': times}))
        elif path.name == 'result.json' or path.name.endswith('-guard.json'):
            row = json.loads(path.read_bytes())
            keys = ('status', 'returncode', 'elapsed_seconds',
                    'peak_process_tree_rss_mib', 'minimum_sampled_available_memory_mib',
                    'source_inventory_unchanged', 'limits')
            print(json.dumps({'path': str(path), **{key: row.get(key) for key in keys}}))
