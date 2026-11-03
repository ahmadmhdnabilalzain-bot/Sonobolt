"""Explicit estimated lyric/DBN entry policy; never a passed legacy voice guard."""
import bisect
import hashlib
import json
import math
from pathlib import Path
import re

ROLES=('alignment','metric','normalization')
def require(value):
    if not value:raise ValueError('labelled_entry_binding_invalid')
def integer(value):return type(value) is int and value>=0
def pin(value):return type(value) is dict and type(value.get('bytes')) is int and value['bytes']>0 and type(value.get('sha256')) is str and re.fullmatch('[0-9a-f]{64}',value['sha256']) is not None
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def check_unchanged(spec,evidence):
    for role in ROLES:
        path=Path(spec[role]['path']);require(not path.is_symlink() and identity(path)==evidence['inputs'][role])

def select_main_section(alignment):
    """Select lexical main-section evidence before grid/donor fitting.

    Earlier unknown reference main sections block entry. Reference structure
    and word times remain estimates; no catalogue-to-recording truth is claimed.
    """
    require(type(alignment) is dict and alignment.get('schema')=='labelled_section_alignment_v1')
    sections=alignment.get('sections');require(type(sections) is list and 0<len(sections)<=100)
    require(all(type(s) is dict and type(s.get('section_id')) is str and s['section_id'] for s in sections))
    require(len({s['section_id'] for s in sections})==len(sections))
    mains=[];selected=[]
    for index,section in enumerate(sections):
        if section.get('label') not in ('verse','chorus','prechorus','refrain'):continue
        require(type(section.get('occurrence')) is int and section['occurrence']>0)
        chosen=section.get('selected_candidate');mains.append((index,section,chosen))
        if chosen is None:
            require(section.get('status')=='unresolved');continue
        require(section.get('status')=='estimated' and type(chosen) is dict)
        require(type(section.get('candidates')) is list and chosen in section['candidates'])
        interval=chosen.get('start_word_interval_frames')
        require(type(interval) is list and len(interval)==2 and all(integer(v) for v in interval) and interval[0]<interval[1])
        selected.append((index,section,chosen))
    if not mains:raise ValueError('labelled_main_entry_no_main_reference_section')
    if mains[0][2] is None:raise ValueError('labelled_main_entry_first_main_unresolved')
    first=min(row[2]['start_word_interval_frames'][0] for row in selected)
    winners=[row for row in selected if row[2]['start_word_interval_frames'][0]==first]
    if len(winners)!=1:raise ValueError('labelled_main_entry_tied_source_starts')
    index,section,chosen=winners[0]
    for previous_index,previous,previous_choice in mains:
        if previous_index>=index:break
        if previous_choice is None:raise ValueError('labelled_main_entry_earlier_reference_main_unresolved')
        if previous_choice['start_word_interval_frames'][0]>=first:
            raise ValueError('labelled_main_entry_reference_order_conflict')
    return {'policy':'labelled_main_section_entry_v2','section_id':section['section_id'],
        'label':section['label'],'occurrence':section['occurrence'],
        'start_word_interval_frames':chosen['start_word_interval_frames'],
        'first_reference_main_section_id':mains[0][1]['section_id'],
        'unresolved_later_main_sections':[s['section_id'] for i,s,c in mains if i>index and c is None],
        'earliest_selected_before_grid_fitting':True,'later_fit_search_performed':False,
        'reference_order_and_edition_verified':False,'musical_acceptance':False}


