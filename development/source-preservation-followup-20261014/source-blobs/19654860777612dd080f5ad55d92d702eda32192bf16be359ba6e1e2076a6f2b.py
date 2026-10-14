"""Read item-level provenance and trial names, without using quality scores."""
import csv
import json
from pathlib import Path
ROOT=Path('/tmp/djai-odaq-quality-reference-20261014/range-metadata-v2')
with (ROOT/'_detailed_license.csv').open(encoding='utf-8-sig',newline='') as stream:
    rows=list(csv.DictReader(stream,delimiter=';'))
print(json.dumps([{'name':row[''],'license':row['license']} for row in rows if row['license']],indent=2))
with (ROOT/'ODAQ_results.csv').open(encoding='utf-8-sig',newline='') as stream:
    results=list(csv.DictReader(stream))
print(json.dumps({'trials':sorted(set(row['item'] for row in results)),
    'conditions':sorted(set(row['condition'] for row in results)),
    'processes':sorted(set(row['process'] for row in results))},indent=2))
