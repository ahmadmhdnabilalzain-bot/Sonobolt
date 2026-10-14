"""Two exact MP3/native-decoder versus retained canonical PCM comparisons.

No model, beat fitting, resampling, render, or audio publication. Unequal PCM
produces bounded correlation observations only and never a qualified mapping.
"""
import time
STARTED=time.monotonic()
import hashlib,json,os,sys,traceback
from pathlib import Path
import wave_authority as a

ROOT=Path('/workspaces/djai-engine')
HERE=Path(__file__).resolve().parent


def main():
    if Path.cwd()!=ROOT or sys.version_info[:2]!=(3,11):raise ValueError('Use canonical ROOT and Python3.11.')
    import numpy as np
    import soundfile as sf
    from djai.audio import decoded_stream,executable,probe
    held={};documents=[];sealed_documents=[];decoder_paths={}
    def retain(path,expected=None,limit=200*1024**2):
        path=Path(path)
        if path in held:
            if expected and (held[path][3]!=expected['sha256'] or ('bytes' in expected and held[path][2]!=expected['bytes'])):
                raise ValueError('Conflicting original input reference.')
            return held[path]
        if path.stat().st_size>limit:raise ValueError('Fixed input exceeds finite bound.')
        if expected:
            value=a.hold(path,expected.get('bytes',path.stat().st_size),expected['sha256'])
        else:value=a.capture(path,limit)
        held[path]=value;return value
    def reference(path):
        value=held[Path(path)];return {'path':str(path),'bytes':value[2],'sha256':value[3]}
    def doc(path,expected=None):
        value=json.loads(retain(path,expected,16*1024**2)[1]);documents.append(value);sealed_documents.append(a.encode(value));return value
    def pure():
        for name,path in decoder_paths.items():
            if Path(executable(name))!=path:raise ValueError('Original decoder resolution changed.')
        if [a.encode(d) for d in documents]!=sealed_documents:raise ValueError('Admitted metadata changed.')
        for path,value in held.items():
            if a.physical(path)!=value[0]:raise ValueError('Original input/output owner or ancestry changed.')
    def tick():
        if time.monotonic()>=STARTED+510:raise TimeoutError('Original analysis deadline exhausted.')
        pure()
    def publish(path,value):
        body=a.encode(value)
        if len(body)>16*1024**2:raise ValueError('Complete measurement metadata exceeds finite bound.')
        held[path]=a.publish(path,body,completion=True);pure();return reference(path)
    result={'schema':'natural-native-canonical-pcm-measurement-v1','status':'incomplete',
        'started_monotonic':STARTED,'deadline_monotonic':STARTED+600,'analysis_deadline_monotonic':STARTED+510,
        'tracks':[],'model_calls':0,'separation_calls':0,'renders':0,'new_audio_files':0,
        'musical_entry_qualified':False,'production_activation':False,'beat_phase_qualified':False,
        'container_timestamp_mapping_qualified':False,'prior_pair_failure_preserved':True}
    output=HERE/'RESULT.json';completion=None
    try:
        protocol=doc(HERE/'PROTOCOL.json');manifest=doc(HERE/'COMMAND-MANIFEST.json')
        if manifest['candidate_metadata_root']!=str(HERE):raise ValueError('Fixed source root differs.')
        branch=doc(HERE/'BRANCH-INPUTS.json',protocol['branch_inputs_transport'])
        entries=doc(HERE/'ENTRY-RESULT.json',protocol['entry_result_transport'])
        if len(branch['pair'])!=2 or len(entries['source_entries'])!=2 or entries['entry_eligible'] is not False:
            raise ValueError('Exact conditional original pair is required.')
        for name in ('ffmpeg','ffprobe'):
            path=Path(executable(name))
            if not path.is_absolute() or path.resolve(strict=True)!=path:raise ValueError('Native decoder path must be direct.')
            decoder_paths[name]=path;retain(path,limit=256*1024**2)
            result[name+'_runtime_reference']=reference(path)
            if Path(executable(name)).resolve(strict=True)!=path:raise ValueError('Native decoder resolution changed.')
        prepared=[]
        for index,(pair,row) in enumerate(zip(branch['pair'],entries['source_entries'])):
            entry=row['prepared_entry']
            if not entry or entry['source_index']!=index or entry['render_authorized'] is not False:
                raise ValueError('Both original conditional entry geometries are required.')
            source=pair['source_reference'];canonical=pair['separation_canonical_reference'];timeline=entry['original_native_timeline']
            separation=doc(pair['branches']['stems']['artifact_reference']['path'],pair['branches']['stems']['artifact_reference'])
            if (separation['status']!='complete' or separation['source_sha256']!=source['sha256']
                    or separation['source']!=source['path'] or separation['canonical_path']!=canonical['path']
                    or separation['canonical_sha256']!=canonical['sha256']
                    or entry['original_source']['sha256']!=source['sha256']
                    or entry['original_source']['path']!=source['path']
                    or entry['separation_reference']!=pair['branches']['stems']['artifact_reference']):
                raise ValueError('Original source/separation/entry association differs.')
            if (timeline['method']!='native_decoded_frame_count' or timeline['sample_rate_hz']!=44100
                    or timeline['channels']!=2 or timeline['frames']!=separation['canonical_frames']):
                raise ValueError('This fixed experiment requires original native44100 stereo and equal declared counts.')
            frames=timeline['frames'];boundaries=entry['geometry']['canonical_boundary_frames']
            if boundaries!=protocol['tracks'][index]['canonical_boundary_frames'] or len(boundaries)!=9:
                raise ValueError('Exact predeclared entry boundaries differ.')
            if any(type(f) is not int or not 0<=f<frames for f in boundaries) or any(b<=a for a,b in zip(boundaries,boundaries[1:])):
                raise ValueError('Original boundary order or coverage differs.')
            retain(source['path'],source);retain(canonical['path'],canonical)
            prepared.append((source,canonical,timeline,boundaries,frames))
        tick()
        result['input_seal_reference']=publish(HERE/'INPUTS-SEALED.json',{
            'schema':'natural-native-canonical-original-inputs-v1','status':'all_original_inputs_held_before_decode',
            'protocol_reference':reference(HERE/'PROTOCOL.json'),'original_saved_entry_reference':protocol['original_saved_entry_reference'],
            'fresh_metadata_copy_ownership_not_historical_continuity':True,
            'original_inputs':[{'reference':reference(p),'physical':v[0]} for p,v in held.items()],
            'source_method':'Unchanged native FFmpeg decoded_stream with no -ar/-ac; canonical WAV lossless float read.',
            'prior_fine_phase_is_not_used_as_mapping_truth':True})
        for index,(source,canonical,timeline,boundaries,frames) in enumerate(prepared):
            tick()
            if STARTED+510-time.monotonic()<210:raise TimeoutError('No original allowance for one bounded native decode.')
            header=probe(Path(source['path']));tick()
            if (header['sample_rate_hz'],header['channels'])!=(44100,2):raise ValueError('Native header differs from original timeline.')
            snapshots=[]
            for boundary in boundaries:
                # Fixed centered1024-frame reference, fixed +/-1024 search, no padding.
                left=boundary-512;right=boundary+512;lo=left-1024;hi=right+1024
                snapshots.append({'boundary':boundary,'left':left,'right':right,'lo':lo,'hi':hi,
                    'supported':0<=lo<hi<=frames,'native':np.empty((3072,2),np.float32) if 0<=lo<hi<=frames else None,
                    'copied':0})
            native_hash=hashlib.sha256();canonical_hash=hashlib.sha256();offset=0;different=0;squared=0.;maximum=0.
            with Path(canonical['path']).open('rb') as raw_canonical:
                if a.fields(os.fstat(raw_canonical.fileno()))!=held[Path(canonical['path'])][0][:-1]:
                    raise ValueError('Canonical descriptor differs from original owner.')
                with sf.SoundFile(raw_canonical,mode='r',closefd=False) as wav:
                    if (wav.frames,wav.samplerate,wav.channels,wav.subtype)!=(frames,44100,2,'FLOAT'):
                        raise ValueError('Canonical original header differs.')
                    with decoded_stream(Path(source['path'])) as stream:
                        while True:
                            tick();raw=stream.read(65536*8)
                            if not raw:break
                            if len(raw)%8 or len(raw)>65536*8:raise ValueError('Incomplete native float frame.')
                            count=len(raw)//8;native=np.frombuffer(raw,dtype='<f4').reshape(count,2)
                            if offset+count>frames:raise ValueError('Native decode exceeds original frame count.')
                            saved=wav.read(count,dtype='float32',always_2d=True)
                            if (saved.shape!=native.shape or not np.isfinite(native).all() or not np.isfinite(saved).all()
                                    or np.max(np.abs(native),initial=0)>1e6 or np.max(np.abs(saved),initial=0)>1e6):
                                raise ValueError('Incomplete or nonfinite original PCM.')
                            native_hash.update(raw);canonical_hash.update(saved.astype('<f4',copy=False).tobytes())
                            different+=int(np.count_nonzero(native.view('<u4')!=saved.view('<u4')))
                            error=native.astype(np.float64)-saved.astype(np.float64)
                            squared+=float(np.sum(error*error));maximum=max(maximum,float(np.max(np.abs(error),initial=0)))
                            for window in snapshots:
                                if not window['supported']:continue
                                lo=max(offset,window['lo']);hi=min(offset+count,window['hi'])
                                if hi>lo:
                                    window['native'][lo-window['lo']:hi-window['lo']]=native[lo-offset:hi-offset]
                                    window['copied']+=hi-lo
                            offset+=count
                    if offset!=frames or wav.read(1,dtype='float32',always_2d=True).shape!=(0,2):
                        raise ValueError('Complete original decoded frame count differs.')
                    exact=different==0
                    if exact!=(native_hash.hexdigest()==canonical_hash.hexdigest()):raise ValueError('Full sample digest/equality disagreement.')
                    boundary_rows=[]
                    for window in snapshots:
                        tick();row={'canonical_frame':window['boundary'],'search_offsets':[-1024,1024],
                            'reference_interval':[window['left'],window['right']],'full_search_support':window['supported']}
                        if exact:
                            row.update(status='exact_same_index_pcm_mapping',native_decoded_frame=window['boundary'],sample_coordinate_offset=0)
                        elif not window['supported']:
                            row.update(status='correlation_unavailable_edge_support',native_decoded_frame=None)
                        else:
                            if window['copied']!=3072:raise ValueError('Incomplete declared native correlation window.')
                            wav.seek(window['left']);reference_pcm=wav.read(1024,dtype='float64',always_2d=True)
                            native_pcm=window['native'].astype(np.float64)
                            reference_pcm-=np.mean(reference_pcm,axis=0)
                            power=float(np.sum(reference_pcm**2));dots=sum(np.correlate(native_pcm[:,c],reference_pcm[:,c],mode='valid') for c in (0,1))
                            sums=np.vstack((np.zeros((1,2)),np.cumsum(native_pcm,axis=0)))
                            powers=np.vstack((np.zeros((1,2)),np.cumsum(native_pcm**2,axis=0)))
                            denominator=np.sum(powers[1024:]-powers[:-1024]-(sums[1024:]-sums[:-1024])**2/1024,axis=1)
                            values=[float(d/math.sqrt(v*power)) if v>0 and power>0 else None for d,v in zip(dots,denominator)]
                            finite=[v for v in values if v is not None]
                            maximum_correlation=max(finite) if finite else None
                            row.update(status='correlation_observation_only',native_decoded_frame=None,
                                offsets=list(range(-1024,1025)),normalized_channel_joint_correlations=values,
                                maximum_correlation=maximum_correlation,
                                all_exact_maximum_offsets=[i-1024 for i,v in enumerate(values) if v is not None and v==maximum_correlation],
                                fitted_offset_applied=False,correlation_is_coordinate_truth=False)
                        boundary_rows.append(row)
                if a.fields(os.fstat(raw_canonical.fileno()))!=held[Path(canonical['path'])][0][:-1]:
                    raise ValueError('Canonical descriptor changed during observation.')
            result['tracks'].append({'source_index':index,'source_reference':source,'canonical_reference':reference(canonical['path']),
                'native_frame_count':offset,'canonical_frame_count':frames,'sample_rate_hz':44100,'channels':2,
                'different_float32_sample_values':different,'full_decoded_pcm_equal':exact,
                'native_pcm_sha256':native_hash.hexdigest(),'canonical_pcm_sha256':canonical_hash.hexdigest(),
                'max_absolute_sample_difference':maximum,'sample_rms_difference':math.sqrt(squared/(frames*2)),
                'mapping':{'status':'exact_decoded_pcm_coordinate_identity' if exact else 'unqualified_observed_difference',
                    'native_frames_per_canonical_frame':[1,1] if exact else None,'native_origin_frame':0 if exact else None,
                    'native_coordinate_definition':'Frame0 is first PCM frame yielded by the recorded unchanged native FFmpeg decoder; not MP3 packet/container time.',
                    'complete_original_recording_compared':True,'phase_offset_fitted':False,'tempo_or_beat_scores_used':False},
                'saved_entry_boundaries':boundary_rows,'container_duration_seconds_descriptive':header['duration_seconds'],
                'original_native_timeline':timeline,'native_time_mapping_is_musical_beat_truth':False})
            tick()
        tick();a.prove(held);tick()
        result.update(status='complete_two_source_pcm_measurement_only',all_original_bytes_and_owners_reproved=True,
            exact_coordinate_mapping_tracks=sum(t['full_decoded_pcm_equal'] for t in result['tracks']))
    except BaseException as primary:
        result.update(status='failed_measurement',error={'type':type(primary).__name__,'message':str(primary),'traceback':traceback.format_exc()[-16000:]})
    try:
        completion=publish(output,result)
        print(json.dumps({'result_path':str(output),**{k:completion[k] for k in ('bytes','sha256')},'status':result['status']}),flush=True)
        if result['status']=='complete_two_source_pcm_measurement_only' and time.monotonic()>=STARTED+510:
            raise TimeoutError('Original analysis deadline expired through completion publication.')
        pure()
    except BaseException as primary:
        try:
            if output in held and a.physical(output)==held[output][0]:output.unlink()
        except BaseException as secondary:primary.add_note('Owned completion cleanup failed: '+repr(secondary))
        raise
    return 0 if result['status']=='complete_two_source_pcm_measurement_only' else 1


if __name__=='__main__':
    import math
    raise SystemExit(main())
