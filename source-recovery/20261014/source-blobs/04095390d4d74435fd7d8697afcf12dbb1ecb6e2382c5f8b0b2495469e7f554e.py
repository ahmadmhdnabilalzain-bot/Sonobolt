import json
from pathlib import Path
from djai.cache import file_hash
root = Path.cwd()
folder = root/'demo-output/el-haraka-intro-20261014'
evidence = json.loads((folder/'delivery-evidence.json').read_text())
diagnosis = json.loads((root/'.runtime/el-haraka-rejection-20261014/diagnosis.json').read_text())
mp3 = Path(evidence['artifacts']['mp3'])
assert file_hash(mp3) == evidence['encoded_delivery']['sha256']
report = {'review_status':'rejected_by_user','target_met':False,
    'source_sha256':evidence['source_sha256'],'mp3_sha256':file_hash(mp3),
    'reported_defects':['Poor intro sound quality','Vocals start at least four bars late, possibly eight'],
    'actual_first_lyric_verified':False,'exact_reported_delay_measured':False,
    'stored_10_8_second_event_kind':'separated-stem amplitude activity, not verified singing',
    'confirmed_processing':{'fixed_other_gain':.08,'other_attenuation_db':diagnosis['other_attenuation_db'],
        'same_stem_control_1_5khz_relative_change_db':diagnosis['relative_band_change_from_same_stem_control_db']['1000_5000Hz']},
    'qualified_musical_reviewer_used':False,
    'technical_receipts_retained':True,'technical_pass_is_not_target_acceptance':True,
    'limits':['Sound quality rejection is the user judgment; the exact audible artifact mechanism is not independently certified.',
             'Four-to-eight-bar delay is the user observation, not an invented exact lyric timestamp.',
             'The same-stem spectral control is not an independent clean instrumental master.']}
with (folder/'review-status.json').open('x',encoding='utf-8') as stream:
    json.dump(report,stream,indent=2)
print(json.dumps({'status':'recorded','review_status':report['review_status'],'audio_unchanged':True}))
