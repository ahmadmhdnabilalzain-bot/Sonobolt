"""Read bounded original maps and rhythm coordinates; never lyrics or gold output."""
import hashlib
import json
import math
from pathlib import Path
from statistics import median

root = Path.cwd()
folder = root/'.runtime/verification/guarded-4fa92bfe55704e82be2e293ba441629e'
output = root/'.runtime/cloud-reports/jam-compact-authentic-fifth-rhythm-audit.json'
assert not output.exists(), 'Do not replay the measurement.'
def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024**2),b''):
            value.update(chunk)
    return value.hexdigest()
def semantic(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode('utf-8')).hexdigest()
def read(path):
    path = Path(path)
    assert path.is_file() and not path.is_symlink() and path.stat().st_size <= 16*1024**2
    raw = path.read_bytes()
    return json.loads(raw),len(raw),hashlib.sha256(raw).hexdigest()
guard,_,_ = read(folder/'result.json')
assert guard['status']=='failed' and guard['returncode']==2
summary,_,_ = read(folder/'worker/summary.json')
assert summary['status']=='unsupported' and summary['evaluated_transitions']==0
assert len(summary['analysis_paths'])==2 and not summary['prediction_references'] and not summary['scores']
request,_,request_raw_sha = read(folder/'worker/request.json')
assert semantic({k:v for k,v in request.items() if k!='request_sha256'}) == request['request_sha256']
rows,beats_by_id = [],{}
for track,source,path in zip(request['tracks'],summary['source_rows'],summary['analysis_paths']):
    path = Path(path)
    assert path.resolve().is_relative_to((folder/'worker/analysis').resolve())
    report,size,identity = read(path)
    record,_,_ = read(path.parent/'result.json')
    assert record['map_sha256']==identity and record['map_semantic_sha256']==semantic(report)
    assert report['source']['sha256']==source['sha256']==track['source_sha256']==sha(source['path'])
    duration = min(report['source']['duration_seconds'],track['source_header']['duration_seconds'])
    beats = [b for b in report['analysis']['rhythm']['beats_seconds'] if b<=duration]
    assert 11<=len(beats)<=12000 and all(math.isfinite(b) for b in beats)
    assert all(a<b for a,b in zip(beats,beats[1:]))
    period = median(b-a for a,b in zip(beats,beats[1:]))
    assert .15<=period<=2
    rows.append({'track_id':track['track_id'],'upload_index':track['upload_index'],
        'source_sha256':source['sha256'],'map_path':str(path),'map_bytes':size,
        'map_sha256':identity,'map_semantic_sha256':record['map_semantic_sha256'],
        'report_duration_seconds':report['source']['duration_seconds'],
        'header_duration_seconds':track['source_header']['duration_seconds'],
        'planning_duration_seconds':duration,'beats_count':len(beats),
        'strictly_increasing':True,'median_period_seconds':period,'bpm':60/period})
    beats_by_id[track['track_id']] = beats
    assert sha(path)==identity
low,high = max(.8*r['bpm'] for r in rows),min(1.25*r['bpm'] for r in rows)
assert low<=high
common = min(high,max(low,median(r['bpm'] for r in rows)))
for row in rows:
    tempo = common/row['bpm']
    beats = beats_by_id[row['track_id']]
    deviations = [abs((b-a-row['median_period_seconds'])/tempo) for a,b in zip(beats,beats[1:])]
    worst = max(range(len(deviations)),key=deviations.__getitem__)
    def stable(start):
        return max(deviations[start:start+4])<=.08
    starts = [start for start in range(len(beats)-4) if stable(start)]
    row.update(tempo_multiplier=tempo,global_max_deviation_seconds=deviations[worst],
        worst_original_interval_indices=[worst,worst+1],
        worst_original_interval_seconds=[beats[worst],beats[worst+1]],
        stable_five_pulse_window_count=len(starts),initial_ingress_stable=stable(0),
        first_stable_original_ingress_indices=starts[:8])
ordered = sorted(rows,key=lambda r:(r['bpm'],r['upload_index']))
outgoing,incoming = ordered
out_beats,in_beats = (beats_by_id[r['track_id']] for r in ordered)
matches=[]
for k in range(6,len(out_beats)):
    if max(abs((out_beats[j+1]-out_beats[j]-outgoing['median_period_seconds'])/outgoing['tempo_multiplier']) for j in range(k-4,k))>.08:
        continue
    if not incoming['initial_ingress_stable']:
        continue
    length=round((out_beats[k]-out_beats[0])/outgoing['tempo_multiplier']*44100)
    overlap=round((out_beats[k]-out_beats[k-4])/outgoing['tempo_multiplier']*44100)
    cursor=length-overlap
    final_length=request['target_frames']-cursor
    available=math.floor((incoming['planning_duration_seconds']-in_beats[0])/incoming['tempo_multiplier']*44100)
    minimum=overlap+round(2*incoming['median_period_seconds']/incoming['tempo_multiplier']*44100)
    if not minimum<=final_length<=available or not 0<cursor<request['target_frames']-overlap:
        continue
    residual=max(abs((out_beats[k-4+j]-out_beats[0])/outgoing['tempo_multiplier']*44100-cursor-(in_beats[j]-in_beats[0])/incoming['tempo_multiplier']*44100)/44100 for j in range(5))
    if residual<=.08:
        matches.append({'exit_original_pulse_index':k,'outgoing_source_start_seconds':out_beats[0],
            'incoming_source_start_seconds':in_beats[0],'first_frames':length,'overlap_frames':overlap,
            'incoming_start_frame':cursor,'last_frames':final_length,
            'reconstructed_max_pair_residual_seconds':residual})
errors=[name for name,expected in guard['source_hashes_at_launch'].items() if sha(name)!=expected]
assert not errors
result={'status':'read_only_original_rhythm_and_json_budget_audit','guard':str(folder),
    'source_hashes_checked':len(guard['source_hashes_at_launch']),'source_hash_errors':errors,
    'request_raw_sha256':request_raw_sha,'request_semantic_sha256':request['request_sha256'],
    'target_frames':request['target_frames'],'common_output_bpm':common,'maps':rows,
    'fixed_initial_ingress_compatible_exit_count':len(matches),'first_compatible_exits':matches[:8],
    'limits':'Original full maps unchanged, no repaired or invented pulses, no source/report write, model, transcript emission or reference read. Metadata compatibility only; no executed plan, render, beat accuracy, phrase or artistic proof.'}
output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
print(output)
