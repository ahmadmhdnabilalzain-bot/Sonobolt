"""Pinned, offline CPU ONNX loader; installation is an explicit operation."""
from pathlib import Path
import hashlib
import json
import urllib.request
from .audio import ROOT
from .cache import atomic_json

COMMIT = 'fa5997af0a8210982619003269994a1be25eddf3'
BASE = f'https://raw.githubusercontent.com/spotify/basic-pitch/{COMMIT}/'
URL = BASE + 'basic_pitch/saved_models/icassp_2022/nmp.onnx'
SIZE = 230444
SHA256 = '2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec'
MODEL_ROOT = ROOT/'models'/'basic-pitch'
OUTPUTS = ['StatefulPartitionedCall:1', 'StatefulPartitionedCall:2', 'StatefulPartitionedCall:0']
INPUT = 'serving_default_input_2:0'


def verify_bytes(data):
    if len(data) != SIZE or hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError('Basic Pitch model integrity mismatch')
    return data


def installed_basic_pitch():
    if not (MODEL_ROOT/'manifest.json').exists():
        return None
    manifest = json.loads((MODEL_ROOT/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('sha256') != SHA256 or manifest.get('commit') != COMMIT:
        raise ValueError('Basic Pitch manifest identity mismatch')
    path = MODEL_ROOT/'nmp.onnx'
    verify_bytes(path.read_bytes())
    return path, manifest


def install_basic_pitch():
    existing = installed_basic_pitch()
    if existing:
        return existing[1]
    with urllib.request.urlopen(URL, timeout=30) as response:
        data = verify_bytes(response.read(SIZE+1))
    with urllib.request.urlopen(BASE+'LICENSE', timeout=30) as response:
        license_data = response.read(30000)
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    with (MODEL_ROOT/'nmp.onnx').open('xb') as stream:
        stream.write(data)
    (MODEL_ROOT/'LICENSE').write_bytes(license_data)
    (MODEL_ROOT/'NOTICE').write_text(
        'Spotify Basic Pitch. Copyright 2022 Spotify AB. Apache License 2.0.\n'
        f'Upstream commit: {COMMIT}\nSource: {BASE}\n'
        'Numeric note_creation.py functions adapted: removed MIDI/sonification dependencies; '
        'guarded all-zero derivative normalization. Model unmodified.\n', encoding='utf-8')
    manifest = {'name':'Spotify Basic Pitch ICASSP 2022 ONNX', 'commit':COMMIT,
                'bytes':SIZE, 'sha256':SHA256, 'source_url':URL, 'license':'Apache-2.0',
                'training_datasets':['MAESTRO','GuitarSet','MedleyDB-Pitch','iKala','Slakh'],
                'evaluation_overlap':'GuitarSet is training data; pilot is development only; exact checkpoint split unverified.'}
    atomic_json(MODEL_ROOT/'manifest.json',manifest)
    return manifest


def validate_session(session):
    inputs = session.get_inputs()
    if len(inputs) != 1 or inputs[0].name != INPUT or inputs[0].type != 'tensor(float)' or inputs[0].shape != ['unk__749',43844,1]:
        raise ValueError('Unexpected Basic Pitch input contract')
    outputs = {v.name:v for v in session.get_outputs()}
    if set(outputs) != set(OUTPUTS):
        raise ValueError('Unexpected Basic Pitch output names')
    for name, bins, batch in zip(OUTPUTS,[88,88,264],['unk__751','unk__750','unk__752']):
        if outputs[name].shape != [batch,172,bins] or outputs[name].type != 'tensor(float)':
            raise ValueError('Unexpected Basic Pitch output contract')


def load_basic_pitch():
    installed = installed_basic_pitch()
    if installed is None:
        raise ValueError('Basic Pitch is not installed; inference never downloads models')
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    # The fixed hash admits only this reviewed self-contained graph. Loading bytes
    # supplies no filesystem location from which external tensor data can resolve.
    session = ort.InferenceSession(verify_bytes(installed[0].read_bytes()),sess_options=options,
                                  providers=['CPUExecutionProvider'])
    validate_session(session)
    return session, installed[1]
