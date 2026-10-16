"""Toy lexical controls; cloud execution is required, not recognition accuracy."""
import copy
import hashlib
import json
import pytest
import labelled_match as C

def digest(text):return hashlib.sha256(' '.join(C.E.tokens(text)).encode()).hexdigest()
def descriptor(rows):
    sections=[];number=0
    for label,occurrence,lines in rows:
        values=[]
        for text in lines:
            number+=1;values.append({'line_number':number,'token_count':len(C.E.tokens(text)),'normalized_tokens_sha256':digest(text)})
        sections.append({'section_id':label+str(occurrence),'label':label,'occurrence':occurrence,'lines':values})
    return {'schema':'labelled_lyric_reference_v1','reference_id':'toy','source_url':'https://example.org/reference','research_metadata':{},'sections':sections}
def analysis(phrases,*,offset=0,kind='full',name='full'):
    frames=4410000 if kind=='full' else 1323000;sha='b'*64 if kind=='full' else 'c'*64
    words=[{'text':text,'start_seconds':float(start),'end_seconds':float(start)+.2} for start,text in phrases]
    raw={'status':'complete','source_sha256':sha,'duration_seconds':frames/44100,
        'source_timeline':{'frames':frames,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},
        'supervision':{'cleanup_complete':True},'windows':[{'status':'transcribed_candidate','start_seconds':0.,'end_seconds':frames/44100,
        'segments':[{'status':'estimated','start_seconds':0.,'end_seconds':frames/44100,'words':words}]}]}
    body=json.dumps(raw).encode();return {'id':name,'kind':kind,'raw_bytes':body,'raw_identity':{'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()},
        'source_identity':{'bytes':100,'sha256':sha},'frames':frames,'offset_frames':offset}
def run(reference,rows):
    return C.match_labelled(reference,rows,original_source={'sha256':'a'*64,'bytes':99,'native_frames':4800000,'sample_rate_hz':48000},
        vocal_source={'sha256':'b'*64,'bytes':100,'frames':4410000,'sample_rate_hz':44100})

def test_opening_line_survives_missing_later_lines_and_preserves_source_proofs():
    reference=descriptor([('intro',1,['quiet first words','missing later words']),('verse',1,['unique verse begins','unheard continuation'])])
    result=run(reference,[analysis([(10,'quiet first words'),(20,'unique verse begins')])])
    assert 'sections' not in {'anchors':[{'start_seconds':20}]}
    intro,verse=result['sections'];assert intro['selected_candidate']['start_word_interval_frames']==[441000,449820]
    assert verse['selected_candidate']['start_word_interval_seconds']==[20.,20.2]
    assert verse['unmatched_reference_lines']==[4] and verse['selected_candidate']['proofs'][0]['accepted_token_range']==[3,6]
    assert result['original_source']['sha256']!=result['vocal_source']['sha256']
    assert result['renderer_activation'] is result['musical_acceptance'] is False
    assert 'unique verse begins' not in json.dumps(result)

def test_three_choruses_use_unique_neighbors_and_monotone_interior_repeat_support():
    chorus=['bright day','next morning','we meet bright day','last evening']
    reference=descriptor([('verse',1,['first story']),('chorus',1,chorus),('verse',2,['second story']),('chorus',2,chorus),('bridge',1,['bridge story']),('chorus',3,chorus)])
    rows=[(1,'first story'),(30,'second story'),(60,'bridge story')]
    for start in (10,40,70):rows.extend([(start,'bright day'),(start+1,'next morning'),(start+3,'we meet bright day'),(start+4,'next morning'),(start+5,'last evening')])
    result=run(reference,[analysis(sorted(rows))]);choruses=[s for s in result['sections'] if s['label']=='chorus']
    assert [s['selected_candidate']['start_word_interval_seconds'][0] for s in choruses]==[10.,40.,70.]
    for section in choruses:
        chosen=section['selected_candidate'];assert chosen['ordered_line_support_count']==4
        assert any(c['within_unique_neighbor_bounds'] and c['ordered_line_support_count']<4 for c in section['candidates'])
        assert len(section['candidates'])==6

def test_ambiguous_repetitions_and_overlapping_clip_proofs_remain_distinct():
    reference=descriptor([('chorus',1,['bright day']),('chorus',2,['bright day'])])
    result=run(reference,[analysis([(10,'bright day'),(40,'bright day')]),analysis([(0,'bright day')],offset=441000,kind='clip',name='clip')])
    for section in result['sections']:
        assert section['status']=='unresolved' and section['selected_candidate'] is None and len(section['candidates'])==2
        assert len(section['candidates'][0]['proofs'])==2
    assert result['catalog_timestamps_used'] is False

def test_wrong_raw_source_clock_offset_and_descriptor_are_rejected():
    reference=descriptor([('verse',1,['unique opening'])]);base=analysis([(2,'unique opening')])
    for fault in ('raw','source','offset','clock','cleanup','descriptor'):
        ref=copy.deepcopy(reference);row=copy.deepcopy(base)
        if fault=='raw':row['raw_identity']['sha256']='f'*64
        elif fault=='source':row['source_identity']['sha256']='f'*64
        elif fault=='offset':row['offset_frames']=True
        elif fault=='clock':row['frames']-=44100
        elif fault=='descriptor':ref['sections'][0]['lines'][0]['normalized_tokens_sha256']='invalid'
        else:
            q=json.loads(row['raw_bytes']);q['supervision']['cleanup_complete']=False;row['raw_bytes']=json.dumps(q).encode()
            row['raw_identity']={'bytes':len(row['raw_bytes']),'sha256':hashlib.sha256(row['raw_bytes']).hexdigest()}
        with pytest.raises(ValueError):run(ref,[row])


def test_partial_later_line_support_breaks_opening_tie_but_cannot_invent_start():
    reference=descriptor([('verse',1,['first story']),('chorus',1,['bright day','we made time for dinner again']),('verse',2,['second story'])])
    line=reference['sections'][1]['lines'][1]
    line['partial_ngrams']=[{'token_start':1,'token_end':5,'token_count':4,
        'normalized_tokens_sha256':digest('made time for dinner')}]
    rows=[analysis([(1,'first story'),(10,'bright day'),(12,'made time for dinner'),(30,'bright day'),(40,'second story')])]
    chorus=run(reference,rows)['sections'][1]
    assert chorus['selected_candidate']['start_word_interval_seconds']==[10.,10.2]
    assert chorus['selected_candidate']['ordered_line_support_count']==2
    partial=chorus['selected_candidate']['ordered_line_matches'][1]
    assert partial['match_kind']=='partial_line' and partial['reference_token_range']==[1,5]
    # Later-line support supplies no timestamp for an unmatched first line.
    rows=[analysis([(1,'first story'),(12,'made time for dinner'),(40,'second story')])]
    assert run(reference,rows)['sections'][1]['selected_candidate'] is None


def test_ordered_support_rejects_overlap_allows_touching_and_later_phrases():
    reference=descriptor([('verse',1,['first story']),('chorus',1,[
        'bright day','one two three absent','two three four absent','four five six seven','truly later words']),('verse',2,['second story'])])
    for line,phrase in zip(reference['sections'][1]['lines'][1:4],['one two three','two three four','four five six']):
        line['partial_ngrams']=[{'token_start':0,'token_end':3,'token_count':3,'normalized_tokens_sha256':digest(phrase)}]
    words=[(1,'first story'),(10,'bright day')]+[(20+i*.2,text)for i,text in enumerate('one two three four five six'.split())]+[(23,'truly later words'),(40,'second story')]
    chosen=run(reference,[analysis(words)])['sections'][1]['selected_candidate']
    assert chosen['ordered_matched_lines']==[2,3,5,6]
    extents=[row['matched_extent_frames']for row in chosen['ordered_line_matches']]
    assert all(right[0]>=left[1]for left,right in zip(extents,extents[1:]))
    assert extents[2][0]==extents[1][1] and extents[3][0]>extents[2][1]


def with_alias(reference,section=0,line=0,joined='sunriseskyline'):
    reference['sections'][section]['lines'][line]['word_boundary_alias']={'normalization':'joined_canonical_tokens_v1','joined_tokens_sha256':hashlib.sha256(joined.encode()).hexdigest(),'minimum_ASR_tokens':2,'maximum_ASR_tokens':4};return reference

def test_exact_joined_word_boundaries_preserve_intervals_and_require_later_canonical_support():
    reference=with_alias(descriptor([('verse',1,['sunrise skyline','gentle rain follows'])]))
    for text in ('sun rise skyline','sunrise sky line','sun rise sky line'):
        row=analysis([(10,text),(12,'gentle rain follows')]);result=run(reference,[row]);chosen=result['sections'][0]['selected_candidate']
        assert chosen['start_word_interval_seconds']==[10.,10.2] and chosen['ordered_line_support_count']==2
        first=chosen['ordered_line_matches'][0];assert first['match_kind']=='word_boundary_alias' and first['matched_extent_frames']==[441000,449820]
        assert first['proof']['raw_report_identity']==row['raw_identity'] and first['proof']['accepted_token_range']==[0,len(C.E.tokens(text))]
        assert chosen['alias_opening_has_later_canonical_full_line_support'] is True and result['renderer_activation'] is False
    merged=with_alias(descriptor([('verse',1,['sun rise skyline','gentle rain follows'])]));assert run(merged,[analysis([(10,'sunrise skyline'),(12,'gentle rain follows')])])['sections'][0]['selected_candidate'] is not None

def test_changed_prefix_or_isolated_alias_cannot_supply_an_opening():
    reference=with_alias(descriptor([('verse',1,['sunrise skyline','gentle rain follows'])]))
    for text in ('sun rise sky','sun rise sky lines','sunrise sky liners','sunrise skyline'):
        rows=[(10,text)]
        if text!='sunrise skyline':rows.append((12,'gentle rain follows'))
        result=run(reference,[analysis(rows)])
        if text=='sunrise skyline':assert result['sections'][0]['selected_candidate'] is not None # Canonical opening behavior is unchanged.
        else:assert result['sections'][0]['selected_candidate'] is None
    assert run(reference,[analysis([(10,'sun rise skyline')])])['sections'][0]['selected_candidate'] is None
    partial=copy.deepcopy(reference);line=partial['sections'][0]['lines'][1];line.update(token_count=4,normalized_tokens_sha256=digest('gentle rain follows today'),partial_ngrams=[{'token_start':0,'token_end':3,'token_count':3,'normalized_tokens_sha256':digest('gentle rain follows')}])
    assert run(partial,[analysis([(10,'sun rise skyline'),(12,'gentle rain follows')])])['sections'][0]['selected_candidate'] is None

def test_ambiguous_repeated_aliases_and_malformed_alias_schemas_refuse():
    reference=with_alias(descriptor([('verse',1,['sunrise skyline','gentle rain follows'])]));rows=[analysis([(10,'sun rise skyline'),(12,'gentle rain follows'),(30,'sun rise skyline'),(32,'gentle rain follows')])]
    result=run(reference,rows);assert result['sections'][0]['selected_candidate'] is None and len(result['sections'][0]['candidates'])==2
    ambiguous=with_alias(with_alias(descriptor([('verse',1,['sunrise skyline','gentle rain follows']),('verse',2,['sun rise skyline','later story follows'])])),section=1)
    with pytest.raises(ValueError):run(ambiguous,rows)
    for key,value in [('minimum_ASR_tokens',True),('minimum_ASR_tokens',1),('maximum_ASR_tokens',5),('joined_tokens_sha256','invalid'),('normalization','prefix'),('extra',1)]:
        bad=copy.deepcopy(reference);bad['sections'][0]['lines'][0]['word_boundary_alias'][key]=value
        with pytest.raises(ValueError):run(bad,rows)


def with_prefix(reference):
    line=reference['sections'][0]['lines'][0];phrase='quiet silver moon';line['partial_ngrams']=[{'token_start':0,'token_end':3,'token_count':3,'normalized_tokens_sha256':digest(phrase)}]
    line['opening_prefix']={'normalization':'canonical_lyric_tokens_v1','token_count':3,'normalized_tokens_sha256':digest(phrase),'minimum_later_full_lines':2};return reference

def test_explicit_first_three_tokens_and_two_later_full_lines_preserve_real_clip_clock():
    reference=with_prefix(descriptor([('verse',1,['quiet silver moon returns again','morning breaks softly','we walk together'])]));row=analysis([(1,'quiet silver moon'),(3,'morning breaks softly'),(5,'we walk together')],kind='clip',offset=20*44100,name='shifted')
    old=copy.deepcopy(reference);del old['sections'][0]['lines'][0]['opening_prefix'];assert run(old,[row])['sections'][0]['selected_candidate'] is None
    result=run(reference,[row]);chosen=result['sections'][0]['selected_candidate'];assert chosen['start_word_interval_seconds']==[21.,21.2]
    assert [m['match_kind']for m in chosen['ordered_line_matches']]==['opening_prefix','full_line','full_line'] and chosen['opening_prefix_later_full_line_count']==2
    first=chosen['ordered_line_matches'][0];assert first['reference_token_range']==[0,3] and first['proof']['source_first_word_observed'] is True and first['proof']['prefix_token_count']==3 and first['proof']['raw_report_identity']==row['raw_identity']
    assert result['renderer_activation'] is False and 'returns again' not in json.dumps(result)

def test_missing_first_word_one_later_full_or_overlapping_context_cannot_select_prefix():
    reference=with_prefix(descriptor([('verse',1,['quiet silver moon returns again','morning breaks softly','we walk together'])]))
    for words in ([(10,'silver moon returns'),(12,'morning breaks softly'),(14,'we walk together')],[(10,'quiet silver moon'),(12,'morning breaks softly')],[(10,'quiet silver moon'),(12,'morning breaks softly'),(12,'we walk together')]):
        assert run(reference,[analysis(words)])['sections'][0]['selected_candidate'] is None
    partial=copy.deepcopy(reference);line=partial['sections'][0]['lines'][2];line.update(token_count=4,normalized_tokens_sha256=digest('we walk together outside'),partial_ngrams=[{'token_start':0,'token_end':3,'token_count':3,'normalized_tokens_sha256':digest('we walk together')}])
    assert run(partial,[analysis([(10,'quiet silver moon'),(12,'morning breaks softly'),(14,'we walk together')])])['sections'][0]['selected_candidate'] is None

def test_prefix_shared_with_other_reference_closing_tag_is_not_an_opening():
    for closing in ('quiet silver moon','night quiet silver moon'):
        reference=with_prefix(descriptor([('verse',1,['quiet silver moon returns again','morning breaks softly','we walk together']),('bridge',1,['another section starts',closing])]))
        if closing.startswith('night'):reference['sections'][1]['lines'][1]['partial_ngrams']=[{'token_start':1,'token_end':4,'token_count':3,'normalized_tokens_sha256':digest('quiet silver moon')}]
        result=run(reference,[analysis([(10,'quiet silver moon'),(12,'morning breaks softly'),(14,'we walk together')])]);assert result['sections'][0]['selected_candidate'] is None and not any(h['match_kind']=='opening_prefix' for h in result['line_matches'])
    reference=with_prefix(descriptor([('verse',1,['quiet silver moon returns again','morning breaks softly','we walk together'])]))
    for key,value in [('token_count',True),('token_count',4),('minimum_later_full_lines',1),('normalized_tokens_sha256','bad'),('normalization','fuzzy')]:
        bad=copy.deepcopy(reference);bad['sections'][0]['lines'][0]['opening_prefix'][key]=value
        with pytest.raises(ValueError):run(bad,[analysis([(10,'quiet silver moon')])])
