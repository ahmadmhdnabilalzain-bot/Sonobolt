from pathlib import Path
import ast, shutil
root=Path(__file__).resolve().parent
p=root/'proposed'
def edit(name,old,new):
    f=p/name;s=f.read_text();assert s.count(old)==1,(name,old[:60]);f.write_text(s.replace(old,new),encoding='utf-8',newline='\n')
edit('natural_execution.py',"folder/'mix.wav'","folder.parent/'render'/'mix.wav'")
edit('natural_contract.py',"'prepared_entry_count': sum(type(e.get('prepared_entry')) is dict for e in entries),","'prepared_entry_count': source_observations.get('prepared_entry_count', 0),")
edit('natural_contract.py',"'render_authorized': False, 'new_worker_calls': 0, 'render_count': 0,","'render_authorized': False, 'new_worker_calls': source_observations.get('new_worker_calls', 0), 'render_count': 0,")
# Accepted word extents and analyzed decoder windows describe different things.
edit('natural_roles.py',"    return {'status': 'detected_word_conflict' if crossings else 'no_detected_cut_conflict',", """    analyzed=[]
    lyric=report['analysis'].get('lyrics')
    if (type(lyric) is dict and lyric.get('status')=='complete'
            and lyric.get('source_sha256')==report['source']['sha256']
            and lyric.get('duration_seconds')==report['source']['duration_seconds']):
        for row in lyric.get('windows',[]):
            # Silence/low-vocal gating did not run a decoder. Empty decoded text
            # is an observation, not proof of no lyrics; calibration owns risk.
            skips=row.get('internal_skip_events',{})
            if (row.get('status') in ('transcribed_candidate','unintelligible_or_uncertain')
                    and not skips.get('events') and row.get('diagnostic_segments_omitted',0)==0):
                begin,finish=row.get('start_seconds'),row.get('end_seconds')
                if (type(begin) in (int,float) and type(finish) in (int,float)
                        and math.isfinite(begin) and math.isfinite(finish)
                        and 0<=begin<finish<=report['source']['duration_seconds']):
                    analyzed.append((begin,finish))
    analysis_covered=0.;cursor=start
    for begin,finish in sorted(analyzed):
        lo,hi=max(cursor,begin,start),min(end,finish)
        if lo<hi:analysis_covered+=hi-lo;cursor=hi
    return {'status': 'detected_word_conflict' if crossings else 'no_detected_cut_conflict',""")
edit('natural_roles.py',"        'unknown_word_timing_seconds': max(0.,end-start-covered),", """        'unknown_word_timing_seconds': max(0.,end-start-covered),
        'analyzed_decoder_window_seconds': analysis_covered,
        'unknown_decoder_window_seconds': max(0.,end-start-analysis_covered),
        'decoder_coverage_is_not_word_or_phrase_truth': True,""")
# Real admission's bar/unit output scope must be owned by the calibrated method.
edit('natural_admission.py',"                or qualification.get('applicability') != method['applicability']):", """                or qualification.get('applicability') != method['applicability']
                or qualification.get('role_parameters',{}) != method.get('role_parameters',{})):""")
edit('natural_producer.py',"    entries=[]; actual_proofs=policy_proofs+[code]; owned=[]", """    geometry_scope=methods['native_bar_geometry'].get('role_parameters',{})
    if geometry_scope!={'estimated_beat_unit':'quarter_note','estimated_meter_numerator':4,'estimated_meter_denominator':4}:
        return observed
    if request['instructions']['text'].strip():
        return {**observed,'status':'unsupported','refuse_playable_output':True,'reason':'Natural no-effect route does not interpret nonempty instructions.'}
    entries=[]; actual_proofs=policy_proofs+[code]; owned=[]
    observed['prepared_entry_count']=0;observed['derived_artifact_references']=[]
    observed['worker_attempts']=[]
    def incomplete():
        observed['retained_transport_dependencies']=deepcopy(owned)
        return observed""")
