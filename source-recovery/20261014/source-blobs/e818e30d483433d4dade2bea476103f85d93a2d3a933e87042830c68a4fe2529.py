"""Inactive natural saved-observation preparation; never a public release.

Uses the original completed separation and existing conditional pulse planner.
No inference, separation, render, native-clock claim or vocal certification.
"""
from contextlib import ExitStack
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat

from conditional_adapter import candidate_planning_inputs, digest
from residual_voice import encoded, parent_identity, ResidualVoiceSession

RATE = 44100
LAYOUT = ('drums_left','drums_right','bass_left','bass_right','other_left','other_right')
OBSERVATION_Q_SHA = '187dcd7665a4b4addc88bd07e47332acb63dc6417a8ecc8b40a7b114141dac39'


def entry_geometries(planning, index):
    """Retain every estimated eight-cycle option, then select earliest geometry.

    Selection is deterministic preparation scheduling, not a musical winner.
    Invalid/alignment-ambiguous options remain in planning; no 4/4 inference.
    """
    options = [deepcopy(row) for row in planning['counted_downbeat_alternatives']
               if row['source_index'] == index and row['observed_cycle_count'] == 8]
    eligible = []
    for row in options:
        if row['status'] != 'conditional_counted_downbeat_geometry':
            continue
        times = row['estimated_canonical_boundary_seconds']
        indices = row['original_detected_pulse_indices']
        counts = row['observed_pulse_intervals_per_cycle']
        if (len(times) != 9 or len(indices) != 9 or len(counts) != 8
                or any(a >= b for a,b in zip(times,times[1:]))
                or any(c <= 0 for c in counts) or times[0] < 0 or times[-1] > 30):
            raise ValueError('Complete original eight-cycle geometry required.')
        frames = [round(Fraction(str(t))*RATE) for t in times]
        if any(a >= b for a,b in zip(frames,frames[1:])):
            continue
        row['canonical_boundary_frames'] = frames
        row['boundary_quantization_frames'] = [float(Fraction(f)-Fraction(str(t))*RATE)
                                                for f,t in zip(frames,times)]
        row['clock_rule'] = 'round(decimal recorded seconds * 44100), no interpolation'
        eligible.append(row)
    eligible.sort(key=lambda row:(row['estimated_canonical_boundary_seconds'],
                                  row['downbeat_observation_indices']))
    return {'source_index':index,'all_eight_cycle_alternatives':options,
            'selected_geometry':eligible[0] if eligible else None,
            'selection_policy':'earliest complete aligned observed eight-cycle geometry only',
            'status':'conditional_geometry_selected' if eligible else 'abstained_no_complete_aligned_eight_cycle_geometry',
            'musical_entry_qualified':False,'meter_verified':False,'render_authorized':False}


