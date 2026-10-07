"""Pure simultaneous estimated word activity; no silence or artistic judgement."""
import hashlib
import json
import math
import re
from pathlib import Path

MAX_EVENTS=100000
MAX_OUTPUT=256
CONTAINMENT_TOLERANCE_SECONDS=1e-6

def _number(x):
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x):raise ValueError('Expected finite number')
    return float(x)

def _hash(x):
    raw=json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if len(raw)>32*1024**2:raise ValueError('Inputs exceed 32 MiB')
    return hashlib.sha256(raw).hexdigest()

def _union(rows):
    result=[]
    for a,b in sorted(rows):
        if result and a<=result[-1][1]:result[-1][1]=max(b,result[-1][1])
        else:result.append([a,b])
    return result

def _intersection(a,b):
    rows=[];i=j=0
    while i<len(a) and j<len(b):
        begin=max(a[i][0],b[j][0]);end=min(a[i][1],b[j][1])
        if begin<end:rows.append([begin,end])
        if a[i][1]<b[j][1]:i+=1
        else:j+=1
    return rows

def _length(rows):return sum(b-a for a,b in rows)

def _summary(rows):
    return {'duration_seconds':_length(rows),'intervals':rows[:MAX_OUTPUT],'interval_count':len(rows),'omitted_interval_count':max(0,len(rows)-MAX_OUTPUT)}

def _prepare(report,start,end,speed):
    try:
        source=report['source'];identity=source['sha256'];duration=_number(source['duration_seconds'])
        if not isinstance(identity,str) or not re.fullmatch('[0-9a-f]{64}',identity):raise ValueError('Invalid source identity')
        if not 0<duration<=1200 or not 0<=start<end<=duration:raise ValueError('Invalid source range')
        branch=report.get('analysis',{}).get('lyrics')
        activity=[];coverage=[];projected=[];count=0
        if branch is not None:
            if branch.get('source_sha256')!=identity or abs(_number(branch.get('duration_seconds'))-duration)>.001:raise ValueError('Lyric source/timeline mismatch')
            windows=branch.get('windows',[])
            if not isinstance(windows,list) or len(windows)>MAX_EVENTS:raise ValueError('Invalid windows')
            for window in windows:
                wa=0.;wb=duration
                if 'start_seconds' in window or 'end_seconds' in window:
                    wa=_number(window.get('start_seconds'));wb=_number(window.get('end_seconds'))
                    if not 0<=wa<wb<=duration:raise ValueError('Invalid window range')
                segments=window.get('segments',[])
                if not isinstance(segments,list):raise ValueError('Invalid segments')
                count+=len(segments)
                if count>MAX_EVENTS:raise ValueError('Too many events')
                for segment in segments:
                    words=segment.get('words',[])
                    if not isinstance(words,list):raise ValueError('Invalid words')
                    count+=len(words)
                    if count>MAX_EVENTS:raise ValueError('Too many events')
                    spans=[]
                    for word in words:
                        a=_number(word['start_seconds']);b=_number(word['end_seconds'])
                        if not 0<=a<b<=duration:raise ValueError('Invalid word range')
                        spans.append([a,b])
                    if not spans:
                        if 'start_seconds' in segment or 'end_seconds' in segment:
                            sa=_number(segment.get('start_seconds'));sb=_number(segment.get('end_seconds'))
                            if not 0<=sa<sb<=duration or sa<wa-CONTAINMENT_TOLERANCE_SECONDS or sb>wb+CONTAINMENT_TOLERANCE_SECONDS:raise ValueError('Empty segment outside declared window; unsupported evidence')
                        continue
                    a=_number(segment.get('start_seconds',min(x[0] for x in spans)))
                    b=_number(segment.get('end_seconds',max(x[1] for x in spans)))
                    if not 0<=a<b<=duration:raise ValueError('Invalid segment range')
                    tolerance=CONTAINMENT_TOLERANCE_SECONDS
                    if a<wa-tolerance or b>wb+tolerance:raise ValueError('Segment outside declared window; unsupported evidence')
                    if any(x<a-tolerance or y>b+tolerance for x,y in spans):raise ValueError('Word outside segment; unsupported evidence')
                    accepted=branch.get('status')=='complete' and window.get('status') in (None,'transcribed_candidate') and segment.get('status') in (None,'estimated')
                    projected.append({'segment':[a,b],'words':spans,'accepted':accepted})
                    if accepted:coverage.append([a,b]);activity.extend(spans)
        def transform(rows):return _union([[(max(a,start)-start)/speed,(min(b,end)-start)/speed] for a,b in rows if max(a,start)<min(b,end)])
        binding={'source_sha256':identity,'duration_seconds':duration,'branch_status':None if branch is None else branch.get('status'),'events':projected,'provenance':None if branch is None else {k:branch.get(k) for k in ('model','method','configuration','implementation_fingerprint')}}
        return {'source_sha256':identity,'consumed_inputs_sha256':_hash(binding),'activity':transform(activity),'coverage':transform(coverage)}
    except (KeyError,TypeError,AttributeError,IndexError) as error:raise ValueError('Malformed word evidence') from error

def compare_word_activity(first_report,second_report,*,first_start,first_end,second_start,second_end,second_tempo_multiplier=1.0):
    """Second source offsets are divided by tempo multiplier; first remains 1x."""
    a,b,c,d,s=map(_number,(first_start,first_end,second_start,second_end,second_tempo_multiplier))
    if not .8<=s<=1.25:raise ValueError('Tempo multiplier must be .8..1.25')
    duration=b-a
    if not math.isclose(duration,(d-c)/s,rel_tol=0,abs_tol=1e-9):raise ValueError('Transformed region durations differ')
    first=_prepare(first_report,a,b,1.0);second=_prepare(second_report,c,d,s)
    query={'first':{k:first[k] for k in ('source_sha256','consumed_inputs_sha256')},'second':{k:second[k] for k in ('source_sha256','consumed_inputs_sha256')},'first_range':[a,b],'second_range':[c,d],'second_tempo_multiplier':s}
    both=_intersection(first['activity'],second['activity'])
    covered=_intersection(first['coverage'],second['coverage'])
    for side in (first,second):
        side['reported_word_activity']=_summary(side.pop('activity'))
        side['accepted_word_timing_coverage']=_summary(side.pop('coverage'))
        side['unknown_coverage_seconds']=max(0,duration-side['accepted_word_timing_coverage']['duration_seconds'])
    return {'status':'complete','capability_status':'estimated','method':'simultaneous-reported-word-activity-v1','duration_seconds':duration,'first':first,'second':second,'simultaneous_reported_word_activity':_summary(both),'joint_accepted_word_timing_coverage':_summary(covered),'unknown_either_source_seconds':max(0,duration-_length(covered)),'transformation':query,'query_sha256':_hash(query),'implementation_fingerprint':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'limits':['Word spans are estimates; accepted segment coverage does not establish silence between words.','Missing/skipped ASR and gaps outside accepted word-timed segments are unknown.','No text, artistic clash score, or source-audio rehash is provided.'],'configuration':{'max_events':MAX_EVENTS,'max_output_intervals':MAX_OUTPUT,'interval_policy':'half-open; union before intersection','containment_tolerance_seconds':CONTAINMENT_TOLERANCE_SECONDS}}