# All early returns after preparation preserve real counts and generated owners.
f=p/'natural_producer.py';s=f.read_text();start=s.index('    entries=[];');s=s[:start]+s[start:].replace('return observed','return incomplete()');s=s.replace("        return incomplete()\n    for index", "        return observed\n    for index") # helper returns original observed
s=s.replace("word_score=min(1.,words['accepted_word_timing_covered_seconds']/span)","word_score=min(1.,words['analyzed_decoder_window_seconds']/span)")
s=s.replace("covered=words['unknown_word_timing_seconds']==0","covered=words['unknown_decoder_window_seconds']==0")
s=s.replace("            'estimated_beat_unit':'quarter_note',", "            'estimated_beat_unit':geometry_scope['estimated_beat_unit'],'estimated_meter':[4,4],")
s=s.replace("        if not candidates:return incomplete()", "        candidates=[v for v in candidates if all(b-a==4 for a,b in zip(v[3],v[3][1:]))]\n        if not candidates:return incomplete()")
s=s.replace("        guard(); summed,sum_owner=", "        observed['prepared_entry_count']+=1\n        observed['derived_artifact_references'].append(deepcopy(packed))\n        owned.extend([a.reference(Path(packed['path'])),a.reference(Path(packed['component_manifest_reference']['path']))])\n        guard(); summed,sum_owner=")
s=s.replace("        owned.append(sum_owner)", "        owned.append(sum_owner);observed['derived_artifact_references'].append(deepcopy(summed))")
s=s.replace("        voice=run_worker(", "        observed['new_worker_calls']+=1\n        observed['worker_attempts'].append({'source_index':index,'input_reference':deepcopy(summed),'grant_seconds':min(600.,allowance)})\n        voice=run_worker(")
s=s.replace("    program=build_natural_program(request,entries,mix_bars=8,backend_reference=request_backend(context))", """    backend=request_backend(context)
    program=None
    for count in range(8,3,-1):
        candidate=build_natural_program(request,entries,mix_bars=count,backend_reference=backend)
        program=candidate
        if candidate['status']!='unsupported':break
    # Complete used-source coverage is separate from the incoming window.
    if program['status']!='unsupported':
        for entry,report in zip(entries,reports):
            event=next(e for e in program['prepared_events'] if e['asset_kind']=='original' and e['logical_track_id']==entry['track_id'])
            first,last=event['source_to_output_keyframes'][0]['source_frame'],event['source_to_output_keyframes'][-1]['source_frame']
            word=observe_words(report,first/44100,last/44100)
            geometry=entry['selected_window']['method_outputs']['native_bar_geometry']
            entry['program_method_outputs']={
                'native_bar_geometry':_output(methods['native_bar_geometry'],geometry['quality_score'],entry['source_reference'],[first,last],domain,covered=True),
                'word_and_phrase_cut_quality':_output(methods['word_and_phrase_cut_quality'],min(1.,word['analyzed_decoder_window_seconds']/((last-first)/44100)),entry['source_reference'],[first,last],domain,covered=word['unknown_decoder_window_seconds']==0)}
            if word['detected_crossings'] or any(decide_role(role,out,catalogue)['status']!='estimated_role_admitted' for role,out in entry['program_method_outputs'].items()):
                return incomplete()""")
f.write_text(s,encoding='utf-8',newline='\n')
# The original writer descriptor identity is retained through first digest capture.
edit('natural_producer.py',"                writer.write(summed)\n        row=a.reference", """                writer.write(summed)
            writer.flush()
            item=destination.lstat()
            final_writer=(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)
        row=a.reference""")
edit('natural_producer.py',"        if row['physical'][:4]!=identity or row['physical'][-1]!=parents:","        if row['physical'][:7]!=final_writer or row['physical'][:4]!=identity or row['physical'][-1]!=parents:")
# Preserve outgoing singing: only cut crossings, not all fade intersections.
f=p/'natural_render_contract.py';s=f.read_text();start=s.index("        edge=next((e for e in transitions if e['outgoing_track_id']==track['track_id']),None)");end=s.index('    # Prepare the first entry',start);s=s[:start]+s[end:]
s=s.replace('from .natural_admission import evaluate_window, load_application_catalogue','from .natural_admission import evaluate_window, load_application_catalogue, decide_role')
s=s.replace("        for knot in knots: _frames(knot['source_frame'], 'source knot', capacity)","        for knot in knots:\n            _frames(knot['source_frame'], 'source knot', capacity)\n            _frames(knot['output_frame'], 'output knot', target)")
s=s.replace("        if cuts['detected_crossings']:","""        for role in ('native_bar_geometry','word_and_phrase_cut_quality'):
            output=selected[track['track_id']].get('program_method_outputs',{}).get(role)
            if (type(output) is not dict or output.get('input_reference')!=selected[track['track_id']]['source_reference']
                    or output.get('source_window_frames')!=[first,last]
                    or decide_role(role,output,catalogue)['status']!='estimated_role_admitted'):
                raise ValueError('Actual consumed original range lacks calibrated geometry/word coverage.')
        if cuts['detected_crossings']:""")
