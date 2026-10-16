"""Boundary proposal controls; no section-end truth or audio-quality claims."""
import hashlib
import json
import pytest
from propose_cut import propose


def fixture():
    ref={'sections':[{'section_id':'chorus_3','lines':[{'line_number':76}]}]}
    digest=hashlib.sha256(json.dumps(ref,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    alignment={'reference':{'descriptor_canonical_sha256':digest},'sections':[{'section_id':'chorus_3',
        'label':'chorus','occurrence':3,'selected_candidate':{'start_word_interval_frames':[60000,60200]}}],
        'line_matches':[{'section_index':0,'reference_line_range':[76,76],'matched_extent_frames':[75000,77000]}]}
    metric={'source_frames':100000,'decoders':{'dbn':{'downbeat_frames':list(range(0,100001,4000))}}}
    return alignment,ref,metric


def test_next_or_exact_saved_boundary_after_terminal_phrase_remains_unverified():
    a,r,m=fixture();spec,evidence=propose(a,r,m)
    assert spec['cut_frame']==80000 and spec['previous_bar_frame']==76000
    assert evidence['source_section_end_verified'] is evidence['physical_vocal_tail_verified'] is False
    a['line_matches'][0]['matched_extent_frames'][1]=80000
    assert propose(a,r,m)[0]['cut_frame']==80000


def test_reference_change_missing_terminal_and_later_unresolved_words_refuse():
    for fault in ('reference','missing','later'):
        a,r,m=fixture()
        if fault=='reference':r['sections'][0]['lines'][0]['line_number']=77
        elif fault=='missing':a['line_matches'][0]['reference_line_range']=[75,75]
        else:a['line_matches'].append({'section_index':0,'reference_line_range':[75,75],'matched_extent_frames':[78000,81000]})
        with pytest.raises(ValueError):propose(a,r,m)


def test_selected_neighbor_upper_excludes_late_repeated_terminal_line():
    a,r,m=fixture();a['sections'][0]['unique_neighbor_bounds_frames']=[50000,85000]
    a['line_matches'].append({'section_index':0,'reference_line_range':[76,76],'matched_extent_frames':[95000,98000]})
    spec,evidence=propose(a,r,m);assert spec['cut_frame']==80000 and evidence['latest_matched_word_end_frame']==77000
    assert evidence['selected_context_window_frames']==[60000,85000] and len(evidence['terminal_match_proofs'])==1
    # The next selected source section still supplies an earlier bound.
    a['sections'].append({'section_id':'later','label':'verse','selected_candidate':{'start_word_interval_frames':[82000,82200]}})
    a['line_matches'].append({'section_index':0,'reference_line_range':[76,76],'matched_extent_frames':[83000,84000]})
    assert propose(a,r,m)[1]['selected_context_window_frames']==[60000,82000]


def test_invalid_context_geometry_or_missing_in_window_terminal_refuses():
    for bounds in ([True,85000],[50000,85000.0],[90000,80000],[0,100001],[0,60000],[61000,85000],None):
        a,r,m=fixture();a['sections'][0]['unique_neighbor_bounds_frames']=bounds
        with pytest.raises(ValueError):propose(a,r,m)
    a,r,m=fixture();a['sections'][0]['unique_neighbor_bounds_frames']=[0,70000]
    with pytest.raises(ValueError,match='third_chorus_terminal_line_unmatched'):propose(a,r,m)
    for frames in (True,100000.0,0):
        a,r,m=fixture();m['source_frames']=frames
        with pytest.raises(ValueError):propose(a,r,m)
