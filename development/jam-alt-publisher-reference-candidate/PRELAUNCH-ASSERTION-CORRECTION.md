# Text omission assertion corrected before first execution

The initial test and RED freeze are preserved exactly as
`frozen-before-text-key-assertion-*`. That epoch was never executed locally or
in the cloud. The root held the pending gate and authorized this narrow
fixture correction after review.

The first test initially rejected the substring `text` anywhere in serialized
result JSON. That includes required original path/code provenance values,
whose arbitrary directory names may contain that substring. It did not
isolate the intended assertion that acquired lyric text is absent. The
replacement checks recursively that no `text` key is returned and that none
of the four exact invented lyric strings appears in the result. Authority
paths remain permitted. The intended full ordered line mapping, raw identity,
source clock, scope, provenance and every other assertion are unchanged.

No parser or driver implementation changed. The candidate remains a stub plus
the byte-exact unadapted earned runner. Expected initial outcome remains nine
feature failures and one legacy control, not an observed result. The
completed original 29-case source/test/release folder remains untouched.
