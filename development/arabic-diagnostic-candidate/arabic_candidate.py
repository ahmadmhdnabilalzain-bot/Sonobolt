"""Reference/scoring seam for the existing guarded adapter evaluator.

No model loading, requests, forced language, prompts, threshold changes or retry
loop belongs here. The existing evaluate.py remains the execution driver.
"""
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
from urllib.parse import unquote, urlsplit

FLEURS = {
    'dataset': 'google/fleurs', 'edition': '70bb2e84b976b7e960aa89f1c648e09c59f894dd',
    'config': 'ar_eg', 'row_index': 0, 'item_id': 1993, 'id': 'fleurs-ar_eg-1993-0',
    'recording_family': 'fleurs-ar_eg-1993', 'publisher_filename': '10019390257075855641.wav',
    'source': {'relative_path': 'benchmarks/fleurs-pilot/ar_eg-0.wav', 'bytes': 522298,
               'sha256': '40d979a6239fc08951f387c671fb5fc46fffdc5df823ed1dbdb809bc75e26620',
               'format_tag': 3, 'sample_rate': 16000, 'channels': 1, 'bits_per_sample': 32,
               'frames': 130560, 'data_bytes': 522240},
    'manifest': {'relative_path': 'benchmarks/fleurs-pilot/manifest.json', 'bytes': 2544,
                 'sha256': '6a66973feb814f35dab2af8dab718538386ff212c0080322b19d19b66d397e42'},
    'metadata': {'relative_path': 'benchmarks/fleurs-pilot/arabic-metadata.json', 'bytes': 7222,
                 'sha256': 'cf77c5fd21d021aec9eb7eca288169661fa90b8a9a710813d43cca794de5f39a'},
    'raw_text_sha256': '4ced92cdb3b94486c8af8d778f5bf6567774a35780c10f5fb47ba4cb41a6af2d',
    'publisher_text_sha256': 'ddbb180d071b3292e528e81a131aa79b80cdef27950740fbb33540740934a740',
}
SCORING_POLICY = {
    'method': 'djai.text_evaluation.score_text_detailed', 'word_policy': 'whitespace',
    'reference': 'Original raw publisher sentence; preserve supplied normalized sentence separately.',
    'hypothesis': 'Join accepted segment text with one ASCII space; retain each segment text verbatim.',
    'normalization': 'NFC, casefold, punctuation to spaces, collapse whitespace; remove spaces for CER.',
    'diacritics_and_letter_forms': 'Retain; no Arabic equivalences, transliteration or repetition removal.',
    'empty_accepted_text': 'No score; report production abstention or rejected decoding separately.',
}
MAX_REFERENCE_BYTES = 2*1024**2


def _canonical(value):
    try:
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                         allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, UnicodeError) as error:
        raise ValueError('Reference and diagnostic data must be finite Unicode JSON.') from error
    if len(raw) > 16*1024**2:
        raise ValueError('Diagnostic JSON exceeds its bounded budget.')
    return raw


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _linked(details):
    return stat.S_ISLNK(details.st_mode) or bool(getattr(details, 'st_file_attributes', 0) & 0x400)


def _path(path, *, directory=False):
    path = Path(os.path.abspath(path))
    if path.resolve() != path:
        raise ValueError('Reference path must be physical and unaliased.')
    for ancestor in path.parents:
        details = ancestor.lstat()
        if _linked(details) or not stat.S_ISDIR(details.st_mode):
            raise ValueError('Reference ancestor is linked or not a directory.')
    details = path.lstat()
    if _linked(details) or not (stat.S_ISDIR(details.st_mode) if directory else stat.S_ISREG(details.st_mode)):
        raise ValueError('Reference must be an unlinked regular file/directory.')
    return path


def _read(root, expected):
    relative = expected['relative_path']
    if (not isinstance(relative, str) or '\\' in relative or ':' in relative
            or any(part in {'', '.', '..'} for part in relative.split('/'))):
        raise ValueError('Reference file needs a safe project-relative path.')
    path = _path(root/relative)
    if not path.is_relative_to(root):
        raise ValueError('Reference escapes its project root.')
    count = expected['bytes']
    if type(count) is not int or not 0 < count <= MAX_REFERENCE_BYTES:
        raise ValueError('Reference bytes exceed the fixed read budget.')
    before = path.stat()
    if before.st_size != count:
        raise ValueError('Original reference byte count changed.')
    def stamp(details):
        return details.st_dev, details.st_ino, details.st_size, details.st_mtime_ns, details.st_ctime_ns
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Reference changed before its read.')
        raw = stream.read(count+1)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Opened reference changed during its read.')
    if len(raw) != count or _sha(raw) != expected['sha256'] or stamp(_path(path).stat()) != stamp(before):
        raise ValueError('Original reference bytes or physical identity changed.')
    return raw, {'path': str(path), 'bytes': count, 'sha256': _sha(raw)}


