"""Deterministic automatic near-tempo order for admitted source entries.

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
