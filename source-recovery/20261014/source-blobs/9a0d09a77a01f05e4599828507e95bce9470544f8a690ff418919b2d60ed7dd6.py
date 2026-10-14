"""Reached loader adapter controls; stdlib file/JSON bindings with explicit header stub.

These exercise genuine load_track control flow, not real PCM/model qualification.
Only C._source's numerical header observation is replaced by a metadata proof.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest

from demo_assets import load_track
from demo_plan import digest


class MetadataC:
    _digest=staticmethod(digest)

    @staticmethod
    def _proof(row):
        path=Path(row['path']);body=path.read_bytes()
        if len(body)!=row['bytes'] or hashlib.sha256(body).hexdigest()!=row['sha256']:
            raise ValueError('Metadata fixture proof mismatch.')
        return deepcopy(row)

    @classmethod
    def _read(cls,row):
        return json.loads(Path(row['path']).read_text()),cls._proof(row)

    @classmethod
    def _source(cls,row):
        return cls._proof(row)


def fixture(folder):
    def bind(path):
        body=path.read_bytes();return {'path':str(path),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
    def write(name,body):
        path=folder/name;path.write_bytes(body);return bind(path)
    def record(name,value):return write(name,json.dumps(value).encode())
    original=write('original.mp3',b'explicit opaque source fixture')
    canonical=write('canonical.wav',b'explicit opaque canonical fixture')
    source=dict(canonical,frames=6000000,sample_rate_hz=44100,channels=2)
    stems=[]
    for name in ('drums','bass','other','vocals'):
        reference=write(name+'.wav',('opaque-'+name).encode())
        stems.append(dict(reference,name=name,frames=source['frames'],sample_rate_hz=44100,channels=2,
                          time_origin_seconds=0,normalization_applied=False))
    sep=record('worker.json',{'status':'complete','source_sha256':original['sha256'],
         'canonical_path':canonical['path'],'canonical_sha256':canonical['sha256'],
         'canonical_frames':source['frames'],'stems':stems})
    stage=record('separation-stage.json',{'stage':'separation','worker_report':sep})
    sem=record('semantic.json',{'stage':'structure','report':{'status':'complete'}})
    beat=record('rhythm.json',{'stage':'beat','report':{'status':'complete'}})
    cue={'schema':'demo-second-chorus-handoff-estimate-v1','original_body_ingress_frame':0,
         'canonical_source_reference':source,'source_sha256':original['sha256'],
         'semantic_artifact_reference':sem,'rhythm_artifact_reference':beat,
         'separation_reference':sep,'separation_stage_reference':stage,
         'beat_frames':[1000+i*22050 for i in range(240)],'bar_beat_indices':list(range(0,240,4)),
         'estimated_native_bpm':120,'second_chorus_estimate':{'estimated':True,'end_frame':2000000,
             'protected_end_frame':2030000,'ordinal_status':'ambiguous_model_ordinal'},
         'frozen_dependencies':[]}
    for reference in [original,canonical,sep,stage,sem,beat]+stems:
        item=Path(reference['path']).stat()
        cue['frozen_dependencies'].append(dict(reference,physical_owner=[item.st_dev,item.st_ino,item.st_mode,
            item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns]))
    cue['result_semantic_sha256']=digest(cue)
    reference=record('cue.json',cue)
    return {'track_id':'actual-request-id','cue_reference':reference,'canonical_source_reference':source},original


class LoaderControls(unittest.TestCase):
    def test_request_identity_survives_dependency_loop_and_protected_endpoint_is_used(self):
        with tempfile.TemporaryDirectory() as temp:
            row,_=fixture(Path(temp).resolve());before=deepcopy(row);proofs=[]
            loaded=load_track(row,MetadataC,None,proofs,time.monotonic()+10)
            self.assertEqual(row,before)
            self.assertEqual(loaded['track_id'],'actual-request-id')
            self.assertEqual(loaded['cue_reference'],row['cue_reference'])
            self.assertEqual(loaded['estimated_second_chorus_end_frame'],2030000)
            self.assertEqual(set(loaded['stems']),{'drums','bass','other','vocals'})
            self.assertEqual(loaded['cue_status'],'ambiguous_model_ordinal')
            self.assertTrue(proofs)

    def test_same_bytes_original_replacement_refuses_reached_owner_check(self):
        with tempfile.TemporaryDirectory() as temp:
            row,original=fixture(Path(temp).resolve());path=Path(original['path'])
            old=path.with_suffix('.preserved');path.rename(old);path.write_bytes(old.read_bytes())
            with self.assertRaisesRegex(ValueError,'Original resolver dependency owner changed'):
                load_track(row,MetadataC,None,[],time.monotonic()+10)

    def test_changed_resolver_semantic_content_refuses(self):
        with tempfile.TemporaryDirectory() as temp:
            row,_=fixture(Path(temp).resolve());path=Path(row['cue_reference']['path'])
            cue=json.loads(path.read_text());cue['second_chorus_estimate']['protected_end_frame']+=1
            body=json.dumps(cue).encode();path.write_bytes(body)
            row['cue_reference'].update(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
            with self.assertRaisesRegex(ValueError,'semantic digest differs'):
                load_track(row,MetadataC,None,[],time.monotonic()+10)


if __name__=='__main__':unittest.main()
