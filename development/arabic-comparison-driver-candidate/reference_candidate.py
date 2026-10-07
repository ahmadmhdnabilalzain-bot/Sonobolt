"""Compatibility preparation for the exact acquired six-family reference batch.

Existing arabic_candidate.py remains unchanged. Its public verify_reference and
score_lyrics bodies, original-script normalization, finite JSON/physical reads
and RIFF geometry are to be reused through a private module instance. Only the
new fixed batch/TSV/source inventory preparation and truthful scope metadata need
compatibility adaptation. No invented cached URL or development-reuse claim.
"""
from copy import deepcopy
import importlib.util
import math
from pathlib import Path
import struct
from urllib.parse import urlsplit

EDITION = '70bb2e84b976b7e960aa89f1c648e09c59f894dd'
ROWS = (2, 3, 4, 5, 6, 8)
ITEM_IDS = (1995, 1942, 1740, 1771, 1976, 1947)
AUTHORITIES = {
    'freeze': {'relative_path':'development/arabic-backend-comparison-candidate/REFERENCE-FREEZE.json',
               'bytes':9685, 'sha256':'0ed11046e44b19f27e8efc8c93bd4154578d90abeebdf56e2b6092001ad57106'},
    'inventory': {'relative_path':'development/arabic-backend-comparison-candidate/SOURCE-INVENTORY.json',
                  'bytes':6615, 'sha256':'c8bb860d439dd3776972870dc4a49232b58f18c00d31393a0bbec6c6f9fbdbed'},
}
SCOPE = {'domain':'read_speech', 'local_split':'project_heldout_before_first_comparison',
         'development_reuse':False, 'training_overlap':'unknown',
         'word_timing_reference':False, 'arabic_music_accuracy_measured':False}


