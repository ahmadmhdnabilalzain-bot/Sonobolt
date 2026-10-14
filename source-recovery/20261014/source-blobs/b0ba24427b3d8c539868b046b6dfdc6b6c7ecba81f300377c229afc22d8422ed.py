"""Three genuine composed render contracts; expected RED before range support."""
from fractions import Fraction
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('_whole_bar_original_support',HERE/'test_prepared_public_route.py')
support=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=support
spec.loader.exec_module(support)
epoch=support.epoch
subjects=support.subjects
RATE=support.RATE


@pytest.fixture(scope='module')
def range_collection(subjects,tmp_path_factory):
    job,prepared,f=subjects
    from djai.automatic_analysis import LocalAdapters
    from djai.mix_execution import ExecutionContext
    import psutil
    started=time.monotonic();pid=os.getpid();birth=psutil.Process(pid).create_time()
    def supervisor():
        process=psutil.Process(pid);assert process.create_time()==birth and process.is_running()
        assert sum(p.memory_info().rss for p in [process,*process.children(recursive=True)] if p.is_running())<=3072*1024**2
        assert psutil.virtual_memory().available>=256*1024**2
    context=ExecutionContext(started_monotonic=started,deadline_monotonic=started+600,supervisor_guard=supervisor)
    rows=f.make_sources(tmp_path_factory.mktemp('whole-bar-composed-originals'));original=f.raw(rows)
    class Unavailable(LocalAdapters):
        def discover(self,branch):return None
    genuine=job.analyze_automatic;calls=[];active={};outcomes={}
    def observed_analysis(path,**kwargs):
        calls.append(str(Path(path).resolve()))
        return genuine(path,**kwargs,adapters=Unavailable())
    def observe(request,reports,folder):
        return support.controlled_observation(prepared,f,rows,request,reports,folder,
            bars=active['bars'],ordering='input_order',tail='known_no_effects_TEST_only')
    old_observer=prepared.observe_entry_evidence
    job.analyze_automatic=observed_analysis;prepared.observe_entry_evidence=observe
    def execute(bars):
        assert bars in (5,6,7) and bars not in outcomes and len(outcomes)<3
        active['bars']=bars;before=len(calls)
        folder=tmp_path_factory.mktemp('whole-bars-'+str(bars))
        result=job.create_mix([r['source']['path'] for r in rows],duration_seconds=75,
            output_root=folder,execution_context=context)
        outcome={'result':result,'items':rows,'bars':bars,'context':context}
        outcomes[bars]=outcome
        # Preserve the real refusal before the first oracle. Setup errors and
        # timeouts do not become evidence of the intended bar-policy defect.
        f.save(folder/'WHOLE-BAR-OBSERVED.json',{'schema':'whole-bar-range-observation-v1',
            'mix_bars':bars,'prepared_asset_bars':8,'result':result,
            'automatic_analysis_call_paths':calls[before:],
            'started_monotonic':context.started,'deadline_monotonic':context.deadline,
            'intended_red_error':'Mix requires four or eight original full bars.',
            'natural_or_product_acceptance':False})
        assert calls[before:]==[r['source']['path'] for r in rows]
        assert result['completed_analyses']==3 and len(result['automatic_analysis'])==3 and len(result['map_paths'])==3
        assert context.deadline==context.started+600
        return outcome
    try:yield {'f':f,'rows':rows,'execute':execute,'outcomes':outcomes}
    finally:
        job.analyze_automatic=genuine;prepared.observe_entry_evidence=old_observer
        assert f.raw(rows)==original
        for row in rows:assert f.ref(row['source']['path'])=={k:row['source'][k] for k in ('path','bytes','sha256')}
        context.guard();context.verify_dependencies()


