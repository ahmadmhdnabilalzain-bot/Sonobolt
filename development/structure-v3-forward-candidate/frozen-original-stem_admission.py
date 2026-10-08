"""RED-only admission of the original supervised-v3 metadata; stdlib only."""
PROJECT_ROOT='/workspaces/djai-engine'
DIAGNOSTIC=PROJECT_ROOT+'/benchmarks/spleeter-stem-only-evaluation-v3/diagnostic-c61f358089ba41cc9fcf49420d8d5a67'
WORKER=DIAGNOSTIC+'/worker/job-b930b59c6dab41808a072fb1ac2448bb'
RECEIPT_PATHS={
    'guard':PROJECT_ROOT+'/.runtime/verification/guarded-b535539914e24ed1b5a44d95663bb9c5/result.json',
    'summary':DIAGNOSTIC+'/results.json','separation':WORKER+'/separation.json',
    'request':WORKER+'/job.json','status':WORKER+'/job-status.json'}
RECEIPT_PINS={
    'guard':{'bytes':14971,'sha256':'a0ff817f7b95665a5de65da7bc29bc1bc3238d13911c495c119182232cce6d46'},
    'summary':{'bytes':8380330,'sha256':'90fafe7262d79964e7e62eeec0b06438598ae098b4229f3031ea03a4bb1fbd47'},
    'separation':{'bytes':10011681,'sha256':'c7e5ea9e7458cdd9aa025adeb3af15e85670ecf8ddd8dbd4a0830d20f44dd662'},
    'request':{'bytes':10158242,'sha256':'1812632e30577e78dc78cf35fd6c912ba36f90d138f81a5f62066bac07b8eefc'},
    'status':{'bytes':16607,'sha256':'3983506bcd21b5cc8e8178e51c74d435ea80f42585d1f3f9e47131e2f1f8f068'}}
SOURCE_PIN={'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
NOTICE_PIN={'bytes':2358,'sha256':'97ae7aa710f64565e90a3be5eaaab0cfb57912d655a37455743220cca01f0345'}
GEOMETRY={'frames':531692,'sample_rate_hz':48000,'channels':1,'bits_per_sample':24,
    'format_tag':1,'expected_canonical_frames':488493,**SOURCE_PIN}
CONFIGURATION={'sample_rate_hz':44100,'channels':2,'frame_length':4096,'frame_step':1024,
    'F':1024,'MWF':False,'multiprocess':False,'device':'cpu','threads':2,
    'mask_extension':'zeros','model_band_ceiling_hz':11025,'outside_model_band':'unknown',
    'independent_normalization':False}
MAX_METADATA_BYTES=16*1024**2


def admit_stem_metadata(payloads, expected_pins=RECEIPT_PINS):
    """Return immutable admitted-view/selection/proof JSON from five bound buffers.

    This checks metadata, not remote files or audio. The prospective forward
    main must separately read original files and retain genuine selected-context
    and derivative/receipt/helper proofs at every existing audit boundary.
    """
    raise NotImplementedError('Authentic supervised-v3 metadata admission awaits actual RED.')
