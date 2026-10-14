"""Initial RED interface to a genuine offline variable-time RubberBand deck.

The standalone CLI is currently absent in the cloud runtime. This baseline
cannot claim frame placement or pitch preservation without real execution.
No constant-tempo or unqualified command-automation fallback is accepted.
"""


def prepare_variable_deck(source_reference, destination, *, event,
                          backend_reference):
    """Execute one original or derived occurrence's fixed source/output map.

    event is an immutable event from build_pair_clock; backend_reference binds
    the fixed actual executable, version/help and capabilities, with original
    whole-job execution allowance retained by the enclosing caller.
    """
    raise NotImplementedError('Offline variable-time deck execution is not implemented.')
