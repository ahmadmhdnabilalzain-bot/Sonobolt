"""Experimental pulse-aligned candidates, with explicit abstention and evidence."""
import numpy as np
from .engine import analyze
from .transition import transition
from .passages import compare_passages
from .cache import atomic_json
from pathlib import Path
import uuid


def _word_activity_summary(first, second, plan):
    """Keep exact aggregate timing evidence bounded across a candidate search."""
    from .word_overlap import compare_word_activity
    result = compare_word_activity(
        first, second,
        first_start=plan['first_start']+plan['first_duration']-plan['overlap'],
        first_end=plan['first_start']+plan['first_duration'],
        second_start=plan['second_start'],
        second_end=plan['second_start']+plan['overlap']*plan['second_tempo'],
        second_tempo_multiplier=plan['second_tempo'])
    summaries = [result['simultaneous_reported_word_activity'],
                 result['joint_accepted_word_timing_coverage']]
    for name in ('first', 'second'):
        summaries.extend([result[name]['reported_word_activity'],
                          result[name]['accepted_word_timing_coverage']])
    for summary in summaries:
        summary['intervals'] = []
        summary['omitted_interval_count'] = summary['interval_count']
    result['configuration']['interval_output'] = 'Aggregate only in candidate search; all interval lists omitted.'
    return result


def pulse_plan(first, second, *, pulse_count=16, first_index=0, second_index=0):
    if not isinstance(pulse_count, int) or isinstance(pulse_count, bool) or not 4 <= pulse_count <= 64:
        raise ValueError('Pulse count must be an integer from 4 to 64; no bar/meter assumption is made.')
    a = first['analysis']['rhythm']['beats_seconds']
    b = second['analysis']['rhythm']['beats_seconds']
    if any(isinstance(v,bool) or not isinstance(v,int) or v < 0 for v in (first_index,second_index)):
        raise ValueError('Pulse indices must be nonnegative integers.')
    a, b = a[first_index:], b[second_index:]
    count = pulse_count * 2
    if len(a) <= count or len(b) <= count:
        raise ValueError('Insufficient detected pulse evidence for this candidate.')
    # Explicit pulse windows, not guessed chorus labels.
    av, bv = np.asarray(a[:count+1]), np.asarray(b[:count+1])
    ad, bd = np.diff(av), np.diff(bv)
    if np.any(ad <= 0) or np.any(bd <= 0) or not np.all(np.isfinite(np.r_[ad,bd])):
        raise ValueError('Invalid pulse timeline.')
    overlap = av[-1]-av[pulse_count]
    tempo = (bv[pulse_count]-bv[0])/overlap
    if not .8 <= tempo <= 1.25:
        raise ValueError('Required tempo transformation exceeds the prototype limit; no half/double guess applied.')
    residual = (bv[:pulse_count+1]-bv[0])/tempo - (av[pulse_count:]-av[pulse_count])
    # Conservative operational guard, not a validated perceptual threshold.
    if np.max(np.abs(residual)) > .08:
        raise ValueError('Constant tempo cannot align the detected pulse windows within 80 ms.')
    return {'first_start': float(av[0]), 'second_start': float(bv[0]),
            'first_duration': float(av[-1]-av[0]), 'second_duration': float(bv[-1]-bv[0]),
            'second_tempo': float(tempo), 'overlap': float(overlap),
            'evidence': {'pulse_count_in_overlap': pulse_count,
                         'maximum_detected_pulse_residual_seconds': float(np.max(np.abs(residual))),
                         'guard_seconds': .08,
                         'first_pulse_index': first_index, 'second_pulse_index': second_index,
                         'limitations': ['Beat hypotheses have not been independently verified on these recordings.',
                                         'Pulse alignment is not phrase/downbeat alignment or proof of musical suitability.',
                                         'Pulse windows only; no chorus preservation, vocal avoidance or artistic ranking.']}}


