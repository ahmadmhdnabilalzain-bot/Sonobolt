"""Source-only automatic ordering successor, no target execution."""
import ast,shutil
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI')
B=R/'.runtime/customer-readiness-next-step/natural-production-kernels-first-connected-retained-refusal-successor/packet/src/djai/prepared_set'
O=R/'.runtime/customer-readiness-next-step/natural-automatic-order-preparation'
assert not O.exists();P=O/'proposed/src/djai/prepared_set';P.mkdir(parents=True)
for name in ('natural_program.py','natural_render_contract.py'):
 shutil.copyfile(B/name,P/name);(O/'originals').mkdir(exist_ok=True);shutil.copyfile(B/name,O/'originals'/name)
text='''"""Deterministic automatic near-tempo order for admitted source entries.

Ascending exact tempo minimizes each necessary one-dimensional tempo-gap
crossing. A disconnected gap remains unsupported when every track is required.
This orders already admitted sources; it grants no musical-role qualification,
harmonic/energy preference or ability to bridge a distant tempo.
"""
from fractions import Fraction
from . import intro_contract as C


def tempo_order(request, entries):
    before=C._buffer([request,entries]);tracks=request['tracks']
    ids=[row['track_id'] for row in tracks]
    if (not 2<=len(ids)<=20 or len(set(ids))!=len(ids) or len(entries)!=len(ids)
            or [row['track_id'] for row in entries]!=ids):
        raise ValueError('Original request and selected source identities/order differ.')
    ranked=[]
    for track,entry in zip(tracks,entries):
        source={key:track['source_'+key] for key in ('path','bytes','sha256')}
        if entry['source_reference']!=source:
            raise ValueError('Automatic order cannot substitute another uploaded source.')
        ratio=entry['native_bpm_rational']
        if (type(ratio) is not list or len(ratio)!=2
                or any(type(v) is not int or v<=0 for v in ratio)):
            raise ValueError('Exact finite estimated native tempo required.')
        tempo=Fraction(*ratio)
        if not 30<=tempo<=400:raise ValueError('Estimated tempo is outside the existing clock range.')
        ranked.append((tempo,entry['track_id'],entry))
    ranked.sort(key=lambda row:(row[0],row[1]))
    if C._buffer([request,entries])!=before:raise ValueError('Original ordering inputs changed.')
    return [row[2] for row in ranked]
'''
(P/'natural_order.py').write_text(text,encoding='utf-8',newline='\n')
p=P/'natural_program.py';text=p.read_text()
text=text.replace("    original=C._buffer([request,entries,backend_reference]); n=len(entries)","    original=C._buffer([request,entries,backend_reference]); original_entries=entries; n=len(entries)")
old="    ids=[t['track_id'] for t in request['tracks']]\n    if ids!=[e['track_id'] for e in entries] or len(set(ids))!=n:\n        raise ValueError('Original uploaded order differs from selected natural entries.')"
new="    from .natural_order import tempo_order\n    entries=tempo_order(request,entries)\n    ids=[entry['track_id'] for entry in entries]"
assert text.count(old)==1;text=text.replace(old,new)
text=text.replace("    if C._buffer([request,entries,backend_reference])!=original:","    if C._buffer([request,original_entries,backend_reference])!=original:")
text=text.replace("'allocation_policy':'earliest_original_bar_then_shortest_occurrence_bar_advance_v1',","'allocation_policy':'earliest_original_bar_then_shortest_occurrence_bar_advance_v1',\n        'ordering_policy':'ascending_exact_native_tempo_then_track_identity_v1',")
p.write_text(text,encoding='utf-8',newline='\n')
p=P/'natural_render_contract.py';text=p.read_text()
old="    if (program.get('schema') != 'natural-exact-set-program-v1'"
assert text.count(old)==1;text=text.replace(old,"    from .natural_order import tempo_order\n    expected_order=[entry['track_id'] for entry in tempo_order(request,entries)]\n"+old)
text=text.replace("or program.get('ordered_track_ids') != [t['track_id'] for t in tracks]","or program.get('ordered_track_ids') != expected_order\n            or program.get('ordering_policy')!='ascending_exact_native_tempo_then_track_identity_v1'")
old="    original_order = sorted(originals, key=lambda e: e['output_start_frame'])"
assert text.count(old)==1;text=text.replace(old,old+"\n    if [event['logical_track_id'] for event in original_order]!=expected_order:\n        raise ValueError('Actual original occurrences differ from the automatic source-bound order.')")
p.write_text(text,encoding='utf-8',newline='\n')
for p in P.glob('*.py'):compile(ast.parse(p.read_text()),str(p),'exec')
print('Held automatic-order source only')
