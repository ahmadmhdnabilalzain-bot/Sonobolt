"""Exact labelled-reference hashes on separate ASR clocks; estimated, never an edit gate."""
import hashlib
import json
import re
import entry_lyrics as E

def require(value):
    if not value:raise ValueError('labelled_lyrics_binding_invalid')
def positive(value):return type(value) is int and value>0
def sha(value):return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None
def canonical(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def identity(value):return type(value) is dict and positive(value.get('bytes')) and sha(value.get('sha256'))

def match_labelled(reference,analyses,*,original_source,vocal_source):
    """Caller verifies PCM lineage; exact raw_bytes identities and declared clocks are checked here."""
    require(identity(original_source) and identity(vocal_source))
    require(positive(original_source.get('native_frames')) and positive(original_source.get('sample_rate_hz')))
    require(positive(vocal_source.get('frames')) and type(vocal_source.get('sample_rate_hz')) is int and vocal_source['sample_rate_hz']==44100)
    rate=44100;frames=vocal_source['frames'];require(abs(original_source['native_frames']/original_source['sample_rate_hz']-frames/rate)<=1/rate)
    require(reference.get('schema')=='labelled_lyric_reference_v1' and type(reference.get('reference_id')) is str)
    require(type(reference.get('source_url')) is str and reference['source_url'].startswith('https://'))
    sections=reference.get('sections');require(type(sections) is list and 0<len(sections)<=100)
    specs=[];partials={};aliases=[];prefixes={};numbers=[];ids=[]
    for si,section in enumerate(sections):
        require(type(section.get('section_id')) is str and type(section.get('label')) is str and positive(section.get('occurrence')))
        ids.append(section['section_id']);lines=section.get('lines');require(type(lines) is list and 0<len(lines)<=500)
        local=[]
        for line in lines:
            n=line.get('line_number');require(positive(n) and positive(line.get('token_count')) and line['token_count']<=128 and sha(line.get('normalized_tokens_sha256')))
            numbers.append(n);local.append(n);specs.append((si,n,n,line['token_count'],line['normalized_tokens_sha256']))
            if 'word_boundary_alias' in line:
                alias=line['word_boundary_alias'];require(type(alias) is dict and set(alias)=={'normalization','joined_tokens_sha256','minimum_ASR_tokens','maximum_ASR_tokens'})
                low,high=alias['minimum_ASR_tokens'],alias['maximum_ASR_tokens'];require(alias['normalization']=='joined_canonical_tokens_v1' and sha(alias['joined_tokens_sha256']) and type(low) is int and type(high) is int and 2<=low<=high<=4)
                aliases.append((si,n,line['normalized_tokens_sha256'],alias['joined_tokens_sha256'],low,high))
            chunks=line.get('partial_ngrams',[]);require(type(chunks) is list and len(chunks)<=400)
            for chunk in chunks:
                a,b,count=chunk.get('token_start'),chunk.get('token_end'),chunk.get('token_count')
                require(type(a) is int and type(b) is int and type(count) is int and 0<=a<b<=line['token_count'])
                require(b-a==count and 3<=count<=5 and count<line['token_count'] and sha(chunk.get('normalized_tokens_sha256')))
                key=(si,n,n,count,chunk['normalized_tokens_sha256']);partials.setdefault(key,[]).append([a,b])
            if 'opening_prefix' in line:
                prefix=line['opening_prefix'];require(line is lines[0] and 'word_boundary_alias' not in line and type(prefix) is dict and set(prefix)=={'normalization','token_count','normalized_tokens_sha256','minimum_later_full_lines'})
                require(prefix['normalization']=='canonical_lyric_tokens_v1' and type(prefix['token_count']) is int and prefix['token_count']==3 and sha(prefix['normalized_tokens_sha256']) and type(prefix['minimum_later_full_lines']) is int and prefix['minimum_later_full_lines']==2)
                key=(si,n,n,3,prefix['normalized_tokens_sha256']);require(key in partials and [0,3] in partials[key]);prefixes[key]=prefix
        for pair in section.get('adjacent_pairs',[]):
            a,b=pair.get('first_line'),pair.get('last_line');require(a in local and b in local and local.index(b)==local.index(a)+1)
            require(positive(pair.get('token_count')) and pair['token_count']<=256 and sha(pair.get('normalized_tokens_sha256')))
            specs.append((si,a,b,pair['token_count'],pair['normalized_tokens_sha256']))
    require(len(set(ids))==len(ids) and numbers==sorted(set(numbers)) and len(numbers)<=500)
    require(len({alias[3] for alias in aliases})==len(aliases)) # A joined alias cannot name multiple reference lines.
    full_specs=specs.copy();specs.extend(partials)
    owners3={}
    for si,first,last,count,digest in specs:
        if count==3:owners3.setdefault(digest,set()).add((si,first,last))
    active_prefixes={key for key in prefixes if owners3[key[4]]=={key[:3]} and {tuple(v)for v in partials[key]}=={(0,3)}}
    require(type(analyses) is list and 0<len(analyses)<=8);hits=[];analysis_ids=[]
    for a in analyses:
        body=a['raw_bytes'];pin=a['raw_identity'];require(type(body) is bytes and len(body)<=8*1024**2 and identity(pin))
        require(pin=={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()} and identity(a.get('source_identity')))
        offset=a.get('offset_frames');size=a.get('frames');require(type(offset) is int and offset>=0 and positive(size) and offset+size<=frames)
        require(type(a.get('id')) is str and a['kind'] in ('full','clip'));analysis_ids.append(a['id'])
        if a['kind']=='full':require(offset==0 and size==frames and a['source_identity']=={'bytes':vocal_source['bytes'],'sha256':vocal_source['sha256']})
        raw=json.loads(body);require(raw.get('supervision',{}).get('cleanup_complete') is True)
        require(all(type(raw.get('source_timeline',{}).get(k)) is int for k in ('frames','sample_rate_hz','channels')))
        words=E.accepted_tokens(raw,a['source_identity']['sha256'],size);sequence=[w[0] for w in words]
        lookup={}
        for count in {s[3] for s in specs}:
            for i in range(len(words)-count+1):lookup.setdefault((count,hashlib.sha256(' '.join(sequence[i:i+count]).encode()).hexdigest()),[]).append(i)
        for si,first,last,count,digest in specs:
            for i in lookup.get((count,digest),[]):
                start,end=offset+round(words[i][1]*rate),offset+round(words[i][2]*rate)
                require(0<=start<end<=frames)
                partial=partials.get((si,first,last,count,digest))
                prefix=(si,first,last,count,digest) in active_prefixes
                hits.append({'section_index':si,'reference_line_range':[first,last],'normalized_tokens_sha256':digest,
                    'match_kind':'opening_prefix' if prefix else ('partial_line' if partial else ('full_line' if first==last else 'adjacent_pair')),
                    'reference_token_ranges':partial,
                    'start_word_interval_frames':[start,end],'matched_extent_frames':[start,offset+round(words[i+count-1][2]*rate)],
                    'proof':{'analysis_id':a['id'],'raw_report_identity':pin,'source_identity':a['source_identity'],'offset_frames':offset,
                        'accepted_token_range':[i,i+count],'reference_line_range':[first,last],**({'source_first_word_observed':True,'prefix_token_count':3}if prefix else {})}})
                require(len(hits)<=30000)
        joined={}
        for count in {n for alias in aliases for n in range(alias[4],alias[5]+1)}:
            for i in range(len(words)-count+1):joined.setdefault((count,hashlib.sha256(''.join(sequence[i:i+count]).encode()).hexdigest()),[]).append(i)
        for si,line,canonical_digest,digest,low,high in aliases:
            for count in range(low,high+1):
                for i in joined.get((count,digest),[]):
                    actual_digest=hashlib.sha256(' '.join(sequence[i:i+count]).encode()).hexdigest()
                    if actual_digest==canonical_digest:continue # Already handled by unchanged canonical full-line matching.
                    start,end=offset+round(words[i][1]*rate),offset+round(words[i][2]*rate);require(0<=start<end<=frames)
                    hits.append({'section_index':si,'reference_line_range':[line,line],'normalized_tokens_sha256':canonical_digest,'match_kind':'word_boundary_alias','reference_token_ranges':None,
                        'ASR_normalized_tokens_sha256':actual_digest,'joined_tokens_sha256':digest,'start_word_interval_frames':[start,end],'matched_extent_frames':[start,offset+round(words[i+count-1][2]*rate)],
                        'proof':{'analysis_id':a['id'],'raw_report_identity':pin,'source_identity':a['source_identity'],'offset_frames':offset,'accepted_token_range':[i,i+count],'reference_line_range':[line,line],
                            'alias_normalization':'joined_canonical_tokens_v1','joined_tokens_sha256':digest,'ASR_normalized_tokens_sha256':actual_digest}});require(len(hits)<=30000)
    require(len(set(analysis_ids))==len(analysis_ids))
    def merge(rows):
        out=[]
        for h in sorted(rows,key=lambda h:h['start_word_interval_frames']):
            start,end=h['start_word_interval_frames']
            if out and start<=out[-1]['start_word_interval_frames'][1]:
                out[-1]['start_word_interval_frames'][1]=max(end,out[-1]['start_word_interval_frames'][1]);out[-1]['proofs'].append(h['proof'])
            else:out.append({'start_word_interval_frames':[start,end],'proofs':[h['proof']]})
        return out
    owners={s[4]:{r[0] for r in full_specs if r[4]==s[4]} for s in full_specs};anchors={}
    for si in range(len(sections)):
        unique=[h for h in hits if h['section_index']==si and h['match_kind'] in ('full_line','adjacent_pair') and len(owners[h['normalized_tokens_sha256']])==1]
        singles=[merge([h for h in unique if h['normalized_tokens_sha256']==digest]) for digest in {h['normalized_tokens_sha256'] for h in unique}]
        bounds=[r[0]['start_word_interval_frames'] for r in singles if len(r)==1]
        if bounds:anchors[si]=[min(b[0] for b in bounds),max(b[1] for b in bounds)]
    results=[]
    for si,s in enumerate(sections):
        lines=[q['line_number'] for q in s['lines']];rows=[h for h in hits if h['section_index']==si]
        candidates=merge([h for h in rows if h['reference_line_range'][0]==lines[0] and h['match_kind']!='partial_line'])
        prior=[i for i in anchors if i<si];later=[i for i in anchors if i>si]
        lower=anchors[max(prior)][1] if prior else -1;upper=anchors[min(later)][0] if later else frames+1
        for c in candidates:
            start,end=c['start_word_interval_frames'];c['start_word_interval_seconds']=[start/rate,end/rate]
            opening=[h for h in rows if h['reference_line_range']==[lines[0],lines[0]] and start<=h['start_word_interval_frames'][0]<=end and h['match_kind']!='partial_line']
            prefix_only=bool(opening) and all(h['match_kind']=='opening_prefix' for h in opening)
            c['within_unique_neighbor_bounds']=lower<start<upper;cursor=start;support=[];matched=[]
            for line in lines:
                matches=[h for h in rows if h['reference_line_range']==[line,line] and cursor<=h['start_word_interval_frames'][0]<upper]
                if line==lines[0]:matches=[h for h in matches if h['start_word_interval_frames'][0]<=end]
                if prefix_only:matches=[h for h in matches if h['match_kind']==('opening_prefix' if line==lines[0] else 'full_line') and h['matched_extent_frames'][1]<=upper]
                if matches:
                    h=min(matches,key=lambda h:h['start_word_interval_frames']);support.append(line);cursor=h['matched_extent_frames'][1]
                    matched.append({'reference_line':line,'start_word_interval_frames':h['start_word_interval_frames'],
                        'matched_extent_frames':h['matched_extent_frames'],'match_kind':h['match_kind'],
                        'reference_token_range':h['reference_token_ranges'][0] if h['reference_token_ranges'] else None,'proof':h['proof']})
            c['ordered_matched_lines']=support;c['ordered_line_support_count']=len(support);c['ordered_line_matches']=matched
            if prefixes:
                c['opening_uses_explicit_prefix']=prefix_only;c['opening_prefix_later_full_line_count']=sum(h['reference_line']>lines[0] and h['match_kind']=='full_line' for h in matched)
            if aliases:
                opening=[h for h in rows if h['reference_line_range']==[lines[0],lines[0]] and start<=h['start_word_interval_frames'][0]<=end]
                c['opening_uses_word_boundary_alias']=bool(opening) and all(h['match_kind']=='word_boundary_alias' for h in opening)
                c['alias_opening_has_later_canonical_full_line_support']=any(h['reference_line']>lines[0] and h['match_kind']=='full_line' for h in matched)
        eligible=[c for c in candidates if c['within_unique_neighbor_bounds'] and (not c.get('opening_uses_word_boundary_alias') or c['alias_opening_has_later_canonical_full_line_support']) and (not c.get('opening_uses_explicit_prefix') or c['opening_prefix_later_full_line_count']>=2)]
        best=max([c['ordered_line_support_count'] for c in eligible],default=0)
        winners=[c for c in eligible if c['ordered_line_support_count']==best];opening=s['lines'][0]['normalized_tokens_sha256']
        selected=winners[0] if len(winners)==1 and (len(owners[opening])==1 or prior or later) else None
        results.append({'section_id':s['section_id'],'label':s['label'],'occurrence':s['occurrence'],'status':'estimated' if selected else 'unresolved',
            'unique_neighbor_bounds_frames':[max(0,lower),min(frames,upper)],'candidates':candidates,'selected_candidate':selected,
            'unmatched_reference_lines':[n for n in lines if n not in (selected or {}).get('ordered_matched_lines',[])]})
    # A single observed start cannot prove multiple reference occurrences.
    selected=[(s['label'],tuple(s['selected_candidate']['start_word_interval_frames'])) for s in results if s['selected_candidate']]
    for s in results:
        c=s['selected_candidate']
        if c and selected.count((s['label'],tuple(c['start_word_interval_frames'])))>1:
            s['selected_candidate']=None;s['status']='unresolved';s['unmatched_reference_lines']=[q['line_number'] for q in sections[results.index(s)]['lines']]
    return {'schema':'labelled_section_alignment_v1','status':'estimated_labelled_candidates','sections':results,'line_matches':hits,
        'reference':{'id':reference['reference_id'],'url':reference['source_url'],'descriptor_canonical_sha256':canonical(reference)},
        'original_source':original_source,'vocal_source':vocal_source,'clock_relation':'declared_same_origin_resampled; PCM lineage verified by caller',
        'catalog_timestamps_used':False,'renderer_activation':False,'musical_acceptance':False,'professional_audio_review_passed':False,
        'limitations':['Exact token hashes can miss ASR substitutions; missing matches do not mean missing vocals.',
            'Partial-line phrases support order only; they cannot supply an unmatched opening timestamp or prove section completion.',
            'Neighbor bounds and monotone line support are lexical estimates, not verified section ends, beat grids or musical roles.',
            *(['Explicit opening-prefix matches observe only the declared first three tokens, not the complete opening line; two disjoint later canonical full lines are required.']if prefixes else [])]}
