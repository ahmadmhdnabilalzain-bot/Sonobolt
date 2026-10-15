"""Two known cause-selected natural regressions; not unseen or musical qualification.

Existing pinned catalogue, acquisition, model setup, CLI observer and saved-PCM
auditor are reused unchanged. Audio/model execution is Ubicloud only. Both
terminal prediction seals precede any optional reference timing acquisition.
"""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

PARENT='efc067707a224ed8130edd906d18164936f60c3e'
CORE='ad74d0bf79f8a67b1bd856d23cb47a7afba8059f'
QUALIFIED='8994e3b9d9f7501951bf69232c6539e4cd85d370'
POLICY='acoustic_phrase_start_v1'
CASES=('case02','case05')
CATALOG='development/jamendolyrics-first-cue/catalog.json'
CATALOG_SHA='71998455d390f39bbd778b37781efbe9882cb3a29eb083cfa272f8251c894116'
PATHS={'.github/workflows/acoustic-phrase-anchor-natural-regression.yml',
       'development/acoustic-phrase-anchor-natural-regression/runner.py'}
MAX_METADATA=64*1024**2
MAX_LEAF=4*1024**2


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def voice_anchor_mapping_v2(result):
    """Independent source-frame association check; no renderer implementation."""
    cue=result['selection']['cue_selection'];activity=cue['vocal_activity']
    proof=result['acoustic_voice_anchor_preservation_v2']
    first,end=activity['protected_source_span_frames']
    onset,bar,prefix=activity['onset_frame'],result['cue_source_frame'],result['cue_output_frame']
    if (activity.get('schema')!='acoustic-voice-anchor-v2'
            or proof.get('schema')!='acoustic-voice-span-preservation-v2'
            or proof.get('policy')!='acoustic_phrase_start_v2'
            or result.get('vocal_anchor_policy')!='acoustic_phrase_start_v2' or activity.get('evidence_kind')!='acoustic_voice_anchor_v2'
            or activity.get('vocal_anchor_policy')!='acoustic_phrase_start_v2'
            or activity.get('lexical_prerequisite_applied') is not False or 'first_word' in activity
            or any(type(v) is not int for v in (first,end,onset,bar,prefix))
            or not 0<=first<=onset<end or cue['vocal_onset_frame']!=onset
            or cue['source_frame']!=bar or result['selection']['cue_source_frame']!=bar):
        raise ValueError('Acoustic onset, lexical span and counted source cue differ')
    width=prefix-result['construction']['final_bar_start_frame']
    preroll=max(0,bar-first);start=max(0,bar-width)
    head=result['junction']['source_pickup_head_fade_frames']
    expected=[prefix+first-bar,prefix+end-bar]
    if (proof.get('protected_source_span_frames')!=[first,end]
            or proof.get('protected_output_span_frames')!=expected
            or proof.get('acoustic_onset_source_frame')!=onset or proof.get('bar_cue_source_frame')!=bar
            or proof.get('protected_span_preroll_frames')!=preroll or cue.get('protected_span_preroll_frames')!=preroll
            or proof.get('source_preroll_start_frame')!=start
            or type(head) is not int or head!=(min(128,bar-start) if bar-start>1 else 0)
            or preroll and first<start+head
            or proof.get('protected_tail_frames',0)<preroll
            or result['junction'].get('trimmed_preroll_frames')!=0
            or proof.get('protected_span_trimmed_or_shifted') is not False
            or proof.get('first_phonation_or_lead_vocal_qualified') is not False
            or result['verification'].get('inserted_gap_frames')!=0):
        raise ValueError('Original first-word source span was trimmed, faded at its head, shifted or falsely associated')
    if preroll and cue.get('requires_outgoing_vocals_ended_before_pickup') is not True:
        raise ValueError('Uncertain first-word pre-roll must constrain outgoing vocals')
    return {'status':'passed_acoustic_source_frame_mapping_v2','protected_source_span_frames': [first,end],
            'protected_output_span_frames':expected,'acoustic_source_frame':onset,'bar_cue_source_frame':bar,
            'protected_span_preroll_frames':preroll,'protected_source_contribution_frames':proof['protected_tail_frames'],
            'source_pickup_head_fade_frames':head,'uncertainty_preserved':True,
            'isolated_source_contribution_output_PCM_identity_claimed':False,
            'first_phonation_or_lexical_accuracy_qualified':False}


