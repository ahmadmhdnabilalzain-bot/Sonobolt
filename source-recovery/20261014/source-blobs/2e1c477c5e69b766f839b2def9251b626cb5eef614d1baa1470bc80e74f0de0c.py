"""Bind learned observations to original automatic worker/runtime evidence.

This selector grants no meter, confidence, musical quality or dual logits. The
application's separately calibrated method is the only positive role policy.
"""
from copy import deepcopy
from . import intro_contract as C, authority as a


def select_learned_rhythm(report, closure, *, checkpoint_sha256):
    original=C._buffer([report,closure]); source=report['source']
    observation=report['analysis'].get('rhythm_model')
    if observation is None:return None,[],[]
    if type(observation) is not dict:raise ValueError('Learned rhythm observation must be an exact object.')
    branches=[row for row in report['processing']['automatic_branches']
              if row['name']=='rhythm_model' and row['status']=='complete']
    reference=observation.get('artifact_reference')
    if (len(branches)!=1 or type(reference) is not dict or set(reference)!={'path','sha256'}
            or branches[0]['result_path']!=reference['path']
            or closure['source_sha256']!=source['sha256']):
        raise ValueError('Original learned branch, report or closure identity differs.')
    dependencies=closure['dependencies']; paths=[row['path'] for row in dependencies]
    if len(paths)!=len(set(paths)):raise ValueError('Duplicate original learned dependency path.')
    def dependency(ref):
        rows=[row for row in dependencies if row['path']==ref['path']]
        if len(rows)!=1 or any(rows[0][key]!=ref[key] for key in ref):
            raise ValueError('Learned artifact/model/runtime is absent from the original closure.')
        private=a.prove_automatic_dependency(rows[0])
        return C._proof({key:private[key] for key in ('path','bytes','sha256')}),private
    artifact_proof,artifact_owner=dependency(reference)
    artifact,read_proof=C._read(artifact_proof)
    if read_proof!=artifact_proof:raise ValueError('Original learned artifact owner changed while reading.')
    rhythm=artifact.get('rhythm')
    if (type(rhythm) is not dict or artifact.get('status')!='complete'
            or artifact.get('source_sha256')!=source['sha256']
            or artifact.get('source_duration_seconds')!=source['duration_seconds']
            or artifact.get('duration_seconds')!=source['duration_seconds']
            or artifact.get('dual_logits_available') is not False
            or artifact.get('musical_quality_verified') is not False
            or artifact.get('configuration',{}).get('cpu_threads')!=2
            or artifact.get('configuration',{}).get('max_source_seconds')!=1200
            or artifact.get('model',{}).get('sha256')!=checkpoint_sha256
            or rhythm.get('checkpoint_sha256')!=checkpoint_sha256
            or rhythm.get('score_kind')!='uncalibrated_model'):
        raise ValueError('Original learned source/model/configuration or uncertainty differs.')
    expected=deepcopy(rhythm)
    expected.update(source_sha256=artifact['source_sha256'],source_duration_seconds=artifact['source_duration_seconds'],
                    artifact_reference=deepcopy(reference),dual_logits_available=False,musical_quality_verified=False)
    if C._buffer(expected)!=C._buffer(observation):
        raise ValueError('Learned report is not the exact original artifact observation.')
    from djai.rhythm_worker import validate_observation
    validate_observation(artifact,source)
    assets=artifact.get('runtime_and_model_assets')
    if (type(assets) is not list or not assets or len(assets)>1024
            or any(type(row) is not dict or not {'path','bytes','sha256'}<=set(row) for row in assets)
            or len({row['path'] for row in assets})!=len(assets)
            or not any(row['sha256']==checkpoint_sha256 for row in assets)):
        raise ValueError('Complete original learned model/runtime asset closure required.')
    proofs=[artifact_proof];owners=[artifact_owner]
    for row in assets:
        proof,owner=dependency({key:row[key] for key in ('path','bytes','sha256')})
        proofs.append(proof);owners.append(owner)
    C._verify(proofs);a.verify(owners)
    if C._buffer([report,closure])!=original:raise ValueError('Original learned report/closure changed.')
    return deepcopy(observation),proofs,owners
