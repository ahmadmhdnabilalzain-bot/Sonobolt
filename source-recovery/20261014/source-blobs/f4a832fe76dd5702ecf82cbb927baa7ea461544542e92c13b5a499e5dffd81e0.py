"""Isolated original frontend code/globals, with the qualified exact recurrence."""
import types
from . import exact_viterbi as core
from .markers import mark, reprove_librosa_sources


def clone(function, globals_copy):
    copied = types.FunctionType(function.__code__, globals_copy, function.__name__,
                                function.__defaults__, function.__closure__)
    copied.__kwdefaults__ = dict(function.__kwdefaults__ or {})
    return copied


class PrivateFrontend:
    def __init__(self):
        mark('private_kernel_and_original_frontend_import_begin')
        self.pitch = core.pinned_module('librosa.core.pitch')
        self.sequence = core.pinned_module('librosa.sequence')
        self.original_frontend = self.pitch.pyin
        self.original_viterbi = self.sequence.viterbi
        self.original_recurrence = self.sequence._viterbi
        self.fastpath_calls = 0
        self.fallback_calls = 0
        self.frontend_calls = 0
        self.silent_core_count = 0
        reprove_librosa_sources()
        self.prove_originals()
        private_viterbi = clone(self.original_viterbi,
            dict(self.original_viterbi.__globals__, _viterbi=self.recurrence))
        proxy = types.SimpleNamespace(viterbi=private_viterbi,
            transition_local=self.sequence.transition_local, transition_loop=self.sequence.transition_loop)
        self.private = clone(self.original_frontend, dict(self.original_frontend.__globals__, sequence=proxy))
        mark('private_kernel_and_original_frontend_import_end')

    def prove_originals(self):
        if (self.pitch.pyin is not self.original_frontend
                or self.sequence.viterbi is not self.original_viterbi
                or self.sequence._viterbi is not self.original_recurrence
                or self.original_frontend.__globals__['sequence'] is not self.sequence
                or self.original_viterbi.__globals__['_viterbi'] is not self.original_recurrence):
            raise ValueError('Original installed frontend/recurrence globals changed.')

    def recurrence(self, *args):
        fast = core.admitted(*args)
        if fast: self.fastpath_calls += 1
        else: self.fallback_calls += 1
        mark('exact_recurrence_begin', fastpath=fast,
             fastpath_calls=self.fastpath_calls, fallback_calls=self.fallback_calls)
        # Same dispatcher tested against the original; includes cold JIT cost.
        result = core.viterbi_exact(*args)
        mark('exact_recurrence_end', fastpath=fast)
        return result

    def record_silence(self):
        self.silent_core_count += 1

    def __call__(self, *args, **kwargs):
        self.frontend_calls += 1
        return self.private(*args, **kwargs)

    def final(self, expected_core_count):
        self.prove_originals()
        reprove_librosa_sources()
        if self.fastpath_calls + self.fallback_calls != self.frontend_calls:
            raise ValueError('Whole frontend recurrence call accounting differs.')
        if self.frontend_calls + self.silent_core_count != expected_core_count:
            raise ValueError('Full original core/silence accounting differs.')
        return {'method':'isolated_original_pyin_and_viterbi_code_globals_exact_private_recurrence',
                'fastpath_calls':self.fastpath_calls,'fallback_calls':self.fallback_calls,
                'frontend_calls':self.frontend_calls,'silent_core_count':self.silent_core_count,
                'all_reached_calls_admitted_fastpath':self.fallback_calls == 0,
                'installed_globals_unchanged':True,
                'performance_scope':'new cold guarded fullinput engineering experiment',
                'natural_accuracy_verified':False,'activation':False}
