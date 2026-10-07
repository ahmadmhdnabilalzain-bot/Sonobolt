"""Pure Pareto comparisons of existing pulse plans and passage measurements."""
import hashlib,json,math,re

DIMENSIONS={
 'pulse_residual_seconds':'Maximum residual between detected pulse hypotheses after the planned constant tempo transform; not rendered timing.',
 'abs_log_tempo_change':'Absolute natural logarithm of the incoming tempo multiplier.',
 'abs_level_difference_db':'Absolute difference of passage mean frame RMS dBFS; not perceived loudness.',
 'abs_low_band_ratio_difference':'Absolute difference between passage mean low-band ratios.',
 'both_have_vocal_evidence_score':'Minimum of two passage maximum uncalibrated vocal scores; not a vocal clash label.'}
DEFAULT=('pulse_residual_seconds','abs_log_tempo_change')

def _finite(v,label,low=None,high=None):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or low is not None and v<low or high is not None and v>high:raise ValueError('Invalid '+label)
    return float(v)

def _hash(v):return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()

def compare_candidates(candidates,*,minimize=DEFAULT):
    """Compare 1..256 records with existing candidate_plan/passage_comparison keys.

    Each plan must carry evidence.source_sha256, as the selected candidate already
    does in candidates.py. Alternative generation must bind its source hashes
    before calling this function. All records must refer to the same ordered pair.
    Optional dimensions are minimized only when explicitly requested. Missing any
    selected dimension makes that pair incomparable, never a zero-cost dimension.
    """
    if not isinstance(candidates,(list,tuple)) or not 1<=len(candidates)<=256:raise ValueError('Expected one to256 candidate records')
    if isinstance(minimize,(str,bytes)) or not isinstance(minimize,(list,tuple)) or not minimize or len(minimize)>len(DIMENSIONS) or any(not isinstance(d,str) or d not in DIMENSIONS for d in minimize) or len(set(minimize))!=len(minimize):raise ValueError('Invalid explicit dimension selection')
    try:encoded=json.dumps(candidates,allow_nan=False,ensure_ascii=False)
    except (TypeError,ValueError) as e:raise ValueError('Candidate evidence must be finite JSON data') from e
    if len(encoded.encode())>2*1024**2:raise ValueError('Candidate evidence exceeds2MiB budget')
    rows=[];identities=None;seen=set()
    for candidate in candidates:
        if not isinstance(candidate,dict) or not isinstance(candidate.get('candidate_plan'),dict):raise ValueError('Existing candidate_plan record required')
        plan=candidate['candidate_plan'];e=plan.get('evidence',{})
        if not isinstance(e,dict):raise ValueError('Invalid plan evidence')
        sources=e.get('source_sha256')
        if not isinstance(sources,list) or len(sources)!=2 or any(not isinstance(s,str) or re.fullmatch('[0-9a-f]{64}',s) is None for s in sources):raise ValueError('Plan source identities required')
        if identities is None:identities=sources
        if sources!=identities:raise ValueError('Candidates belong to different ordered source pairs')
        controls={k:_finite(plan.get(k),k,0,1200) for k in ['first_start','second_start','first_duration','second_duration','overlap']}
        tempo=_finite(plan.get('second_tempo'),'second_tempo',.8,1.25)
        if min(controls['first_duration'],controls['second_duration'],controls['overlap'])<=0 or controls['overlap']>min(controls['first_duration'],controls['second_duration']/tempo)+1e-9:raise ValueError('Invalid positive passage/overlap dimensions')
        if any(controls[p+'_start']+controls[p+'_duration']>1200 for p in ['first','second']):raise ValueError('Passage exceeds supported source duration ceiling')
        residual=_finite(e.get('maximum_detected_pulse_residual_seconds'),'pulse residual',0)
        guard=_finite(e.get('guard_seconds'),'pulse guard',0,.08)
        count=e.get('pulse_count_in_overlap')
        if isinstance(count,bool) or not isinstance(count,int) or not 4<=count<=64 or residual>guard:raise ValueError('Unsupported pulse-plan evidence')
        values=dict.fromkeys(DIMENSIONS);values.update(pulse_residual_seconds=residual,abs_log_tempo_change=abs(math.log(tempo)))
        passage=candidate.get('passage_comparison')
        if passage is not None:
            if not isinstance(passage,dict) or passage.get('status')!='provisional':raise ValueError('Expected existing provisional passage comparison')
            expected=[(controls['first_start']+controls['first_duration']-controls['overlap'],controls['first_start']+controls['first_duration']), (controls['second_start'],controls['second_start']+controls['overlap']*tempo)]
            for i,key in enumerate(['first','second']):
                region=passage.get(key,{})
                if not isinstance(region,dict) or region.get('source_sha256')!=sources[i]:raise ValueError('Passage source mismatch')
                if any(abs(_finite(region.get(k),'passage timeline')-v)>1e-8 for k,v in zip(['start_seconds','end_seconds'],expected[i])):raise ValueError('Passage controls/timeline mismatch')
            level=passage.get('second_minus_first_level_db');vocal=passage.get('both_have_vocal_evidence_score')
            if level is not None:values['abs_level_difference_db']=abs(_finite(level,'passage level difference'))
            if vocal is not None:values['both_have_vocal_evidence_score']=_finite(vocal,'vocal evidence',0,1)
            bands=[passage[k].get('mean_low_band_ratio') for k in ['first','second']]
            for b in bands:
                if b is not None:_finite(b,'low band ratio',0,1)
            if all(b is not None for b in bands):values['abs_low_band_ratio_difference']=abs(bands[1]-bands[0])
        identity=_hash(candidate)
        if identity in seen:raise ValueError('Duplicate candidate evidence')
        seen.add(identity)
        rows.append({'candidate_sha256':identity,'dimensions':{d:{'status':'unknown' if v is None else 'measured_or_estimated','value':v} for d,v in values.items()},'missing_selected_dimensions':[d for d in minimize if values[d] is None],'dominated_by':[],'dominates':[],'incomparable_with':[],'tradeoff_with':[],'equivalent_dimensions_with':[]})
    input_candidate_ids=[r['candidate_sha256'] for r in rows]
    rows.sort(key=lambda r:r['candidate_sha256'])
    for i,a in enumerate(rows):
        for b in rows[i+1:]:
            if a['missing_selected_dimensions'] or b['missing_selected_dimensions']:
                a['incomparable_with'].append(b['candidate_sha256']);b['incomparable_with'].append(a['candidate_sha256']);continue
            av=[a['dimensions'][d]['value'] for d in minimize];bv=[b['dimensions'][d]['value'] for d in minimize]
            ab=all(x<=y for x,y in zip(av,bv)) and any(x<y for x,y in zip(av,bv))
            ba=all(y<=x for x,y in zip(av,bv)) and any(y<x for x,y in zip(av,bv))
            if ab:a['dominates'].append(b['candidate_sha256']);b['dominated_by'].append(a['candidate_sha256'])
            elif ba:b['dominates'].append(a['candidate_sha256']);a['dominated_by'].append(b['candidate_sha256'])
            elif av==bv:
                a['equivalent_dimensions_with'].append(b['candidate_sha256']);b['equivalent_dimensions_with'].append(a['candidate_sha256'])
            else:
                a['incomparable_with'].append(b['candidate_sha256']);b['incomparable_with'].append(a['candidate_sha256'])
                a['tradeoff_with'].append(b['candidate_sha256']);b['tradeoff_with'].append(a['candidate_sha256'])
    policy={'minimize':list(minimize),'comparison':'All selected dimensions known for both; no worse in every dimension and strictly better in at least one. No tolerance or weighted sum.','unknown_policy':'Missing selected dimension prevents pairwise dominance; incomplete candidates are separate from complete Pareto frontier.'}
    return {'status':'complete','source_sha256':identities,'input_candidate_ids':input_candidate_ids,'comparison_sha256':_hash({'policy':policy,'candidate_ids':[r['candidate_sha256'] for r in rows]}),'policy':policy,'dimension_definitions':DIMENSIONS,'candidates':rows,
        'pareto_candidate_ids':[r['candidate_sha256'] for r in rows if not r['dominated_by'] and not r['missing_selected_dimensions']],
        'insufficient_evidence_candidate_ids':[r['candidate_sha256'] for r in rows if r['missing_selected_dimensions']],
        'limitations':['Pareto membership is a dimension-specific tradeoff, not artistic quality or a recommended winner.','Residual compares detected pulse hypotheses, not measured rendered samples.','Minimizing level/band/vocal dimensions is an explicitly chosen objective, not an inherent musical preference.','Pure metadata validation does not rehash source audio or verify estimator correctness.']}
