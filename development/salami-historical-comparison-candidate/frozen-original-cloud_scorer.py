"""Off-host historical metadata scoring only; no media or producer acceptance."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API_PINS = {
    'src/djai/structure_evaluation.py': '9cf1014a1ebb3df5d762664192a6f4622ef1e974834240b831c42922e4c6c093',
    'src/djai/evaluation.py': '8fd0e54a782b669c62d4cddc64aa14532585b5175f1a8ca7240d2ad039f1aa5f',
}


def score_packet(packet_path, witness_path, output_path, *, expected_packet_sha256,
                 expected_witness_sha256, publish=None):
    """Bind exact original buffers and score guarded/raw rows per annotator."""
    raise NotImplementedError('Earn historical metadata scoring after actual RED.')


def main(argv=None):
    """Root runs this bounded diagnostic under the genuine existing outer guard."""
    raise NotImplementedError('Earn cloud diagnostic entry after actual RED.')


if __name__ == '__main__':
    main()
