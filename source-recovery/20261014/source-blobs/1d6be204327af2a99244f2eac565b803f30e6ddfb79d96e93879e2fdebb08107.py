"""Finite three-barrier schedule over one original full-runtime stamp ledger.

The bootstrap hashes all admitted runtime rows once before constructing this
object. Stage checks never replace that original ledger. Only this two-source
measurement uses this schedule; it changes no production admission policy.
"""
from copy import deepcopy


class AuthorityLedger:
    def __init__(self, helpers, retained, runtime, critical_paths):
        self._helpers = helpers
        self._retained = retained
        self._runtime = runtime
        self._bindings = tuple(helpers[k] for k in ('retain', 'proof', 'encode', 'physical'))
        encode = helpers['encode']
        self._runtime_buffer = encode(runtime)
        rows = runtime['files']
        if not rows or len({r['path'] for r in rows}) != len(rows):
            raise ValueError('Unique complete runtime admission required')
        self._paths = frozenset(r['path'] for r in rows)
        originals = []
        for row in rows:
            if row['path'] not in retained or retained[row['path']][0] != row:
                raise ValueError('Full pre-import row was not originally byte-proved')
            value = retained[row['path']]
            originals.append((row['path'], encode(value[0]), deepcopy(value[1])))
        self._originals = tuple(originals)
        self._critical = frozenset(str(p) for p in critical_paths)
        if not self._critical <= self._paths:
            raise ValueError('Stage authority is outside original runtime')
        self._phase = 'preimport_complete'
        self._identity = (self._helpers, self._retained, self._runtime,
                          self._runtime_buffer, self._paths, self._originals,
                          self._critical, self._bindings)

    def check(self):
        current = (self._helpers, self._retained, self._runtime,
                   self._runtime_buffer, self._paths, self._originals,
                   self._critical, self._bindings)
        if any(a is not b for a, b in zip(current, self._identity)):
            raise ValueError('Original ledger identity was replaced')
        if tuple(self._helpers[k] for k in ('retain', 'proof', 'encode', 'physical')) != self._bindings:
            raise ValueError('Original pure authority functions changed')
        encode = self._bindings[2]
        if encode(self._runtime) != self._runtime_buffer:
            raise ValueError('Original full runtime buffer changed')
        if self._paths != frozenset(r['path'] for r in self._runtime['files']):
            raise ValueError('Original runtime membership changed')
        for path, original_row, original_stamp in self._originals:
            value = self._retained.get(path)
            if value is None or encode(value[0]) != original_row or value[1] != original_stamp:
                raise ValueError('Original runtime row/stamp was silently rebased')

    def stage(self):
        self.check()
        subset = {path: value for path, value in self._retained.items()
                  if path not in self._paths or path in self._critical}
        self._bindings[1](subset)
        self.check()

    def full(self, phase):
        required = {'before_reference': 'preimport_complete',
                    'terminal': 'all_predictions_full_proved'}
        if phase not in required or self._phase != required[phase]:
            raise ValueError('Original three-barrier order changed')
        self.check()
        self._bindings[1](self._retained)
        self.check()
        self._phase = ('all_predictions_full_proved' if phase == 'before_reference'
                       else 'terminal_full_proved')

    def require_reference_gate(self):
        self.check()
        if self._phase != 'all_predictions_full_proved':
            raise ValueError('Reference cannot be parsed before four predictions and full proof')

    def require_terminal(self):
        self.check()
        if self._phase != 'terminal_full_proved':
            raise ValueError('Complete result lacks original terminal full proof')
