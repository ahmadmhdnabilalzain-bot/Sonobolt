from pathlib import Path
import json
r=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/CI-0B486-independent-review')
for name in ['cpu-torch-verification','base-verification-ubuntu-24.04','adjacent-set-library_sixteen']:
 d=r/name;print(name)
 print([p.relative_to(d).as_posix() for p in d.rglob('*') if p.is_file() and (p.suffix=='.xml' or p.name in ['selected-inputs.json','runtime.json','CURRENT-EPOCH.json','source-admission.json'] or ('current' in p.name.lower() and p.suffix=='.json'))][:30])
 print('d1 witnesses',[p.relative_to(d).as_posix() for p in d.rglob('*.json') if p.stat().st_size<4_000_000 and 'd1c8db06d28a73fa5b964939f48ef3bc096eb284b18ffe460a57052dad005175' in p.read_text(errors='replace')][:10])