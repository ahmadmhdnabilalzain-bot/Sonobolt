"""Read retained original metadata with stdlib only; no waveform recalculation."""
import base64, hashlib, io, json, stat, zipfile
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET
ROOT=Path('C:/Users/Opera/Projects/DJAI');OWN=Path(__file__).resolve().parent
CAPTURE=ROOT/'.runtime/variable-prepared-waveform-continuation-stream-actual-0a0d55ecce294ecfaa1b388643992532'
SOURCE=ROOT/'.runtime/variable-prepared-waveform-continuation-preparation'
def digest(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
held={}
def read(p):
 before=p.stat();body=p.read_bytes();after=p.stat()
 fields=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 assert fields(before)==fields(after) and stat.S_ISREG(before.st_mode)
 held[p]=(fields(before),body)
 return body
def ref(p):
 b=read(p);return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':digest(b)}
def doc(p):return json.loads(read(p))
archive=read(CAPTURE/'ORIGINAL-METADATA.zip')
assert (len(archive),digest(archive))==(13532,'8eacdc7ae269739cf77273894b53a7b1216aa49fee5c4b852b568975a6108357')
raw=read(CAPTURE/'SSH.stdout.txt');lines=raw.decode('utf-8').splitlines()
beg=[i for i,s in enumerate(lines) if s.startswith('NATURAL_VARIABLE_CLOCK_METADATA_BEGIN ')]
end=[i for i,s in enumerate(lines) if s.startswith('NATURAL_VARIABLE_CLOCK_METADATA_END ')]
assert len(beg)==len(end)==1 and end[0]==len(lines)-1 and beg[0]==1
assert lines[beg[0]].split()[1:]==lines[end[0]].split()[1:]==[str(len(archive)),digest(archive)]
assert base64.b64decode(''.join(lines[beg[0]+1:end[0]]),validate=True)==archive
summary=json.loads(lines[0]);assert summary['guard_returncode']==0
assert read(CAPTURE/'SSH.stderr.txt')==b'' and read(CAPTURE/'SSH.EXIT.txt').strip()==b'0'
with zipfile.ZipFile(io.BytesIO(archive)) as z:
 names=z.namelist();assert len(names)==len(set(names))==10 and z.testzip() is None
 payload={name:z.read(name) for name in names}
 assert all(read(CAPTURE/'metadata'/name)==body for name,body in payload.items())
collection=json.loads(payload['COLLECTION.json']);records=collection['original_records']
assert names==[r['archive_member'] for r in records]+['COLLECTION.json']
assert len(records)==9 and collection['original_omissions']==[]
for row in records:
 b=payload[row['archive_member']];r=row['original_reference'];p=row['original_physical']
 assert (len(b),digest(b))==(r['bytes'],r['sha256']) and len(p)==8 and p[3]==1 and p[4]==len(b)
 # Remote POSIX syntax is inspected without resolving it on Windows.
 from pathlib import PurePosixPath
 assert [x[0] for x in p[-1]]==[str(x) for x in PurePosixPath(r['path']).parents]
plan=doc(SOURCE/'packet/CONTROL-MANIFEST.json');freeze=doc(SOURCE/'packet/SOURCE-FREEZE.json')
guard=json.loads(payload['guard/result.json']);terminal=json.loads(payload['operator/TERMINAL.json']);dispatch=json.loads(payload['operator/DISPATCH.json'])
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['command']==plan['child_command'] and guard['limits']==plan['limits']
assert dispatch['command']==plan['command'] and terminal['returncode']==0
assert terminal['source_postflight']==collection['source_postflight']=={'errors':[],'rows':303,'production_members':116,'permanent_members':126,'exact_guard_script_references':1}
assert summary['terminal_bytes']==len(payload['operator/TERMINAL.json']) and summary['terminal_sha256']==digest(payload['operator/TERMINAL.json'])
for key in ('stdout','stderr'):assert guard[key+'_sha256']==digest(payload['guard/'+key+'.txt'])
for key,leaf in [('source_freeze_reference','SOURCE-FREEZE.json'),('source_manifest_reference','CONTROL-MANIFEST.json')]:
 r=collection[key];b=read(SOURCE/'packet'/leaf)
 assert r['path']==plan['candidate_metadata_root']+'/'+leaf and (r['bytes'],r['sha256'])==(len(b),digest(b))
xml=ET.fromstring(payload['tests.xml']);cases=xml.findall('.//testcase')
assert len(cases)==1 and [{'classname':x.attrib['classname'],'name':x.attrib['name']} for x in cases]==plan['expected_cases']
assert not xml.findall('.//failure') and not xml.findall('.//error') and not xml.findall('.//skipped')
suite=xml.find('testsuite');assert {k:int(suite.attrib[k]) for k in ('tests','failures','errors','skipped')}=={'tests':1,'failures':0,'errors':0,'skipped':0}
assert len(freeze['owned_files'])==7 and len(freeze['external_files'])==296
for row in freeze['owned_files']+freeze['external_files']:
 p=SOURCE/'packet'/row['candidate_path'] if 'candidate_path' in row else ROOT/row['path']
 b=read(p);assert (len(b),digest(b))==(row['bytes'],row['sha256'])
for key,folder,count in [('production_members','src/djai',116),('permanent_test_members','tests',126),('script_members','scripts',53)]:
 assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))==freeze[key] and len(freeze[key])==count
