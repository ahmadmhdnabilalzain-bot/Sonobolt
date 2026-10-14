"""Inspect already CRC-verified metadata; never extracts or scores audio."""
import csv
import io
import json
from pathlib import Path

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014/range-metadata-v2')
print((ROOT/'_license_disclaimer.txt').read_text())
for name in ('_detailed_license.csv','ODAQ_results.csv'):
    text=(ROOT/name).read_text(encoding='utf-8-sig')
    dialect=csv.Sniffer().sniff(text[:8192],delimiters=',;\t')
    rows=list(csv.DictReader(io.StringIO(text),dialect=dialect))
    print(json.dumps({'file':name,'separator':dialect.delimiter,'fields':list(rows[0]),'rows':len(rows),
        'first_metadata_rows':rows[:4] if name.startswith('_') else
        [{key:value for key,value in row.items() if 'score' not in key.lower()} for row in rows[:4]]},indent=2))
    if name.startswith('_'):
        print(json.dumps({key:sorted(set(row[key] for row in rows)) for key in rows[0] if 'lic' in key.lower()},indent=2))
inventory=json.loads((ROOT/'RANGE-ACQUISITION.json').read_bytes())['entries']
print(json.dumps({'example_listening_audio':[item['name'] for item in inventory
    if 'ODAQ_listening_test' in item['name'] and item['name'].lower().endswith('.wav')][:15],
    'text_files':[item['name'] for item in inventory if item['name'].lower().endswith(('.csv','.txt','.json'))]},indent=2))
