"""Preserve and stage the public verifier's genuine two-upload queue contract."""
from pathlib import Path
import hashlib
import ast

root=Path(r'C:\Users\Opera\Projects\DJAI')
original=root/'scripts/verify_autonomous_mix.py'
raw=original.read_bytes()
folder=root/'.runtime/public-queue-validator-successor'
folder.mkdir(exist_ok=False)
(folder/'ORIGINAL.py').write_bytes(raw)
text=raw.decode('utf-8')
old='    from djai.automatic_analysis import POLICY, BRANCHES\n'
assert text.count(old)==1
text=text.replace(old,'    from djai.automatic_analysis import POLICY, BRANCHES, PAIR_QUEUE_POLICY\n')
old="        assert record['limits']['remaining_tracks'] == len(tracks)-index-1\n"
assert text.count(old)==1
new="""        if len(tracks) == 2:
            assert record['scheduling_policy'] == PAIR_QUEUE_POLICY
            assert record['limits']['collection_size'] == 2
            assert record['upload_slot'] == index
            assert all(branch['queue_terminal'] is True
                       and type(branch['admission_attempts']) is int
                       and 0 <= branch['admission_attempts'] <= 2*len(BRANCHES)+1
                       and type(branch['worker_attempts']) is int
                       and branch['worker_attempts'] in (0, 1)
                       for branch in record['branches'])
        else:
            assert record['limits']['remaining_tracks'] == len(tracks)-index-1
"""
text=text.replace(old,new)
body=text.encode('utf-8')
ast.parse(body)
(folder/'verify_autonomous_mix.py').write_bytes(body)
assert original.read_bytes()==raw
print('original',len(raw),hashlib.sha256(raw).hexdigest())
print('successor',len(body),hashlib.sha256(body).hexdigest())
print('scope: inactive source-only; no test or target import')