def sustained_phrase_mapping(result):
    """Independent original-report/group/native-output checks; no selector import."""
    entry=result['selection']['cue_selection'];activity=entry['vocal_activity']
    context=activity['raw_voice_context']; grouping=activity['voice_grouping']
    proof=result['sustained_phrase_preservation_v1']; rate=context['sample_rate_hz']
    frames,end=context['frames'],context['coverage_end_frame']
    if (result.get('vocal_anchor_policy')!='first_sustained_phrase_v1'
            or result['selection'].get('cue_policy')!='first_sustained_phrase'
            or activity.get('schema')!='first-sustained-phrase-anchor-v1'
            or activity.get('evidence_kind')!='first_sustained_voice_phrase'
            or activity.get('vocal_anchor_policy')!='first_sustained_phrase_v1'
            or context.get('schema')!='validated-raw-voice-context-v1'
            or context.get('time_origin_seconds')!=0 or context.get('coverage_start_frame')!=0
            or context.get('source_sha256')!=result['source_sha256']
            or type(rate) is not int or not 8000<=rate<=192000
            or type(frames) is not int or type(end) is not int or not 0<end<=frames
            or context.get('threshold')!=.51 or context.get('comparison')!='strictly_greater'
            or context.get('short_positive_events_retained') is not True
            or context.get('grouping')!=grouping or grouping.get('schema')!='sustained-voice-grouping-v1'):
        raise ValueError('Independent sustained phrase/source policy association differs')
    voice_path,word_path=Path(context['voice_report_path']),Path(context['words_report_path'])
    for path,key in ((voice_path,'voice_report_sha256'),(word_path,'words_report_sha256')):
        if path.resolve(strict=True)!=path or digest(path)!=context[key] or result['dependencies_sha256'].get(str(path))!=context[key]:
            raise ValueError('Independent original report hash or owner changed')
    voice=json.loads(voice_path.read_bytes());words=json.loads(word_path.read_bytes())
    centers,scores=voice['frame_centers_seconds'],voice['author_smoothed_scores']
    if (len(centers)!=len(scores) or len(scores)<2 or centers!=[i/70 for i in range(len(scores))]
            or abs(centers[-1]-frames/rate)>.03
            or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in scores)
            or voice.get('source_sha256')!=result['source_sha256'] or voice.get('model')!=context['model']
            or voice.get('source_timeline')!=context['native_source_timeline']
            or words.get('source_sha256')!=result['source_sha256'] or words.get('model')!=context['word_model']
            or words.get('source_timeline')!=voice.get('source_timeline')
            or words.get('time_origin_seconds')!=0 or words.get('status')!='complete'
            or words.get('evidence_kind')!='word_timing'):
        raise ValueError('Independent complete score/ASR source clock differs')
    events=[];start=None
    for i,score in enumerate(scores[:-1]):
        a,b=min(end,round(centers[i]*rate)),min(end,round(centers[i+1]*rate))
        if a==b:break
        if score>.51 and start is None:start=a
        if score<=.51 and start is not None:
            events.append({'start_frame':start,'end_frame':a});start=None
        if b==end:
            if start is not None:events.append({'start_frame':start,'end_frame':b});start=None
            break
    if start is not None:events.append({'start_frame':start,'end_frame':min(end,round(centers[-1]*rate))})
    if (json.dumps(events,sort_keys=True)!=json.dumps(context['all_positive_intervals'],sort_keys=True)
            or json.dumps(events,sort_keys=True)!=json.dumps(grouping['all_positive_intervals'],sort_keys=True)):
        raise ValueError('Independent raw-event replay differs; earlier voice was changed')
    groups=[]
    for i,event in enumerate(events):
        if not groups or event['start_frame']-events[i-1]['end_frame']>rate:groups.append([])
        groups[-1].append(i)
    rows=grouping['groups']
    if len(rows)!=len(groups) or json.dumps(grouping.get('policy'),sort_keys=True)!=json.dumps({'minimum_voiced_frames':3*rate,'maximum_rest_frames':rate,
            'qualifying_prefix_frames':8*rate,'minimum_isolation_gap_frames':5*rate},sort_keys=True):
        raise ValueError('Independent fixed grouping policy differs')
    qualifiers=[]
    for i,members in enumerate(groups):
        a,b=events[members[0]]['start_frame'],events[members[-1]]['end_frame']
        voiced=sum(events[j]['end_frame']-events[j]['start_frame'] for j in members)
        count=0;crossing=None
        for j in members:
            value=max(0,min(events[j]['end_frame'],a+8*rate)-events[j]['start_frame'])
            if crossing is None and count+value>=3*rate:crossing=events[j]['start_frame']+3*rate-count
            count+=value
        expected={'event_indices':members,'start_frame':a,'end_frame':b,'voiced_frames':voiced,
            'qualifying_prefix_voiced_frames':count,'qualification_context_end_frame':crossing,
            'qualifies':crossing is not None,'classification':'unknown_voice'}
        if json.dumps(rows[i],sort_keys=True)!=json.dumps(expected,sort_keys=True):raise ValueError('Independent group membership or cumulative duration differs')
        if crossing is not None:qualifiers.append(i)
    selected=grouping['selected_group_index']
    if (type(selected) is not int or not qualifiers or selected!=qualifiers[0]
            or json.dumps(grouping['omitted_prefix_group_indices'])!=json.dumps(list(range(selected)))
            or grouping['first_positive_event']!=events[0]
            or any(rows[i]['voiced_frames']>=3*rate for i in range(selected))
            or rows[selected]['end_frame']==end and end<frames):
        raise ValueError('Independent earliest sustained group or complete coverage differs')
    gap=None if selected==0 else rows[selected]['start_frame']-rows[selected-1]['end_frame']
    if grouping['isolation_gap_frames']!=gap or gap is not None and gap<5*rate:
        raise ValueError('Independent isolated-prefix five-second rule differs')
    onset=rows[selected]['start_frame'];span=[onset,rows[selected]['end_frame']]
    from djai.lyrics_worker import inspect_decoded_segments
    transcript=activity['original_transcription'];projected=[];offset=0.
    windows=words.get('windows')
    if not isinstance(windows,list) or not 1<=len(windows)<=4:
        raise ValueError('Independent bounded original ASR windows are missing')
    for window in windows:
        finish=min(offset+30.,end/rate)
        if (not isinstance(window,dict) or window.get('start_seconds')!=offset
                or abs(window.get('end_seconds',-1)-finish)>1/16000
                or not isinstance(window.get('decoded_segments'),list) or len(window['decoded_segments'])>1024):
            raise ValueError('Independent original ASR window coverage has a gap or changed origin')
        accepted,_=inspect_decoded_segments(window['decoded_segments'],offset,finish-offset)
        if accepted!=window.get('segments'):
            raise ValueError('Independent accepted ASR rows conflict with the original raw decoder')
        for segment in accepted:
            for word in segment['words']:
                a,b=round(word['start_seconds']*rate),round(word['end_seconds']*rate)
                if 0<=a<b<=end and word['text'].strip():projected.append({'start_frame':a,'end_frame':b,
                    'text':word['text'],'score':word['score'],'language':window['detected_language']['code'],'segment_text':segment['text']})
        offset=finish
    if (abs(offset-end/rate)>1/16000 or json.dumps(transcript['words'],sort_keys=True)!=json.dumps(projected,sort_keys=True)
            or transcript['coverage_start_frame']!=0 or transcript['coverage_end_frame']!=end):
        raise ValueError('Independent original transcription was erased or changed')
    import unicodedata
    captions={'music','instrumental','musique','música','musica','musik','музыка','音乐','音樂','音楽','음악','संगीत','موسيقى','الموسيقى'}
    def caption(value):
        value=unicodedata.normalize('NFKC',value).casefold().strip()
        return ''.join(c for c in value if unicodedata.category(c)!='Cf').strip(' [](){}<>♪♫.,!?:;_-—。،؛؟').strip()
    expected_excluded=[]
    for i,word in enumerate(projected):
        normalized=caption(word['text']);segment=caption(word.get('segment_text',''))
        if normalized in captions and segment==normalized:
            expected_excluded.append({'word_index':i,'word':dict(word),
                'reason':'explicit_known_non_lyrical_whole_segment_annotation','normalized_caption':normalized})
    excluded=activity['excluded_non_lyrical_annotations']
    if excluded!=expected_excluded:raise ValueError('Independent caption exclusions suppress original lexical evidence')
    exclusions={row['word_index'] for row in excluded}
    if len(exclusions)!=len(excluded) or any(projected[row['word_index']]!=row['word'] for row in excluded):
        raise ValueError('Independent caption exclusion no longer retains original rows')
    lexical=[word for i,word in enumerate(projected) if i not in exclusions];associations=[]
    for i,word in enumerate(lexical):
        hits=[j for j,event in enumerate(events) if word['start_frame']<event['end_frame'] and event['start_frame']<word['end_frame']]
        memberships=[j for j,members in enumerate(groups) if any(k in members for k in hits)]
        if not hits:raise ValueError('Independent unmatched lexical evidence remains unresolved')
        associations.append({'lexical_word_index':i,'raw_event_indices':hits,'group_indices':memberships,
                             'retained_omitted_prefix_evidence':any(j<selected for j in memberships)})
        if selected in memberships:span=[min(span[0],word['start_frame']),max(span[1],word['end_frame'])]
    if (activity['lexical_group_associations']!=associations or activity['protected_source_span_frames']!=span
            or activity['onset_frame']!=onset or grouping['selected_onset_frame']!=onset
            or activity['lead_phrase_established'] is not False or activity['first_phonation_qualified'] is not False
            or activity['earlier_voice_classified_as_effects'] is not False):
        raise ValueError('Independent selected onset/protected span or uncertainty differs')
    bar,prefix=result['cue_source_frame'],result['cue_output_frame'];width=prefix-result['construction']['final_bar_start_frame']
    start=max(0,bar-width);preroll=max(0,bar-span[0]);head=min(128,bar-start) if bar-start>1 else 0
    if (proof.get('schema')!='sustained-phrase-span-preservation-v1' or proof.get('policy')!='first_sustained_phrase_v1'
            or proof.get('protected_source_span_frames')!=span
            or proof.get('protected_output_span_frames')!=[prefix+span[0]-bar,prefix+span[1]-bar]
            or proof.get('selected_group_index')!=selected or proof.get('omitted_prefix_group_indices')!=list(range(selected))
            or entry['vocal_onset_frame']!=onset or entry['source_frame']!=bar or result['selection']['cue_source_frame']!=bar
            or proof.get('acoustic_onset_source_frame')!=onset or proof.get('bar_cue_source_frame')!=bar
            or proof.get('protected_span_preroll_frames')!=preroll or entry.get('protected_span_preroll_frames')!=preroll
            or proof.get('source_preroll_start_frame')!=start or result['junction'].get('source_preroll_start_frame')!=start
            or proof.get('source_pickup_head_fade_frames')!=head or result['junction']['source_pickup_head_fade_frames']!=head
            or preroll and span[0]<start+head or proof.get('protected_tail_frames',0)<preroll
            or proof.get('protected_tail_frames')!=result['junction']['melody_entry'].get('protected_tail_frames',0)
            or result['junction']['trimmed_preroll_frames']!=0 or result['verification']['inserted_gap_frames']!=0
            or proof.get('protected_span_trimmed_or_shifted') is not False
            or proof.get('earlier_voice_classified_as_effects') is not False
            or proof.get('first_phonation_or_lead_vocal_qualified') is not False
            or preroll and entry.get('requires_outgoing_vocals_ended_before_pickup') is not True):
        raise ValueError('Independent sustained phrase source/output preservation differs')
    return {'status':'passed_sustained_phrase_mapping_v1','selected_group_index':selected,
        'omitted_prefix_group_indices':list(range(selected)),'protected_source_span_frames':span,
        'protected_output_span_frames':[prefix+span[0]-bar,prefix+span[1]-bar],
        'first_phonation_or_lead_vocal_qualified':False,'earlier_voice_classified_as_effects':False}