@pytest.mark.parametrize('bars',(5,6,7),ids=('five-bars','six-bars','seven-bars'))
def test_full_eight_bar_entry_supports_each_interior_whole_bar_blend(range_collection,bars):
    c=range_collection;f=c['f'];out=c['execute'](bars)
    assert out['result']['status']=='complete_TEST_set',out['result'].get('error')
    core,clock,pcm=support.audio(out)
    assert clock['target_frames']==75*RATE and clock['sample_rate_hz']==RATE
    assert clock['ordered_track_ids']==clock['input_track_ids']
    assert len(clock['prepared_events'])==5 and len(clock['transitions'])==2
    # Reuse the unchanged full-asset PCM oracle: all three eight-bar assets
    # must still exist and contain drums/bass/other without the vocal carriers.
    support.test_E1_every_source_including_unused_first_has_full_instrumental_entry(
        {'f':f,'rows':c['rows'],'positive':out})
    originals=[e for e in clock['prepared_events'] if e['asset_kind']=='original']
    assert len(originals)==3 and len({e['logical_track_id'] for e in originals})==3
    assert originals[0]['output_start_frame']==0 and originals[-1]['output_end_frame']==len(pcm)
    edge_checks=[]
    for edge in clock['transitions']:
        index=clock['input_track_ids'].index(edge['incoming_track_id'])
        common=Fraction(c['rows'][index-1]['bpm']+c['rows'][index]['bpm'],2)
        expected=[edge['output_start_frame']+round(Fraction(k*60*RATE)/common) for k in range(4*bars+1)]
        assert edge['incoming_intro_bars']==bars and edge['incoming_intro_beat_count']==4*bars
        assert edge['shared_beat_frames']==expected
        assert edge['output_end_frame']==expected[-1]
        incoming=next(e for e in originals if e['logical_track_id']==edge['incoming_track_id'])
        assert incoming['output_start_frame']==edge['output_end_frame']
        intro=next(e for e in clock['prepared_events'] if e['event_id']==edge['incoming_intro_event_id'])
        full=intro['clock_inputs']['prepared_entry_bar_window']
        overlap=intro['clock_inputs']['intro_bar_window']
        assert full['bar_count']==8 and full['beat_count']==32
        assert overlap['bar_count']==bars and overlap['beat_count']==4*bars
        assert overlap['source_beat_frames']==full['source_beat_frames'][:4*bars+1]
        assert overlap['source_end_frame']==full['source_beat_frames'][4*bars]
        for beat in (bars,2*bars,3*bars):
            sample=support.one_second(pcm,expected[beat])
            assert f.carrier(sample,f.BASSES[index])>.001 and f.carrier(sample,f.OTHERS[index])>.002
            at=expected[beat];assert f.drum_energy(pcm[at-882:at+883,0],f.DRUMS[index])>1e-7
        assert f.carrier(support.one_second(pcm,(incoming['output_start_frame']+incoming['output_end_frame'])//2),f.VOICES[index])>.002
        support.require_incoming_bass_handoff(out,f,core,clock,pcm,edge,index)
        edge_checks.append({'index':edge['index'],'incoming_bars':bars,'prepared_bars':8,
            'shared_beat_frames':expected,'incoming_original_start_frame':incoming['output_start_frame']})
    tail=json.loads(Path(core['vocal_tail_decision_reference']['path']).read_bytes())
    assert tail['status']=='known_dry_TEST_only' and tail['natural_vocal_quality']=='unknown'
    boundaries=sorted({e[k] for e in originals for k in ('output_start_frame','output_end_frame')})
    voice_windows=0
    for first,last in zip(boundaries,boundaries[1:]):
        assert sum(e['output_start_frame']<=first and e['output_end_frame']>=last for e in originals)==1
        for center in range(first+RATE,last-RATE+1,RATE):
            assert sum(f.carrier(support.one_second(pcm,center),v)>.002 for v in f.VOICES)<=1
            voice_windows+=1
    assert voice_windows>0
    assert f.carrier(pcm[-RATE:,0],f.VOICES[-1])>.002
    f.save(Path(out['result']['output_directory'])/'WHOLE-BAR-PCM-CHECKS.json',{
        'schema':'whole-bar-range-composed-pcm-checks-v1','status':'all_case_oracles_reached',
        'mix_bars':bars,'prepared_asset_bars':8,'pcm_frames':len(pcm),'sample_rate_hz':RATE,
        'edges':edge_checks,'dry_voice_probe_windows':voice_windows,
        'bass_handoff_records':2,'natural_or_product_acceptance':False})
