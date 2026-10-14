"""Prospective real-CLI synthetic controls; no natural/production timing claim."""
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RATE = 44100
FRAMES = 661500
BINARY = ROOT/'.runtime/rubberband-anchor-cli-build-6e433ce6c1914a7e925af4af4aedca28/rubberband-anchor-aligned'
BINARY_PIN = (61544, 'ce207915edf0a265cf85b2a4a76aafd2665eebd623c29acfefe429d01c56fe04')
TOOLS = ROOT/'.runtime/dispatch_rubberband_anchor_cli_build_v2.py'
TOOLS_PIN = (24249, '46109288f4511f90849e05b2b2c91d787c7310e12dc3711b84a1a4e9e02365c5')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def native():
    assert sys.platform == 'linux' and ROOT == Path('/workspaces/djai-engine')
    raw = TOOLS.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == TOOLS_PIN
    tools = load('_anchor_cli_native_control_authority', TOOLS)
    ledger = tools.Ledger()
    parent = os.getppid()
    command = (Path('/proc')/str(parent)/'cmdline').read_bytes()
    assert b'run_guarded_check.py' in command
    stat_text = (Path('/proc')/str(parent)/'stat').read_text()
    birth = int(stat_text[stat_text.rfind(')')+2:].split()[19])
    # Conservative original owner-process birth, never a fresh per-case grant.
    deadline = birth/os.sysconf('SC_CLK_TCK')+600
    assert deadline-600 <= time.monotonic() < deadline
    held_owner = (parent, birth, command)
    try:
        ledger.retain(TOOLS, TOOLS_PIN)
        freeze_ref = ledger.retain(HERE/'SOURCE-FREEZE.json')
        frozen = json.loads(ledger.read_original(HERE/'SOURCE-FREEZE.json', 1024*1024))
        for row in frozen['files']:
            ledger.retain(ROOT/row['path'], (row['bytes'], row['sha256']))
        q_path = Path(os.environ['RUBBERBAND_BUILD_QUALIFICATION_PATH'])
        q_size = int(os.environ['RUBBERBAND_BUILD_QUALIFICATION_BYTES'])
        q_sha = os.environ['RUBBERBAND_BUILD_QUALIFICATION_SHA256']
        assert (q_size,q_sha) == (35370,'c23b0b235a8482459ac895d156b498852f22be27b379dae1e6993113499f87db')
        ledger.retain(q_path, (q_size, q_sha))
        qualification = json.loads(ledger.read_original(q_path, 1024*1024))
        assert qualification['schema'] == 'rubberband-anchor-cli-build-qualified-v1'
        assert qualification['status'] == 'qualified_actual_compiler_and_cli_metadata_only'
        assert qualification['executable'] == {'path':str(BINARY), 'bytes':BINARY_PIN[0], 'sha256':BINARY_PIN[1]}
        ledger.retain(BINARY, BINARY_PIN)
        for row in qualification['original_cloud_records'].values():
            ledger.retain(row['path'], (row['bytes'], row['sha256']))
        guard_ref = qualification['original_cloud_records']['guard']
        actual_guard = json.loads(ledger.read_original(guard_ref['path'], 1024*1024))
        assert actual_guard['status'] == 'complete' and actual_guard['returncode'] == 0
        assert actual_guard['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,
            'available_floor_mib':256,'minimum_launch_mib':1536}
        for key,field in (('stdout','stdout_sha256'),('stderr','stderr_sha256')):
            assert actual_guard[field] == qualification['original_cloud_records'][key]['sha256']
        original_build = qualification['original_cloud_records']['observation']
        ledger.retain(original_build['path'], (original_build['bytes'], original_build['sha256']))
        observed = json.loads(ledger.read_original(original_build['path'], 16*1024*1024))
        assert observed['audio_processed'] is False
        for row in observed['dynamic_libraries']:
            ledger.retain(row['path'], (row['bytes'], row['sha256']))
        assert observed['source_freeze'] == qualification['source_freeze']
        oracle = load('_anchor_cli_literal_marker_oracle', HERE/'oracle.py')

        def proof():
            current = (Path('/proc')/str(parent)/'stat').read_text()
            assert int(current[current.rfind(')')+2:].split()[19]) == held_owner[1]
            assert (Path('/proc')/str(parent)/'cmdline').read_bytes() == held_owner[2]
            assert time.monotonic() < deadline
            ledger.prove()
        proof()
        yield tools, ledger, deadline, proof, oracle, freeze_ref
        proof()
    finally:
        ledger.close()