def anchor_mapping(result):
    """Independent source-frame association check; no renderer implementation."""
    if result.get('vocal_anchor_policy') == 'first_sustained_context_v1':
        return context_phrase_mapping(result)
    if result.get('vocal_anchor_policy') == 'first_sustained_phrase_v1':
        return sustained_phrase_mapping(result)
    if result.get('vocal_anchor_policy') == 'acoustic_phrase_start_v2':
        return voice_anchor_mapping_v2(result)
    cue=result['selection']['cue_selection'];activity=cue['vocal_activity']
    proof=result['acoustic_anchor_preservation'];word=activity['first_word']
    first,end=word['start_frame'],word['end_frame']
    onset,bar,prefix=activity['onset_frame'],result['cue_source_frame'],result['cue_output_frame']
    if (result.get('vocal_anchor_policy')!=POLICY or activity.get('evidence_kind')!='acoustic_phrase_anchor'
            or activity.get('vocal_anchor_policy')!=POLICY
            or activity.get('word_onset_tolerance_applied') is not False
            or any(type(v) is not int for v in (first,end,onset,bar,prefix))
            or not 0<=first<=onset<end or cue['vocal_onset_frame']!=onset
            or cue['source_frame']!=bar or result['selection']['cue_source_frame']!=bar):
        raise ValueError('Acoustic onset, lexical span and counted source cue differ')
    width=prefix-result['construction']['final_bar_start_frame']
    preroll=max(0,bar-first);start=max(0,bar-width)
    head=result['junction']['source_pickup_head_fade_frames']
    expected=[prefix+first-bar,prefix+end-bar]
    if (proof.get('original_first_word_source_span_frames')!=[first,end]
            or proof.get('original_first_word_output_span_frames')!=expected
            or proof.get('acoustic_onset_source_frame')!=onset or proof.get('bar_cue_source_frame')!=bar
            or proof.get('word_span_preroll_frames')!=preroll or cue.get('word_span_preroll_frames')!=preroll
            or proof.get('source_preroll_start_frame')!=start
            or type(head) is not int or head!=min(128,bar-start)
            or preroll and first<start+head
            or proof.get('protected_tail_frames',0)<preroll
            or result['junction'].get('trimmed_preroll_frames')!=0
            or proof.get('first_word_span_trimmed_or_shifted') is not False
            or proof.get('pre_roll_voice_presence_or_absence_established') is not False
            or result['verification'].get('inserted_gap_frames')!=0):
        raise ValueError('Original first-word source span was trimmed, faded at its head, shifted or falsely associated')
    if preroll and cue.get('requires_outgoing_vocals_ended_before_pickup') is not True:
        raise ValueError('Uncertain first-word pre-roll must constrain outgoing vocals')
    return {'status':'passed_source_frame_mapping','original_word_source_span': [first,end],
            'original_word_output_span':expected,'acoustic_source_frame':onset,'bar_cue_source_frame':bar,
            'word_span_preroll_frames':preroll,'protected_source_contribution_frames':proof['protected_tail_frames'],
            'source_pickup_head_fade_frames':head,'uncertainty_preserved':True,
            'isolated_source_contribution_output_PCM_identity_claimed':False,
            'first_phonation_or_lexical_accuracy_qualified':False}


def first_positive(voice,rate,frames,coverage):
    """Read the first positive run, including short events, without model calls."""
    centers,scores=voice['frame_centers_seconds'],voice['author_smoothed_scores']
    if (len(centers)!=len(scores) or len(scores)<2 or centers[0]!=0
            or abs(centers[-1]-frames/rate)>.03
            or any(type(s) not in (int,float) or not math.isfinite(s) or not 0<=s<=1 for s in scores)
            or any(type(t) not in (int,float) or not math.isfinite(t) for t in centers)
            or any(a>=b for a,b in zip(centers,centers[1:]))):
        raise ValueError('Complete original positive-score clock required')
    start=None;end=None
    for index,score in enumerate(scores[:-1]):
        first=min(coverage,round(centers[index]*rate))
        last=min(coverage,round(centers[index+1]*rate))
        if last<=first:break
        if score>.51:
            if start is None:start=first
            end=last
        elif start is not None:break
        if last==coverage:break
    return None if start is None else {'start_frame':start,'end_frame':end}


