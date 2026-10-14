"""Independent retained JSON/ZIP/source audit, without audio or target imports."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path.cwd();HOME=ROOT/'.runtime/natural-native-canonical-map-independent'
A=ROOT/'.runtime/native-canonical-map-stream-actual-081a695549304325a7f7f660ee7b8e32'
P=ROOT/'.runtime/natural-native-canonical-map-preparation/payload'
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp(p):
 s=p.lstat();return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def pin(b,r):assert(len(b),sha(b))==(r['bytes'],r['sha256']),r
archive=A/'ORIGINAL-METADATA.zip'
pin(archive.read_bytes(),{'bytes':14222,'sha256':'aac344cd88aab2732ba5e8183c065db474e49ec7d028777479262e480909c08a'})
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==10
 bodies={n:z.read(n) for n in z.namelist()}
for n,b in bodies.items():assert(A/'metadata'/n).read_bytes()==b
data={n:json.loads(b) for n,b in bodies.items() if n.endswith('.json')}
c=data['COLLECTION.json'];g=data['guard/result.json'];r=data['RESULT.json'];seal=data['INPUTS-SEALED.json']
records={v['archive_member']:v for v in c['original_records']}
assert set(records)==set(bodies)-{'COLLECTION.json'} and len(records)==9
for n,v in records.items():
 pin(bodies[n],v['original_reference']);assert v['original_physical'][4]==len(bodies[n]) and v['original_physical'][3]==1
assert c['original_omissions']==[] and c['media_or_model_bodies_collected'] is False
freeze=json.loads((P/'SOURCE-FREEZE.json').read_bytes());m=json.loads((P/'COMMAND-MANIFEST.json').read_bytes());protocol=json.loads((P/'PROTOCOL.json').read_bytes())
pin((P/'SOURCE-FREEZE.json').read_bytes(),c['source_freeze_reference']);pin((P/'COMMAND-MANIFEST.json').read_bytes(),c['source_manifest_reference'])
held={}
for base,rows in ((P,freeze['owned_files']),(ROOT,freeze['external_files'])):
 for row in rows:
  path=base/row['path'];s=stamp(path);b=path.read_bytes();pin(b,row);assert stamp(path)==s;held[path]=(s,b)
assert len(held)==freeze['row_count']==302
for folder,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
 assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))==freeze[key] and len(freeze[key])==count
expected={'/workspaces/djai-engine/'+v['path']:v['sha256'] for v in freeze['external_files'] if v['path'].startswith('src/djai/')}
assert len(expected)==116 and g['source_hashes_at_launch']==expected
assert g['status']=='complete' and g['returncode']==0 and g['source_inventory_unchanged'] is True
assert g['command']==m['child_argv'] and g['limits']==m['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert g['elapsed_seconds']<600 and g['peak_process_tree_rss_mib']<3072 and g['minimum_sampled_available_memory_mib']>=256
for leaf in ('stdout','stderr'):assert sha(bodies['guard/'+leaf+'.txt'])==g[leaf+'_sha256']
assert bodies['operator/guard-parent-stdout.txt'].decode().strip()==records['guard/result.json']['original_reference']['path'] and bodies['operator/guard-parent-stderr.txt']==b''
d=data['operator/DISPATCH.json'];t=data['operator/TERMINAL.json']
assert d['command']==m['guard_argv'] and d['limits']==m['limits'] and d['root_no_jobs_asserted'] is True
assert t['returncode']==0 and t['source_postflight']==c['source_postflight']=={'errors':[],'permanent_members':126,'production_members':116,'rows':302,'script_members':53}
assert r['status']=='complete_two_source_pcm_measurement_only' and r['exact_coordinate_mapping_tracks']==len(r['tracks'])==2
assert r['deadline_monotonic']==r['started_monotonic']+600 and r['analysis_deadline_monotonic']==r['started_monotonic']+510
assert all(r[k]==0 for k in ('model_calls','separation_calls','renders','new_audio_files'))
assert all(r[k] is False for k in ('beat_phase_qualified','container_timestamp_mapping_qualified','musical_entry_qualified','production_activation'))
assert r['all_original_bytes_and_owners_reproved'] is True and r['prior_pair_failure_preserved'] is True
pin(bodies['INPUTS-SEALED.json'],r['input_seal_reference']);pin((P/'PROTOCOL.json').read_bytes(),seal['protocol_reference'])
assert seal['status']=='all_original_inputs_held_before_decode' and seal['fresh_metadata_copy_ownership_not_historical_continuity'] is True
assert seal['original_saved_entry_reference']==protocol['original_saved_entry_reference'] and seal['prior_fine_phase_is_not_used_as_mapping_truth'] is True
sealed={v['reference']['path']:v for v in seal['original_inputs']}
for v in sealed.values():assert v['physical'][4]==v['reference']['bytes'] and v['physical'][3]==1
for k in ('ffmpeg_runtime_reference','ffprobe_runtime_reference'):assert sealed[r[k]['path']]['reference']==r[k]
for i,(track,declared) in enumerate(zip(r['tracks'],protocol['tracks'])):
 assert track['source_index']==declared['source_index']==i and track['source_reference']==declared['source_reference']
 assert all(track['canonical_reference'][k]==v for k,v in declared['canonical_reference'].items())
 for key in ('source_reference','canonical_reference'):assert sealed[track[key]['path']]['reference']==track[key]
 assert track['original_native_timeline']==declared['native_timeline']
 assert track['native_frame_count']==track['canonical_frame_count']==declared['native_timeline']['frames']
 assert track['sample_rate_hz']==44100 and track['channels']==2 and track['full_decoded_pcm_equal'] is True
 assert track['native_pcm_sha256']==track['canonical_pcm_sha256'] and len(track['native_pcm_sha256'])==64
 assert track['different_float32_sample_values']==track['max_absolute_sample_difference']==track['sample_rms_difference']==0
 mp=track['mapping'];assert mp['status']=='exact_decoded_pcm_coordinate_identity' and mp['native_origin_frame']==0 and mp['native_frames_per_canonical_frame']==[1,1]
 assert mp['complete_original_recording_compared'] is True and mp['phase_offset_fitted'] is False and mp['tempo_or_beat_scores_used'] is False
 assert track['native_time_mapping_is_musical_beat_truth'] is False
 assert len(track['saved_entry_boundaries'])==9
 for row,frame in zip(track['saved_entry_boundaries'],declared['canonical_boundary_frames']):
  assert row['canonical_frame']==row['native_decoded_frame']==frame and row['sample_coordinate_offset']==0 and row['status']=='exact_same_index_pcm_mapping'
for path,(s,b) in held.items():assert stamp(path)==s and path.read_bytes()==b and stamp(path)==s
q={'schema':'natural-native-canonical-pcm-actual-qualified-v1','status':'qualified_actual_two_full_decoded_pcm_coordinate_identities_only',
 'qualification_method':'Independent stdlib retained ZIP/JSON/source audit; no engine imports, audio reads, cloud access or numerical recomputation.',
 'original_archive_reference':ref(archive),'original_cloud_records':{n:v['original_reference'] for n,v in records.items()},
 'guard':{k:g[k] for k in ('status','returncode','output_directory','limits','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','source_inventory_unchanged','stdout_sha256','stderr_sha256')},
 'source_audit':{'freeze_reference':c['source_freeze_reference'],'all302_local_source_rows_exact_before_after':True,'production_members':116,'permanent_test_members':126,'script_members':53,'launch116_exact':True,'operator_postflight_as_recorded':t['source_postflight']},
 'command_manifest_reference':c['source_manifest_reference'],'protocol_reference':seal['protocol_reference'],'input_seal_reference':r['input_seal_reference'],
 'outcome':{'full_recordings_compared':2,'exact_coordinate_mappings':2,'boundaries_joined':18,'models':0,'separations':0,'renders':0,'new_audio_files':0,'software_test_counts':'No pytest controls selected; not inferred from process success.'},
 'tracks':r['tracks'],'ffmpeg_runtime_reference':r['ffmpeg_runtime_reference'],'ffprobe_runtime_reference':r['ffprobe_runtime_reference'],
 'resource_deadlines':{k:r[k] for k in ('started_monotonic','deadline_monotonic','analysis_deadline_monotonic')},
 'evidence_limits':['Complete decoded float32 equality, media digests and cloud original ownership are producer-reported results bound to source/retained records; no independent local audio recomputation or cloud physical rehash.',
 'Mapping origin is first native FFmpeg decoded PCM frame, not MP3 packet/container timestamps. No offset or gain was fitted.',
 'One first boundary lacks full optional correlation-search support; full-file exact identity establishes the reported same-index map without using that fallback.',
 'No musical beat/meter/phrase, voice absence, natural eligibility, customer render or production activation earned. Existing failed natural pair remains failed.',
 'No extra guard fields or per-worker cleanup claims added where absent; original nine payloads and omission list preserved.'],
 'omissions_as_recorded':c['original_omissions'],'musical_entry_qualified':False,'beat_phase_qualified':False,'production_activation':False,'checker_reference':ref(HOME/'qualify_actual.py')}
out=HOME/'ACTUAL-QUALIFIED.json'
with out.open('xb') as f:f.write((json.dumps(q,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
print(json.dumps(ref(out)))
