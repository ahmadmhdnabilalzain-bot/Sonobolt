"""Experimental saved-model chorus scheduling. Stdlib only; never a manual cue.

Labels, beats, and ordinal are model estimates. This module neither analyses
audio nor certifies chorus accuracy. It preserves distinct original/canonical
identities and refuses missing second runs and incompatible bar grids.
"""
import argparse
import bisect
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import re
import difflib


SCHEMA = 'demo-second-chorus-handoff-estimate-v1'


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError('Expected finite numeric prediction.')
    return value


def _owner(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


class SavedInputs:
    def __init__(self):
        self.proofs = {}

    def bind(self, path, expected=None, decode=False):
        path = Path(path)
        if not path.is_absolute():
            raise ValueError('Saved artifact paths must be absolute.')
        if path.is_symlink() or path.resolve() != path:
            raise ValueError('Indirect saved artifact unsupported.')
        key = str(path)
        if key in self.proofs:
            old = self.proofs[key]
            if expected and any(old['reference'][k] != expected[k] for k in ('path', 'sha256', 'bytes') if k in expected):
                raise ValueError('Conflicting saved reference.')
            return old['reference'], old['value'] if decode else None
        before = path.stat()
        if not path.is_file() or before.st_nlink != 1 or before.st_size > (16 * 1024 * 1024 if decode else 2 * 1024 ** 3):
            raise ValueError('Unsupported saved artifact.')
        digest = hashlib.sha256()
        body = bytearray() if decode else None
        with path.open('rb') as stream:
            if _owner(os.fstat(stream.fileno())) != _owner(before):
                raise ValueError('Saved artifact changed before read.')
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
                if decode:
                    body.extend(block)
            if _owner(os.fstat(stream.fileno())) != _owner(before):
                raise ValueError('Saved artifact changed during read.')
        ref = {'path': key, 'bytes': before.st_size, 'sha256': digest.hexdigest()}
        if expected and any(ref[k] != expected[k] for k in ('path', 'sha256', 'bytes') if k in expected):
            raise ValueError('Saved artifact reference changed.')
        value = json.loads(body.decode('utf-8')) if decode else None
        if decode:
            _json(value)
        self.proofs[key] = {'reference': ref, 'owner': _owner(before), 'parent_owner': _owner(path.parent.stat())[:3], 'value': value}
        return ref, value

    def stage(self, path, name, optional=False):
        ref, stage = self.bind(path, decode=True)
        if stage.get('stage') != name:
            raise ValueError('Stage identity mismatch.')
        if optional and stage.get('status') == 'unavailable':
            return ref, stage
        if stage.get('status') != 'complete':
            raise ValueError('Required analysis stage is not complete.')
        _, report = self.bind(stage['worker_report']['path'], stage['worker_report'], decode=True)
        if report != stage['report'] or report.get('status') != 'complete':
            raise ValueError('Saved worker report and envelope disagree.')
        # Public adapters publish annotations in a separate persisted pipeline.
        # Preserve that envelope equality, then verify its original worker leaf.
        if 'supervised_worker_artifact' in report:
            authority = report['supervised_worker_artifact']
            _, raw = self.bind(authority['path'], authority, decode=True)
            _, journal = self.bind(authority['status_path'], {'path': authority['status_path'], 'sha256': authority['status_sha256']}, decode=True)
            permitted = {'supervised_worker_artifact'}
            if name == 'structure':
                permitted.update({'pipeline_elapsed_seconds', 'separation_resources'})
            elif name == 'lyrics':
                permitted.update({'vocal_stage_resources', 'vocal_stage_reused'})
            if any(report.get(key) != value for key, value in raw.items() if key != 'result_path') or set(report) - set(raw) - permitted:
                raise ValueError('Pipeline wrapper changed original worker fields.')
            if raw.get('result_path') != authority['path'] or journal.get('status') != 'complete' or journal.get('cleanup_complete') is not True or journal.get('result_sha256') != authority['sha256']:
                raise ValueError('Pipeline original worker completion is unbound.')
        return ref, stage

    def verify(self):
        # Original owner, captured before reading, remains authoritative.
        for path, proof in self.proofs.items():
            if Path(path).is_symlink() or Path(path).resolve() != Path(path) or _owner(Path(path).stat()) != proof['owner'] or _owner(Path(path).parent.stat())[:3] != proof['parent_owner']:
                raise ValueError('Original saved dependency changed.')
            digest = hashlib.sha256()
            with open(path, 'rb') as stream:
                if _owner(os.fstat(stream.fileno())) != proof['owner']:
                    raise ValueError('Original saved dependency changed.')
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    digest.update(block)
                if _owner(os.fstat(stream.fileno())) != proof['owner']:
                    raise ValueError('Original saved dependency changed.')
            if digest.hexdigest() != proof['reference']['sha256']:
                raise ValueError('Original saved dependency content changed.')


def _runs(segments, duration):
    runs, uncertainty, previous_end = [], [], 0.0
    for index, row in enumerate(segments):
        start, end = _number(row['start_seconds']), _number(row['end_seconds'])
        if start < previous_end - 1e-6 or end <= start or end > duration + .1:
            raise ValueError('Unordered or incompatible semantic intervals.')
        if start > previous_end + 1e-6:
            uncertainty.append({'reason': 'uncovered_interval', 'start_seconds': previous_end, 'end_seconds': start})
        uncertain = row.get('status') != 'candidate' or row.get('candidate_label') is None
        if uncertain:
            uncertainty.append({'reason': 'uncertain_semantic_interval', 'start_seconds': start, 'end_seconds': end, 'segment_index': index})
        if row.get('raw_label') == 'chorus':
            if runs and abs(runs[-1]['end_seconds'] - start) <= 1e-6 and runs[-1]['source_segment_indices'][-1] == index - 1:
                runs[-1]['end_seconds'] = end
                runs[-1]['source_segment_indices'].append(index)
                runs[-1]['uncertain'] |= uncertain
            else:
                runs.append({'start_seconds': start, 'end_seconds': end, 'source_segment_indices': [index], 'uncertain': uncertain})
        previous_end = end
    if previous_end < duration - .1:
        uncertainty.append({'reason': 'uncovered_interval', 'start_seconds': previous_end, 'end_seconds': duration})
    return runs, uncertainty


def _grid(rhythm, frames, sample_rate):
    beats = [round(_number(t) * sample_rate) for t in rhythm['beats_seconds']]
    downs = [round(_number(t) * sample_rate) for t in rhythm['downbeats_seconds']]
    if len(beats) < 2 or any(t < 0 or t >= frames for t in beats) or any(b <= a for a, b in zip(beats, beats[1:])):
        raise ValueError('Unsupported predicted beat grid.')
    bars = []
    for frame in downs:
        pos = bisect.bisect_left(beats, frame)
        matches = [i for i in (pos - 1, pos) if 0 <= i < len(beats) and abs(beats[i] - frame) <= math.ceil(sample_rate * .001)]
        if len(matches) != 1:
            raise ValueError('Downbeat cannot be joined uniquely to predicted beat.')
        bars.append(matches[0])
    if len(bars) < 2 or any(b <= a for a, b in zip(bars, bars[1:])):
        raise ValueError('Unsupported predicted bar grid.')
    bpm = rhythm.get('bpm')
    if bpm is None:
        bpm = 60 * sample_rate / statistics.median(b - a for a, b in zip(beats, beats[1:]))
    if _number(bpm) <= 0:
        raise ValueError('Unsupported estimated BPM.')
    return beats, bars, bpm


def _native_tempo(beats, bars, sample_rate, reported):
    """Longer original anchor spans reduce hundredth-second quantization bias.

    Only consecutive predicted four-beat bars contribute. Irregular spans stay
    in raw predictions; they are neither rephased nor silently repaired.
    """
    spans = []
    for bar_count in (2, 4, 8):
        values = []
        for start in range(len(bars)-bar_count):
            if all(bars[i+1]-bars[i] == 4 for i in range(start,start+bar_count)):
                distance = beats[bars[start+bar_count]]-beats[bars[start]]
                values.append(bar_count*4*60*sample_rate/distance)
        spans.append({'beats_per_span':bar_count*4,'supported_span_count':len(values),'median_bpm':statistics.median(values) if values else None})
    selected = next((row for row in reversed(spans) if row['supported_span_count'] >= 3), None)
    return {'bpm':selected['median_bpm'] if selected else reported,
            'method':'median_longest_supported_8_16_32_beat_endpoint_spans' if selected else 'reported_model_bpm_no_three_supported_long_spans',
            'selected_beats_per_span':selected['beats_per_span'] if selected else None,
            'span_observations':spans, 'reported_model_bpm':reported,
            'status':'estimated','score_kind':'uncalibrated_model',
            'limitations':['Predicted bar spans can be wrong; no external song tempo or musical truth used.','Local four-beat span filtering neither asserts global meter nor repairs raw downbeat anchors.']}


def _protected_endpoint(endpoint, phrases, duration=None):
    """Protect estimated words crossing a semantic end, never later phrases.

    ASR decoder segments can contain both a hook and the following section.
    Valid exported word boundaries therefore take precedence over the whole
    decoder segment. Missing/malformed word clocks retain conservative fallback.
    """
    protected, observations = endpoint, []
    timeline_end=duration if duration is not None else max([endpoint]+[row['end_seconds'] for row in phrases])
    for phrase_index, phrase in enumerate(phrases):
        if not phrase['start_seconds'] < endpoint < phrase['end_seconds']:
            continue
        words = phrase.get('words')
        valid = isinstance(words, list) and bool(words)
        previous = 0
        if valid:
            try:
                for word in words:
                    start, end = _number(word['start_seconds']), _number(word['end_seconds'])
                    if start < previous - .02 or end <= start or start < 0 or end>timeline_end+.1:
                        valid = False
                        break
                    previous = start
            except (KeyError, TypeError, ValueError):
                valid = False
        if valid:
            crossings = [index for index, word in enumerate(words) if word['start_seconds'] < endpoint < word['end_seconds']]
            end = max([endpoint] + [words[index]['end_seconds'] for index in crossings])
            observations.append({'phrase_index':phrase_index,'method':'exported_estimated_words_straddling_semantic_endpoint','crossing_word_indices':crossings,'protected_end_seconds':end,'estimated':True})
        else:
            end = phrase['end_seconds']
            observations.append({'phrase_index':phrase_index,'method':'conservative_phrase_fallback','protected_end_seconds':end,'estimated':True,'limitation':'Exported word timestamps absent or malformed; decoder segment can include a later musical section.'})
        protected = max(protected,end)
    return protected, observations


def _fuse_chorus_recurrence(raw_runs, phrases, segments):
    """Find vocal reprises of an estimated functional chorus across all time.

    No phrase is a chorus merely because it repeats. The template is anchored
    to a raw functional-model chorus, and every crossmodal inference retains
    that model's uncertainty and contradictory labels. Development matching
    thresholds are explicitly uncalibrated, never accuracy probabilities.
    """
    if not raw_runs:
        return raw_runs, {'status':'unavailable','reason':'no_functional_model_anchor'}
    tokens=[]
    skipped=[]
    for phrase_index,phrase in enumerate(phrases):
        words=phrase.get('words')
        if not isinstance(words,list):
            skipped.append(phrase_index)
            continue
        previous=0
        timeline_end=max(row['end_seconds'] for row in segments)
        try:
            for word in words:
                start,end=_number(word['start_seconds']),_number(word['end_seconds'])
                if not isinstance(word['text'],str) or start<previous-.02 or start<0 or end>timeline_end+.1 or end<=start:
                    raise ValueError('Malformed exported ASR word clock.')
                previous=start
        except (KeyError,TypeError,ValueError):
            skipped.append(phrase_index)
            continue
        for word_index,word in enumerate(words):
            try:
                start,end=_number(word['start_seconds']),_number(word['end_seconds'])
                if start<0 or end>timeline_end+.1 or end<=start:
                    continue
                normalized=re.sub(r'[^\w\s]', '',str(word['text']).casefold(),flags=re.UNICODE)
                for token in normalized.split():
                    tokens.append({'token':token,'start_seconds':start,'end_seconds':end,'phrase_index':phrase_index,'word_index':word_index})
            except (KeyError,TypeError,ValueError):
                continue
    tokens.sort(key=lambda row:(row['start_seconds'],row['end_seconds']))
    # Exact timestamp/text duplicates at ASR window edges are one observation.
    unique=[]
    for row in tokens:
        if not unique or any(row[key]!=unique[-1][key] for key in ('token','start_seconds','end_seconds')):
            unique.append(row)
    tokens=unique
    anchor=raw_runs[0]
    template=[i for i,row in enumerate(tokens) if row['start_seconds']>=anchor['start_seconds'] and row['end_seconds']<=anchor['end_seconds']]
    policy={'ngram_tokens':4,'minimum_distinct_ngrams':2,'minimum_matched_tokens':8,'minimum_distinct_tokens':4,'minimum_template_token_coverage':.25,'maximum_matching_gap_seconds':6,'threshold_validation':'uncalibrated development guards; no musical truth or reference timing used'}
    evidence={'status':'estimated','method':'functional_model_anchor_plus_timestamped_ASR_four_token_recurrence','anchor':dict(anchor),'template_word_references':[tokens[i] for i in template],'policy':policy,'matches':[],'skipped_missing_or_malformed_word_clock_phrase_indices':skipped,'limitations':['ASR errors and repetitive verses can cause false or missed recurrence.','A functional-model anchor may itself be wrong or may miss earlier hooks.','An unmatched expanded vocal continuation has unknown functional role.']}
    if len(template)<8 or len({tokens[i]['token'] for i in template})<4:
        evidence.update(status='unavailable',reason='insufficient_distinct_timestamped_template_words')
        return raw_runs,evidence
    grams={}
    template_text=[tokens[i]['token'] for i in template]
    for i in range(len(template)-3):
        gram=tuple(template_text[i:i+4])
        if len(set(gram))>=3:
            grams.setdefault(gram,[]).append(i)
    hits=[]
    for i in range(len(tokens)-3):
        gram=tuple(row['token'] for row in tokens[i:i+4])
        if gram in grams and tokens[i+3]['end_seconds']-tokens[i]['start_seconds']<=12:
            hits.append({'index':i,'gram':gram,'template_indices':grams[gram]})
    groups=[]
    for hit in hits:
        if groups and tokens[hit['index']]['start_seconds']-tokens[groups[-1][-1]['index']+3]['end_seconds']<=6:
            groups[-1].append(hit)
        else:
            groups.append([hit])
    inferred=[]
    for group in groups:
        actual_indices={j for hit in group for j in range(hit['index'],hit['index']+4)}
        template_indices={j for hit in group for i in hit['template_indices'] for j in range(i,i+4)}
        distinct_grams={hit['gram'] for hit in group}
        coverage=len(template_indices)/len(template)
        if len(distinct_grams)<2 or len(actual_indices)<8 or len({tokens[i]['token'] for i in actual_indices})<4 or coverage<.25:
            continue
        first,last=min(actual_indices),max(actual_indices)
        text=[row['token'] for row in tokens[first:last+1]]
        similarity=difflib.SequenceMatcher(None,template_text,text,autojunk=False).ratio()
        candidate={'start_seconds':tokens[first]['start_seconds'],'end_seconds':tokens[last]['end_seconds'],'source_segment_indices':[i for i,row in enumerate(segments) if row['start_seconds']<tokens[last]['end_seconds'] and row['end_seconds']>tokens[first]['start_seconds']], 'uncertain':True,'method':'estimated_crossmodal_chorus_recurrence','boundary_status':'matched_words_with_unknown_possible_expanded_continuation','matched_word_references':[tokens[i] for i in sorted(actual_indices)],'template_token_coverage':coverage,'lexical_sequence_similarity':similarity,'matched_distinct_ngrams':len(distinct_grams)}
        # Preserve full model chorus boundaries when they support this reprise,
        # including expanded choruses beyond the initial ASR template.
        overlapping=[row for row in raw_runs if row['start_seconds']<candidate['end_seconds'] and row['end_seconds']>candidate['start_seconds']]
        if overlapping:
            candidate['start_seconds']=min([candidate['start_seconds']]+[row['start_seconds'] for row in overlapping])
            candidate['end_seconds']=max([candidate['end_seconds']]+[row['end_seconds'] for row in overlapping])
            candidate['boundary_status']='full_overlapping_model_chorus_preserved_with_ASR_recurrence'
        else:
            # Retain nearby accepted vocal continuation instead of treating a
            # template's last matching word as the end of an expanded hook.
            extensions=[]
            for phrase in phrases:
                if candidate['end_seconds']<=phrase['start_seconds']<=candidate['end_seconds']+6 and phrase['start_seconds']<candidate['start_seconds']+2*(anchor['end_seconds']-anchor['start_seconds']):
                    extensions.append({'start_seconds':phrase['start_seconds'],'end_seconds':phrase['end_seconds'],'status':'unknown_functional_continuation'})
                    candidate['end_seconds']=max(candidate['end_seconds'],phrase['end_seconds'])
            candidate['unmatched_continuation']=extensions
            candidate['model_disagreement']=[{'segment_index':i,'raw_label':segments[i].get('raw_label'),'candidate_label':segments[i].get('candidate_label')} for i in candidate['source_segment_indices']]
        inferred.append(candidate)
    evidence['matches']=inferred
    # Union keeps every original model run; overlapping evidence is one event.
    combined=sorted([dict(row) for row in raw_runs]+inferred,key=lambda row:row['start_seconds'])
    fused=[]
    for row in combined:
        if fused and row['start_seconds']<fused[-1]['end_seconds']:
            fused[-1]['end_seconds']=max(fused[-1]['end_seconds'],row['end_seconds'])
            fused[-1]['start_seconds']=min(fused[-1]['start_seconds'],row['start_seconds'])
            fused[-1]['source_segment_indices']=sorted(set(fused[-1]['source_segment_indices']+row['source_segment_indices']))
            fused[-1]['uncertain']|=row['uncertain']
            fused[-1]['crossmodal_evidence']=True
        else:
            fused.append(dict(row))
    return fused,evidence


def resolve_from_stage_files(separation_path, structure_path, beat_path, *, lyrics_path=None, mix_bars=4):
    if type(mix_bars) is not int or not 4 <= mix_bars <= 8:
        raise ValueError('Overlap policy must be four to eight bars.')
    saved = SavedInputs()
    sep_ref, sep = saved.stage(separation_path, 'separation')
    sem_ref, sem = saved.stage(structure_path, 'structure')
    beat_ref, beat = saved.stage(beat_path, 'beat')
    original_ref, _ = saved.bind(sep['source']['path'], sep['source'])
    if sem['source'] != sep['source'] or beat['source'] != sep['source']:
        raise ValueError('Encoded original source joins disagree.')
    separation = sep['report']
    canonical_ref, _ = saved.bind(separation['canonical_path'], {'path': separation['canonical_path'], 'sha256': separation['canonical_sha256']})
    frames = separation['canonical_frames']
    if type(frames) is not int or frames <= 0 or separation['source_sha256'] != original_ref['sha256']:
        raise ValueError('Canonical separation source join unsupported.')
    stem_rows = separation['stems']
    if not isinstance(stem_rows, list) or len(stem_rows) != 4 or len({row['name'] for row in stem_rows}) != 4:
        raise ValueError('Expected four distinct original stem rows.')
    stems = {row['name']: row for row in stem_rows}
    if set(stems) != {'vocals', 'drums', 'bass', 'other'}:
        raise ValueError('Unsupported stem taxonomy.')
    for row in stem_rows:
        saved.bind(row['path'], row)
        if row['frames'] != frames or row['sample_rate_hz'] != 44100 or row['channels'] != 2 or row['time_origin_seconds'] != 0:
            raise ValueError('Stem timeline differs from original canonical timeline.')
    probe = beat['canonical_probe']
    if probe['frames'] != frames or probe['sample_rate_hz'] != 44100 or probe['channels'] != 2:
        raise ValueError('Only shared full-length canonical stereo44100 timeline supported.')
    join = beat['beat_input']
    if join['original_source_sha256'] != original_ref['sha256'] or join['canonical'] != canonical_ref or join['frames'] != frames or join['sample_rate_hz'] != 44100 or join['time_origin_seconds'] != 0:
        raise ValueError('Predicted beat timeline join unsupported.')
    semantic = sem['report']
    if semantic['source_sha256'] != original_ref['sha256'] or semantic['separation_path'] != sep['worker_report']['path'] or beat['report']['source_sha256'] != canonical_ref['sha256']:
        raise ValueError('Model report source/separation joins disagree.')
    duration = frames / 44100
    if abs(_number(semantic['duration_seconds']) - duration) > .1:
        raise ValueError('Encoded/canonical duration alignment unsupported.')
    runs, ambiguity = _runs(semantic['segments'], duration)
    beats, bars, bpm = _grid(beat['report']['rhythm'], frames, 44100)
    tempo = _native_tempo(beats, bars, 44100, bpm)
    result = {'schema': SCHEMA, 'experimental': True, 'source_sha256': original_ref['sha256'],
              'original_source_reference': original_ref, 'canonical_source_reference': dict(canonical_ref, frames=frames, sample_rate_hz=44100, channels=2),
              'semantic_artifact_reference': sem_ref, 'rhythm_artifact_reference': beat_ref, 'separation_reference': sep['worker_report'], 'separation_stage_reference': sep_ref,
              'beat_frames': beats, 'bar_beat_indices': bars, 'estimated_native_bpm': tempo['bpm'], 'reported_model_bpm': beat['report']['rhythm'].get('bpm'), 'native_tempo_estimate':tempo,
              'original_body_ingress_frame': 0, 'chorus_instruction_verified': False,
              'cue_status': 'unsupported', 'second_chorus_estimate': None, 'transition': None,
              'raw_predictions': {'semantic_segments': semantic['segments'], 'rhythm': beat['report']['rhythm']},
              'provenance': {'semantic_model': semantic.get('model'), 'rhythm_model': beat['report'].get('model'), 'decision_policy': semantic.get('decision_policy'), 'semantic_duration_seconds': semantic['duration_seconds'], 'canonical_duration_seconds': duration, 'time_origin_seconds': 0},
              'chorus_runs': runs, 'ambiguity': ambiguity, 'reasons': [], 'corroboration': [],
              'limitations': ['Raw model labels, ordinal, beats, meter and phrase boundaries are uncalibrated estimates.', 'Repeated ASR phrases cannot establish chorus function.', 'No caller timestamps or labels are accepted.', 'An eight-bar intro copy and original-body pickup alignment are independent render responsibilities.']}
    phrases = []
    if lyrics_path is not None:
        lyric_ref, lyric = saved.stage(lyrics_path, 'lyrics', optional=True)
        result['lyrics_artifact_reference'] = lyric_ref
        if lyric['source'] != sep['source']:
            raise ValueError('Lyric original join disagrees.')
        if lyric['status'] == 'complete':
            lyric_join = lyric['lyric_input']
            vocal = stems['vocals']
            if lyric_join['original_source_sha256'] != original_ref['sha256'] or lyric_join['vocal_stem'] != vocal or lyric_join['time_origin_seconds'] != 0 or lyric['report']['source_sha256'] != vocal['sha256']:
                raise ValueError('Lyric vocal timeline join unsupported.')
            # Genuine worker phrases only; retain all decoder uncertainty.
            for region in lyric['report']['windows']:
                for phrase in region.get('segments', []):
                    start, end = _number(phrase['start_seconds']), _number(phrase['end_seconds'])
                    if start < 0 or end <= start or end > duration + .1:
                        raise ValueError('Unsupported saved lyric phrase interval.')
                    phrases.append(phrase)
            result['raw_predictions']['lyrics'] = lyric['report']
        else:
            result['reasons'].append('optional_lyrics_unavailable')
    raw_runs=[dict(row) for row in runs]
    runs,fusion=_fuse_chorus_recurrence(raw_runs,phrases,semantic['segments'])
    result['raw_model_chorus_runs']=raw_runs
    result['chorus_runs']=runs
    result['crossmodal_chorus_recurrence']=fusion
    crossmodal_changed = len(runs)!=len(raw_runs) or any(abs(a['start_seconds']-b['start_seconds'])>.5 or abs(a['end_seconds']-b['end_seconds'])>.5 for a,b in zip(runs,raw_runs))
    if len(runs) < 2:
        result['reasons'].append('fewer_than_two_raw_model_chorus_runs')
    else:
        second = runs[1]
        prior_unknown = [row for row in ambiguity if row['start_seconds'] < second['end_seconds']]
        status = 'estimated_crossmodal_chorus' if crossmodal_changed else ('ambiguous_model_ordinal' if prior_unknown or second['uncertain'] else 'estimated_model_ordinal')
        protected_end, protection = _protected_endpoint(second['end_seconds'],phrases,duration)
        result['endpoint_protection'] = protection
        endpoint = math.ceil(protected_end * 44100)
        start_bar = bisect.bisect_left([beats[i] for i in bars], endpoint)
        end_bar = start_bar + mix_bars
        result['second_chorus_estimate'] = {'start_frame': math.floor(second['start_seconds'] * 44100), 'end_frame': math.ceil(second['end_seconds'] * 44100), 'protected_end_frame': endpoint, 'estimated': True, 'ordinal_status': status, 'source_segment_indices': second['source_segment_indices']}
        if end_bar >= len(bars):
            result['reasons'].append('insufficient_complete_bars_after_estimated_second_chorus')
        elif any(bars[i + 1] - bars[i] != 4 for i in range(start_bar, end_bar)):
            result['reasons'].append('requested_transition_not_predicted_four_beat_bars')
        else:
            result['cue_status'] = status
            result['transition'] = {'start_frame': beats[bars[start_bar]], 'end_frame': beats[bars[end_bar]], 'bars': mix_bars, 'start_bar_index': start_bar, 'end_bar_index': end_bar}
        result['corroboration'] = _phrase_corroboration(phrases, runs[:2])
    saved.verify()
    result['frozen_dependencies'] = [dict(row['reference'], physical_owner=row['owner']) for row in saved.proofs.values()]
    result['result_semantic_sha256'] = hashlib.sha256(_json(result)).hexdigest()
    return result


def _phrase_corroboration(phrases, runs):
    groups = []
    for run in runs:
        texts = set()
        for phrase in phrases:
            if phrase['start_seconds'] >= run['start_seconds'] and phrase['end_seconds'] <= run['end_seconds']:
                text = ' '.join(str(phrase.get('text', '')).casefold().split())
                if len(text.split()) >= 3:
                    texts.add(text)
        groups.append(texts)
    if len(groups) != 2:
        return []
    return [{'kind': 'identical_estimated_asr_phrase', 'text': text, 'proves_chorus_function': False, 'proves_ordinal': False} for text in sorted(groups[0] & groups[1])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--separation', required=True)
    parser.add_argument('--structure', required=True)
    parser.add_argument('--beat', required=True)
    parser.add_argument('--lyrics')
    parser.add_argument('--output', required=True)
    parser.add_argument('--mix-bars', type=int, default=4, choices=range(4, 9))
    args = parser.parse_args()
    result = resolve_from_stage_files(args.separation, args.structure, args.beat, lyrics_path=args.lyrics, mix_bars=args.mix_bars)
    with open(args.output, 'x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