def self_checks():
    import copy
    checks=[]
    root=Path(__file__).resolve().parents[2]
    baseline=load(root/'development/jamendolyrics-first-cue/runner.py','existing_reference_helpers')
    checks.extend(baseline.self_checks())
    voice={'frame_centers_seconds':[i/70 for i in range(141)],'author_smoothed_scores':[.1]*141}
    voice['author_smoothed_scores'][14:21]=[.9]*7
    voice['author_smoothed_scores'][70:100]=[.9]*30
    assert first_positive(voice,8000,16000,16000)=={'start_frame':1600,'end_frame':2400}
    checks.append('first100ms_positive_retained_not_later_sustained')
    fixture={'vocal_anchor_policy':POLICY,'cue_source_frame':16000,'cue_output_frame':64000,
        'selection':{'cue_source_frame':16000,'cue_selection':{'source_frame':16000,'vocal_onset_frame':16800,
            'word_span_preroll_frames':4000,'requires_outgoing_vocals_ended_before_pickup':True,
            'vocal_activity':{'evidence_kind':'acoustic_phrase_anchor','vocal_anchor_policy':POLICY,
                'word_onset_tolerance_applied':False,'first_word':{'start_frame':12000,'end_frame':17200},'onset_frame':16800}}},
        'construction':{'final_bar_start_frame':56000},'junction':{'source_pickup_head_fade_frames':128,'trimmed_preroll_frames':0},
        'verification':{'inserted_gap_frames':0},'acoustic_anchor_preservation':{
            'original_first_word_source_span_frames':[12000,17200],'original_first_word_output_span_frames':[60000,65200],
            'acoustic_onset_source_frame':16800,'bar_cue_source_frame':16000,'word_span_preroll_frames':4000,
            'source_preroll_start_frame':8000,'protected_tail_frames':4000,
            'first_word_span_trimmed_or_shifted':False,'pre_roll_voice_presence_or_absence_established':False}}
    anchor_mapping(fixture);checks.append('unaltered_word_onset_bar_mapping')
    for defect in ('shifted_word','lost_preroll'):
        damaged=copy.deepcopy(fixture)
        if defect=='shifted_word':damaged['acoustic_anchor_preservation']['original_first_word_output_span_frames'][0]+=1
        else:damaged['acoustic_anchor_preservation']['protected_tail_frames']=0
        try:anchor_mapping(damaged)
        except ValueError:checks.append('refuse-'+defect)
        else:raise AssertionError('Invalid native mapping admitted')
    return checks


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-root',type=Path)
    parser.add_argument('--self-check',action='store_true')
    parser.add_argument('--reference-metrics',action='store_true')
    args=parser.parse_args()
    if args.self_check:
        print(json.dumps({'software_controls':self_checks(),'models_audio_or_engine_calls':0}));return 0
    if args.work_root is None:raise ValueError('Fresh exclusive work root required')
    if len(PARENT)!=40 or any(c not in '0123456789abcdef' for c in PARENT):raise ValueError('Unsealed source parent cannot run')
    root=Path(__file__).resolve().parents[2]
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if head!=os.environ.get('GITHUB_SHA') or head!=os.environ.get('APPROVED_SOURCE_SHA'):raise ValueError('Exact approved source required')
    if subprocess.check_output(['git','rev-parse','HEAD^'],cwd=root,text=True).strip()!=PARENT:raise ValueError('Exact ad74 parent required')
    subprocess.run(['git','merge-base','--is-ancestor',QUALIFIED,PARENT],cwd=root,check=True)
    subprocess.run(['git','merge-base','--is-ancestor',CORE,PARENT],cwd=root,check=True)
    if subprocess.check_output(['git','diff','--name-only',CORE,PARENT,'--','src','tests'],cwd=root,text=True).strip():raise ValueError('Reviewed metadata parent changed the focused ad74 core')
    if set(subprocess.check_output(['git','diff','--name-only',PARENT,head],cwd=root,text=True).splitlines())!=PATHS:raise ValueError('Unexpected auxiliary changes')
    if subprocess.check_output(['git','diff','--name-only',PARENT,head,'--','src','tests'],cwd=root,text=True).strip():raise ValueError('Candidate application/tests changed')
    subprocess.run(['git','diff','--check',PARENT,head],cwd=root,check=True)
    if digest(root/CATALOG)!=CATALOG_SHA:raise ValueError('Original six-row catalogue changed')
    catalog=json.loads((root/CATALOG).read_bytes())
    B=load(root/'development/jamendolyrics-first-cue/runner.py','existing_reference_helpers')
    for name,row in catalog['reused_files'].items():B.bound(root/name,row)
    C=load(root/'development/natural-intro-corpus-current/driver.py','existing_corpus_helpers')
    observer=load(root/'development/automatic-reviewer-candidate/independent_audit.py','existing_pcm_auditor')
    owned=set(catalog['reused_files'])|PATHS|{CATALOG,'development/jamendolyrics-first-cue/runner.py'}
    def inventory():
        return {p.relative_to(root).as_posix():digest(p) for scope in ('src','tests') for p in sorted((root/scope).rglob('*.py'))}|{name:digest(root/name) for name in sorted(owned)}
    baseline=inventory()
    if sum(n.startswith('src/') for n in baseline)!=121 or sum(n.startswith('tests/') for n in baseline)!=134:raise ValueError('Source/test membership differs')
    def prove():
        C.verify_git_source(root,head)
        if inventory()!=baseline:raise ValueError('Current source/test/helper/catalogue bytes changed')
    work=args.work_root.absolute()
    if work.exists() or work.is_symlink():raise ValueError('Fresh work root required')
    if shutil.disk_usage(work.parent).free<13*1024**3:raise ValueError('Preserved13GiB storage reservation unavailable')
    work.mkdir();export=work/'export';export.mkdir();(work/'cases').mkdir();(work/'references').mkdir()
    C.atomic(export/'CONFIGURATION.json',{'head':head,'source_parent':PARENT,'qualified_software_ancestor':QUALIFIED,'source_parent_full_CI_qualification':'pending',
        'fixed_selected_cases':list(CASES),'selection':'known measured cause-selected regressions, not unseen validation',
        'parent_catalog_sha256':CATALOG_SHA,'workers':1,'vocal_anchor_policy':POLICY,
        'headroom_policy':'final_peak_minus3_v1','vocal_pickup_policy':'preserve_bounded_pickup',
        'request_seconds':1800,'CLI_observer_seconds':1950,'model_profile_mib':3072,
        'no_reference_or_language_hints':True,'reference_download_only_after_both_prediction_seals':True,
        'models_unchanged':True,'delivery':'none; exact versioned delivery licences unconfirmed'})
    C.atomic(export/'SOURCE-INVENTORY.json',{'current_head':head,'sha256':baseline,'historical_receipts_rewritten':False})
    env=dict(os.environ,PYTHONPATH=str(root/'src'),DJAI_CORPUS_REPOSITORY=str(root),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    C.preflight_interpreter(Path(sys.executable),root,C.interpreter_identity(Path(sys.executable))[1])
    sys.path.insert(0,str(root/'src'))
    from djai.models import installed_model
    from djai.stem_model import installed_stem_model
    from djai.structure_model import installed_structure_model
    from djai.intro_worker import installed_vocal_entry_models
    if installed_model() is None or installed_stem_model() is None or installed_structure_model() is None:raise ValueError('Existing installed models required')
    voice,words,_,_,backend=installed_vocal_entry_models()
    C.atomic(export/'MODEL-INVENTORY.json',{'rhythm':C.checkpoint_inventory(installed_model()),'stems':C.checkpoint_inventory(installed_stem_model()),
        'allinone':installed_structure_model(),'voice':voice,'words':words,'backend':backend})
    refs=[row for row in catalog['references'] if row['case_id'] in CASES]
    if catalog['fixed_denominator']!=6 or [row['case_id'] for row in refs]!=list(CASES):raise ValueError('Frozen two-case selection changed')
    if any(row['known_embedded_rights_conflict'] is not None or row['license_family']!='BY-SA' or row['license_version'] is not None for row in refs):raise ValueError('Original processing/delivery scope changed')
    rights=work/'publisher.csv';C.acquire(catalog['publisher_csv']['url'],rights,MAX_LEAF);B.bound(rights,catalog['publisher_csv'])
    rights_rows=list(csv.DictReader(io.StringIO(rights.read_text(encoding='utf-8-sig'))))
    results=[];seals=[];sources=set()
    for row in refs:
        prove();case=work/'cases'/row['case_id'];case.mkdir()
        status={'case_id':row['case_id'],'status':'acquiring','professional_qualified':False}
        source=case/'source.mp3'
        try:
            match=[r for r in rights_rows if r[catalog['publisher_key_column']]==row['publisher_key_value']]
            if len(match)!=1 or B.family(match[0]['LicenseType'])!=row['license_family']:raise ValueError('Publisher rights row differs')
            C.atomic(case/'rights.json',{'publisher_csv_sha256':digest(rights),'publisher_row':match[0],
                'family':row['license_family'],'version':None,'delivery_authorized':False,'attribution':row['attribution']})
            C.acquire(row['audio']['url'],source,40*1024**2);B.bound(source,row['audio'])
            actual=digest(source);status['source_sha256']=actual
            if actual in sources:raise ValueError('Duplicate actual recording')
            sources.add(actual);C.atomic(case/'source-geometry.json',C.probe(source,minimum=90,maximum=600))
            status['status']='engine'
            command=[sys.executable,'-m','djai','prepare-intro',str(source),'--cue-policy','first_vocal',
                     '--vocal-anchor-policy',POLICY,'--output',str(case/'output'),'--headroom-policy','final_peak_minus3_v1',
                     '--vocal-pickup-policy','preserve_bounded_pickup','--export-mp3']
            result,execution=C.run_cli(command,case,env);status['execution']=execution
            if result is None:status.update(status='failed',failure_stage='engine')
            else:
                C.atomic(case/'public-result.json',result)
                if result.get('preparation_status')=='unsupported':status.update(status='refused',reason=result.get('selection',{}).get('reason') or result.get('reason'))
                elif result.get('preparation_status')!='prepared_experimental':raise ValueError('Unexpected engine result')
                else:
                    if result['source_sha256']!=actual or result.get('professional_qualified') is not False:raise ValueError('Source/quality association differs')
                    C.verify_dependencies(result['dependencies_sha256'],case,(root/'models').resolve(strict=True))
                    full,intro,preview=[C.within(result['audio'][role],case) for role in ('full','intro','preview')]
                    if any(digest(p)!=result['output_sha256'][p.name] for p in (full,intro,preview)):raise ValueError('Output changed')
                    separations=[json.loads(p.read_bytes()) for p in (case/'output').rglob('separation.json')]
                    matches=[s for s in separations if s.get('source_sha256')==actual]
                    if len(matches)!=1:raise ValueError('Canonical source not unique')
                    canonical=C.within(matches[0]['canonical_path'],case)
                    options=argparse.Namespace(source_status='published_current',headroom_policy='final_peak_minus3_v1',
                        vocal_pickup_policy='preserve_bounded_pickup',current_source_path=str(source))
                    gain=C.verify_output_policy(result,options,full)
                    construction=result['construction']
                    audit=observer.audit_intro(full,intro,canonical,result['cue_source_frame'],construction['phrase_frames'],
                        construction['final_bar_start_frame'],body_gain_linear=gain)
                    C.atomic(case/'independent-audit.json',audit)
                    C.verify_audit_association(audit,result,full,intro,canonical,gain,uniform=True)
                    C.atomic(case/'eight-bar-geometry.json',C.eight_geometry(result,intro))
                    mapping=anchor_mapping(result);C.atomic(case/'independent-anchor-mapping.json',mapping)
                    manifests=[m for p in (case/'output/analysis').rglob('intro.json')
                        if (m:=json.loads(p.read_bytes())).get('evidence_kind')=='corroborated_vocal_phrase']
                    if len(manifests)!=1 or manifests[0]['source_sha256']!=actual:raise ValueError('Fresh vocal evidence not unique/source-bound')
                    evidence=manifests[0];activity=result['selection']['cue_selection']['vocal_activity']
                    if result.get('vocal_anchor_policy') == 'acoustic_phrase_start_v2':
                        if ('first_word' in activity or activity.get('original_transcription') != evidence['transcription']):
                            raise ValueError('V2 original transcription changed or a first word was invented')
                    elif activity['first_word']!=evidence['transcription']['lexical_projection']['words'][0]:raise ValueError('Original first-word estimate changed')
                    raw_voice=C.within(evidence['reports']['voice']['path'],case)
                    if digest(raw_voice)!=evidence['reports']['voice']['sha256']:raise ValueError('Raw voice report changed')
                    voice_report=json.loads(raw_voice.read_bytes())
                    earliest=first_positive(voice_report,evidence['sample_rate_hz'],evidence['frames'],evidence['transcription']['coverage_end_frame'])
                    witness=activity['earliest_positive_voice_witness']
                    if (earliest!=witness['interval'] or witness['voice_report_sha256']!=digest(raw_voice)
                            or earliest!=activity['corroborating_voice_interval'] or witness['short_positive_events_retained'] is not True
                            or earliest['end_frame']-earliest['start_frame']<math.ceil(.15*evidence['sample_rate_hz'])):
                        raise ValueError('Earlier positive/short source event was hidden or anchor witness changed')
                    C.atomic(case/'independent-earliest-positive.json',{'status':'passed_original_score_clock_replay',
                        'voice_report_sha256':digest(raw_voice),'earliest_positive_interval':earliest,'threshold':.51,
                        'comparison':'strictly_greater','short_events_were_not_deleted':True,'first_phonation_qualified':False})
                    from djai.intro_preparation import audit_intro_handoff,verify_intro_publication
                    verify_intro_publication(result,full.parent,source)
                    handoff=audit_intro_handoff(full,result['cue_output_frame']);C.atomic(case/'fresh-handoff.json',handoff)
                    if handoff['status']!='passed_engineering_policy' or handoff['meter']['summary']['true_peak_dbfs']>-3:raise ValueError('Fresh peak/handoff failed')
                    from djai.quality import loudness,_decoded_sample_peak
                    mp3=C.within(result['audio']['mp3'],case)
                    if digest(mp3)!=result['output_sha256'][mp3.name]:raise ValueError('MP3 changed')
                    samples=_decoded_sample_peak(mp3)
                    measured=loudness(mp3,samples['frames']/samples['sample_rate_hz'])
                    C.atomic(case/'fresh-mp3-levels.json',{'sample_decode':samples,'meter':measured})
                    import soundfile as sf
                    native=sf.info(full)
                    if (measured.get('status')!='measured' or measured.get('true_peak_dbfs',math.inf)>-3
                            or samples['sample_peak_linear']>10**(-3/20) or samples['frames']!=native.frames
                            or samples['sample_rate_hz']!=native.samplerate):raise ValueError('Fresh MP3 geometry/peak failed')
                    status.update(status='rendered_engineering_only',physical_audit_passed=True,
                        word_span_mapping_passed=True,earliest_positive_witness_passed=True,
                        source_cue_seconds=result['cue_source_frame']/result['sample_rate_hz'],
                        returned_audio=False,delivery_reason='Exact versioned delivery licence unconfirmed')
        except Exception as error:
            status.update(status='acquisition_failure' if status['status']=='acquiring' else 'failed',
                error_type=type(error).__name__,error='Bounded acquisition/engine/audit failure; original logs and model reports retained')
        finally:
            if source.exists():
                status['source_unchanged']=digest(source)==status.get('source_sha256')
                if status.get('source_sha256') and not status['source_unchanged']:raise ValueError('Source changed')
            prove();C.atomic(case/'CASE-SUMMARY.json',status)
            files={p.relative_to(case).as_posix():digest(p) for p in sorted(case.rglob('*')) if p.is_file() and p.suffix.lower() in ('.json','.log')}
            seals.append({'case_id':row['case_id'],'prediction_files':files});results.append(status)
    seal=work/'BOTH-PREDICTIONS-SEALED.json'
    C.atomic(seal,{'cases':seals,'configuration_sha256':digest(export/'CONFIGURATION.json'),'fixed_denominator':2})
    seal_hash=digest(seal);scores=[]
    for row,status,sealed in zip(refs,results,seals):
        case=work/'cases'/row['case_id']
        if any(digest(case/name)!=h for name,h in sealed['prediction_files'].items()):raise ValueError('Sealed prediction changed')
        score={'case_id':row['case_id'],'engine_status':status['status'],'reference_metric_status':'not_requested'}
        if args.reference_metrics:
            try:
                reference=work/'references'/(row['case_id']+'.csv')
                C.acquire(row['word_annotation']['url'],reference,MAX_LEAF);B.bound(reference,row['word_annotation'])
                truth=B.first_reference(reference.read_bytes(),predictions_sealed=True)
                score.update(reference_metric_status='available',reference_sha256=digest(reference),human_first_word=truth,
                    reference_scope='Known exposed lexical proxy, not first phonation; encoded/player/native delay uncalibrated')
                if (case/'public-result.json').exists():
                    result=json.loads((case/'public-result.json').read_bytes())
                    activity=result.get('selection',{}).get('cue_selection',{}).get('vocal_activity')
                    if activity and result.get('vocal_anchor_policy') == 'acoustic_phrase_start_v2':
                        score.update(reference_metric_status='not_applicable_v2_acoustic_not_lexical',
                            acoustic_source_onset_seconds=activity['onset_frame']/result['sample_rate_hz'],
                            counted_bar_source_seconds=result['cue_source_frame']/result['sample_rate_hz'])
                    elif activity:
                        rate=result['sample_rate_hz'];original=activity['first_word']['start_frame']/rate
                        acoustic=activity['onset_frame']/rate
                        score.update(original_ASR_word_onset_seconds=original,acoustic_source_onset_seconds=acoustic,
                            original_ASR_signed_lexical_proxy_error_seconds=original-truth['start_seconds'],
                            acoustic_signed_lexical_proxy_error_seconds=acoustic-truth['start_seconds'],
                            counted_bar_source_seconds=result['cue_source_frame']/rate)
                C.copy_checked(reference,export/'references'/reference.name,work)
            except (OSError,ValueError,KeyError) as error:
                score.update(reference_metric_status='unavailable',reference_error_type=type(error).__name__)
        scores.append(score)
    prove()
    if digest(seal)!=seal_hash:raise ValueError('Two-case prediction seal changed')
    used=sum(p.stat().st_size for p in export.rglob('*') if p.is_file())
    for case in sorted((work/'cases').iterdir()):
        for path in sorted(case.rglob('*')):
            if not path.is_file() or path.suffix.lower() not in ('.json','.log'):continue
            if path.stat().st_size>MAX_LEAF or used+path.stat().st_size>MAX_METADATA:raise ValueError('Metadata bound exceeded')
            used+=path.stat().st_size;C.copy_checked(path,export/'evidence'/case.name/path.relative_to(case),case)
    C.copy_checked(seal,export/seal.name,work)
    engineering=all(r['status']=='rendered_engineering_only' for r in results) and len(results)==2
    summary={'status':'regression_completed','fixed_denominator':2,'selected_known_cases':list(CASES),'head':head,
        'source_parent':PARENT,'source_parent_full_CI_qualification':'pending','merge_clearance':False,'parent_catalog_sha256':CATALOG_SHA,'cases':results,'scores':scores,
        'both_prediction_seal_sha256':seal_hash,'references_downloaded_and_parsed_only_after_both_seals':True,
        'regression_engineering_passed':engineering,'no_threshold_or_offset_fitted':True,
        'audio_returned':False,'six_case_parent_catalog_unchanged':True,'other_four_cases_not_run':True,
        'scope_limits':['Two known cause-selected development regressions, not unseen/generalization evidence',
            'Original lexical spans, voice crossing and counted cue remain distinct model estimates',
            'Protected source contribution overlaps donor/effect; isolated output pre-roll PCM identity is not claimed',
            'Eight bar labels and first phonation lack independent annotations',
            'Exact MP3 identity bound; encoded/player/native reference delay remains uncalibrated',
            'Prior same-type installed-model provenance is not a new execution receipt'],
        'musical_or_professional_qualified':False,'completion_does_not_imply_two_passes':True}
    encoded=(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+'\n').encode('utf8')
    if len(encoded)>MAX_LEAF or sum(p.stat().st_size for p in export.rglob('*') if p.is_file())+len(encoded)>MAX_METADATA:raise ValueError('Final metadata bound exceeded')
    C.atomic(export/'SUMMARY.json',summary)
    prove();print(json.dumps({'regression_completed':True,'cases':2,'returned_audio':False,'engineering_passed':engineering,'statuses':[r['status'] for r in results]}));return 0




def _independent_context_words(result, activity, context, grouping, global_words, global_lexical, events, caption):
    """Independent raw/context/window/bar replay; imports no selector or producer helper."""
    import statistics
    import soundfile as sf
    from djai.lyrics_worker import inspect_decoded_segments
    supplied=activity['phrase_context'];path=Path(supplied['report_path'])
    if (path.resolve(strict=True)!=path or digest(path)!=supplied['report_sha256']
            or result['dependencies_sha256'].get(str(path))!=supplied['report_sha256']):
        raise ValueError('Independent context original report proof differs')
    report=json.loads(path.read_bytes());rate,frames=context['sample_rate_hz'],context['frames']
    selected=grouping['selected_group_index'];group=grouping['groups'][selected];onset=group['start_frame']
    canonical=global_words['canonical'];cp=Path(canonical['path']);header=sf.info(cp)
    if (cp.resolve(strict=True)!=cp or digest(cp)!=canonical['sha256']
            or (header.samplerate,header.channels,header.frames)!=(16000,1,canonical['frames'])
            or abs(header.frames/16000-frames/rate)>.02):
        raise ValueError('Independent actual context decode geometry differs')
    start=max(0,round((onset/rate-5)*16000));end=min(header.frames,start+480000)
    window={'start_sample_16k':start,'end_sample_16k':end,'start_seconds':start/16000,'end_seconds':end/16000,
        'native_start_frame':round(start/16000*rate),'native_end_frame':min(frames,round(end/16000*rate)),
        'sample_rate_hz':16000,'channels':1,'native_sample_rate_hz':rate,'native_frames':frames,
        'native_time_origin_seconds':0,'selected_group_index':selected,'selected_group_start_frame':onset,
        'policy':'one_original_30s_window_starting_group_minus5s_clipped_to_source'}
    if (not start<end or report.get('schema')!='phrase-context-word-timing-v1'
            or report.get('status')!='complete' or report.get('word_context_policy')!='first_sustained_context_v1'
            or report.get('source_sha256')!=result['source_sha256'] or report.get('source_timeline')!=context['native_source_timeline']
            or report.get('canonical')!=canonical or report.get('model')!=context['word_model']
            or report.get('backend')!='turbo-int8' or report.get('time_origin_seconds')!=0
            or report.get('window')!=window or report.get('global_opening_report_replaced') is not False
            or report.get('additional_context_calls')!=1
            or report.get('decoder_parameters')!={'language':None,'task':'transcribe','word_timestamps':True,
                'temperature':0,'beam_size':3,'condition_on_previous_text':False,'vad_filter':False}
            or not isinstance(report.get('decoded_segments'),list) or len(report['decoded_segments'])>1024):
        raise ValueError('Independent context source/settings/offset/group identity differs')
    accepted,_=inspect_decoded_segments(report['decoded_segments'],start/16000,(end-start)/16000)
    if accepted!=report.get('segments'):raise ValueError('Independent contextual accepted/raw decoder conflict')
    projected=[]
    for segment in accepted:
        for word in segment['words']:
            a,b=round(word['start_seconds']*rate),round(word['end_seconds']*rate)
            if not 0<=a<b<=frames or not word['text'].strip():raise ValueError('Independent context native word invalid')
            projected.append({'start_frame':a,'end_frame':b,'text':word['text'],'score':word['score'],
                'language':report['detected_language']['code'],'segment_text':segment['text']})
    expected_phrase={'schema':'validated-phrase-context-v1','status':'complete','source_sha256':result['source_sha256'],
        'canonical_frames_16k':header.frames,'window':window,'words':projected,'grid_reference':report['grid_reference'],
        'report_path':str(path),'report_sha256':digest(path)}
    if json.dumps(supplied,sort_keys=True)!=json.dumps(expected_phrase,sort_keys=True):
        raise ValueError('Independent contextual projection or report association differs')
    gp=Path(report['grid_reference']['path']);gh=report['grid_reference']['sha256']
    if gp.resolve(strict=True)!=gp or digest(gp)!=gh or result['dependencies_sha256'].get(str(gp))!=gh:
        raise ValueError('Independent original observed grid proof differs')
    grid=json.loads(gp.read_bytes());beats,down=grid['beat_frames'],grid['downbeat_indices'];meter=grid['beats_per_bar']
    if (grid.get('source_sha256')!=result['source_sha256'] or grid.get('status')!='estimated'
            or grid.get('sample_rate_hz')!=rate or grid.get('time_origin_seconds',0)!=0 or isinstance(grid.get('time_origin_seconds'),bool)
            or type(meter) is not int or not 2<=meter<=7
            or not isinstance(beats,list) or any(type(v) is not int or not 0<=v<=frames for v in beats)
            or any(a>=b for a,b in zip(beats,beats[1:])) or len(down)<5
            or any(type(v) is not int or not 0<=v<len(beats) for v in down)
            or any(a>=b for a,b in zip(down,down[1:]))):
        raise ValueError('Independent source bar geometry is invalid')
    preceding=[i for i in down if beats[i]<=onset]
    if not preceding:raise ValueError('Independent context has no observed preceding bar')
    index=preceding[-1];supported=[down[i:i+5] for i in range(len(down)-4)
        if down[i:i+5]==list(range(down[i],down[i]+4*meter+1,meter))]
    stable=False
    for sequence in supported:
        anchors=beats[sequence[0]:sequence[-1]+1];spans=[b-a for a,b in zip(anchors,anchors[1:])]
        period=statistics.mean(spans)
        cv=statistics.pstdev(spans)/period
        residual=max(abs(v-(anchors[0]+j*(anchors[-1]-anchors[0])/(len(anchors)-1))) for j,v in enumerate(anchors))/period
        stable=stable or cv<=.03 and residual<=.03
    if not stable:raise ValueError('Independent context lacks a stable observed donor window')
    support=next((v for v in supported if index in v),None);policy=activity['pickup_policy']
    if policy not in ('preserve_bounded_pickup','containing_bar','preserve_half_beat_pickup'):
        raise ValueError('Independent context pickup policy invalid')
    if support is None or index+meter not in down or not beats[index]<=onset<beats[index+meter]:
        raise ValueError('Independent context bar cannot contain the group start')
    musical=policy=='preserve_half_beat_pickup'
    bound=round(statistics.median([b-a for a,b in zip(beats[index:index+meter],beats[index+1:index+meter+1])])/2) if musical else round(rate*.07)
    following=index+meter;next_support=next((v for v in supported if following in v),None)
    if (policy in ('preserve_bounded_pickup','preserve_half_beat_pickup') and 0<beats[following]-onset<=bound
            and next_support is not None and following+meter in down):
        if musical:
            next_support=next((v for v in supported if v[0]==following),None)
            if next_support is None:raise ValueError('Independent context following bar lacks observed support')
        index,support=following,next_support
    if index-meter not in down:raise ValueError('Independent contextual previous bar is missing')
    geometry={'source_beat_index':index,'source_frame':beats[index],'supporting_downbeat_indices':support,
        'preroll_source_start_frame':beats[index-meter],'body_bar_end_frame':beats[index+meter],
        'pickup_bound_frames':bound,'pickup_bound_method':'half_median_observed_local_beat' if musical else 'fixed_70ms',
        'active_cut_source_span_frames':[beats[index-meter],max(beats[index],onset)]}
    if activity.get('cut_geometry')!=geometry or any(result['selection']['cue_selection'].get(k)!=v for k,v in geometry.items()):
        raise ValueError('Independent observed active-cut scope or source bar differs')
    if window['native_start_frame']>beats[index-meter]:raise ValueError('Independent context misses the pickup bar')
    captions={'music','instrumental','musique','música','musica','musik','музыка','音乐','音樂','音楽','음악','संगीत','موسيقى','الموسيقى'}
    lexical=[w for w in projected if not (caption(w['text']) in captions and caption(w.get('segment_text',''))==caption(w['text']))]
    if not lexical or start>0 and any(w['start_frame']<=window['native_start_frame']+max(1,round(rate/16000)) for w in lexical):
        raise ValueError('Independent contextual lexical output is empty or left-truncated')
    span=[onset,group['end_frame']];associations=[];local_entry=False
    for role,words in [('global_diagnostic',global_lexical),('context',lexical)]:
        for i,word in enumerate(words):
            a,b=word['start_frame'],word['end_frame']
            hits=[j for j,event in enumerate(events) if a<event['end_frame'] and event['start_frame']<b]
            members=[j for j,g in enumerate(grouping['groups']) if any(k in g['event_indices'] for k in hits)]
            active=a<max(beats[index],onset) and beats[index-meter]<b
            if active and not hits:raise ValueError('Independent unmatched active-cut lexical conflict')
            if selected in members:
                span=[min(span[0],a),max(span[1],b)]
                if role=='context' and a<onset+8*rate:local_entry=True
            associations.append({'report_role':role,'lexical_word_index':i,'raw_event_indices':hits,
                'group_indices':members,'active_cut':active,'diagnostic_outside_active_cut':not active,
                'retained_omitted_prefix_evidence':any(j<selected for j in members)})
    if not local_entry or span[0]<beats[index-meter]:raise ValueError('Independent whole contextual pickup cannot fit')
    if activity.get('global_ASR_erased') is not False or activity.get('outside_cut_global_ASR_is_diagnostic') is not True:
        raise ValueError('Independent global diagnostic retention policy differs')
    for p,h in [(path,supplied['report_sha256']),(gp,gh)]:
        if digest(p)!=h:raise ValueError('Independent context/grid changed during replay')
    return span,associations

def context_phrase_mapping(result):
    """Independent original-report/group/native-output checks; no selector import."""
    entry=result['selection']['cue_selection'];activity=entry['vocal_activity']
    context=activity['raw_voice_context']; grouping=activity['voice_grouping']
    proof=result['sustained_context_preservation_v1']; rate=context['sample_rate_hz']
    frames,end=context['frames'],context['coverage_end_frame']
    if (result.get('vocal_anchor_policy')!='first_sustained_context_v1'
            or result['selection'].get('cue_policy')!='first_sustained_phrase'
            or activity.get('schema')!='first-sustained-context-anchor-v1'
            or activity.get('evidence_kind')!='first_sustained_context_phrase'
            or activity.get('vocal_anchor_policy')!='first_sustained_context_v1'
            or context.get('schema')!='validated-raw-voice-context-v1'
            or context.get('time_origin_seconds')!=0 or context.get('coverage_start_frame')!=0
            or context.get('source_sha256')!=result['source_sha256']
            or type(rate) is not int or not 8000<=rate<=192000
            or type(frames) is not int or type(end) is not int or not 0<end<=frames
            or context.get('threshold')!=.51 or context.get('comparison')!='strictly_greater'
            or context.get('short_positive_events_retained') is not True
            or context.get('grouping')!=grouping or grouping.get('schema')!='sustained-voice-grouping-v1'):
        raise ValueError('Independent sustained phrase/source policy association differs')
    voice_path,word_path=Path(context['voice_report_path']),Path(context['words_report_path'])
    for path,key in ((voice_path,'voice_report_sha256'),(word_path,'words_report_sha256')):
        if path.resolve(strict=True)!=path or digest(path)!=context[key] or result['dependencies_sha256'].get(str(path))!=context[key]:
            raise ValueError('Independent original report hash or owner changed')
    voice=json.loads(voice_path.read_bytes());words=json.loads(word_path.read_bytes())
    centers,scores=voice['frame_centers_seconds'],voice['author_smoothed_scores']
    if (len(centers)!=len(scores) or len(scores)<2 or centers!=[i/70 for i in range(len(scores))]
            or abs(centers[-1]-frames/rate)>.03
            or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1 for v in scores)
            or voice.get('source_sha256')!=result['source_sha256'] or voice.get('model')!=context['model']
            or voice.get('source_timeline')!=context['native_source_timeline']
            or words.get('source_sha256')!=result['source_sha256'] or words.get('model')!=context['word_model']
            or words.get('source_timeline')!=voice.get('source_timeline')
            or words.get('time_origin_seconds')!=0 or words.get('status')!='complete'
            or words.get('evidence_kind')!='word_timing'):
        raise ValueError('Independent complete score/ASR source clock differs')
    events=[];start=None
    for i,score in enumerate(scores[:-1]):
        a,b=min(end,round(centers[i]*rate)),min(end,round(centers[i+1]*rate))
        if a==b:break
        if score>.51 and start is None:start=a
        if score<=.51 and start is not None:
            events.append({'start_frame':start,'end_frame':a});start=None
        if b==end:
            if start is not None:events.append({'start_frame':start,'end_frame':b});start=None
            break
    if start is not None:events.append({'start_frame':start,'end_frame':min(end,round(centers[-1]*rate))})
    if (json.dumps(events,sort_keys=True)!=json.dumps(context['all_positive_intervals'],sort_keys=True)
            or json.dumps(events,sort_keys=True)!=json.dumps(grouping['all_positive_intervals'],sort_keys=True)):
        raise ValueError('Independent raw-event replay differs; earlier voice was changed')
    groups=[]
    for i,event in enumerate(events):
        if not groups or event['start_frame']-events[i-1]['end_frame']>rate:groups.append([])
        groups[-1].append(i)
    rows=grouping['groups']
    if len(rows)!=len(groups) or json.dumps(grouping.get('policy'),sort_keys=True)!=json.dumps({'minimum_voiced_frames':3*rate,'maximum_rest_frames':rate,
            'qualifying_prefix_frames':8*rate,'minimum_isolation_gap_frames':5*rate},sort_keys=True):
        raise ValueError('Independent fixed grouping policy differs')
    qualifiers=[]
    for i,members in enumerate(groups):
        a,b=events[members[0]]['start_frame'],events[members[-1]]['end_frame']
        voiced=sum(events[j]['end_frame']-events[j]['start_frame'] for j in members)
        count=0;crossing=None
        for j in members:
            value=max(0,min(events[j]['end_frame'],a+8*rate)-events[j]['start_frame'])
            if crossing is None and count+value>=3*rate:crossing=events[j]['start_frame']+3*rate-count
            count+=value
        expected={'event_indices':members,'start_frame':a,'end_frame':b,'voiced_frames':voiced,
            'qualifying_prefix_voiced_frames':count,'qualification_context_end_frame':crossing,
            'qualifies':crossing is not None,'classification':'unknown_voice'}
        if json.dumps(rows[i],sort_keys=True)!=json.dumps(expected,sort_keys=True):raise ValueError('Independent group membership or cumulative duration differs')
        if crossing is not None:qualifiers.append(i)
    selected=grouping['selected_group_index']
    if (type(selected) is not int or not qualifiers or selected!=qualifiers[0]
            or json.dumps(grouping['omitted_prefix_group_indices'])!=json.dumps(list(range(selected)))
            or grouping['first_positive_event']!=events[0]
            or any(rows[i]['voiced_frames']>=3*rate for i in range(selected))
            or rows[selected]['end_frame']==end and end<frames):
        raise ValueError('Independent earliest sustained group or complete coverage differs')
    gap=None if selected==0 else rows[selected]['start_frame']-rows[selected-1]['end_frame']
    if grouping['isolation_gap_frames']!=gap or gap is not None and gap<5*rate:
        raise ValueError('Independent isolated-prefix five-second rule differs')
    onset=rows[selected]['start_frame'];span=[onset,rows[selected]['end_frame']]
    from djai.lyrics_worker import inspect_decoded_segments
    transcript=activity['original_transcription'];projected=[];offset=0.
    windows=words.get('windows')
    if not isinstance(windows,list) or not 1<=len(windows)<=4:
        raise ValueError('Independent bounded original ASR windows are missing')
    for window in windows:
        finish=min(offset+30.,end/rate)
        if (not isinstance(window,dict) or window.get('start_seconds')!=offset
                or abs(window.get('end_seconds',-1)-finish)>1/16000
                or not isinstance(window.get('decoded_segments'),list) or len(window['decoded_segments'])>1024):
            raise ValueError('Independent original ASR window coverage has a gap or changed origin')
        accepted,_=inspect_decoded_segments(window['decoded_segments'],offset,finish-offset)
        if accepted!=window.get('segments'):
            raise ValueError('Independent accepted ASR rows conflict with the original raw decoder')
        for segment in accepted:
            for word in segment['words']:
                a,b=round(word['start_seconds']*rate),round(word['end_seconds']*rate)
                if 0<=a<b<=end and word['text'].strip():projected.append({'start_frame':a,'end_frame':b,
                    'text':word['text'],'score':word['score'],'language':window['detected_language']['code'],'segment_text':segment['text']})
        offset=finish
    if (abs(offset-end/rate)>1/16000 or json.dumps(transcript['words'],sort_keys=True)!=json.dumps(projected,sort_keys=True)
            or transcript['coverage_start_frame']!=0 or transcript['coverage_end_frame']!=end):
        raise ValueError('Independent original transcription was erased or changed')
    import unicodedata
    captions={'music','instrumental','musique','música','musica','musik','музыка','音乐','音樂','音楽','음악','संगीत','موسيقى','الموسيقى'}
    def caption(value):
        value=unicodedata.normalize('NFKC',value).casefold().strip()
        return ''.join(c for c in value if unicodedata.category(c)!='Cf').strip(' [](){}<>♪♫.,!?:;_-—。،؛؟').strip()
    expected_excluded=[]
    for i,word in enumerate(projected):
        normalized=caption(word['text']);segment=caption(word.get('segment_text',''))
        if normalized in captions and segment==normalized:
            expected_excluded.append({'word_index':i,'word':dict(word),
                'reason':'explicit_known_non_lyrical_whole_segment_annotation','normalized_caption':normalized})
    excluded=activity['excluded_non_lyrical_annotations']
    if excluded!=expected_excluded:raise ValueError('Independent caption exclusions suppress original lexical evidence')
    exclusions={row['word_index'] for row in excluded}
    if len(exclusions)!=len(excluded) or any(projected[row['word_index']]!=row['word'] for row in excluded):
        raise ValueError('Independent caption exclusion no longer retains original rows')
    lexical=[word for i,word in enumerate(projected) if i not in exclusions]
    span,associations=_independent_context_words(result,activity,context,grouping,words,lexical,events,caption)
    if (activity['lexical_group_associations']!=associations or activity['protected_source_span_frames']!=span
            or activity['onset_frame']!=onset or grouping['selected_onset_frame']!=onset
            or activity['lead_phrase_established'] is not False or activity['first_phonation_qualified'] is not False
            or activity['earlier_voice_classified_as_effects'] is not False):
        raise ValueError('Independent selected onset/protected span or uncertainty differs')
    bar,prefix=result['cue_source_frame'],result['cue_output_frame'];width=prefix-result['construction']['final_bar_start_frame']
    start=max(0,bar-width);preroll=max(0,bar-span[0]);head=min(128,bar-start) if bar-start>1 else 0
    if (not result.get('verification',{}).get('body_uniform_gain_equivalence')
            or proof.get('schema')!='sustained-context-span-preservation-v1' or proof.get('policy')!='first_sustained_context_v1'
            or proof.get('protected_source_span_frames')!=span
            or proof.get('protected_output_span_frames')!=[prefix+span[0]-bar,prefix+span[1]-bar]
            or proof.get('selected_group_index')!=selected or proof.get('omitted_prefix_group_indices')!=list(range(selected))
            or entry['vocal_onset_frame']!=onset or entry['source_frame']!=bar or result['selection']['cue_source_frame']!=bar
            or proof.get('acoustic_onset_source_frame')!=onset or proof.get('bar_cue_source_frame')!=bar
            or proof.get('protected_span_preroll_frames')!=preroll or entry.get('protected_span_preroll_frames')!=preroll
            or proof.get('source_preroll_start_frame')!=start or result['junction'].get('source_preroll_start_frame')!=start
            or proof.get('source_pickup_head_fade_frames')!=head or result['junction']['source_pickup_head_fade_frames']!=head
            or preroll and span[0]<start+head or proof.get('protected_tail_frames',0)<preroll
            or proof.get('protected_tail_frames')!=result['junction']['melody_entry'].get('protected_tail_frames',0)
            or result['junction']['trimmed_preroll_frames']!=0 or result['verification']['inserted_gap_frames']!=0
            or proof.get('protected_span_trimmed_or_shifted') is not False
            or proof.get('earlier_voice_classified_as_effects') is not False
            or proof.get('first_phonation_or_lead_vocal_qualified') is not False
            or preroll and entry.get('requires_outgoing_vocals_ended_before_pickup') is not True):
        raise ValueError('Independent sustained phrase source/output preservation differs')
    return {'status':'passed_context_phrase_mapping_v1','selected_group_index':selected,
        'omitted_prefix_group_indices':list(range(selected)),'protected_source_span_frames':span,
        'protected_output_span_frames':[prefix+span[0]-bar,prefix+span[1]-bar],
        'first_phonation_or_lead_vocal_qualified':False,'earlier_voice_classified_as_effects':False}

if __name__=='__main__':raise SystemExit(main())
