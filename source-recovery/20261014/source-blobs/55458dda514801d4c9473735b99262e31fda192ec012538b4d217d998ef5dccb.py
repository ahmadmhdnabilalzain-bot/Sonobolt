"""Two-source measurement companion, with observations saved before scoring.

No CLI, report replacement, clock proposal, mixer or model inference is exposed.
An admitted root guard must own any invocation. Underscored decoder and observer
seams exist for controlled software tests; they are not customer/provider inputs.
"""
from pathlib import Path
from copy import deepcopy
import stat

from . import authority as a
from .fine_phase import observe_pcm


class ReferenceGate:
    def __init__(self):
        self._open = False
        self._index = None

    def read(self, callback):
        if not self._open or self._index is None:
            raise ValueError('Reference access precedes the complete observation freeze.')
        return callback(self._index)


def native_decode(path, gate):
    import numpy as np
    import soundfile as sf
    with sf.SoundFile(str(path), 'r') as source:
        if (source.samplerate != 44100 or source.channels != 2 or source.frames <= 0 or
                source.format not in {'WAV','WAVEX'} or
                source.subtype not in {'PCM_U8','PCM_16','PCM_24','PCM_32','FLOAT','DOUBLE'}):
            raise ValueError('Measurement requires uncompressed native44100 stereo originals.')
        frames = source.frames
        pcm = np.empty((frames,2), dtype=np.float64)
        offset = 0
        while offset < frames:
            amount = min(65536, frames-offset)
            block = source.read(frames=amount, dtype='float64', always_2d=True)
            if block.shape != (amount,2):
                raise ValueError('Original native decode ended before its declared frame count.')
            pcm[offset:offset+amount] = block
            offset += amount
        if source.read(frames=1, dtype='float64', always_2d=True).shape != (0,2):
            raise ValueError('Original native decode exceeds its declared frame count.')
    if pcm.shape != (frames, 2):
        raise ValueError('The complete original native PCM was not decoded.')
    return pcm


def _directories(path):
    rows = []
    for directory in (path, *path.parents):
        stamp = directory.lstat()
        if (not directory.is_absolute() or directory.resolve() != directory or directory.is_symlink()
                or not stat.S_ISDIR(stamp.st_mode)):
            raise ValueError('Measurement directory ancestry is indirect.')
        rows.append((str(directory), stamp.st_dev, stamp.st_ino, stamp.st_mode))
    return rows


def collect_pair(records, destination, *, _decoder=None, score_after_freeze=None,
                 publication_observer=None):
    """Bind two full originals and report buffers, retain every row, then score.

    The minimal read of report source/rhythm fields does not certify the complete
    canonical report schema or scientific accuracy. Caller admission must bind
    the genuine automatic report/closure before any future real-data dispatch.
    """
    if len(records) != 2:
        raise ValueError('The finite companion requires exactly two originals.')
    original_records = a.encoded(records)
    proofs = []
    reports = []
    for record in records:
        if set(record) != {'source_reference','report_reference'}:
            raise ValueError('Unexpected input authority fields.')
        source = a.prove(record['source_reference'])
        report, report_proof = a.read(record['report_reference'])
        if report['source']['sha256'] != source['sha256']:
            raise ValueError('Original report/source association differs.')
        rhythm = report['analysis']['rhythm']
        if rhythm['status'] != 'estimated':
            raise ValueError('No original estimated pulse list is available.')
        reports.append(report)
        proofs.extend((source, report_proof))
    if len({p['path'] for p in proofs}) != 4:
        raise ValueError('Source and report authorities must be distinct.')
    report_buffers = [a.encoded(r) for r in reports]
    destination = Path(destination)
    parents_before = _directories(destination.parent)
    destination.mkdir()
    directories = _directories(destination)
    if directories[1:] != parents_before:
        raise ValueError('Output ancestors changed during exclusive creation.')
    decoder = native_decode if _decoder is None else _decoder
    gate = ReferenceGate()
    owned = []
    summaries = []
    complete = None
    original_complete_owner = None

    def reprove():
        if _directories(destination) != directories:
            raise ValueError('Original observation directory was replaced.')
        if a.encoded(records) != original_records or [a.encoded(r) for r in reports] != report_buffers:
            raise ValueError('Original input/report buffers changed.')
        a.verify(proofs + owned)

    try:
        for index, report in enumerate(reports):
            reprove()
            pcm = decoder(Path(proofs[index*2]['path']), gate)
            reprove()
            rhythm = report['analysis']['rhythm']
            observation = observe_pcm(pcm, reported_seconds=rhythm['beats_seconds'], reported_bpm=rhythm['bpm'])
            event_refs = []
            midpoint_refs = []
            for kind, rows, refs in [('event', observation['events'], event_refs),
                                     ('midpoint', observation['midpoints'], midpoint_refs)]:
                for event_index, value in enumerate(rows):
                    ref = a.publish(destination/f'{index}-{kind}-{event_index}.json', value)
                    owned.append(ref); refs.append(ref)
            summary = {key: value for key,value in observation.items() if key not in {'events','midpoints'}}
            summary.update(source_reference=proofs[index*2], report_reference=proofs[index*2+1],
                           event_references=event_refs, midpoint_references=midpoint_refs)
            ref = a.publish(destination/f'{index}-source-observation.json', summary)
            owned.append(ref); summaries.append(ref)
            reprove()
        index_ref = a.publish(destination/'observations.json', {
            'schema':'native-acoustic-location-pair-freeze-v1', 'status':'observations_saved_before_reference',
            'source_observations':summaries, 'sources':2, 'clock_activation':False,
            'all_events_and_midpoints_retained':True})
        owned.append(index_ref)
        reprove()
        gate._index = index_ref
        gate._open = True
        gate_index_buffer = a.encoded(index_ref)
        scored = score_after_freeze(gate) if score_after_freeze is not None else None
        reprove()
        complete = a.publish(destination/'result.json', {
            'schema':'native-acoustic-location-measurement-result-v1', 'status':'measurement_complete',
            'observation_reference':index_ref, 'scoring':scored, 'clock_activation':False,
            'metrical_unit':'unknown', 'phase_accuracy_claim':False})
        original_complete_owner = deepcopy(complete)
        complete_buffer = a.encoded(complete)
        owned.append(complete)
        if publication_observer is not None:
            publication_observer(deepcopy(complete))
        # Every callback precedes the final full original-leaf proof.
        reprove()
        if gate._open is not True or gate._index is not index_ref or a.encoded(index_ref) != gate_index_buffer:
            raise ValueError('Original reference gate changed during publication.')
        if a.encoded(complete) != complete_buffer:
            raise ValueError('Original completion reference changed during publication.')
        return complete
    except BaseException:
        if original_complete_owner is not None:
            a.remove_owned(original_complete_owner)
        raise