def search_pulse_candidates(first, second, *, pulse_count=16):
    """Bounded source-bound plans and dimension tradeoffs, without rendering."""
    if isinstance(pulse_count,bool) or not isinstance(pulse_count,int) or not 4<=pulse_count<=64:
        raise ValueError('Pulse count must be an integer from 4 to 64.')
    from .candidate_comparison import compare_candidates
    from .cut_boundaries import prepare_cut_evidence,observe_cut_boundaries
    cut_contexts=[prepare_cut_evidence(report) for report in (first,second)]
    options, failures = [], {}
    def anchors(report):
        last = len(report['analysis']['rhythm']['beats_seconds'])-2*pulse_count-1
        return sorted(set(np.linspace(0,last,min(12,last+1),dtype=int).tolist())) if last >= 0 else []
    for first_index in anchors(first):
        for second_index in anchors(second):
            try:
                options.append(pulse_plan(first,second,pulse_count=pulse_count,first_index=first_index,second_index=second_index))
            except ValueError as exc:
                failures[str(exc)] = failures.get(str(exc),0)+1
    if not options:
        raise ValueError('No supported pulse candidate. '+str(failures or 'Insufficient pulse evidence.'))
    options.sort(key=lambda p:(p['evidence']['maximum_detected_pulse_residual_seconds'], abs(np.log(p['second_tempo']))))
    identities=[first['source']['sha256'],second['source']['sha256']]
    records=[]
    for plan in options:
        plan['evidence']['source_sha256']=list(identities)
        try:
            passage=compare_passages(first,second,
                first_start=plan['first_start']+plan['first_duration']-plan['overlap'],
                first_end=plan['first_start']+plan['first_duration'],
                second_start=plan['second_start'],
                second_end=plan['second_start']+plan['overlap']*plan['second_tempo'])
            cuts={name:observe_cut_boundaries(context,[
                {'id':'source_entry','time_seconds':plan[name+'_start']},
                {'id':'source_exit','time_seconds':plan[name+'_start']+plan[name+'_duration']}])
                for name,context in zip(('first','second'),cut_contexts)}
            words = _word_activity_summary(first, second, plan)
        except ValueError as exc:
            reason='Unsupported passage evidence: '+str(exc)
            failures[reason]=failures.get(reason,0)+1
            continue
        records.append({'candidate_plan':plan,'passage_comparison':passage,'cut_boundaries':cuts,
                        'word_activity_comparison':words})
    if not records:raise ValueError('No supported pulse candidate with contained passage evidence. '+str(failures))
    return {'status':'provisional','candidates':records,'comparison':compare_candidates(records),
            'rejected_by_reason':failures,'source_sha256':identities,
            'ordering':'Smallest detected pulse residual, then absolute log tempo change; not artistic ranking.'}


def render_pulse_candidate(first_path, second_path, output_root, *, pulse_count=16):
    first, second = analyze(first_path), analyze(second_path)
    search=search_pulse_candidates(first,second,pulse_count=pulse_count)
    options=[row['candidate_plan'] for row in search['candidates']]
    plan = options[0]
    controls = {k:v for k,v in plan.items() if k != 'evidence'}
    identities=[first['source']['sha256'],second['source']['sha256']]
    plan['evidence']['source_sha256']=identities
    result = transition(first_path, second_path, output_root, expected_source_sha256=identities, **controls)
    if [deck['source_sha256'] for deck in result['decks']] != identities:
        result.update(status='failed',error='Rendered decks do not match pulse-analysis sources.')
        atomic_json(Path(result['folder'])/'performance.json',result)
        raise ValueError(result['error'])
    result['candidate_plan'] = plan
    result['candidate_search'] = {'accepted': len(options), 'rejected_by_reason': search['rejected_by_reason'],
                                  'selection': 'Smallest detected pulse residual, then smallest absolute log tempo change; not artistic ranking.',
                                  'alternatives': options[1:4]}
    result['candidate_search']['dimension_comparison']=search['comparison']
    result['passage_comparison'] = search['candidates'][0]['passage_comparison']
    result['cut_boundaries'] = search['candidates'][0]['cut_boundaries']
    result['word_activity_comparison'] = search['candidates'][0]['word_activity_comparison']
    result['status'] = 'rendered_unvalidated_candidate'
    atomic_json(Path(result['folder'])/'performance.json',result)
    return result