def write_json(path, value, tools, ledger):
    body = tools.encoded(value)
    original = None
    try:
        with path.open('xb') as f:
            original = tools.owner(path, f.fileno())
            f.write(body); f.flush(); os.fsync(f.fileno())
        row = ledger.retain(path)
        tools.prove_owner(original)
        assert ledger.read_original(path, 16*1024*1024) == body
        return row
    except BaseException:
        if original is not None:
            tools.remove_original(original)
        raise


def source(path, holdout=False):
    import numpy as np
    import soundfile as sf
    carriers = (330,550) if holdout else (440,660)
    first, spacing, width, gain, bed = (1632,30001,330,.45,.06) if holdout else (8820,29400,220,.6,.08)
    frames = 882000
    data = np.column_stack([bed*np.sin(2*np.pi*c*np.arange(frames)/RATE) for c in carriers])
    markers = list(range(first, frames-width, spacing))
    pulse = gain*np.hanning(width)*np.sin(2*np.pi*5000*np.arange(width)/RATE)
    for start in markers:
        data[start:start+width] += pulse[:,None]
    assert np.isfinite(data).all() and float(np.max(np.abs(data))) < 1
    assert not path.exists()
    sf.write(path, data, RATE, format='WAV', subtype='FLOAT')
    return [start+width//2 for start in markers], carriers


def map_rows(q0, q1):
    start, end = 88200, 441000
    span = end-start
    count = math.ceil(span/882)
    xs = [start+i*span//count for i in range(count+1)]
    def target(x):
        if x <= start:
            return q0*x
        if x < end:
            z = x-start
            return q0*start+q0*z+(q1-q0)*z*z/(2*span)
        return q0*start+(q0+q1)*span/2+q1*(x-end)
    knots = [(0,0)]+[(x,round(target(x))) for x in xs]+[(FRAMES,round(target(FRAMES)))]
    assert all(0 < b[0]-a[0] and 0 < b[1]-a[1] for a,b in zip(knots,knots[1:]))
    return knots


def project(knots, x):
    for (s,o),(t,p) in zip(knots,knots[1:]):
        if s <= x <= t:
            return Fraction(o)+Fraction(x-s)*Fraction(p-o,t-s)
    raise AssertionError('Original marker outside submitted map')


def run_cli(native, root, *, entry, knots, holdout=False, frequency=False):
    import numpy as np
    import soundfile as sf
    tools, ledger, deadline, proof, oracle, freeze_ref = native
    root.mkdir(exist_ok=False)
    original_dir = tools.alias_chain(root)
    full = root/'original.wav'
    markers, carriers = source(full, holdout)
    source_ref = ledger.retain(full)
    segment = root/'prepared.wav'
    with sf.SoundFile(full) as reader, sf.SoundFile(segment,'w',samplerate=RATE,channels=2,format='WAV',subtype='FLOAT') as writer:
        reader.seek(entry); remaining = FRAMES
        while remaining:
            block = reader.read(min(16384,remaining),dtype='float64',always_2d=True)
            assert len(block) and block.shape[1] == 2
            writer.write(block/16); remaining -= len(block)
    segment_ref = ledger.retain(segment)
    mapping = root/'timemap.txt'
    body = ''.join(f'{s} {o}\n' for s,o in knots[1:]).encode()
    with mapping.open('xb') as f: f.write(body)
    map_ref = ledger.retain(mapping)
    assert ledger.read_original(mapping, 1024*1024) == body
    output = root/'raw-output.wav'
    assert not os.path.lexists(output)
    command = [str(BINARY),'-3','-p','0','-t',format(float(Fraction(knots[-1][1],FRAMES)),'.17g'),'-M',str(mapping)]
    if frequency:
        freq = root/'freqmap.txt'
        with freq.open('xb') as f:f.write(b'0 1\n177 1\n1187 1\n65599 1\n661499 1\n')
        ledger.retain(freq)
        command += ['--freqmap',str(freq),'--debug','1']
    command += [str(segment),str(output)]
    proof()
    with (root/'stdout.txt').open('xb') as so, (root/'stderr.txt').open('xb') as se:
        oo = tools.owner(root/'stdout.txt',so.fileno()); eo = tools.owner(root/'stderr.txt',se.fileno())
        completed = subprocess.run(command,stdin=subprocess.DEVNULL,stdout=so,stderr=se,
            env=tools.clean_environment(ROOT,ROOT/'.runtime/temp'),cwd=ROOT,
            timeout=max(.001,deadline-time.monotonic()),check=False)
        so.flush(); se.flush(); os.fsync(so.fileno()); os.fsync(se.fileno())
        tools.prove_owner(oo); tools.prove_owner(eo)
    for path, owner in ((root/'stdout.txt',oo),(root/'stderr.txt',eo)):
        assert path.stat().st_size <= 1024*1024
        ledger.retain(path); tools.prove_owner(owner)
    assert completed.returncode == 0
    native_stderr = ledger.read_original(root/'stderr.txt', 1024*1024)
    assert all(message not in native_stderr for message in
        (b'Clipping detected', b'restarting with', b'reduced gain')), 'Native gain retry/correction is forbidden'
    output_owner = tools.owner(output)
    output_ref = ledger.retain(output)
    proof(); assert tools.alias_chain(root) == original_dir
    data, rate = sf.read(output,dtype='float64',always_2d=True)
    assert rate == RATE and data.shape[1] == 2 and np.isfinite(data).all()
    assert len(data) and np.max(np.abs(data)) < 1
    # Same common reversible scaling; no channel gain choice or tail correction.
    restored = data*16
    if not frequency:
        assert len(data) == knots[-1][1], 'Raw offline frame count must be exact; no pad/trim.'
    original, original_rate = sf.read(full,dtype='float64',always_2d=True)
    assert original_rate == RATE
    rows = []
    for center in markers:
        relative = center-entry
        if not 882 < relative < FRAMES-882:
            continue
        expected = project(knots,relative)
        if not 882 < expected < len(data)-882:
            continue
        measured, energy = oracle.estimated_transient_position(restored,round(expected))
        native_center, native_energy = oracle.estimated_transient_position(original,center)
        rows.append({'original_source_frame':center,'relative_source_frame':relative,
            'projected_output':[expected.numerator,expected.denominator],
            'measured_output_frame':measured,'residual':[ (Fraction(measured)-expected).numerator,(Fraction(measured)-expected).denominator],
            'native_measured_frame':native_center,'native_residual_frames':native_center-center,
            'peak_band_energy':energy,'native_peak_band_energy':native_energy})
    receipt = {'schema':'anchor-cli-synthetic-waveform-observation-v1','scope':'Synthetic native experiments only; unqualified until assertions/outer guard/source proofs pass.',
        'command':command,'returncode':completed.returncode,'entry':entry,'source':source_ref,
        'prepared':segment_ref,'map':map_ref,'knots':knots,'output':output_ref,'output_owner':output_owner,
        'raw_output_frames':len(data),'expected_offline_frames':knots[-1][1],'frequency_realtime':frequency,
        'markers':rows,'carrier_hz':carriers,'divisor_and_multiplier':16,'tail_correction_frames':0,
        'source_freeze':freeze_ref,'supplied_equals_consumed_clock':'not_established','transformed_estimator_bias':'unknown',
        'natural_quality':'unknown','production_activation':False}
    write_json(root/'observations.json',receipt,tools,ledger)
    proof(); tools.prove_owner(output_owner); assert tools.alias_chain(root) == original_dir
    return receipt, restored, rows, carriers


def waveform_oracle(data, rows, carriers, knots, *, pitch_centers=(3*RATE//2,)):
    import numpy as np
    assert len(rows) >= 3
    for row in rows:
        assert abs(row['native_residual_frames']) <= 88 and row['native_peak_band_energy'] > 1e-5
        assert abs(Fraction(*row['residual'])) <= 88 and row['peak_band_energy'] > 1e-5
    for a,b in zip(rows,rows[1:]):
        assert abs((b['measured_output_frame']-a['measured_output_frame'])-(Fraction(*b['projected_output'])-Fraction(*a['projected_output']))) <= 176
    for source_center in pitch_centers:
        center = round(project(knots,source_center))
        for channel, carrier in enumerate(carriers):
            sample=data[center-22050:center+22050,channel]
            assert len(sample)==44100
            spectrum=np.abs(np.fft.rfft(sample*np.hanning(len(sample))))
            freq=np.fft.rfftfreq(len(sample),1/44100);selected=(freq>carrier-30)&(freq<carrier+30)
            assert abs(freq[selected][np.argmax(spectrum[selected])]-carrier)<2


def ramp_oracle(rows, knots):
    start,end = 88200,441000
    begin,finish = project(knots,start),project(knots,end)
    used = [r for r in rows if start+882 < r['relative_source_frame'] < end-882]
    assert len(used) >= 3
    gaps = []
    for row in used:
        constant=begin+Fraction(row['relative_source_frame']-start,end-start)*(finish-begin)
        gaps.append(abs(Fraction(*row['projected_output'])-constant))
    assert any(gap > 176 for gap in gaps), 'No ramp evidence from an inconclusive constant-average oracle'


def test_identity_arbitrary_anchors_and_eof(native,tmp_path):
    xs=[0,1,177,887,1025,65599,660731,661499,661500]; knots=[(x,x) for x in xs]
    _,data,rows,carriers=run_cli(native,tmp_path/'identity',entry=0,knots=knots)
    waveform_oracle(data,rows,carriers,knots)
    assert len(data)==FRAMES and rows[-1]['relative_source_frame']>FRAMES-2*RATE


def test_compress_nonzero_entry_ramp(native,tmp_path):
    knots=map_rows(Fraction(1),Fraction(50,51))
    _,data,rows,carriers=run_cli(native,tmp_path/'compress',entry=8311,knots=knots)
    waveform_oracle(data,rows,carriers,knots,pitch_centers=(3*RATE//2,4*RATE,6*RATE,8*RATE,12*RATE));ramp_oracle(rows,knots)


def test_expand_nonzero_entry_ramp(native,tmp_path):
    knots=map_rows(Fraction(51,50),Fraction(1))
    _,data,rows,carriers=run_cli(native,tmp_path/'expand',entry=12017,knots=knots)
    waveform_oracle(data,rows,carriers,knots,pitch_centers=(3*RATE//2,4*RATE,6*RATE,8*RATE,12*RATE));ramp_oracle(rows,knots)


def test_distinct_holdout_ramp(native,tmp_path):
    knots=map_rows(Fraction(1),Fraction(100,103))
    _,data,rows,carriers=run_cli(native,tmp_path/'holdout',entry=19001,knots=knots,holdout=True)
    waveform_oracle(data,rows,carriers,knots,pitch_centers=(3*RATE//2,4*RATE,6*RATE,8*RATE,12*RATE));ramp_oracle(rows,knots)


def test_paired_shared_marker_alignment(native,tmp_path):
    knots=[(0,0),(887,887),(FRAMES,FRAMES)]
    pair=[]
    for entry in (8311,12017):
        _,data,rows,carriers=run_cli(native,tmp_path/('paired-'+str(entry)),entry=entry,knots=knots)
        waveform_oracle(data,rows,carriers,knots)
        pair.append({r['original_source_frame']:r['measured_output_frame']+entry for r in rows})
    shared=sorted(set(pair[0])&set(pair[1]))
    assert len(shared)>=3
    assert all(abs(pair[0][s]-pair[1][s])<=882 for s in shared)


def test_frequency_map_supplied_counter_splitting(native,tmp_path):
    knots=[(0,0),(887,887),(FRAMES,FRAMES)]
    receipt,data,_,carriers=run_cli(native,tmp_path/'frequency',entry=0,knots=knots,frequency=True)
    assert receipt['frequency_realtime'] is True
    stderr=(tmp_path/'frequency/stderr.txt').read_text()
    for source in (0,177,1187,65599,661499):
        assert re.search(r'at frame '+str(source)+r' \(requested at '+str(source)+r' ',stderr)
    # This is a supplied-counter observation, not internal R3 consumed timing.
    import numpy as np
    for channel,carrier in enumerate(carriers):
        sample=data[RATE:2*RATE,channel];assert len(sample)==RATE
        amplitude=np.abs(np.fft.rfft(sample*np.hanning(len(sample))))
        freq=np.fft.rfftfreq(len(sample),1/RATE);selected=(freq>carrier-30)&(freq<carrier+30)
        assert abs(freq[selected][np.argmax(amplitude[selected])]-carrier)<2
