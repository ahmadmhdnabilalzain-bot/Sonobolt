"""Parse GuitarSet's string-derived JAMS references without executing metadata."""
import math
import numpy as np


def observations(data):
    if isinstance(data,list):
        return data
    if isinstance(data,dict) and {'time','duration','value'}<=data.keys():
        lengths={len(data[k]) for k in ('time','duration','value')}
        if len(lengths)!=1:
            raise ValueError('Mismatched JAMS observation arrays.')
        return [dict(time=t,duration=d,value=v) for t,d,v in zip(data['time'],data['duration'],data['value'])]
    raise ValueError('Unsupported JAMS observation layout.')


def parse_guitarset(record):
    duration=float(record['file_metadata']['duration'])
    if not math.isfinite(duration) or not 0<duration<=1200:
        raise ValueError('Invalid reference duration.')
    contours={}; notes=[]; beats=[]; seen_notes=set(); issues=[]
    for annotation in record['annotations']:
        namespace=annotation['namespace']
        if namespace not in {'pitch_contour','note_midi','beat_position'}:
            continue
        string=annotation['annotation_metadata'].get('data_source')
        if namespace in {'pitch_contour','note_midi'} and string not in set('012345'):
            raise ValueError('Invalid reference string identity.')
        rows=observations(annotation['data'])
        previous=-1.
        for row in rows:
            t=float(row['time']); length=float(row['duration'])
            if not math.isfinite(t) or not math.isfinite(length) or length<0 or t<0 or t<previous or t+length>duration+.02:
                raise ValueError('Invalid reference timeline.')
            previous=t
        if namespace=='pitch_contour':
            if string in contours:
                raise ValueError('Duplicate string contour.')
            values=[]
            for r in rows:
                v=r['value']; frequency=float(v['frequency'])
                if not math.isfinite(frequency) or frequency<0:
                    raise ValueError('Invalid reference frequency.')
                if v['voiced'] and frequency==0:
                    issues.append({'kind':'voiced_with_zero_frequency','string':string,'time_seconds':float(r['time'])})
                if v['voiced'] and frequency>0:
                    values.append((float(r['time']),frequency))
            contours[string]=np.asarray(values,dtype=float).reshape(-1,2)
        elif namespace=='note_midi':
            if string in seen_notes:
                raise ValueError('Duplicate string note annotation.')
            seen_notes.add(string)
            for r in rows:
                midi=float(r['value'])
                if not math.isfinite(midi) or not 0<=midi<=127 or r['duration']<=0:
                    raise ValueError('Invalid reference note.')
                notes.append({'string':string,'start_seconds':float(r['time']),
                    'end_seconds':float(r['time']+r['duration']),'continuous_midi':midi})
        else:
            beats.extend({'time_seconds':float(r['time']),'position':r['value']['position'],
                          'measure':r['value']['measure'],'beats_per_measure':r['value']['num_beats']} for r in rows)
    if set(contours)!=set('012345') or seen_notes!=set('012345'):
        raise ValueError('Six independent string contours and note annotations are required.')
    return {'duration_seconds':duration,'contours':contours,'notes':notes,'beats':beats,'annotation_issues':issues,
            'annotation_method':'String-derived pitch/note estimates; provided metrical reference, not universal ground truth.'}


def reference_pitch_grid(reference,step=.02,contour_tolerance=.004):
    times=np.arange(step/2,reference['duration_seconds'],step)
    states=np.full(len(times),'unknown',dtype=object)
    frequencies=np.full(len(times),np.nan)
    active_notes=np.zeros((6,len(times)),dtype=bool)
    pitches=np.full((6,len(times)),np.nan)
    for row in reference['notes']:
        active_notes[int(row['string'])] |= (times>=row['start_seconds']) & (times<row['end_seconds'])
    for string,contour in reference['contours'].items():
        if not len(contour):
            continue
        insertion=np.searchsorted(contour[:,0],times)
        left=np.clip(insertion-1,0,len(contour)-1); right=np.clip(insertion,0,len(contour)-1)
        nearest=np.where(abs(contour[left,0]-times)<=abs(contour[right,0]-times),left,right)
        valid=abs(contour[nearest,0]-times)<=contour_tolerance
        pitches[int(string),valid]=contour[nearest[valid],1]
    for i in range(len(times)):
        n=int(active_notes[:,i].sum()); present=np.isfinite(pitches[:,i]); count=int(present.sum())
        if n==0 and count==0:
            states[i]='no_annotated_note'
        elif n>1 or count>1:
            states[i]='polyphonic'
        elif n==1 and count==1 and active_notes[present,i].all():
            states[i]='monophonic'; frequencies[i]=pitches[present,i][0]
    # Invalid reference observations remain unknown even outside annotated notes.
    for issue in reference.get('annotation_issues',[]):
        invalid=abs(times-issue['time_seconds'])<=contour_tolerance
        states[invalid]='unknown'; frequencies[invalid]=np.nan
    return times,states,frequencies
