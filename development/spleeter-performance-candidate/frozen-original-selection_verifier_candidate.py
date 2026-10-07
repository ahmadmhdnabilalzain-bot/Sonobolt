"""RED delegation to the unchanged full verifier; no audit optimization yet.

The future instance owns one exact immutable selection baseline. It must earn
that baseline through the genuine original full verifier, then check original
asset bytes once per repeat, exact tree membership, physical identities and
original helper/code expectations before and after the pass. No file-content
cache, refreshed expectations, global cross-selection trust or numerical import.
"""


class FrozenSelectionVerifier:
    def __init__(self, selection, *, contract):
        self.contract = contract
        # Genuine baseline behavior, deliberately without the proposed retained
        # immutable/code/physical authority; connected RED must expose the gaps.
        self.contract.assert_frozen(selection)

    def assert_frozen(self, selection):
        # Actual current semantics and repeated full reconstruction, not a stub
        # exception or simulated file verifier. No runtime helper is changed.
        self.contract.assert_frozen(selection)