class SavedEntryPreparation:
    """One fresh diagnostic context over two original sources; no model calls."""
    def __init__(self, branch_inputs, context, folder, *, observation_reference, qualification_reference):
        self.session = ResidualVoiceSession(branch_inputs, context, folder)
        self.started = False
        self.documents = []
        self.observations = self._read(observation_reference)
        q = self._read(qualification_reference)
        if (qualification_reference['sha256'] != OBSERVATION_Q_SHA
                or q['schema'] != 'natural-entry-diagnostic-actual-qualified-v1'
                or q['status'] != 'qualified_actual_eight_software_controls_and_four_model_observations_only'
                or q['counts']['model_observations_complete'] != 4
                or q['natural_acceptance'] is not False):
            raise ValueError('Exact earned original diagnostic observations required.')
        declared = q['original_cloud_records']['observations/natural-entry-observations.json']
        if any(observation_reference[k] != declared[k] for k in ('bytes','sha256')):
            raise ValueError('Transport metadata is not the original qualified observation body.')
        self.document_bytes = encoded(self.documents)
        self.planning = candidate_planning_inputs(deepcopy(self.observations), deepcopy(self.session.reports))
        self.planning_bytes = encoded(self.planning)
        self.outputs = []
        self.output_bytes = []
        for i in (0,1):
            beat, voice = self.observations['observations'][2*i:2*i+2]
            separation_ref = self.session.input_copy['pair'][i]['branches']['stems']['artifact_reference']
            if (beat['status'] != 'model_observations_only' or voice['status'] != 'residual_detector_observations_only'
                    or beat['lineage']['separation_reference'] != separation_ref
                    or voice['lineage']['separation_reference'] != separation_ref
                    or beat['lineage']['original_canonical_reference']['sha256'] != self.session.separations[i]['canonical_sha256']):
                raise ValueError('Saved observations belong to another original separation.')
        for path in (Path(__file__).resolve(),Path(__file__).with_name('conditional_adapter.py').resolve()):
            self.session.retain(path)
        self.final()

    def _read(self, reference):
        path = Path(reference['path']); self.session.retain(path, reference)
        if reference['bytes'] > 16*1024**2:
            raise ValueError('Saved metadata exceeds the existing 16MiB bound.')
        raw = path.read_bytes()
        if len(raw) != reference['bytes'] or hashlib.sha256(raw).hexdigest() != reference['sha256']:
            raise ValueError('Original saved diagnostic metadata changed.')
        self.session.prove_continuity(path,self.session.proofs[path])
        value = json.loads(raw,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        if not isinstance(value,dict): raise ValueError('Original metadata object required.')
        self.documents.append(value)
        return value

    def pure(self):
        self.session.pure()
        if (encoded(self.documents) != self.document_bytes or encoded(self.planning) != self.planning_bytes
                or [encoded(x) for x in self.outputs] != self.output_bytes):
            raise ValueError('Saved observations, planning or prepared output semantics changed.')

    def final(self):
        self.session.final(); self.pure()

    def _pack(self,index,geometry):
        import numpy as np
        import soundfile as sf
        separation = self.session.separations[index]
        stems = separation['stems']
        if [row['name'] for row in stems] != ['drums','bass','other','vocals']:
            # The original worker order is not an authority for channel layout.
            if sorted(row['name'] for row in stems) != ['bass','drums','other','vocals']:
                raise ValueError('Exact original four-stem membership required.')
        selected = [next(row for row in stems if row['name']==name) for name in ('drums','bass','other')]
        geometry_bytes=encoded(geometry)
        first,last = geometry['canonical_boundary_frames'][0],geometry['canonical_boundary_frames'][-1]
        for row in selected:
            if (row['frames'] != separation['canonical_frames'] or row['sample_rate_hz'] != RATE
                    or row['channels'] != 2 or row['time_origin_seconds'] != 0
                    or row['normalization_applied'] is not False or not 0<=first<last<=row['frames']):
                raise ValueError('Canonical stem clock/coverage/gain differs from original separation.')
            self.session.retain(row['path'],row)
        path = self.session.folder/f'entry-{index}-eight-observed-cycles-six-channel.wav'
        parents = parent_identity(path); owner = None
        try:
            self.session.guard(); self.pure()
            if encoded(geometry)!=geometry_bytes:raise ValueError('Selected original geometry changed.')
            with path.open('xb') as raw:
                s=os.fstat(raw.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink)
                leaf=path.lstat()
                if (not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or parent_identity(path)!=parents
                        or (leaf.st_dev,leaf.st_ino,leaf.st_mode,leaf.st_nlink)!=owner):
                    raise ValueError('Original component writer lost ownership.')
                with ExitStack() as stack:
                    readers=[stack.enter_context(sf.SoundFile(row['path'])) for row in selected]
                    if any((r.frames,r.samplerate,r.channels,r.subtype)!=(separation['canonical_frames'],RATE,2,'FLOAT') for r in readers):
                        raise ValueError('Original stem headers changed.')
                    for reader in readers:reader.seek(first)
                    writer=stack.enter_context(sf.SoundFile(raw,mode='w',samplerate=RATE,channels=6,format='WAV',subtype='FLOAT',closefd=False))
                    remaining=last-first
                    while remaining:
                        self.session.guard();self.pure()
                        if encoded(geometry)!=geometry_bytes:raise ValueError('Selected original geometry changed.')
                        count=min(16384,remaining)
                        blocks=[reader.read(count,dtype='float64',always_2d=True) for reader in readers]
                        if any(b.shape!=(count,2) or not np.isfinite(b).all() or np.max(np.abs(b))>1e6 for b in blocks):
                            raise ValueError('Incomplete or nonfinite original component block.')
                        writer.write(np.concatenate(blocks,axis=1));remaining-=count
                raw.flush();os.fsync(raw.fileno())
                s=os.fstat(raw.fileno());fd=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
                if fd[:4]!=owner:raise ValueError('Original component writer changed.')
            reference=self.session.retain(path)
            if self.session.proofs[path][0]!=fd or self.session.proofs[path][1]!=parents:
                raise ValueError('Published component asset differs from original writer.')
            with sf.SoundFile(path) as result:
                if (result.frames,result.samplerate,result.channels,result.subtype)!=(last-first,RATE,6,'FLOAT'):
                    raise ValueError('Prepared component header differs.')
            self.pure()
            return {'schema':'natural-eight-observed-cycle-component-entry-v1',
                'status':'prepared_conditional_geometry_only','source_index':index,
                'original_source':deepcopy(self.session.reports[index]['source']),
                'separation_reference':deepcopy(self.session.input_copy['pair'][index]['branches']['stems']['artifact_reference']),
                'component_sources':deepcopy(selected),'asset_reference':reference,'component_layout':list(LAYOUT),
                'canonical_start_frame':first,'canonical_end_frame':last,'frames':last-first,'sample_rate_hz':RATE,
                'geometry':deepcopy(geometry),'mixing_cycle_prefixes':{str(n):geometry['canonical_boundary_frames'][:n+1] for n in range(4,9)},
                'prepared_observed_cycle_count':8,'gain':1,'resampling':'none','normalization_applied':False,
                'original_native_timeline':deepcopy(self.session.original_voice[index]['source_timeline']),
                'native_to_canonical_mapping':{'status':'unqualified','conditional_rate_conversion_only':'native_frame = canonical_frame * native_rate / 44100; phase and container offset unknown',
                    'native_boundary_frames':None,'conditional_native_frame_estimates':[float(Fraction(f*self.session.original_voice[index]['source_timeline']['sample_rate_hz'],RATE)) for f in geometry['canonical_boundary_frames']],
                    'estimated_mapping_is_boundary_authority':False,'canonical_time_origin_seconds':0},
                'pre_entry_canonical_prefix_frames':[0,first],'prefix_consumption':'unresolved_not_removed_from_customer_plan',
                'residual_score_scope':'saved opening30s accompaniment observation, not a six-channel or selected-window absence test',
                'residual_observation_reference':deepcopy(self.observations['observations'][2*index+1]['voice_artifact']),
                'vocal_absence_certified':False,'wet_tail_authority':'unknown','musical_entry_qualified':False,'render_authorized':False}
        except BaseException as primary:
            try:
                if owner is not None and os.path.lexists(path):
                    s=path.lstat()
                    if ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink)==owner and parent_identity(path)==parents and not path.is_symlink()):
                        path.unlink()
            except BaseException as secondary:primary.add_note('Original component cleanup failed: '+repr(secondary))
            raise

    def run(self):
        from djai.automatic_analysis import _queue_publish
        if self.started:raise ValueError('No repeat diagnostic preparation.')
        self.started=True
        for index in (0,1):
            choice=entry_geometries(self.planning,index)
            entry=self._pack(index,choice['selected_geometry']) if choice['selected_geometry'] is not None else None
            value={'geometry_selection':choice,'prepared_entry':entry}
            self.outputs.append(value);self.output_bytes.append(encoded(value));self.final()
        result={'schema':'natural-pair-saved-entry-preparation-v1','status':'conditional_prepared_entries_and_planner_abstention',
                'source_entries':deepcopy(self.outputs),'candidate_selection_inputs':deepcopy(self.planning),
                'automatic_ranking':{'policy':'existing pulse residual / tempo Pareto rankings retained by family',
                    'selected_candidate':None,'abstention_reasons':deepcopy(self.planning['qualification_blockers'])},
                'new_worker_calls':0,'separation_repeated':False,'render_count':0,
                'entry_eligible':False,'production_activation':False,'render_authorized':False,
                'scope':'opening canonical30s observations and same-source components; no full customer completion',
                'original_deadline':self.session.context.deadline,'analysis_deadline':self.session.context.deadline-90}
        self.session.final_full();self.pure()
        path=self.session.folder/'prepared-natural-diagnostic.json';proof=None
        try:
            if len(encoded(result))>16*1024**2:raise ValueError('Full retained diagnostic result exceeds16MiB; no truncation.')
            proof=_queue_publish(path,result);self.session.proofs[path]=proof
            self.pure();self.session.terminal_continuity();return deepcopy(result)
        except BaseException as primary:
            try:
                if proof is not None and self.session.file_identity(path)==proof:path.unlink()
            except BaseException as secondary:primary.add_note('Original outcome cleanup failed: '+repr(secondary))
            raise