def _helper():
    # Private module instance: the original verifier/scorer function bodies and
    # public production module are unchanged. Only this instance's scope differs.
    path = Path(__file__).resolve().parents[2]/'development/arabic-diagnostic-candidate/arabic_candidate.py'
    spec = importlib.util.spec_from_file_location('_private_six_reference_helper', path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper._scope = lambda: deepcopy(SCOPE)
    return helper


def prepare_references(project_root, *, spec=AUTHORITIES):
    """Bind the preregistered six sources, original text and complete authority.

    ``spec`` is a trusted tiny-fixture seam, never CLI input. All JSON is parsed
    from its verified original buffer. No decoder receives this reference data.
    """
    helper = _helper()
    from djai.text_evaluation import normalize
    try:
        original_spec = helper._canonical(spec)
        root = helper._path(project_root, directory=True)
        buffers, identities, expected_files = {}, {}, {}

        def read(entry):
            expected = {'relative_path':entry.get('relative_path', entry.get('path')),
                        'bytes':entry['bytes'], 'sha256':entry['sha256']}
            relative = expected['relative_path']
            if relative in expected_files and expected_files[relative] != expected:
                raise ValueError('Contradictory retained reference identity.')
            raw, identity = helper._read(root, expected)
            if relative in buffers and buffers[relative] != raw:
                raise ValueError('Original reference changed while preparing its batch.')
            expected_files[relative], buffers[relative], identities[relative] = expected, raw, identity
            return raw

        plan = helper._json(read(spec['freeze']))
        inventory = helper._json(read(spec['inventory']))
        fixed = {'schema_version':'arabic-backend-reference-freeze-v1',
                 'status':'references_frozen_before_audio_and_predictions',
                 'dataset':'google/fleurs', 'edition':EDITION, 'config':'ar_eg',
                 'publisher_split':'test', 'local_split':SCOPE['local_split'],
                 'training_overlap':'Unknown; upstream test label is not model-training independence.',
                 'license':'CC-BY-4.0', 'excluded_item_ids':[1730,1993],
                 'budgets':{'metadata_bytes':2*1024**2, 'audio_bytes':10*1024**2,
                            'total_audio_seconds':120}}
        if any(plan.get(key) != value for key,value in fixed.items()):
            raise ValueError('Frozen reference scope, edition, license or fixed bounds differ.')
        if (inventory.get('schema_version') != 'arabic-six-source-inventory-v1'
                or inventory.get('status') != 'acquired_verified_not_transcribed'
                or inventory.get('inference_performed') is not False
                or inventory.get('source_recordings_unchanged') is not True):
            raise ValueError('Source acquisition inventory is not the frozen pre-prediction record.')
        freeze = inventory['reference_freeze']
        if (freeze['path'] != spec['freeze']['relative_path']
                or freeze['bytes'] != spec['freeze']['bytes']
                or freeze['sha256'] != spec['freeze']['sha256']):
            raise ValueError('Source inventory binds a different reference freeze.')
        read(freeze)
        receipt = helper._json(read(inventory['acquisition_receipt']))
        if (receipt.get('status') != 'complete_source_acquisition_only'
                or receipt.get('plan_sha256') != freeze['sha256']
                or receipt.get('inference_performed') is not False
                or receipt.get('audio_uploaded') is not False
                or receipt.get('items') != inventory['sources']):
            raise ValueError('Original acquisition receipt differs from its retained sources.')
        for relative, identity in plan['reference_authorities'].items():
            read(dict(identity, relative_path=relative))
        metadata = inventory['publisher_metadata']
        if not isinstance(metadata,list) or not 3 <= len(metadata) <= 16:
            raise ValueError('Publisher metadata inventory is incomplete or excessive.')
        if len({item['path'] for item in metadata}) != len(metadata):
            raise ValueError('Duplicate retained publisher metadata.')
        for entry in metadata:
            read(entry)
        metadata_bytes = sum(entry['bytes'] for entry in metadata)
        if (metadata_bytes > 2*1024**2
                or inventory['total_retained_publisher_metadata_bytes'] != metadata_bytes):
            raise ValueError('Retained publisher metadata exceeds its fixed bound.')

        def named(name):
            matches = [relative for relative in buffers if Path(relative).name == name]
            if len(matches) != 1:
                raise ValueError('Missing or ambiguous original reference: '+name)
            return buffers[matches[0]]

        rows = helper._json(named('publisher-first-rows.json'))['rows']
        if not isinstance(rows,list) or not 6 <= len(rows) <= 100:
            raise ValueError('Publisher first-row snapshot is outside its preregistered bound.')
        tsv = [line.split('\t') for line in named('publisher-test.tsv').decode('utf-8').splitlines()]
        card = named('publisher-README.md').decode('utf-8').lower()
        if 'cc-by-4.0' not in card:
            raise ValueError('Retained publisher card does not declare the acquired license.')
        old_rows = helper._json(named('arabic-metadata.json'))['rows']
        old_items = helper._json(named('manifest.json'))['items']
        if ({entry['row']['id'] for entry in old_rows} != {1730,1993}
                or {item['recording_family'] for item in old_items} != {'fleurs-ar_eg-1730','fleurs-ar_eg-1993'}):
            raise ValueError('Prior development family exclusions differ.')
        excluded = {helper._sha(normalize(entry['row'][field]).encode('utf-8'))
                    for entry in old_rows for field in ('raw_transcription','transcription')}
        excluded.update(helper._sha(normalize(item['reference_text']).encode('utf-8')) for item in old_items)
        if set(plan['excluded_normalized_text_sha256']) != excluded:
            raise ValueError('Prior sentence exclusions differ from original retained references.')
        items, sources = plan['items'], inventory['sources']
        if not isinstance(items,list) or not isinstance(sources,list) or len(items) != 6 or len(sources) != 6:
            raise ValueError('Exactly the preregistered six full sources are required.')
        attribution = plan['attribution']
        compact_attribution = ''.join(attribution.upper().split()).replace('-', '')
        if not all(term in compact_attribution for term in ('FLEURS','GOOGLE','CCBY4.0')):
            raise ValueError('Publisher attribution is incomplete.')
        result_refs, normalized_sentences = [], set()
        for item, source, row_index, item_id in zip(items,sources,ROWS,ITEM_IDS):
            family = 'fleurs-ar_eg-'+str(item_id)
            if (item['row_index'] != row_index or item['item_id'] != item_id
                    or item['recording_family'] != family or source['row_index'] != row_index
                    or source['item_id'] != item_id or source['path'] != item['relative_path']):
                raise ValueError('Frozen source order, row or unique recording family differs.')
            entries = [entry['row'] for entry in rows if entry.get('row_idx') == row_index]
            annotations = [row for row in tsv if len(row) == 7 and row[0] == str(item_id)
                           and row[1] == item['publisher_filename']]
            if len(entries) != 1 or len(annotations) != 1:
                raise ValueError('Exact matched publisher row/TSV association is missing or duplicated.')
            row, annotation = entries[0], annotations[0]
            raw_text, publisher_text = item['raw_text'], item['publisher_text']
            frames = item['frames']
            if (type(frames) is not int or not 80000 <= frames <= 320000
                    or item['sample_rate'] != 16000 or item['duration_seconds'] != frames/16000
                    or row.get('id') != item_id or row.get('num_samples') != frames
                    or row.get('path','').rsplit('/',1)[-1] != item['publisher_filename']
                    or annotation[2:4] != [raw_text,publisher_text] or annotation[5] != str(frames)
                    or row.get('raw_transcription') != raw_text or row.get('transcription') != publisher_text):
                raise ValueError('Same-row raw sentence, publisher text, filename or full frame count differs.')
            url = f'https://datasets-server.huggingface.co/assets/google/fleurs/--/{EDITION}/--/ar_eg/test/{row_index}/audio/audio.wav'
            media = row.get('audio')
            if not isinstance(media,list) or len(media) != 1 or media[0].get('type') != 'audio/wav':
                raise ValueError('Publisher row has no unique audio association.')
            parsed = urlsplit(media[0]['src'])
            if (parsed._replace(query='',fragment='').geturl() != url or parsed.fragment
                    or item['source_url_without_query'] != url):
                raise ValueError('Publisher URL does not bind the exact edition/config/split/row.')
            normalized = helper._sha(normalize(raw_text).encode('utf-8'))
            # Keep publisher-normalized text separately; it is not necessarily
            # identical under our preregistered diacritic-preserving policy.
            # Same-row TSV/raw/string hashes above establish the association.
            if (normalized != item['normalized_raw_sha256'] or normalized in excluded
                    or normalized in normalized_sentences):
                raise ValueError('Sentence family is reused, duplicated or its original-script hash differs.')
            normalized_sentences.add(normalized)
            for text, key in ((raw_text,'raw_text_sha256'),(publisher_text,'publisher_text_sha256')):
                if helper._sha(text.encode('utf-8')) != item[key] or item[key] != source[key]:
                    raise ValueError('Original-script reference text hash differs.')
            expected_geometry = {'frames':frames,'sample_rate':16000,'channels':1,
                                 'format_tag':3,'bits_per_sample':32,'data_bytes':frames*4}
            if (any(source.get(key) != value for key,value in expected_geometry.items() if key != 'data_bytes')
                    or source['duration_seconds'] != frames/16000 or source.get('finite_samples') is not True
                    or source.get('publisher_endpoint_host') != 'datasets-server.huggingface.co'):
                raise ValueError('Retained source inventory geometry differs.')
            raw = read(source)
            helper._geometry(raw, expected_geometry)
            position = 12
            while position < len(raw):
                name, size = struct.unpack_from('<4sI', raw, position)
                if name == b'data' and any(not math.isfinite(value[0]) for value in
                        struct.iter_unpack('<f',raw[position+8:position+8+size])):
                    raise ValueError('Original FLOAT source contains nonfinite samples.')
                position += 8+size+(size % 2)
            identity = identities[source['path']]
            source_protocol = dict(identity, **expected_geometry, duration_seconds=frames/16000,
                                   source_interval_frames=[0,frames])
            result_refs.append({'schema':'djai.arabic-read-speech-diagnostic.v1','project_root':str(root),
                'recording_profile':'fleurs-ar-eg-'+str(row_index), 'source':source_protocol,
                'reference':{'raw_text':raw_text,'publisher_text':publisher_text,
                             'raw_text_sha256':item['raw_text_sha256'],'publisher_text_sha256':item['publisher_text_sha256']},
                'provenance':{'dataset':'google/fleurs','edition':EDITION,'config':'ar_eg',
                              'row_index':row_index,'item_id':item_id,'recording_family':family,
                              'publisher_filename':item['publisher_filename'],'license':'CC-BY-4.0','attribution':attribution},
                'scope':deepcopy(SCOPE),'decoder':helper._decoder(),'scoring_policy':deepcopy(helper.SCORING_POLICY)})
        total_bytes = sum(source['bytes'] for source in sources)
        total_seconds = sum(source['frames'] for source in sources)/16000
        if (total_bytes > 10*1024**2 or total_seconds > 120
                or any(record.get('total_audio_bytes') != total_bytes
                       or abs(record.get('total_duration_seconds',-1)-total_seconds) > 1e-9
                       for record in (inventory,receipt))):
            raise ValueError('Complete source batch totals differ or exceed fixed bounds.')
        for reference in result_refs:
            reference['files'] = deepcopy(identities)
        for relative, expected in expected_files.items():
            raw, identity = helper._read(root, expected)
            if raw != buffers[relative] or identity != identities[relative]:
                raise ValueError('Reference batch changed after its parsed-buffer verification.')
        if helper._canonical(spec) != original_spec:
            raise ValueError('Trusted batch authority changed during verification.')
        result = {'schema':'arabic-comparison-references-v1','project_root':str(root),
                  'scope':deepcopy(SCOPE),'references':result_refs,
                  'authorities':list(identities.values()),'authority_spec':deepcopy(spec)}
        helper._canonical(result)
        return result
    except (OSError,KeyError,TypeError,AttributeError,UnicodeError,struct.error) as error:
        raise ValueError('Cannot verify the original six-source reference batch.') from error


def verify_references(bundle):
    """Re-read original authority, invoking existing verify_reference for each item."""
    helper = _helper()
    original = helper._canonical(bundle)
    try:
        current = prepare_references(bundle['project_root'],spec=bundle['authority_spec'])
        if helper._canonical(current) != original:
            raise ValueError('Original batch protocol changed.')
        # Invoke the unchanged public verifier with only a private preparation
        # hook for this genuinely different batch format. No public module patch.
        helper.prepare_reference = lambda project_root, *, spec: deepcopy(current['references'][spec])
        for index, reference in enumerate(bundle['references']):
            helper.verify_reference(reference,spec=index)
        if helper._canonical(bundle) != original:
            raise ValueError('Original batch changed during reference verification.')
    except (KeyError,TypeError) as error:
        raise ValueError('Incomplete six-source reference protocol.') from error


def score_reference(reference, artifact):
    """Reuse existing score_lyrics with truthful fixed project-heldout scope only."""
    return _helper().score_lyrics(reference, artifact)
