from pathlib import Path
import ast,shutil
r=Path(__file__).resolve().parent;p=r/'proposed'
def edit(name,old,new):
 f=p/name;s=f.read_text()
 if new in s:return
 assert s.count(old)==1,(name,old[:50]);f.write_text(s.replace(old,new),encoding='utf-8',newline='\n')
edit('prepared_set_init.py',"            supplied = natural_contract.compile_natural_entry(request, reports, supplied)\n            seal(supplied); guard()", "            supplied = natural_contract.compile_natural_entry(request, reports, supplied)\n            c_proofs.extend(deepcopy(supplied.get('retained_dependencies',supplied.get('retained_policy_dependencies',[]))))\n            seal(supplied); guard()")
edit('natural_producer.py',"    owners={}; destination=Path(destination)","    import os\n    owners={}; destination=Path(destination); descriptor=None")
edit('natural_producer.py',"        _reserve(destination,owners)","        _reserve(destination,owners)\n        descriptor=os.open(destination,os.O_RDONLY)\n        first=os.fstat(descriptor)\n        if (first.st_dev,first.st_ino,first.st_mode,first.st_nlink)!=owners[str(destination)][0]:\n            raise ValueError('Original accompaniment descriptor changed.')")
edit('natural_producer.py',"            item=destination.lstat()\n            final_writer=(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)","        item=os.fstat(descriptor)\n        final_writer=(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)")
edit('natural_producer.py',"        raise\n\n\ndef produce", "        raise\n    finally:\n        if descriptor is not None:os.close(descriptor)\n\n\ndef produce")
# Scores for the complete used original range are calculated from that range,
# not a confidence recycled from its introduction.
edit('natural_producer.py',"            geometry=entry['selected_window']['method_outputs']['native_bar_geometry']", """            pulse=[v for v in entry['original_pulse_frames'] if first<=v<=last]
            differences=[b-a for a,b in zip(pulse,pulse[1:])]
            full_score=max(0.,1-(max(differences)-min(differences))/(sum(differences)/len(differences))) if differences else 0.
            full_geometry_covered=(len(pulse)>=2 and all(entry['original_pulse_frames'][v] in pulse for v in entry['original_bar_pulse_indices'] if first<=entry['original_pulse_frames'][v]<=last))""")
edit('natural_producer.py',"_output(methods['native_bar_geometry'],geometry['quality_score'],entry['source_reference'],[first,last],domain,covered=True)","_output(methods['native_bar_geometry'],full_score,entry['source_reference'],[first,last],domain,covered=full_geometry_covered)")
edit('natural_render_contract.py',"        expected_source=[v-entry['canonical_boundary_frames'][0]", """        outgoing_entry=selected[outgoing]
        outgoing_bars=edge['outgoing_source_bar_frames']
        outgoing_indices=outgoing_entry['original_bar_pulse_indices'];outgoing_pulses=outgoing_entry['original_pulse_frames']
        if (len(outgoing_bars)!=bars+1 or any(type(v) is not int for v in outgoing_bars)
                or any(v not in [outgoing_pulses[k] for k in outgoing_indices] for v in outgoing_bars)):
            raise ValueError('Outgoing overlap lacks admitted original bar endpoints.')
        original_knots={k['source_frame']:k['output_frame'] for k in old['source_to_output_keyframes']}
        if any(original_knots.get(source)!=output for source,output in zip(outgoing_bars,shared)):
            raise ValueError('Outgoing and incoming complete bars do not share the actual frame grid.')
        expected_source=[v-entry['canonical_boundary_frames'][0]""")
# Exact separately reviewed pure veto and controls. Agreement grants no bar role.
base=Path('C:/Users/Opera/Projects/DJAI/.runtime/pulse-lattice-agreement-preparation/proposed')
shutil.copyfile(base/'src/djai/pulse_lattice.py',p/'pulse_lattice.py')
shutil.copyfile(base/'tests/test_pulse_lattice.py',r/'tests/test_pulse_lattice.py')
# Software-positive fixtures cover the additional used-range contract explicitly.
f=r/'tests/test_natural_execution.py';s=f.read_text()
s=s.replace("'estimated_beat_unit':'quarter_note','native_bpm_rational'", "'estimated_beat_unit':'quarter_note','estimated_meter':[4,4],'native_bpm_rational'")
s=s.replace("        return {'schema':'natural-prepared-entry-evidence-v1'", """        for entry in entries:
            event=next(e for e in program['prepared_events'] if e['asset_kind']=='original' and e['logical_track_id']==entry['track_id'])
            bounds=[event['source_to_output_keyframes'][0]['source_frame'],event['source_to_output_keyframes'][-1]['source_frame']]
            entry['program_method_outputs']={role:{**deepcopy(entry['selected_window']['method_outputs'][role]),'source_window_frames':bounds}
                for role in ('native_bar_geometry','word_and_phrase_cut_quality')}
        return {'schema':'natural-prepared-entry-evidence-v1'""")
s=s.replace("    boundaries=sorted({event[k]", """    # Outgoing original vocals remain audible inside the same overlap where
    # the incoming copy is instrumental; incoming original starts at zero-out.
    for index,edge in enumerate(clock['transitions']):
        center=edge['shared_beat_frames'][bars]
        sample=pcm[center-22050:center+22050,0]
        assert f.carrier(sample,f.VOICES[index])>.002
        assert f.carrier(sample,f.VOICES[index+1])<.0005
    boundaries=sorted({event[k]""")
f.write_text(s,encoding='utf-8',newline='\n')
for f in p.glob('*.py'):compile(ast.parse(f.read_text()),str(f),'exec')
for f in (r/'tests').glob('*.py'):compile(ast.parse(f.read_text()),str(f),'exec')
print('AST-only controls and original proof retention updated')
