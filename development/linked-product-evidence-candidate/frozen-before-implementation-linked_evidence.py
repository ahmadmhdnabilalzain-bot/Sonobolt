"""RED-only bounded lossless reference contracts; no implementation or promotion."""


def publish_dependency_index(rows, destination, *, maximum_chunk_bytes=1024*1024):
    """Preserve exact ordered rows and identities in owned bounded JSON chunks."""
    raise NotImplementedError('Earned RED required: lossless dependency index')


def read_dependency_rows(reference, *, owned_root):
    """Verify complete bound index/chunks and return every original row in order."""
    raise NotImplementedError('Earned RED required: dependency resolution')


def project_source_view(artifact_path, *, selection_reference, owned_root):
    """Small exact source/geometry/stem view backed by unchanged full artifact."""
    raise NotImplementedError('Earned RED required: source-bound projection')


def verify_source_view(view, *, owned_root, expected_source_sha256):
    """Reject any reference or projected-field change; no absence inference."""
    raise NotImplementedError('Earned RED required: projection correspondence')


def publish_job_evidence(track_graphs, destination, *, shared_selection_reference):
    """One common original selection plus 2-20 distinct complete source graphs."""
    raise NotImplementedError('Earned RED required: compact whole-job graph')


def verify_job_evidence(reference, *, owned_root, expected_track_ids):
    """Resolve all graphs; exact track coverage, references and leaf metadata."""
    raise NotImplementedError('Earned RED required: complete graph resolution')