expected_hashes={'/workspaces/djai-engine/'+r['path']:r['sha256'] for r in freeze['external_files'] if r['path'].startswith('src/djai/')}
assert guard['source_hashes_at_launch']==expected_hashes
resultname='case/test_original_prepared_assets_0/WAVEFORM-CONTINUATION.json'
result=json.loads(payload[resultname]);expected=doc(SOURCE/'packet/EXPECTED.json');envelope=doc(SOURCE/'packet/WORKER-TRANSPORT.json')
assert result['original_surviving_references']==expected[2:] and len(expected)==7
assert envelope['core_result']['asset_references']==expected[2:4] and envelope['core_result']['planning_reference']==expected[4]
assert result['status']=='all_selected_waveform_assertions_passed' and result['model_calls']==result['renders']==0
assert result['original_controller_result']=='failed' and result['original_final_mix']=='missing_after_owned_controller_failure_cleanup'
assert result['final_master_waveform_checks']=='unreached_not_recreated' and result['production_activation'] is False
checks={r['check']:r for r in result['records']};assert len(checks)==len(result['records'])==10
assert all(r['status']=='passed' for r in checks.values())
shared=[checks['shared_pulses_'+str(i)]['observation'] for i in (0,1)]
assert shared==[[624716,653793,682868],[624778,653852,682929]]
gaps=[abs(a-b) for a,b in zip(*shared)];assert max(gaps)<=882
assert checks['shared_alignment']['observation']=={'positions':shared,'tolerance_frames':882}
ramps=[]
for label,count in [('approach',7),('return',8)]:
 v=checks[label+'_ramp']['observation'];positions=v['positions'];intervals=v['interval_speeds']
 assert len(positions)==count and len(intervals)==count-1 and v['position_tolerance_frames']==88 and v['required_strict_separation_frames']==176
 errors=[];separations=[]
 for row in positions:
  planned=Fraction(row['planned_output_numerator'],row['planned_output_denominator'])
  constant=Fraction(row['constant_average_output_numerator'],row['constant_average_output_denominator'])
  gap=Fraction(row['counterfactual_separation_numerator'],row['counterfactual_separation_denominator'])
  assert gap==abs(planned-constant)
  error=abs(Fraction(row['measured_output_frame'])-planned);assert error<=88
  errors.append(error);separations.append(gap)
 interval_errors=[];speeds=[]
 for left,right,row in zip(positions,positions[1:],intervals):
  source=right['source_frame']-left['source_frame'];measured=right['measured_output_frame']-left['measured_output_frame']
  planned=Fraction(right['planned_output_numerator'],right['planned_output_denominator'])-Fraction(left['planned_output_numerator'],left['planned_output_denominator'])
  assert row['source_frames']==source>0 and row['measured_output_frames']==measured>0 and planned>0
  assert Fraction(row['measured_speed_numerator'],row['measured_speed_denominator'])==Fraction(source,measured)
  speed=Fraction(row['planned_speed_numerator'],row['planned_speed_denominator']);assert speed==Fraction(source)/planned
  error=abs(Fraction(measured)-planned);assert error<=176
  interval_errors.append(error);speeds.append(speed)
 assert len(set(speeds))>1 and max(separations)>176 and v['oracle_admission']=='discriminating'
 assert checks[label+'_counterfactual']['observation']=={'oracle_admission':'discriminating','strict_separation_frames':176}
 ramps.append({'phase':label,'observed_markers':count,'maximum_absolute_position_error_frames':float(max(errors)),
  'maximum_absolute_interval_error_frames':float(max(interval_errors)),'maximum_endpoint_constant_separation_frames':float(max(separations)),
  'position_bound_frames':88,'interval_bound_frames':176,'counterfactual_strict_bound_frames':176})
