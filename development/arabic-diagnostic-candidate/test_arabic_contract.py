"""Tiny invented float-WAV/text fixtures; no FLEURS media or model inference."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

import pytest


SPEC = importlib.util.spec_from_file_location('arabic_diagnostic_candidate',
                                             Path(__file__).with_name('arabic_candidate.py'))
subject = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = subject
SPEC.loader.exec_module(subject)
RAW = 'أغنية مُسماة، اليوم.'
TEXT = 'أغنية مُسماة اليوم'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')
    path.write_bytes(raw)
    return raw


def fixture(tmp_path):
    spec = deepcopy(subject.FLEURS)
    samples = struct.pack('<16f', *([.125]*16))
    fmt = struct.pack('<HHIIHHH', 3, 1, 16000, 64000, 4, 32, 0)
    body = b'WAVE'+b'fmt '+struct.pack('<I',len(fmt))+fmt+b'fact'+struct.pack('<II',4,16)
    body += b'data'+struct.pack('<I',len(samples))+samples
    audio = b'RIFF'+struct.pack('<I',len(body))+body
    source = tmp_path/spec['source']['relative_path']; source.parent.mkdir(parents=True);source.write_bytes(audio)
    spec['source'].update(bytes=len(audio),sha256=sha(audio),frames=16,data_bytes=64)
    spec['raw_text_sha256'] = sha(RAW.encode('utf-8'))
    spec['publisher_text_sha256'] = sha(TEXT.encode('utf-8'))
    item = {'id': spec['id'], 'audio': source.name, 'sha256': spec['source']['sha256'],
            'reference_text': TEXT, 'language': 'ar', 'recording_family': spec['recording_family'],
            'source_split': 'test', 'local_split': 'development',
            'provenance': {'dataset':spec['dataset'],'revision':spec['edition'],'row_index':0,
                           'config':'ar_eg','license':'CC-BY-4.0',
                           'source':'https://huggingface.co/datasets/google/fleurs',
                           'training_overlap':'Unknown; no held-out claim.'}}
    manifest = {'items':[item], 'attribution':'FLEURS, Google and contributors, CC-BY-4.0.',
                'normalization':'NFC, casefold, punctuation replaced by spaces, whitespace collapsed; no script-specific equivalences.'}
    metadata = {'rows':[{'row_idx':0,'row':{'id':1993,'num_samples':16,
                'path':'/publisher/'+spec['publisher_filename'], 'raw_transcription':RAW,'transcription':TEXT,
                'audio':[{'type':'audio/wav','src':'https://datasets-server.huggingface.co/cached-assets/google/fleurs/'+spec['edition']+'/ar_eg/test/0/audio/audio.wav'}]}}]}
    for role, value in [('manifest',manifest),('metadata',metadata)]:
        raw = write(tmp_path/spec[role]['relative_path'],value)
        spec[role].update(bytes=len(raw),sha256=sha(raw))
    return tmp_path, spec


def replace_record(data, role, mutate):
    root,spec = data;path=root/spec[role]['relative_path'];value=json.loads(path.read_bytes());mutate(value)
    raw=write(path,value);spec[role].update(bytes=len(raw),sha256=sha(raw))


def protocol(data):
    root,spec=data
    files={role:{'path':str((root/spec[role]['relative_path']).resolve()),'bytes':spec[role]['bytes'],
                 'sha256':spec[role]['sha256']} for role in ('source','manifest','metadata')}
    return {'schema':'djai.arabic-read-speech-diagnostic.v1','project_root':str(root.resolve()),
            'recording_profile':'fleurs-ar-eg-0','files':files,
            'source':dict(files['source'],frames=16,sample_rate=16000,channels=1,bits_per_sample=32,
                          format_tag=3,data_bytes=64,duration_seconds=16/16000,source_interval_frames=[0,16]),
            'reference':{'raw_text':RAW,'publisher_text':TEXT,'raw_text_sha256':spec['raw_text_sha256'],
                         'publisher_text_sha256':spec['publisher_text_sha256']},
            'provenance':{'dataset':spec['dataset'],'edition':spec['edition'],'config':'ar_eg','row_index':0,
                          'item_id':1993,'recording_family':spec['recording_family'],
                          'publisher_filename':spec['publisher_filename'],'license':'CC-BY-4.0',
                          'attribution':'FLEURS, Google and contributors, CC-BY-4.0.'},
            'scope':{'domain':'read_speech','local_split':'development','development_reuse':True,
                     'training_overlap':'unknown','word_timing_reference':False,'arabic_music_accuracy_measured':False},
            'decoder':{'forced_language':None,'reference_prompt':None,'vocal_gate_override':False},
            'scoring_policy':deepcopy(subject.SCORING_POLICY)}


def artifact(reference, *, state='transcribed_candidate', text=TEXT):
    return {'status':'complete','source_sha256':reference['source']['sha256'],
            'duration_seconds':reference['source']['duration_seconds'],
            'configuration':{'language':None,'backend':'base','task':'transcribe','word_timestamps':True,
                             'temperature':0,'beam_size':3,'vocal_gate':.2},
            'windows':[{'start_seconds':0,'end_seconds':reference['source']['duration_seconds'],'status':state,
                        'segments':[{'text':text}] if state=='transcribed_candidate' else [],
                        'language_hypotheses':[{'code':'ar','score':.8}],
                        'rejected_segments':[{'text':'مرشح مرفوض','acceptance':'rejected','reasons':['logprob']}]}]}


def test_selected_actual_recording_is_full_original_fleurs_speech():
    value=subject.FLEURS
    assert value['source']['bytes']==522298 and value['source']['frames']==130560
    assert value['source']['sha256']=='40d979a6239fc08951f387c671fb5fc46fffdc5df823ed1dbdb809bc75e26620'
    assert value['source']['sample_rate']==16000 and value['source']['format_tag']==3
    assert value['item_id']==1993 and value['row_index']==0 and value['config']=='ar_eg'


def test_reference_protocol_preserves_matched_original_script_and_development_limits(tmp_path):
    data=fixture(tmp_path);result=subject.prepare_reference(data[0],spec=data[1])
    assert result==protocol(data)
    assert result['source']['source_interval_frames']==[0,16]
    assert result['reference']['raw_text']==RAW and 'ُ' in result['reference']['publisher_text']
    assert result['scope']['training_overlap']=='unknown' and result['scope']['word_timing_reference'] is False


@pytest.mark.parametrize('role',['source','manifest','metadata'])
def test_changed_source_or_reference_bytes_fail_before_analysis(tmp_path,role):
    root,spec=fixture(tmp_path);(root/spec[role]['relative_path']).write_bytes(b'changed original')
    with pytest.raises(ValueError):subject.prepare_reference(root,spec=spec)


@pytest.mark.parametrize('damage',['header','row','text','edition'])
def test_independent_header_and_same_publisher_row_checks_are_required(tmp_path,damage):
    data=fixture(tmp_path);root,spec=data
    if damage=='header':
        path=root/spec['source']['relative_path'];raw=bytearray(path.read_bytes());struct.pack_into('<I',raw,24,8000)
        path.write_bytes(raw);spec['source'].update(sha256=sha(raw))
        replace_record(data,'manifest',lambda v:v['items'][0].update(sha256=sha(raw)))
    elif damage=='row':replace_record(data,'metadata',lambda v:v['rows'][0]['row'].update(id=2000))
    elif damage=='text':replace_record(data,'metadata',lambda v:v['rows'][0]['row'].update(raw_transcription='مرجع مختلف'))
    else:replace_record(data,'metadata',lambda v:v['rows'][0]['row']['audio'][0].update(src='https://datasets-server.huggingface.co/cached-assets/google/fleurs/wrong-edition/audio.wav'))
    with pytest.raises(ValueError):subject.prepare_reference(root,spec=spec)


@pytest.mark.parametrize('role',['source','manifest','metadata'])
def test_late_original_reference_change_invalidates_frozen_protocol(tmp_path,role):
    data=fixture(tmp_path);frozen=protocol(data);root,spec=data
    (root/spec[role]['relative_path']).write_bytes(b'changed after actual analysis boundary')
    with pytest.raises(ValueError):subject.verify_reference(frozen,spec=spec)


def test_only_accepted_text_uses_existing_original_script_cer_and_whitespace_wer(tmp_path):
    reference=protocol(fixture(tmp_path));prediction=artifact(reference)
    result=subject.score_lyrics(reference,prediction)
    assert result['status']=='scored_accepted_text' and result['accepted_text']==TEXT
    assert result['metrics']['normalized_characters']['cer']==0
    assert result['metrics']['normalized_words']['wer']==0
    assert result['metrics']['raw_characters']['errors']==2  # Independent comma/full-stop difference.
    assert result['decoding_attempted'] is True
    assert result['rejected_candidate_diagnostics']==prediction['windows'][0]['rejected_segments']
    assert result['language_hypotheses']==[prediction['windows'][0]['language_hypotheses']]


@pytest.mark.parametrize('state',['not_attempted_low_vocal_evidence','unintelligible_or_uncertain','failed'])
def test_abstention_rejected_candidates_and_failed_worker_never_receive_reference_words(tmp_path,state):
    reference=protocol(fixture(tmp_path));prediction=artifact(reference,state=state)
    if state=='failed':prediction={'status':'failed','error':'worker stopped'}
    result=subject.score_lyrics(reference,prediction)
    assert result['accepted_text']=='' and result['metrics'] is None
    assert result['status']==('not_scored_failed_worker' if state=='failed' else 'not_scored_no_accepted_text')
    assert result['decoding_attempted'] is (state=='unintelligible_or_uncertain')


@pytest.mark.parametrize('damage',['language','vocal-gate','prompt','source'])
def test_scoring_refuses_prompted_or_changed_production_policy_or_other_source(tmp_path,damage):
    reference=protocol(fixture(tmp_path));prediction=artifact(reference)
    if damage=='language':prediction['configuration']['language']='ar'
    elif damage=='vocal-gate':prediction['configuration']['vocal_gate']=0
    elif damage=='prompt':prediction['configuration']['initial_prompt']=RAW
    else:prediction['source_sha256']='0'*64
    with pytest.raises(ValueError):subject.score_lyrics(reference,prediction)


@pytest.mark.parametrize('hypothesis',['أغنية مسماة اليوم','اغنية مُسماة اليوم'])
def test_preregistered_normalization_does_not_erase_diacritics_or_arabic_letter_errors(tmp_path,hypothesis):
    reference=protocol(fixture(tmp_path));result=subject.score_lyrics(reference,artifact(reference,text=hypothesis))
    assert result['metrics']['normalized_characters']['errors']==1
    assert result['metrics']['normalized_characters']['cer']==1/len(TEXT.replace(' ',''))
