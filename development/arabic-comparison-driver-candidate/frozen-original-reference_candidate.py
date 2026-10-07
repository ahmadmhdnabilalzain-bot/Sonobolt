"""RED contracts for the exact acquired six-family reference batch.

Existing arabic_candidate.py remains unchanged. Its public verify_reference and
score_lyrics bodies, original-script normalization, finite JSON/physical reads
and RIFF geometry are to be reused through a private module instance. Only the
new fixed batch/TSV/source inventory preparation and truthful scope metadata need
compatibility adaptation. No invented cached URL or development-reuse claim.
"""
EDITION = '70bb2e84b976b7e960aa89f1c648e09c59f894dd'
ROWS = (2, 3, 4, 5, 6, 8)
ITEM_IDS = (1995, 1942, 1740, 1771, 1976, 1947)
AUTHORITIES = {
    'freeze': {'relative_path':'development/arabic-backend-comparison-candidate/REFERENCE-FREEZE.json',
               'bytes':9685, 'sha256':'0ed11046e44b19f27e8efc8c93bd4154578d90abeebdf56e2b6092001ad57106'},
    'inventory': {'relative_path':'development/arabic-backend-comparison-candidate/SOURCE-INVENTORY.json',
                  'bytes':6615, 'sha256':'c8bb860d439dd3776972870dc4a49232b58f18c00d31393a0bbec6c6f9fbdbed'},
}
SCOPE = {'domain':'read_speech', 'local_split':'project_heldout_before_first_comparison',
         'development_reuse':False, 'training_overlap':'unknown',
         'word_timing_reference':False, 'arabic_music_accuracy_measured':False}


def prepare_references(project_root, *, spec=AUTHORITIES):
    """Return schema, root, fixed scope, six reference protocols and authorities.

    spec is a trusted small-fixture authority seam, never CLI/user input. Bind
    unchanged freeze/inventory, every retained metadata/source buffer, old
    exclusions, pinned TSV same-row association, exact /assets/ edition+row,
    complete finite FLOAT source and each text/hash. Order is ROWS/ITEM_IDS.
    """
    raise NotImplementedError('Six-family reference compatibility awaits actual RED.')


def verify_references(bundle):
    """Re-read original authority, invoking existing verify_reference for each item."""
    raise NotImplementedError('Six-family reference verification awaits actual RED.')


def score_reference(reference, artifact):
    """Reuse existing score_lyrics with truthful fixed project-heldout scope only."""
    raise NotImplementedError('Six-family original-script score compatibility awaits actual RED.')