s=s.replace("        proof = C._proof(entry['prepared_asset_reference']); proofs.append(proof)","""        source=entry['prepared_asset_reference']
        manifest,mproof=C._read(source['component_manifest_reference'])
        if (manifest.get('schema')!='natural-component-pack-v1' or manifest.get('status')!='complete_aligned_components'
                or manifest.get('lineage_reference')!=entry['separation_reference']
                or manifest.get('normalization_applied') is not False
                or manifest['window']['canonical_boundary_frames']!=entry['canonical_boundary_frames']
                or any(manifest[k]!=source[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels'))):
            raise ValueError('Natural original component manifest/lineage differs.')
        C._verify(manifest['retained_dependencies'])
        proofs += [mproof]+deepcopy(manifest['retained_dependencies'])
        proof = C._proof(source); proofs.append(proof)""")
s=s.replace("    if (program.get('schema')", "    if request['instructions']['text'].strip():raise ValueError('Natural no-effect contract cannot ignore caller instructions.')\n    if (program.get('schema')")
f.write_text(s,encoding='utf-8',newline='\n')
# Compare physical bar boundaries on both original and copy, not just pulse total.
edit('natural_program.py',"        unit=entry['estimated_beat_unit']", """        if (entry.get('estimated_meter')!=[4,4] or any(b-a!=4 for a,b in zip(prepared,prepared[1:]))):
            raise ValueError('This incremental natural program needs calibrated quarter-note four-four bars.')
        unit=entry['estimated_beat_unit']""")
edit('natural_program.py',"        cues=[v for v in bars[i] if v-4>=after and v+count<len(beats[i]) and v+count in bars[i]]", "        cues=[v for v in bars[i] if v-4>=after and v+count<len(beats[i]) and all(v+4*k in bars[i] for k in range(mix_bars+1))]")
edit('natural_program.py',"                    'incoming_intro_bars':mix_bars,'shared_bar_frames'", "                    'incoming_intro_bars':mix_bars,'outgoing_source_bar_frames':[beats[i][cue+4*k] for k in range(mix_bars+1)],'shared_bar_frames'")
# Every callback protects the fixed producer function as well as file bytes.
edit('prepared_set_init.py',"    original_observer = observe_entry_evidence", "    from . import natural_producer\n    original_producer=natural_producer.produce\n    original_observer = observe_entry_evidence")
edit('prepared_set_init.py',"        if observe_entry_evidence is not original_observer:","        if natural_producer.produce is not original_producer:\n            raise ValueError('Original natural producer binding changed.')\n        if observe_entry_evidence is not original_observer:")
edit('prepared_set_init.py',"            from .natural_producer import produce", "            produce=original_producer")
edit('prepared_set_init.py',"Public default remains the existing technical pilot. No caller profile knob,", "Public default refuses unqualified natural roles. No caller profile knob,")
edit('prepared_set_init.py',"    Natural refusal does not silently replace the preexisting technical pilot.", "    Explicit natural refusal blocks ordinary fallback; calibrated estimates use a distinct contract.")
shutil.copyfile(root.parents[0]/'natural-contract-pair-fixture-successor/packet/src/djai/prepared_set/natural_clock.py',p/'natural_clock.py')
shutil.copyfile(Path('C:/Users/Opera/Projects/DJAI/.runtime/prepared-connected-range-integration-preparation/packet/tests/controlled_sources.py'),root/'tests/controlled_sources.py')
for f in p.glob('*.py'):compile(ast.parse(f.read_text()),str(f),'exec')
print('AST-only draft tightening complete')
