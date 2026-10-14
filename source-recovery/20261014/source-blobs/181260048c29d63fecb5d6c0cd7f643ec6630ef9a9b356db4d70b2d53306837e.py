"""Initial RED interface for source-bound, test-qualified eight-bar windows.

This file is a causal baseline, not an implemented or activated feature.
See INTERFACE.json for the exact input and output records. Production pulse
counts are not eligible meter, phrase, or vocal-absence qualifications.
"""


def resolve_intro_window(request, report, *, source_reference,
                         bar_profile_reference, qualification_policy_reference):
    """Resolve the incoming source's eight COMPLETE qualified bars.

    References are {path, bytes, sha256} records. The source reference also
    carries observed frames, sample_rate_hz and channels. The request/report
    are genuine prepared-request/schema-valid analysis objects. No public
    reliability boolean or caller-supplied certificate establishes eligibility.
    """
    raise NotImplementedError('Eight-bar source/profile admission is not implemented.')