def _json(raw):
    def invalid(value):
        raise ValueError('Nonfinite reference JSON: '+value)
    value = json.loads(raw.decode('utf-8'), parse_constant=invalid)
    if not isinstance(value, dict):
        raise ValueError('Reference metadata must be a JSON object.')
    return value


def _geometry(raw, expected):
    if len(raw) < 12 or raw[:4] != b'RIFF' or raw[8:12] != b'WAVE' or struct.unpack_from('<I',raw,4)[0] != len(raw)-8:
        raise ValueError('Original source RIFF/WAVE header differs.')
    chunks, position, count = {}, 12, 0
    while position < len(raw):
        count += 1
        if count > 32 or position+8 > len(raw):
            raise ValueError('Invalid or excessive original WAV chunks.')
        name, size = struct.unpack_from('<4sI',raw,position)
        begin, end = position+8, position+8+size
        if end+(size % 2) > len(raw) or name in chunks:
            raise ValueError('Truncated or duplicate original WAV chunk.')
        chunks[name] = raw[begin:end]
        position = end+(size % 2)
    if not {b'fmt ',b'fact',b'data'} <= set(chunks) or len(chunks[b'fmt ']) not in {16,18} or len(chunks[b'fact']) != 4:
        raise ValueError('Expected the original float-WAV format/fact/data records.')
    tag, channels, rate, byte_rate, alignment, bits = struct.unpack_from('<HHIIHH',chunks[b'fmt '])
    wanted = (expected['format_tag'], expected['channels'], expected['sample_rate'], expected['bits_per_sample'])
    if ((tag,channels,rate,bits) != wanted or tag != 3 or channels != 1 or rate != 16000 or bits != 32
            or alignment != 4 or byte_rate != 64000 or len(chunks[b'data']) != expected['data_bytes']
            or len(chunks[b'data']) != expected['frames']*alignment
            or struct.unpack('<I',chunks[b'fact'])[0] != expected['frames']):
        raise ValueError('Original complete source frame/header geometry differs.')


def _scope():
    return {'domain':'read_speech','local_split':'development','development_reuse':True,
            'training_overlap':'unknown','word_timing_reference':False,'arabic_music_accuracy_measured':False}


def _decoder():
    return {'forced_language':None,'reference_prompt':None,'vocal_gate_override':False}


