"""Propose a saved DBN boundary after final-line lyric evidence, not section truth."""
import bisect
import hashlib
import json


def propose(alignment,reference,metric):
    digest=hashlib.sha256(json.dumps(reference,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    if alignment['reference']['descriptor_canonical_sha256']!=digest:raise ValueError('lyric_reference_identity_changed')
    sections=alignment['sections']
    found=[(i,s)for i,s in enumerate(sections)if s.get('label')=='chorus' and s.get('occurrence')==3]
    if len(found)!=1:raise ValueError('third_chorus_reference_unavailable')
    index,section=found[0];chosen=section.get('selected_candidate')
    if chosen is None:raise ValueError('third_chorus_start_unresolved')
    ref=[s for s in reference['sections']if s['section_id']==section['section_id']]
    if len(ref)!=1:raise ValueError('third_chorus_reference_unavailable')
    last_line=ref[0]['lines'][-1]['line_number']
    start=chosen['start_word_interval_frames'][0]
    later=[s['selected_candidate']['start_word_interval_frames'][0]for s in sections[index+1:]if s.get('selected_candidate')]
    stop=min(later)if later else metric['source_frames']
    rows=[h for h in alignment['line_matches']if h['section_index']==index and start<=h['matched_extent_frames'][0]<stop]
    terminal=[h for h in rows if h['reference_line_range'][-1]==last_line]
    if not terminal:raise ValueError('third_chorus_terminal_line_unmatched')
    last=max(h['matched_extent_frames'][1]for h in terminal)
    if any(h['matched_extent_frames'][1]>last for h in rows):raise ValueError('later_unresolved_lyric_context')
    downbeats=metric['decoders']['dbn']['downbeat_frames']
    position=bisect.bisect_left(downbeats,last)
    if not 0<position<len(downbeats):raise ValueError('third_chorus_next_boundary_unavailable')
    return {'policy':'after_third_chorus_candidate_v1','cut_frame':downbeats[position],
        'previous_bar_frame':downbeats[position-1]}, {'section_id':section['section_id'],
        'last_reference_line':last_line,'latest_matched_word_end_frame':last,
        'terminal_match_proofs':[h for h in terminal if h['matched_extent_frames'][1]==last],
        'source_section_end_verified':False,'physical_vocal_tail_verified':False,
        'method':'first_saved_DBN_boundary_at_or_after_latest_final_reference_line_word_match',
        'limitations':['A partial final-line match does not establish a complete section end.',
            'Candidate requires the real audio construction and boundary measurements.']}