def render_pulse_alternatives(first, second, output_root, *, pulse_count=8, max_candidates=3):
    """Render at most three short Pareto plans and audit each actual output."""
    from .cache import file_hash
    from .contracts import validate_report
    from .render_audit import audit_rendered_candidate
    if isinstance(max_candidates,bool) or not isinstance(max_candidates,int) or not 1<=max_candidates<=3:
        raise ValueError('Alternative rendering is bounded to one through three candidates.')
    for report in (first,second):validate_report(report)
    source_paths=[Path(report['source']['path']) for report in (first,second)]
    identities=[report['source']['sha256'] for report in (first,second)]
    if [file_hash(path) for path in source_paths]!=identities:
        raise ValueError('Source audio no longer matches the saved music maps.')
    search=search_pulse_candidates(first,second,pulse_count=pulse_count)
    frontier=set(search['comparison']['pareto_candidate_ids'])
    selected=[];omitted=[]
    for candidate,identity in zip(search['candidates'],search['comparison']['input_candidate_ids']):
        if identity not in frontier:continue
        plan=candidate['candidate_plan']
        duration=plan['first_duration']+plan['second_duration']/plan['second_tempo']-plan['overlap']
        if duration>60:
            omitted.append({'candidate_sha256':identity,'reason':'Expected output exceeds60second experiment bound.'})
        elif len(selected)<max_candidates:selected.append((candidate,identity))
    if not selected:raise ValueError('No Pareto candidate fits the60second rendering bound.')
    folder=Path(output_root).resolve()/('transition-alternatives-'+uuid.uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    result={'status':'running','folder':str(folder),'source_sha256':identities,'search':search,
            'rendered_candidates':[],'omitted':omitted,'limits':{
                'maximum_candidates':max_candidates,'maximum_output_seconds_per_candidate':60},
            'selection':'First bounded Pareto plans in pulse-residual/tempo ordering; no artistic winner.',
            'limitations':['Analysis may contain incorrect pulse hypotheses or missing vocal/phrase evidence.',
                           'Technical render audit does not establish musical quality.']}
    atomic_json(folder/'alternatives.json',result)
    for candidate,identity in selected:
        plan=candidate['candidate_plan'];row={'candidate_sha256':identity,'status':'running'}
        try:
            performance=transition(*source_paths,folder,expected_source_sha256=identities,
                                   **{k:v for k,v in plan.items() if k!='evidence'})
            rendered=Path(performance['folder'])/'transition.wav'
            audit=audit_rendered_candidate(performance,rendered)
            atomic_json(Path(performance['folder'])/'technical-audit.json',audit)
            row.update(status='contract_failed' if audit['contract_errors'] else 'rendered_unvalidated',
                       performance_path=str(Path(performance['folder'])/'performance.json'),
                       audit_path=str(Path(performance['folder'])/'technical-audit.json'),
                       output_path=str(rendered),output_sha256=performance['output_sha256'],audit=audit)
        except Exception as exc:
            row.update(status='failed',error=f'{type(exc).__name__}: {exc}')
        result['rendered_candidates'].append(row)
        atomic_json(folder/'alternatives.json',result)
    success=sum(row['status']=='rendered_unvalidated' for row in result['rendered_candidates'])
    result['status']='rendered_unvalidated_alternatives' if success==len(selected) else 'partial' if success else 'failed'
    atomic_json(folder/'alternatives.json',result)
    return result