def prepare_reference(project_root, *, spec=FLEURS) -> dict:
    """Verify original source/manifest/metadata buffers and prepare a protocol.

Only FLEURS is exposed by the eventual driver profile; spec is a trusted tiny
test seam. Bind full RIFF float32 geometry and source interval without decoding,
same-row raw/normalized text, exact edition in retained audio URL path, publisher
filename, family, split, attribution and license. Header inspection is not sample
finiteness or an authentic decoding receipt. Preserve original-script text.
"""
    try:
        frozen_spec = _canonical(spec)
        root = _path(project_root, directory=True)
        buffers, identities = {}, {}
        for role in ('source','manifest','metadata'):
            buffers[role], identities[role] = _read(root,spec[role])
        _geometry(buffers['source'],spec['source'])
        manifest, metadata = _json(buffers['manifest']), _json(buffers['metadata'])
        items = [item for item in manifest['items'] if item.get('id') == spec['id']]
        entries = [entry for entry in metadata['rows'] if entry.get('row_idx') == spec['row_index']]
        if len(items) != 1 or len(entries) != 1:
            raise ValueError('The exact matched publisher item/row is absent or duplicated.')
        item, row = items[0], entries[0]['row']
        provenance = item['provenance']
        for key, value in {'dataset':spec['dataset'],'revision':spec['edition'],'row_index':spec['row_index'],
                           'config':spec['config'],'license':'CC-BY-4.0',
                           'source':'https://huggingface.co/datasets/google/fleurs'}.items():
            if provenance.get(key) != value:
                raise ValueError('Original item provenance differs: '+key)
        if (item.get('audio') != Path(spec['source']['relative_path']).name
                or item.get('sha256') != identities['source']['sha256'] or item.get('language') != 'ar'
                or item.get('recording_family') != spec['recording_family']
                or item.get('source_split') != 'test' or item.get('local_split') != 'development'
                or row.get('id') != spec['item_id'] or row.get('num_samples') != spec['source']['frames']
                or not isinstance(row.get('path'),str) or row['path'].rsplit('/',1)[-1] != spec['publisher_filename']):
            raise ValueError('Source, family, split or matched publisher row differs.')
        audio = row.get('audio')
        if not isinstance(audio,list) or len(audio) != 1 or audio[0].get('type') != 'audio/wav':
            raise ValueError('Original same-row audio association is absent.')
        url = urlsplit(audio[0]['src'])
        if (url.scheme != 'https' or url.netloc != 'datasets-server.huggingface.co'
                or not url.path.startswith('/cached-assets/google/fleurs/')
                or spec['edition'] not in unquote(url.path).split('/')):
            raise ValueError('Retained publisher media URL does not bind the exact edition.')
        raw_text, publisher_text = row.get('raw_transcription'), row.get('transcription')
        if (not isinstance(raw_text,str) or not isinstance(publisher_text,str)
                or _sha(raw_text.encode('utf-8')) != spec['raw_text_sha256']
                or _sha(publisher_text.encode('utf-8')) != spec['publisher_text_sha256']
                or item.get('reference_text') != publisher_text):
            raise ValueError('Original same-row reference strings differ.')
        from djai.text_evaluation import normalize
        if normalize(raw_text) != normalize(publisher_text):
            raise ValueError('Raw and publisher-normalized sentence correspondence differs.')
        attribution = manifest.get('attribution')
        if not isinstance(attribution,str) or not all(term in attribution for term in ('FLEURS','Google','CC-BY-4.0')):
            raise ValueError('Retained publisher attribution is incomplete.')
        source = dict(identities['source'],**{key:spec['source'][key] for key in
                      ('frames','sample_rate','channels','bits_per_sample','format_tag','data_bytes')})
        source.update(duration_seconds=source['frames']/source['sample_rate'],
                      source_interval_frames=[0,source['frames']])
        result = {'schema':'djai.arabic-read-speech-diagnostic.v1','project_root':str(root),
                  'recording_profile':'fleurs-ar-eg-0','files':identities,'source':source,
                  'reference':{'raw_text':raw_text,'publisher_text':publisher_text,
                               'raw_text_sha256':spec['raw_text_sha256'],
                               'publisher_text_sha256':spec['publisher_text_sha256']},
                  'provenance':{'dataset':spec['dataset'],'edition':spec['edition'],'config':spec['config'],
                                'row_index':spec['row_index'],'item_id':spec['item_id'],
                                'recording_family':spec['recording_family'],
                                'publisher_filename':spec['publisher_filename'],'license':'CC-BY-4.0',
                                'attribution':attribution},
                  'scope':_scope(),'decoder':_decoder(),'scoring_policy':deepcopy(SCORING_POLICY)}
        for role in ('source','manifest','metadata'):
            raw, identity = _read(root,spec[role])
            if raw != buffers[role] or identity != identities[role]:
                raise ValueError('Source/reference changed after its parsed-buffer verification.')
        if _canonical(spec) != frozen_spec:
            raise ValueError('Trusted source selection changed during verification.')
        _canonical(result)
        return result
    except (OSError, KeyError, TypeError, AttributeError, UnicodeError, struct.error) as error:
        raise ValueError('Cannot verify the original Arabic speech reference.') from error


def verify_reference(protocol: dict, *, spec=FLEURS) -> None:
    """Repeat immutable reference checks and require the exact original protocol."""
    try:
        original = _canonical(protocol)
        current = prepare_reference(protocol['project_root'],spec=spec)
        if _canonical(current) != original or _canonical(protocol) != original:
            raise ValueError('Original frozen Arabic reference protocol changed.')
    except (KeyError,TypeError) as error:
        raise ValueError('Incomplete frozen Arabic reference protocol.') from error