def prepare(spec,inputs,frames,*,grid_builder):
    require(type(spec) is dict and set(spec)==set(ROLES)|{'policy','section_id'} and spec['policy'] in ('labelled_verse_entry_v1','labelled_main_section_entry_v2'))
    main_mode=spec['policy']=='labelled_main_section_entry_v2'
    require(type(spec['section_id']) is str and type(frames) is int and frames>0 and all(pin(inputs.get(k)) for k in ('source','vocals')))
    docs={};pins={}
    for role in ROLES:
        row=spec[role];require(type(row) is dict and set(row)=={'path','sha256'})
        path=Path(row['path']);require(not path.is_symlink() and path.is_file() and path.stat().st_size<=16*1024**2)
        before=identity(path);require(before['sha256']==row['sha256']);docs[role]=json.loads(path.read_bytes());require(identity(path)==before);pins[role]=before
    a,m,n=(docs[k] for k in ROLES);rate=44100
    if main_mode:
        main_selection=select_main_section(a)
        require(spec['section_id']==main_selection['section_id'])
    require(n.get('schema')=='playlist24-common-rate-admission-v1' and n.get('status')=='seven_common_rate_files_equal_length')
    require(type(n.get('common_frames')) is int and n['common_frames']==frames and type(n.get('sample_rate_hz')) is int and n['sample_rate_hz']==rate and type(n.get('channels')) is int and n['channels']==2)
    original=n['files']['source']['input_identity'];native=n['files']['source']['native_geometry'];require(pin(original))
    require(all(type(native.get(k)) is int and native[k]>0 for k in ('frames','sample_rate_hz','channels')) and native['channels']==2)
    require(abs(native['frames']/native['sample_rate_hz']-frames/rate)<=1/rate)
    require(all(n['files'][k]['output_identity']==inputs[k] for k in ('source','vocals')))
    require(a.get('schema')=='labelled_section_alignment_v1' and all(a.get(k) is False for k in ('renderer_activation','musical_acceptance','professional_audio_review_passed')))
    require(a['original_source']==dict(original,native_frames=native['frames'],sample_rate_hz=native['sample_rate_hz']))
    require(a['vocal_source']==dict(inputs['vocals'],frames=frames,sample_rate_hz=rate))
    require(m.get('schema')=='official_beatthis_metric_comparison_v1' and m.get('status')=='comparison_complete')
    require(m.get('source_identity')==inputs['source'] and m.get('source_sha256')==inputs['source']['sha256'] and m.get('original_source_identity')==original)
    require(all(m['original_native_geometry'].get(k)==native[k] for k in ('frames','sample_rate_hz','channels')))
    require(type(m.get('source_frames')) is int and m['source_frames']==frames and type(m.get('sample_rate_hz')) is int and m['sample_rate_hz']==rate and type(m.get('channels')) is int and m['channels']==2)
    require(type(m.get('time_origin_seconds')) in (int,float) and m['time_origin_seconds']==0 and m.get('all_observed_inputs_unchanged') is True)
    require(all(m.get(k) is False for k in ('source_hash_relabelled','renderer_activation','musical_acceptance')) and pin(m.get('raw_logits_identity')) and pin(m.get('checkpoint')))
    dbn=m['decoders']['dbn'];require(dbn.get('status')=='estimated_decoder_hypothesis' and dbn.get('musical_meter_verified') is False)
    require(type(dbn.get('sample_rate_hz')) is int and dbn['sample_rate_hz']==rate and type(dbn.get('time_origin_seconds')) in (int,float) and dbn['time_origin_seconds']==0)
    arrays={}
    for name in ('beat','downbeat'):
        values=dbn[name+'_frames'];seconds=dbn[name+'s_seconds']
        require(type(values) is list and 2<=len(values)<=100000 and all(integer(v) and v<frames for v in values) and all(b>a for a,b in zip(values,values[1:])))
        require(type(seconds) is list and len(seconds)==len(values) and all(type(t) in (int,float) and math.isfinite(t) and 0<=t<frames/rate for t in seconds))
        require([round(t*rate) for t in seconds]==values);arrays[name]=values
    indices=dbn['downbeat_beat_indices'];require(type(indices) is list and len(indices)==len(arrays['downbeat']) and all(integer(i) and i<len(arrays['beat']) for i in indices))
    require(all(b>a for a,b in zip(indices,indices[1:])) and [arrays['beat'][i] for i in indices]==arrays['downbeat'])
    matches=[s for s in a['sections'] if s['section_id']==spec['section_id']];require(len(matches)==1)
    section=matches[0];chosen=section.get('selected_candidate')
    if main_mode:
        require(section.get('label') in ('verse','chorus','prechorus','refrain') and type(section.get('occurrence')) is int and section['occurrence']>0 and section.get('status')=='estimated' and type(chosen) is dict and chosen in section['candidates'])
    else:
        require(section.get('label')=='verse' and section.get('occurrence')==1 and type(section['occurrence']) is int and section.get('status')=='estimated' and type(chosen) is dict and chosen in section['candidates'])
    interval=chosen['start_word_interval_frames'];require(type(interval) is list and len(interval)==2 and all(integer(v) for v in interval) and 0<=interval[0]<interval[1]<frames)
    require(type(chosen.get('proofs')) is list and len(chosen['proofs'])>0 and any(v['start_word_interval_frames']==interval for v in chosen['ordered_line_matches']))
    for proof in chosen['proofs']:
        require(pin(proof.get('raw_report_identity')) and pin(proof.get('source_identity')) and integer(proof.get('offset_frames')))
        token_range=proof.get('accepted_token_range');require(type(token_range) is list and len(token_range)==2 and all(integer(i) for i in token_range) and token_range[1]>token_range[0])
    grid=grid_builder(arrays['beat'],arrays['downbeat'],indices,rate=rate,source_sha256=inputs['source']['sha256'],method='official_beat_this_postprocessor_dbn')
    grid.update(status='estimated',events_inferred_by_decoder=True,metrical_truth_verified=False,metric_analysis_identity=pins['metric'],DBN_constraints=m['DBN_constraints'])
    grid['meter_authority']='official_DBN_3_or_4_state_hypothesis_not_time_signature'
    for value in (grid,grid.get('local_observed_evidence',{})):
        if 'all_raw_events_retained' in value:value['all_decoded_events_retained']=value.pop('all_raw_events_retained')
        if 'invented_or_projected_anchors' in value:value['additional_anchors_after_DBN']=value.pop('invented_or_projected_anchors')
    if 'raw_global_beat_spacing_histogram' in grid:grid['decoded_beat_spacing_histogram']=grid.pop('raw_global_beat_spacing_histogram')
    for run in grid.get('qualified_local_runs',[]):
        run.pop('all_boundaries_are_original_model_events',None);run['all_boundaries_are_saved_DBN_decoded_events']=True
    if 'local_observed_evidence' in grid:
        grid['local_observed_evidence']['event_input_kind']='saved_official_DBN_decoded_events'
    index=bisect.bisect_right(arrays['downbeat'],interval[0])-1
    require(0<=index<len(arrays['downbeat'])-1 and interval[0]<arrays['downbeat'][index+1])
    # A main vocal word may sustain across a barline; its observed onset chooses the bar.
    if not main_mode:require(interval[1]<=arrays['downbeat'][index+1])
    require(index in grid.get('qualifying_local_four_bar_start_indices',range(len(arrays['downbeat'])-4)))
    cue={'cue_source_frame':arrays['downbeat'][index],'onset_frame':interval[0],'previous_bar_frame':arrays['downbeat'][index-1] if index else None,
        'pickup_frames':0,'one_bar_pickup_available':index>0,'status':'estimated','word_onset_verified':False,'method':('labelled '+section['label'].title()+str(section['occurrence'])+' estimated first-word containing DBN bar' if main_mode else 'labelled Verse1 estimated first-word containing DBN bar'),
        'legacy_RMS_voice_guard_applied':False,'section_id':spec['section_id'],'first_word_interval_frames':interval,'source_semantics_verified':False}
    evidence={'policy':spec['policy'],'inputs':pins,'original_source_identity':original,'normalized_source_identity':inputs['source'],
        'vocal_source_identity':inputs['vocals'],'selected_section_id':spec['section_id'],'selected_candidate':chosen,'metric_resolution':m['metric_resolution'],
        'earlier_labelled_context':[s['section_id'] for s in a['sections'] if s.get('label')=='intro'],'musical_acceptance':False,'professional_audio_review_passed':False}
    if main_mode:
        evidence['main_section_selection']=main_selection
        evidence['first_word_bar_relation']={
            'selection_rule':'observed_word_onset_containing_DBN_bar',
            'first_word_interval_frames':list(interval),
            'containing_bar_frames':[arrays['downbeat'][index],arrays['downbeat'][index+1]],
            'crosses_next_barline':interval[1]>arrays['downbeat'][index+1],
            'full_word_interval_preserved':True,'onset_relocated':False,'later_fit_search_performed':False}
    check_unchanged(spec,evidence);return grid,cue,evidence
