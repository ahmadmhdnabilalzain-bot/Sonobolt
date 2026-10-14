from pathlib import Path
from fractions import Fraction
import hashlib,json,zipfile,xml.etree.ElementTree as ET
R=Path.cwd();H=R/'.runtime/variable-prepared-waveform-continuation-independent'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def pin(b,v):assert(len(b),sha(b))==(v['bytes'],v['sha256'])
p=R/'.runtime/variable-prepared-waveform-continuation-actual-review/QUALIFIED.json';q=json.loads(p.read_bytes());pin(p.read_bytes(),{'bytes':6209,'sha256':'4f842f015bee544e34171e13971fb499447247ef56ee18da55d62fb1b670e38b'})
archive=R/q['archive_reference']['path'];pin(archive.read_bytes(),q['archive_reference'])
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==10
 bodies={n:z.read(n) for n in z.namelist()}
for n,v in q['original_cloud_records'].items():pin(bodies[n],v)
c=json.loads(bodies['COLLECTION.json']);g=json.loads(bodies['guard/result.json'])
for row in c['original_records']:pin(bodies[row['archive_member']],row['original_reference'])
assert g['status']=='complete' and g['returncode']==0 and g['source_inventory_unchanged'] is True
for k in ('stdout','stderr'):assert sha(bodies['guard/'+k+'.txt'])==g[k+'_sha256']
assert g['limits']==q['guard']['limits'] and all(g[k]==q['guard'][k] for k in ('elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib'))
cases=list(ET.fromstring(bodies['tests.xml']).iter('testcase'));assert len(cases)==1 and len(cases[0])==0
d=json.loads(bodies['case/test_original_prepared_assets_0/WAVEFORM-CONTINUATION.json']);r={v['check']:v['observation'] for v in d['records']}
assert len(r)==10 and all(v['status']=='passed' for v in d['records'])
assert d['model_calls']==d['renders']==0 and d['original_controller_result']=='failed' and d['final_master_waveform_checks']=='unreached_not_recreated'
gaps=[abs(a-b) for a,b in zip(r['shared_pulses_0'],r['shared_pulses_1'])];assert gaps==q['results']['pairwise_gap_frames'] and max(gaps)<=882
for phase,summary in zip(('approach','return'),q['results']['ramps']):
 o=r[phase+'_ramp'];positions=o['positions'];planned=[Fraction(v['planned_output_numerator'],v['planned_output_denominator']) for v in positions]
 maxpos=max(abs(v['measured_output_frame']-x) for v,x in zip(positions,planned))
 maxinterval=max(abs(Fraction(b['measured_output_frame']-a['measured_output_frame'])-(y-x)) for a,b,x,y in zip(positions,positions[1:],planned,planned[1:]))
 maxsep=max(Fraction(v['counterfactual_separation_numerator'],v['counterfactual_separation_denominator']) for v in positions)
 assert maxpos<=88 and maxinterval<=176 and maxsep>176
 assert float(maxpos)==summary['maximum_absolute_position_error_frames'] and float(maxinterval)==summary['maximum_absolute_interval_error_frames'] and float(maxsep)==summary['maximum_endpoint_constant_separation_frames']
for i,expected in enumerate((440,660)):
 o=r['prepared_pitch_'+str(i)];assert o['carrier_hz']==expected and abs(o['observed_peak_hz']-expected)<2 and o['observed_peak_hz']==q['results']['prepared_carrier_peaks_hz'][i]
assert r['native_tail_geometry_only']['source_frames']==r['native_tail_geometry_only']['output_frames']==q['results']['native_tail_geometry_frames']
assert c['source_postflight']['errors']==[]
out={'schema':'prepared-waveform-continuation-nonauthor-actual-metadata-review-v1','status':'clear_scoped_original_one_pass_ten_waveform_checks','reviewed_qualification_reference':ref(p),'original_archive_reference':ref(archive),'checks':{'ten_original_records_CRC_hashes':True,'original_guard_complete_zero_and_stream_hashes':True,'exact_one_pass_no_other_outcomes':True,'ten_recorded_checks_pass':True,'independent_rational_position_interval_discrimination_arithmetic':True,'source_postflight_errors_empty':True},'results':q['results'],'guard':q['guard'],'scope':'Independent original metadata and saved rational arithmetic only. No local waveform/model/target execution. Prepared assets only; original connected controller failure and deleted master remain unqualified. No instantaneous continuity, natural geometry or musical acceptance.','checker_reference':ref(H/'review_actual.py')}
target=H/'ACTUAL-REVIEW.json'
with target.open('xb') as f:f.write((json.dumps(out,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(ref(target)))
