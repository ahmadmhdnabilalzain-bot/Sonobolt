"""Standard-library local original-file witnesses; never import DJAI/numerics."""


def make_witness(packet_path, original_rows, output_path, *, code_paths=()):
    """Bind physical original files and packet, rechecking after owned publication."""
    raise NotImplementedError('Earn local preflight witness after actual RED.')


def postflight(witness_path, packet_path, result_path, guard_path, output_path, *,
               expected_witness_sha256, expected_packet_sha256, expected_result_sha256,
               expected_guard_sha256, publish=None):
    """Invalidate changed originals/results; preserve historical-only scope."""
    raise NotImplementedError('Earn local postflight witness after actual RED.')


def main(argv=None):
    """Run preflight/postflight only on root's original local files."""
    raise NotImplementedError('Earn witness entry after actual RED.')


if __name__ == '__main__':
    main()
