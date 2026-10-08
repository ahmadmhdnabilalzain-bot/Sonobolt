"""Deferred, source-bound publisher JSONL reference admission; RED stub only."""

MAPPING_POLICY = 'jam-alt-full-ordered-line-envelopes-v1'
REVISION = '28302224954ef050fe752d1628dd9bac4fc8c02b'


def admit_reference(descriptor, *, source_rows, source_geometry):
    """Bind original JSONL bytes and all selected full-song line envelopes.

    Return {'reference': text-free scorer reference, 'provenance': immutable
    metadata/descriptor/source-mapping/code identities}. The connected caller
    may call only after both genuine predictions have been saved and verified.
    This helper performs no media read, selection, model work or network call.
    """
    raise NotImplementedError('Deferred original publisher JSONL admission is not implemented.')
