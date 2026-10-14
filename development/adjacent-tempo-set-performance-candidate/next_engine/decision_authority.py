"""One original set decision and contradiction-rejecting original proof union."""
from copy import deepcopy
from .set_clock import build_set_clock,C


def unique_original_proofs(rows):
    """Compare original rows before any current-path proof; never choose a later row."""
    unique={}
    for row in rows:
        previous=unique.get(row['path'])
        if previous is not None and C._buffer(previous)!=C._buffer(row):
            raise ValueError('Repeated set dependency contradicts its original authority.')
        if previous is None:unique[row['path']]=deepcopy(row)
    # Original physical tuples cross JSON as arrays. Restore only that wire
    # shape for the unchanged tuple-checking proof routine, without any stat.
    def tuples(value):
        return tuple(tuples(v) for v in value) if isinstance(value,(list,tuple)) else value
    result=list(unique.values())
    for row in result:
        original=C._buffer(row)
        row['physical']=tuples(row['physical'])
        if C._buffer(row)!=original:
            raise ValueError('Original dependency wire normalization changed its values.')
    return result


class _OriginalSetDecision:
    def __init__(self,input_reference):
        self._clock=build_set_clock(deepcopy(input_reference))
        self._clock_bytes=C._buffer(self._clock)
        self._proofs=unique_original_proofs(self._clock['retained_dependencies'])
        self._proof_bytes=C._buffer(self._proofs)
        self._bindings=(build_set_clock,C._verify,C._buffer,C._digest)
    def snapshot(self):
        self._check_buffers()
        return deepcopy(self._clock)
    def _check_buffers(self):
        if (self._bindings!=(build_set_clock,C._verify,C._buffer,C._digest)
                or C._buffer(self._clock)!=self._clock_bytes
                or C._buffer(self._proofs)!=self._proof_bytes):
            raise ValueError('Original set decision binding or retained buffer changed.')
    def require_clock(self,clock):
        self._check_buffers()
        if C._buffer(clock)!=self._clock_bytes:
            raise ValueError('All-set render differs from the original decision.')
        C._verify(self._proofs)
        self._check_buffers()
        return deepcopy(self._proofs)
    def require_event(self,event):
        self._check_buffers()
        matches=[e for e in self._clock.get('prepared_events',[]) if e['event_id']==event.get('event_id')]
        if len(matches)!=1 or C._buffer(matches[0])!=C._buffer(event):
            raise ValueError('Prepared occurrence is not the original all-required-track decision.')
        C._verify(self._proofs)
        self._check_buffers()
        return deepcopy(self._proofs)


def bind_set_decision(input_reference):
    # A reference causes the genuine solver to run. A caller-supplied clock or
    # event seal cannot mint this private original decision authority.
    return _OriginalSetDecision(input_reference)


def require_decision(value):
    if type(value) is not _OriginalSetDecision:
        raise ValueError('Missing privately bound original set decision.')
    return value
