import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[3]
audit = Path(__file__).resolve().parent
collection = (audit / 'collection.txt').read_text(encoding='utf-8-sig')
nodes = [line.strip() for line in collection.splitlines() if line.startswith('tests/') and '::' in line]
output = (root / '.runtime/verification/guarded-88cbf536cab045ea80f12f7aac062c1e/stdout.txt').read_text()
symbols = ''
rows = []
for line in output.splitlines():
    match = re.fullmatch(r'([.FEsxX]+)(?:\s+\[\s*(\d+)%\])?', line)
    if not match:
        raise ValueError(f'Unrecognized progress line: {line!r}')
    symbols += match.group(1)
    percent = int(match.group(2)) if match.group(2) is not None else None
    observed = int(len(symbols) * 100 / len(nodes))
    rows.append({'cumulative_outcomes': len(symbols), 'reported_percent': percent,
                 'calculated_percent': observed, 'matches': percent is None or observed == percent})
if not all(row['matches'] for row in rows):
    raise ValueError('Collection denominator and progress percentages disagree')
failed = [{'ordinal': i + 1, 'nodeid': nodes[i]} for i, symbol in enumerate(symbols) if symbol == 'F']
result = {'collected_count': len(nodes), 'observed_outcomes': len(symbols),
          'passed_symbols': symbols.count('.'), 'failed_symbols': symbols.count('F'),
          'percentage_validation': rows, 'inferred_failed_nodes': failed,
          'uncertainty': 'Node association assumes unchanged collection order and one progress symbol per test; first inferred failure will be rerun explicitly. Original full run timed out before failure summaries.'}
(audit / 'INFERRED-FAILURES.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, indent=2))
