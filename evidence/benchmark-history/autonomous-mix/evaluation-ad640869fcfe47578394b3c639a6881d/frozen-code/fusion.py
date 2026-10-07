"""Attach independently produced evidence only to its matching source timeline."""
from copy import deepcopy
import math
from .contracts import AdapterEvidence, validate_report
from . import __version__


def attach_derived(report, *, lyrics=None, separation=None, semantic_structure=None, pitch_tracking=None, polyphonic_notes=None, sound_evidence=None, source_activity=None, bass_pitch=None, loop_regions=None, dedicated_voice_activity=None):
    result = deepcopy(report)
    if dedicated_voice_activity is not None:
        from .dedicated_voice_activity import attach_activity
        attach_activity(result,dedicated_voice_activity)
    for name, evidence in [('lyrics',lyrics),('sources',separation),('semantic_structure',semantic_structure),('pitch_tracking',pitch_tracking),('polyphonic_notes',polyphonic_notes),('sound_evidence',sound_evidence),('source_activity',source_activity),('bass_pitch',bass_pitch),('loop_regions',loop_regions)]:
        if evidence is None:
            continue
        if evidence.get('status') != 'complete' or evidence.get('source_sha256') != report['source']['sha256']:
            raise ValueError('Derived evidence belongs to another source or is incomplete.')
        if not math.isfinite(evidence['duration_seconds']) or abs(evidence['duration_seconds']-report['source']['duration_seconds']) > .1:
            raise ValueError('Derived evidence has a mismatched timeline.')
        # A branch replacement must replace its displayed and formal provenance too.
        capability_names = {
            'lyrics': {'Language and lyrics', 'Vocals, language and instruments'},
            'sources': {'Broad source separation'},
            'semantic_structure': {'Functional section candidates'},
            'pitch_tracking': {'Detailed monophonic pitch'},
            'polyphonic_notes': {'Polyphonic note candidates'},
            'sound_evidence': {'Vocal and instrument evidence', 'Vocals, language and instruments'},
            'source_activity': {'Separated source activity'},
            'bass_pitch': {'Estimated bass-stem pitch'},
            'loop_regions': {'Loop boundary observations'},
        }
        result['capabilities'] = [row for row in result.get('capabilities', [])
                                  if row['name'] not in capability_names[name]]
        result['evidence'] = [row for row in result.get('evidence', [])
                              if row['capability'] != name]
        result['analysis'][name] = deepcopy(evidence)
        if name=='sound_evidence':
            result['analysis'][name]=deepcopy(evidence['analysis'])
            result['analysis'][name]['source_sha256']=evidence['source_sha256']
            result['analysis'][name]['worker_resources']=evidence.get('resources')
            result['analysis'][name]['implementation_fingerprint']=evidence['implementation_fingerprint']
    for capability, evidence, rate, method in [
        ('pitch_tracking', pitch_tracking, 32000, None),
        ('polyphonic_notes', polyphonic_notes, 22050, 'Spotify Basic Pitch ONNX; local note and bend decoding'),
        ('sound_evidence', sound_evidence, 32000, None)]:
        if evidence is None:
            continue
        payload = evidence['analysis'] if capability == 'sound_evidence' else evidence
        configuration = deepcopy(payload['decision_policy'] if capability == 'sound_evidence' else payload['configuration'])
        configuration['implementation_fingerprint'] = evidence['implementation_fingerprint']
        configuration['derived_duration_seconds'] = evidence['duration_seconds']
        if capability == 'sound_evidence':
            configuration['window_seconds'] = payload['window_seconds']
        model = payload.get('model', {})
        model_hash = model.get('sha256')
        if capability == 'sound_evidence':
            assets = model['assets']
            model_hash = assets['checkpoint.pth']['sha256']
            configuration['asset_sha256'] = {name: item['sha256'] for name, item in assets.items()}
        if capability in {'polyphonic_notes', 'sound_evidence'} and model_hash is None:
            raise ValueError('Model-derived evidence is missing its checkpoint identity.')
        adapter = AdapterEvidence(capability, method or payload['method'], __version__,
            evidence.get('capability_status', 'estimated'), report['source']['sha256'],
            report['source']['duration_seconds'], rate,
            payload.get('score_kind', 'uncalibrated_model'), configuration, model_hash).to_dict()
        # Reattaching a branch replaces its formal provenance, just as its analysis does.
        result['evidence'] = [row for row in result.get('evidence', []) if row['capability'] != capability]
        result['evidence'].append(adapter)
    if loop_regions is not None:
        config=deepcopy(loop_regions['configuration'])
        config['implementation_fingerprint']=loop_regions['implementation_fingerprint']
        result['evidence']=[row for row in result.get('evidence',[]) if row['capability']!='loop_regions']
        result['evidence'].append(AdapterEvidence('loop_regions',loop_regions['method'],__version__,
            'estimated',report['source']['sha256'],report['source']['duration_seconds'],44100,
            'uncalibrated_heuristic',config).to_dict())
        result['capabilities']=[row for row in result['capabilities'] if row['name']!='Loop boundary observations']
        result['capabilities'].append({'name':'Loop boundary observations','status':'estimated',
            'detail':'Measured seams at estimated pulse boundaries; clean sample joins do not establish musical suitability.'})
    if bass_pitch is not None:
        config=deepcopy(bass_pitch['configuration'])
        config['implementation_fingerprint']=bass_pitch['implementation_fingerprint']
        result.setdefault('evidence',[]).append(AdapterEvidence('bass_pitch',bass_pitch['method'],__version__,
            'estimated',report['source']['sha256'],report['source']['duration_seconds'],32000,
            'uncalibrated_model',config,bass_pitch['separation_model_sha256']).to_dict())
        result['capabilities'].append({'name':'Estimated bass-stem pitch','status':'estimated',
            'detail':'Periodic 30-600Hz pitch from an estimated bass stem; leakage and octave errors remain possible.'})
    if source_activity is not None:
        config=deepcopy(source_activity['configuration'])
        config['implementation_fingerprint']=source_activity['implementation_fingerprint']
        config['derived_duration_seconds']=source_activity['duration_seconds']
        result.setdefault('evidence',[]).append(AdapterEvidence('source_activity',source_activity['method'],
            __version__,'measured',report['source']['sha256'],report['source']['duration_seconds'],44100,
            'not_applicable',config,source_activity['separation_model_sha256']).to_dict())
        result['capabilities'].append({'name':'Separated source activity','status':'measured',
            'detail':'Levels measured on estimated stems; energy fractions do not prove original source presence, identity or musical role.'})
    if sound_evidence:
        result['capabilities']=[r for r in result['capabilities'] if r['name']!='Vocals, language and instruments']
        result['capabilities'].append({'name':'Vocal and instrument evidence','status':'estimated',
            'detail':'Independent local sound candidates; names are uncalibrated and vocabulary-limited.'})
    if lyrics:
        result['capabilities'] = [r for r in result['capabilities'] if r['name'] not in {'Language and lyrics','Vocals, language and instruments'}]
        result['capabilities'].append({'name':'Language and lyrics','status':'estimated',
            'detail':'Local Whisper original-script candidates, language per 30-second window and estimated word timing. Singing/dialect accuracy remains unverified; weak vocal evidence remains unknown.'})
    if separation:
        result['capabilities'].append({'name':'Broad source separation','status':'estimated',
            'detail':'Aligned float WAV estimates for drums, bass, other and vocals. Leakage is possible; these names do not prove source presence.'})
    if semantic_structure:
        state=semantic_structure.get('capability_status','estimated')
        result['capabilities'].append({'name':'Functional section candidates','status':state,
            'detail':'All-In-One model labels and candidate occurrence numbers. Not verified chorus instructions; fixed taxonomy and unvalidated preprocessing/style coverage limit reliability.'})
        result['evidence'].append(AdapterEvidence('semantic_structure',semantic_structure['method'],__version__,
            state,report['source']['sha256'],report['source']['duration_seconds'],44100,
            'uncalibrated_model',semantic_structure['decision_policy'],semantic_structure['model']['sha256']).to_dict())
    for name,evidence,detail in [
        ('Detailed monophonic pitch',pitch_tracking,'Periodic pitch trajectory with explicit unpitched frames; not voice identity or polyphonic transcription.'),
        ('Polyphonic note candidates',polyphonic_notes,'Overlapping note and pitch-bend candidates; no individual instrument identity or validated universal transcription.')]:
        if evidence is not None:
            result['capabilities'].append({'name':name,'status':evidence.get('capability_status','estimated'),'detail':detail})
    validate_report(result)
    return result
