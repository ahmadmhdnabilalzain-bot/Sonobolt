"""Invented six-source fixtures in the real new publisher/inventory shapes.

Reference texts are invented; FLOAT sources are generated in cloud pytest only.
Outer trusted size/hash fixture expectations can be rebound deliberately so
semantic negatives exercise same-row/geometry/scope checks beyond hash mismatch.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('six_reference_subject',HERE/'reference_candidate.py')
subject=importlib.util.module_from_spec(spec);sys.modules[spec.name]=subject;spec.loader.exec_module(subject)


def hash_bytes(raw):return hashlib.sha256(raw).hexdigest()


def identity(root,path):
    raw=path.read_bytes()
    return {'path':path.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hash_bytes(raw)}


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def read(path):return json.loads(path.read_bytes())


def float_wav(path,index):
    frames=80000;samples=struct.pack('<f',.125+index/64)*frames
    fmt=struct.pack('<HHIIHHH',3,1,16000,64000,4,32,0)
    body=b'WAVE'+b'fmt '+struct.pack('<I',len(fmt))+fmt+b'fact'+struct.pack('<II',4,frames)
    body+=b'data'+struct.pack('<I',len(samples))+samples
    path.write_bytes(b'RIFF'+struct.pack('<I',len(body))+body)


@pytest.fixture
def batch(tmp_path):
    root=tmp_path/'project';folder=root/'.runtime/arabic-backend-comparison-reference'
    folder.mkdir(parents=True)
    candidate=root/'development/arabic-backend-comparison-candidate';candidate.mkdir(parents=True)
    plan={'schema_version':'arabic-backend-reference-freeze-v1',
        'status':'references_frozen_before_audio_and_predictions','dataset':'google/fleurs',
        'edition':subject.EDITION,'config':'ar_eg','publisher_split':'test',
        'local_split':'project_heldout_before_first_comparison',
        'training_overlap':'Unknown; upstream test label is not model-training independence.',
        'selection':'First six unique sentence families in first100 publisher test rows after exclusions; full5-20second utterances. Selection uses metadata only.',
        'excluded_item_ids':[1730,1993],'excluded_normalized_text_sha256':[],
        'budgets':{'metadata_bytes':2*1024**2,'audio_bytes':10*1024**2,'total_audio_seconds':120},
        'reference_authorities':{},'items':[],'license':'CC-BY-4.0',
        'attribution':'FLEURS, Google and contributors, CC-BY-4.0.',
        'limitations':['Arabic read-speech diagnostic; no singing or timing acceptance.']}
    entries=[];tsv=[];sources=[]
    for index,(row,item_id) in enumerate(zip(subject.ROWS,subject.ITEM_IDS)):
        path=folder/f'ar_eg-{row}.wav';float_wav(path,index)
        raw=f'نصّ تجريبي، رقم {index}.';normalized=f'نصّ تجريبي رقم {index}'
        filename=f'publisher-{item_id}.wav'
        url=f'https://datasets-server.huggingface.co/assets/google/fleurs/--/{subject.EDITION}/--/ar_eg/test/{row}/audio/audio.wav'
        source=dict(identity(root,path),row_index=row,item_id=item_id,frames=80000,sample_rate=16000,
                    channels=1,format_tag=3,bits_per_sample=32,duration_seconds=5.,finite_samples=True,
                    publisher_endpoint_host='datasets-server.huggingface.co',
                    raw_text_sha256=hash_bytes(raw.encode()),publisher_text_sha256=hash_bytes(normalized.encode()))
        sources.append(source)
        plan['items'].append({'row_index':row,'item_id':item_id,'recording_family':f'fleurs-ar_eg-{item_id}',
            'publisher_filename':filename,'frames':80000,'sample_rate':16000,'duration_seconds':5.,
            'raw_text':raw,'publisher_text':normalized,'raw_text_sha256':source['raw_text_sha256'],
            'publisher_text_sha256':source['publisher_text_sha256'],
            'normalized_raw_sha256':hash_bytes(normalized.encode()),
            'source_url_without_query':url,'relative_path':source['path']})
        entries.append({'row_idx':row,'row':{'id':item_id,'num_samples':80000,'path':'/publisher/'+filename,
            'audio':[{'type':'audio/wav','src':url}],'raw_transcription':raw,'transcription':normalized,
            'language':'Arabic','lang_id':2}})
        tsv.append('\t'.join([str(item_id),filename,raw,normalized,'unused',str(80000),'FEMALE']))
    save(folder/'publisher-first-rows.json',{'rows':entries,'num_rows_total':428,'partial':False})
    (folder/'publisher-test.tsv').write_text('\n'.join(tsv)+'\n',encoding='utf-8')
    (folder/'publisher-README.md').write_text('---\nlicense:\n- cc-by-4.0\n---\nFLEURS Google\n',encoding='utf-8')
    old=root/'benchmarks/fleurs-pilot';old.mkdir(parents=True)
    old_entries=[{'row_idx':i,'row':{'id':item_id,'raw_transcription':f'مرجع قديم {i}',
                                    'transcription':f'مرجع قديم {i}'}} for i,item_id in enumerate((1993,1730))]
    save(old/'arabic-metadata.json',{'rows':old_entries})
    save(old/'manifest.json',{'items':[{'id':f'fleurs-ar_eg-{item_id}-{i}',
         'recording_family':f'fleurs-ar_eg-{item_id}','reference_text':f'مرجع قديم {i}'}
         for i,item_id in enumerate((1993,1730))]})
    plan['excluded_normalized_text_sha256']=sorted(hash_bytes(f'مرجع قديم {i}'.encode()) for i in range(2))
    plan_path=candidate/'REFERENCE-FREEZE.json';inventory_path=candidate/'SOURCE-INVENTORY.json'
    receipt=folder/'acquisition-receipt.json'
    save(receipt,{'status':'complete_source_acquisition_only','items':sources,
                 'total_audio_bytes':sum(s['bytes'] for s in sources),'total_duration_seconds':30.,
                 'inference_performed':False,'audio_uploaded':False})
    metadata=[folder/'publisher-first-rows.json',folder/'publisher-test.tsv',folder/'publisher-README.md']
    authorities=[*metadata[:2],old/'arabic-metadata.json',old/'manifest.json']
    for path in authorities:
        entry=identity(root,path);plan['reference_authorities'][entry['path']]={k:entry[k] for k in ('bytes','sha256')}
    save(plan_path,plan)
    inventory={'schema_version':'arabic-six-source-inventory-v1','status':'acquired_verified_not_transcribed',
        'reference_freeze':identity(root,plan_path),'acquisition_receipt':identity(root,receipt),
        'publisher_metadata':[identity(root,path) for path in metadata], 'sources':sources,
        'total_audio_bytes':sum(s['bytes'] for s in sources),'total_duration_seconds':30.,
        'inference_performed':False,'source_recordings_unchanged':True,
        'total_retained_publisher_metadata_bytes':sum(path.stat().st_size for path in metadata)}
    save(inventory_path,inventory)
    state=SimpleNamespace(root=root,folder=folder,plan_path=plan_path,inventory_path=inventory_path,
                          receipt=receipt,metadata=metadata,authorities=authorities)

    def refresh():
        # Rebind only test authority identities, never repair semantic data.
        plan=read(plan_path);inventory=read(inventory_path)
        for path in authorities:
            entry=identity(root,path);plan['reference_authorities'][entry['path']]={k:entry[k] for k in ('bytes','sha256')}
        save(plan_path,plan)
        inventory['reference_freeze']=identity(root,plan_path)
        inventory['publisher_metadata']=[identity(root,path) for path in metadata]
        inventory['total_retained_publisher_metadata_bytes']=sum(path.stat().st_size for path in metadata)
        for source in inventory['sources']:
            updated=identity(root,root/source['path']);source.update(bytes=updated['bytes'],sha256=updated['sha256'])
        inventory['total_audio_bytes']=sum(s['bytes'] for s in inventory['sources'])
        receipt_value=read(receipt);receipt_value['items']=deepcopy(inventory['sources'])
        receipt_value['plan_sha256']=hash_bytes(plan_path.read_bytes())
        receipt_value['total_audio_bytes']=inventory['total_audio_bytes'];save(receipt,receipt_value)
        inventory['acquisition_receipt']=identity(root,receipt);save(inventory_path,inventory)
        state.spec={role:dict(relative_path=identity(root,path)['path'],bytes=path.stat().st_size,
                             sha256=hash_bytes(path.read_bytes()))
                    for role,path in [('freeze',plan_path),('inventory',inventory_path)]}
    state.refresh=refresh;refresh()
    state.prepare=lambda:subject.prepare_references(root,spec=state.spec)
    return state


def test_six_source_preparation_binds_new_publisher_rows_and_truthful_scope(batch):
    value=batch.prepare()
    assert value['scope']==subject.SCOPE
    assert len(value['references'])==6
    assert [r['provenance']['item_id'] for r in value['references']]==list(subject.ITEM_IDS)
    assert [r['provenance']['row_index'] for r in value['references']]==list(subject.ROWS)
    for reference in value['references']:
        assert reference['source']['frames']==80000
        assert reference['source']['source_interval_frames']==[0,80000]
        assert reference['scope']==subject.SCOPE
        assert 'ّ' in reference['reference']['raw_text']
    assert len(value['authorities'])>=12
    subject.verify_references(value)


@pytest.mark.parametrize('role',['source','freeze','inventory','metadata','tsv','prior_reference'])
def test_retained_authority_mutation_is_denied(batch,role):
    value=batch.prepare()
    path={'source':batch.folder/'ar_eg-2.wav','freeze':batch.plan_path,'inventory':batch.inventory_path,
          'metadata':batch.folder/'publisher-first-rows.json','tsv':batch.folder/'publisher-test.tsv',
          'prior_reference':batch.root/'benchmarks/fleurs-pilot/arabic-metadata.json'}[role]
    path.write_bytes(path.read_bytes()+b' ')
    with pytest.raises(ValueError):subject.verify_references(value)


@pytest.mark.parametrize('damage',['same-row-text','wrong-row-url','wrong-edition','prior-family','duplicate-family',
                                    'false-scope','header-frames','nonfinite-source'])
def test_semantic_bad_reference_is_denied_even_with_rebound_fixture_hashes(batch,damage):
    plan=read(batch.plan_path);metadata=read(batch.folder/'publisher-first-rows.json')
    if damage=='same-row-text':
        changed='نص مختلف'
        metadata['rows'][0]['row'].update(raw_transcription=changed,transcription=changed)
        plan['items'][0].update(raw_text=changed,publisher_text=changed,
            raw_text_sha256=hash_bytes(changed.encode()),publisher_text_sha256=hash_bytes(changed.encode()))
    if damage=='wrong-row-url':metadata['rows'][0]['row']['audio'][0]['src']=metadata['rows'][1]['row']['audio'][0]['src']
    if damage=='wrong-edition':metadata['rows'][0]['row']['audio'][0]['src']=metadata['rows'][0]['row']['audio'][0]['src'].replace(subject.EDITION,'f'*40)
    if damage=='prior-family':plan['items'][0]['item_id']=1993
    if damage=='duplicate-family':plan['items'][1]['recording_family']=plan['items'][0]['recording_family']
    if damage=='false-scope':plan['training_overlap']='guaranteed disjoint'
    if damage in {'header-frames','nonfinite-source'}:
        path=batch.folder/'ar_eg-2.wav';raw=bytearray(path.read_bytes())
        if damage=='header-frames':struct.pack_into('<I',raw,raw.index(b'fact')+8,79999)
        else:struct.pack_into('<f',raw,len(raw)-4,float('nan'))
        path.write_bytes(raw)
    save(batch.plan_path,plan);save(batch.folder/'publisher-first-rows.json',metadata);batch.refresh()
    with pytest.raises(ValueError):batch.prepare()


def test_existing_scoring_retains_arabic_diacritics_and_new_scope(batch):
    reference=batch.prepare()['references'][0]
    artifact={'status':'complete','source_sha256':reference['source']['sha256'],'duration_seconds':5.,
        'configuration':{'language':None,'backend':'base','task':'transcribe','word_timestamps':True,
                         'temperature':0,'beam_size':3,'vocal_gate':.2},
        'windows':[{'start_seconds':0.,'end_seconds':5.,'status':'transcribed_candidate',
                    'segments':[{'text':'نص تجريبي رقم 0'}]}]}
    result=subject.score_reference(reference,artifact)
    assert result['scope']==subject.SCOPE
    assert result['metrics']['normalized_characters']['errors']==1
    assert result['metrics']['raw_characters']['errors']>1


def test_existing_scoring_keeps_failed_worker_unscored(batch):
    reference=batch.prepare()['references'][0]
    result=subject.score_reference(reference,{'status':'failed','error':{'message':'fixture failure'}})
    assert result['metrics'] is None and result['accepted_text']==''
    assert result['scope']==subject.SCOPE