for index,carrier in enumerate((440,660)):
 assert checks['prepared_pitch_'+str(index)]['observation']=={'carrier_hz':carrier,'observed_peak_hz':float(carrier),'strict_tolerance_hz':2}
tail=checks['native_tail_geometry_only']['observation'];assert tail=={'phase':'native_tail','source_frames':380551,'output_frames':380551}
receipt={'schema':'retained-prepared-waveform-continuation-metadata-qualified-v1',
 'status':'qualified_actual_one_case_ten_checks_prepared_assets_only',
 'reviewer_authored_continuation_source':True,'review_method':'Separate stdlib original-frame/ZIP/source/association and rational arithmetic audit; no waveform recomputation or numerical execution.',
 'archive_reference':ref(CAPTURE/'ORIGINAL-METADATA.zip'),'raw_stdout_reference':ref(CAPTURE/'SSH.stdout.txt'),
 'source_proposal_reference':ref(SOURCE/'SOURCE-PROPOSAL.json'),
 'independent_source_review_reference':ref(ROOT/'.runtime/variable-prepared-waveform-continuation-independent/SOURCE-REVIEW.json'),
 'original_cloud_records':{r['archive_member']:r['original_reference'] for r in records},
 'counts':{'tests':1,'passed':1,'failed':0,'errors':0,'skipped':0,'waveform_checks':10,'model_calls':0,'renders':0},
 'guard':{k:guard[k] for k in ('output_directory','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','limits')},
 'source_audit':{'exact_local_current_rows':303,'production_members':116,'permanent_test_members':126,'script_members':53,
                'original_cloud_pre_post_authority':'attributed to retained dispatcher/test original records; no new remote filesystem inspection by reviewer'},
 'results':{'shared_positions':shared,'pairwise_gap_frames':gaps,'ramps':ramps,'prepared_carrier_peaks_hz':[440.,660.],'native_tail_geometry_frames':380551},
 'scope':'Finite composed-waveform prepared assets only. Original controller/test remains failed. Deleted original master is not recreated; final master waveform and connected completion remain unqualified. Transformed estimator bias and instantaneous rate continuity remain unknown.',
 'original_survivor_reference_count':5,'original_deleted_reference_count':2,'activation':False}
for p,(identity,body) in held.items():
 s=p.stat();assert (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==identity and p.read_bytes()==body
out=OWN/'QUALIFIED.json'
with out.open('xb') as f:f.write(enc(receipt))
print(json.dumps({'qualification':ref(out),'results':receipt['results']}))