def score_lyrics(protocol: dict, artifact: dict) -> dict:
    """Use the existing detailed scorer only for actual accepted segment text.

Bind source and full duration. Require normal production configuration: no forced
language or prompt, no changed vocal gate. Preserve window statuses, language
hypotheses and rejected-candidate diagnostics separately. Failed/no-accepted
results have no CER; they never acquire the reference words as predictions.
Scoring cannot establish timing, music accuracy or independent model acceptance.
"""
    try:
        original = _canonical([protocol,artifact])
        if (protocol.get('schema') != 'djai.arabic-read-speech-diagnostic.v1'
                or protocol.get('scope') != _scope() or protocol.get('decoder') != _decoder()
                or protocol.get('scoring_policy') != SCORING_POLICY):
            raise ValueError('Diagnostic scope or preregistered scoring policy changed.')
        reference = protocol['reference']
        for text_key, hash_key in (('raw_text','raw_text_sha256'),('publisher_text','publisher_text_sha256')):
            if not isinstance(reference.get(text_key),str) or _sha(reference[text_key].encode('utf-8')) != reference.get(hash_key):
                raise ValueError('Original-script reference identity changed.')
        result = {'status':'not_scored_no_accepted_text','accepted_text':'','metrics':None,
                  'decoding_attempted':False,'rejected_candidate_diagnostics':[],
                  'language_hypotheses':[],'window_status_counts':{},'scope':_scope(),
                  'scoring_policy':deepcopy(SCORING_POLICY)}
        if artifact.get('status') in {'failed','cancelled','error'}:
            result.update(status='not_scored_failed_worker',worker_status=artifact['status'],
                          error=deepcopy(artifact.get('error')),attempt_observation='unavailable_on_worker_failure')
            return result
        if artifact.get('status') != 'complete':
            raise ValueError('Unknown lyric worker completion state.')
        source = protocol['source']
        duration = source['frames']/source['sample_rate']
        reported = artifact.get('duration_seconds')
        if (artifact.get('source_sha256') != source['sha256'] or isinstance(reported,bool)
                or not isinstance(reported,(int,float)) or not math.isfinite(reported)
                or abs(reported-duration) > 1e-9 or source['source_interval_frames'] != [0,source['frames']]):
            raise ValueError('Lyric publication does not cover this full original recording.')
        cfg = artifact.get('configuration')
        if not isinstance(cfg,dict) or 'language' not in cfg or cfg['language'] is not None:
            raise ValueError('Forced language or missing production configuration is not eligible.')
        if cfg.get('task') != 'transcribe' or cfg.get('word_timestamps') is not True:
            raise ValueError('Production transcription configuration changed.')
        for key,value in (('temperature',0),('beam_size',3),('vocal_gate',.2)):
            observed=cfg.get(key)
            if isinstance(observed,bool) or not isinstance(observed,(int,float)) or observed != value:
                raise ValueError('Production decoding/gate policy changed: '+key)
        if (any(cfg.get(key) not in (None,'') for key in ('prompt','initial_prompt','reference_prompt','hotwords','prefix'))
                or cfg.get('vocal_gate_override',False) is not False
                or cfg.get('outer_gates_bypassed',False) is not False):
            raise ValueError('Prompted or gate-overridden decoding is not eligible.')
        windows = artifact.get('windows')
        if not isinstance(windows,list) or not windows:
            raise ValueError('Completed worker has no complete window coverage.')
        accepted, previous = [], 0.
        allowed = {'transcribed_candidate','unintelligible_or_uncertain','not_attempted_low_vocal_evidence','silence','uncertain'}
        for window in windows:
            start,end = window['start_seconds'],window['end_seconds']
            if (any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in (start,end))
                    or abs(start-previous) > 1e-9 or not start < end <= duration+1e-9):
                raise ValueError('Lyric windows do not retain the complete original timeline.')
            previous=end
            state=window.get('status')
            if state not in allowed or not isinstance(window.get('segments'),list):
                raise ValueError('Unknown lyric window or accepted-segment shape.')
            result['window_status_counts'][state]=result['window_status_counts'].get(state,0)+1
            result['decoding_attempted'] |= state in {'transcribed_candidate','unintelligible_or_uncertain'}
            hypotheses,rejected=window.get('language_hypotheses',[]),window.get('rejected_segments',[])
            if not isinstance(hypotheses,list) or not isinstance(rejected,list):
                raise ValueError('Invalid language or rejected-candidate diagnostics.')
            result['language_hypotheses'].append(deepcopy(hypotheses))
            result['rejected_candidate_diagnostics'].extend(deepcopy(rejected))
            if state != 'transcribed_candidate' and window['segments']:
                raise ValueError('Nonaccepted window contains asserted accepted text.')
            for segment in window['segments']:
                text=segment.get('text')
                if not isinstance(text,str) or not text.strip():
                    raise ValueError('Accepted segment has no nonempty original-script candidate.')
                accepted.append(text)
        if abs(previous-duration) > 1e-9:
            raise ValueError('Lyric publication truncates the original timeline.')
        result['windows']=deepcopy(windows)
        if accepted:
            from djai.text_evaluation import score_text_detailed
            result['accepted_text']=' '.join(accepted)
            result['metrics']=score_text_detailed(reference['raw_text'],result['accepted_text'],word_policy='whitespace')
            result['status']='scored_accepted_text'
        if _canonical([protocol,artifact]) != original:
            raise ValueError('Original reference or lyric publication changed during scoring.')
        _canonical(result)
        return result
    except (KeyError,TypeError,AttributeError,UnicodeError,ZeroDivisionError) as error:
        raise ValueError('Cannot score the source-bound Arabic speech diagnostic.') from error
