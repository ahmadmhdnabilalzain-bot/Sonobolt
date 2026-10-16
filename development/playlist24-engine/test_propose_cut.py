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
