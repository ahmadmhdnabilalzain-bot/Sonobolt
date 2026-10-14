"""Inactive opening-30s residual detector prototype; no absence/entry decision.

Called only inside the root-owned shared experiment. Imports numerical/project
modules only on construction/execution, never for source preparation. Reports
and separation are supplied once; there is no original analysis or separation
call in this module. The caller owns the enclosing process/resource guard.
"""
from copy import deepcopy
from contextlib import ExitStack
import json
import hashlib
import math
import os
from pathlib import Path
import stat
import time

RATE = 44100
FRAMES = 30 * RATE
POLICY = 'opening-accompaniment-voice-diagnostic-v1'
STEM_NAMES = ('drums', 'bass', 'other')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def parent_identity(path):
    rows=[]
    for p in Path(path).parents:
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or p.resolve(strict=True)!=p:
            raise ValueError('An original evidence parent is aliased or missing.')
        rows.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)


class ResidualVoiceSession:
    """Exactly two source reports; at most one residual inference per source.

    This is an experimental diagnostic API, not a public qualification gate.
    The shared coordinator records pending voice/beat obligations and passes
    their actual remaining count; it must not manufacture a fresh deadline.
    """
    def __init__(self, reports, closures, context, folder):
        from djai.mix_execution import ExecutionContext
        from djai.automatic_analysis import _queue_file_identity, verify_dependency_closure
        if not isinstance(context, ExecutionContext) or len(reports) != 2 or len(closures) != 2:
            raise ValueError('Two original reports/closures and the genuine caller context are required.')
        self.context, self.budget = context, context.analysis_budget()
        if (self.budget.reserve_render != 90 or self.budget.reserve_baseline != 10
                or self.budget.memory_mib != 3072 or context.available_floor_mib != 256):
            raise ValueError('Original analysis/render/resource policy changed.')
        self.identity = (context.started, context.deadline, context.clock, context._supervisor_guard,
                         context.memory_mib, context.available_floor_mib, context._launch,
                         self.budget.deadline, self.budget.clock, self.budget.supervisor_guard,
                         self.budget.reserve_render, self.budget.reserve_baseline, self.budget.memory_mib)
        self.launch_bytes = None if context._launch is None else (str(context._launch[0]),context._launch[1],encoded(context._launch[2]))
        self.inputs = (reports, closures)
        self.input_bytes = encoded(self.inputs)
        self.context_closures = encoded(context._closures)
        if encoded(closures) != self.context_closures:
            raise ValueError('Use exactly the two closures already retained by the original context.')
        self.reports, self.closures = deepcopy(reports), deepcopy(closures)
        self.proofs, self.prepared, self.attempted = {}, {}, set()
        self.prepared_originals, self.preparation_attempted = {}, set()
        self.file_identity = _queue_file_identity
        self.folder = Path(folder)
        if not self.folder.is_absolute() or self.folder.resolve() != self.folder:
            raise ValueError('Use a direct exclusive experiment directory.')
        self.folder.mkdir(exist_ok=False)
        self.folder_parents = parent_identity(self.folder/'uncreated-leaf')
        if context._launch is not None:
            launch_path,launch_sha,launch=context._launch
            self.retain(launch_path,{'sha256':launch_sha})
            implementation=launch['execution']['implementation']
            for row in implementation['source_inventory']:
                self.retain(row['path'],row)
                self.retain(row['archive_path'],{'sha256':row['sha256']})
            for prefix in ('controller','python','supervisor_python','ffmpeg','ffprobe'):
                self.retain(implementation[prefix+'_path'],{'sha256':implementation[prefix+'_sha256']})
            self.retain(implementation['controller_archive'],{'sha256':implementation['controller_sha256']})
        for report, closure in zip(self.reports, self.closures):
            verify_dependency_closure(closure)
            if closure['source_sha256'] != report['source']['sha256']:
                raise ValueError('Automatic closure belongs to another upload.')
            for row in closure['dependencies']:
                self.retain(row['path'], row)
            map_path = Path(closure['map_path'])
            if map_path.stat().st_size > 16*1024**2 or json.loads(map_path.read_bytes()) != report:
                raise ValueError('Original saved automatic report differs from supplied report.')
            original_voice=report['analysis'].get('dedicated_voice_activity')
            if (not isinstance(original_voice,dict) or original_voice.get('status')!='complete'
                    or original_voice.get('source_sha256')!=report['source']['sha256']
                    or not any(row.get('role')=='model_asset_dedicated_voice' for row in closure['dependencies'])):
                raise ValueError('Require original complete voice evidence and its retained offline model assets.')
            if report['source']['duration_seconds']<30:
                raise ValueError('This fixed diagnostic requires full30s original coverage.')
        if self.reports[0]['source']['sha256'] == self.reports[1]['source']['sha256']:
            raise ValueError('The fixed pair must retain two distinct originals.')
        self.guard()

    def retain(self, path, expected=None):
        path = Path(path)
        proof = self.file_identity(path)
        if expected is not None and (proof[2] != expected['sha256']
                or ('bytes' in expected and proof[0][4] != expected['bytes'])):
            raise ValueError('Declared original evidence bytes differ.')
        if path in self.proofs and self.proofs[path] != proof:
            raise ValueError('An original evidence owner was replaced.')
        self.proofs[path] = proof
        return {'path':str(path),'bytes':proof[0][4],'sha256':proof[2]}

    def pure(self, *, full=True):
        c,b = self.context,self.budget
        if (c.started,c.deadline,c.clock,c._supervisor_guard,c.memory_mib,c.available_floor_mib,c._launch,
                b.deadline,b.clock,b.supervisor_guard,b.reserve_render,b.reserve_baseline,b.memory_mib) != self.identity:
            raise ValueError('Original context or analysis deadline changed.')
        launch_bytes=None if c._launch is None else (str(c._launch[0]),c._launch[1],encoded(c._launch[2]))
        if launch_bytes!=self.launch_bytes:raise ValueError('Original launch semantics changed.')
        if encoded(self.inputs) != self.input_bytes or encoded((self.reports,self.closures)) != self.input_bytes:
            raise ValueError('Original report/closure semantics changed.')
        if encoded(c._closures)!=self.context_closures:
            raise ValueError('Original execution context closures changed.')
        if self.prepared != self.prepared_originals:
            raise ValueError('Prepared accompaniment lineage changed.')
        if parent_identity(self.folder/'uncreated-leaf') != self.folder_parents:
            raise ValueError('Original experiment directory changed.')
        for path, proof in self.proofs.items():
            if full:
                if self.file_identity(path) != proof:
                    raise ValueError('Original residual evidence bytes or physical identity changed.')
            else:
                s=path.lstat()
                original=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
                parents=parent_identity(path)
                if original!=proof[0] or parents!=proof[1] or path.is_symlink():
                    raise ValueError('Original residual evidence continuity changed after an observer.')

    def guard(self):
        self.context.guard()
        self.context.verify_dependencies()
        self.budget.guard_analysis()
        self.pure()

    def final(self):
        # Sample callback-capable clock first; all semantic/file proofs follow it.
        observed = self.budget.clock()
        started = time.monotonic()
        self.pure()
        elapsed = time.monotonic()-started
        if (isinstance(observed,bool) or not isinstance(observed,(int,float))
                or not math.isfinite(observed) or not math.isfinite(elapsed) or elapsed < 0
                or observed+elapsed >= self.identity[7]-90):
            raise TimeoutError('The original analysis allowance expired; render reserve remains intact.')

    def prepare(self, index):
        """One reusable exact FLOAT accompaniment sum, shared with beat/entry code."""
        import numpy as np
        import soundfile as sf
        if type(index) is not int or index not in (0,1) or index in self.preparation_attempted:
            raise ValueError('Prepare each admitted original exactly once.')
        self.preparation_attempted.add(index)
        self.guard()
        report = self.reports[index]
        separation = report['analysis'].get('sources')
        if (not isinstance(separation,dict) or separation.get('status') != 'complete'
                or separation.get('source_sha256') != report['source']['sha256']
                or type(separation.get('canonical_frames')) is not int
                or separation['canonical_frames'] < FRAMES):
            raise ValueError('Full same-source completed separation covering30s is required.')
        separation_ref=self.retain(separation['result_path'])
        if (separation_ref['bytes']>16*1024**2
                or json.loads(Path(separation_ref['path']).read_bytes())!=separation):
            raise ValueError('Saved original separation differs from supplied report.')
        rows = separation['stems']
        if len(rows) != 4 or {r['name'] for r in rows} != {'drums','bass','other','vocals'}:
            raise ValueError('Original four-stem membership required.')
        selected = [next(r for r in rows if r['name']==name) for name in STEM_NAMES]
        for row in selected:
            if (row['frames'] != separation['canonical_frames'] or row['sample_rate_hz'] != RATE
                    or row['channels'] != 2 or row['time_origin_seconds'] != 0
                    or row['normalization_applied'] is not False):
                raise ValueError('No stem shifting, resampling, independent gain or unequal coverage allowed.')
            self.retain(row['path'],row)
        path = self.folder/f'accompaniment-{index}-opening30.wav'
        ancestry=parent_identity(path)
        owner = None
        try:
            with path.open('xb') as raw:
                s=os.fstat(raw.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink)
                leaf=path.lstat()
                if (not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or parent_identity(path)!=ancestry
                        or (leaf.st_dev,leaf.st_ino,leaf.st_mode,leaf.st_nlink)!=owner):
                    raise ValueError('Accompaniment writer lost original path ownership.')
                with ExitStack() as stack:
                    inputs=[stack.enter_context(sf.SoundFile(r['path'])) for r in selected]
                    if any((x.frames,x.samplerate,x.channels,x.subtype)!=(separation['canonical_frames'],RATE,2,'FLOAT') for x in inputs):
                        raise ValueError('Stem native headers disagree with original separation.')
                    output=stack.enter_context(sf.SoundFile(raw,mode='w',samplerate=RATE,channels=2,
                        format='WAV',subtype='FLOAT',closefd=False))
                    for start in range(0,FRAMES,65536):
                        self.context.guard();self.budget.guard_analysis();self.pure(full=False)
                        count=min(65536,FRAMES-start)
                        blocks=[f.read(count,dtype='float64',always_2d=True) for f in inputs]
                        if any(x.shape!=(count,2) or not np.isfinite(x).all() for x in blocks):
                            raise ValueError('Incomplete/nonfinite accompaniment stem block.')
                        summed=np.asarray(blocks[0]+blocks[1]+blocks[2],dtype=np.float32)
                        if not np.isfinite(summed).all():raise ValueError('Nonfinite accompaniment sum.')
                        output.write(summed)
                raw.flush();os.fsync(raw.fileno())
                s=os.fstat(raw.fileno());fd=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)
                if fd[:4]!=owner:raise ValueError('Original accompaniment writer changed.')
            ref=self.retain(path)
            if self.proofs[path][0][:6]!=fd or self.proofs[path][1]!=ancestry:
                raise ValueError('Accompaniment path differs from original writer.')
            lineage={'schema':'source-bound-accompaniment-opening-v1','source':deepcopy(report['source']),
                'source_report_sha256':hashlib.sha256(encoded(report)).hexdigest(),
                'separation_source_sha256':separation['source_sha256'],
                'separation_reference':separation_ref,
                'stems':deepcopy(selected),'derivative':ref,'sample_rate_hz':RATE,'channels':2,
                'start_canonical_frame':0,'end_canonical_frame':FRAMES,
                'sum_rule':'float32(float64(drums)+float64(bass)+float64(other))',
                'gain':1,'resampling':'none','native_source_frame_equivalence':'not_asserted',
                'original_native_timeline':deepcopy(report['analysis']['dedicated_voice_activity']['source_timeline']),
                'canonical_interval_seconds':[0,30],
                'mapping_scope':'Separation canonical44100 frame clock starts0; original native frame identity/resampler phase not inferred.',
                'semantic_stem_isolation_verified':False,'vocal_absence_certified':False}
            self.prepared[index]=encoded(lineage)
            self.prepared_originals[index]=encoded(lineage)
            self.final()
            return deepcopy(lineage)
        except BaseException as primary:
            try:
                if owner is not None and os.path.lexists(path):
                    s=path.lstat()
                    if ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink)==owner
                            and parent_identity(path)==ancestry and not path.is_symlink()):path.unlink()
            except BaseException as secondary:
                primary.add_note('Owned accompaniment cleanup failed: '+str(secondary))
            raise

    def observe(self, index, *, pending_obligations):
        """One genuine residual inference; original mixture scores are reused only."""
        from djai.jobs import run_worker
        from djai.voice_activity_query import query_voice_activity
        from djai.automatic_analysis import _queue_publish
        if (type(index) is not int or index not in self.prepared or index in self.attempted or type(pending_obligations) is not int
                or not 1<=pending_obligations<=4):
            raise ValueError('Require one unattempted source and exact pending beat/voice obligation count.')
        self.attempted.add(index)
        self.guard()
        lineage=json.loads(self.prepared[index]);report=self.reports[index]
        allowance=self.budget.allowance(self.budget.deadline-90,pending_obligations)
        proof_started=time.monotonic()
        self.pure(full=False)
        allowance=max(0.,allowance-(time.monotonic()-proof_started))
        if allowance<5:
            self.final()
            return {'status':'deferred_budget','reason':'Existing5s voice startup floor unavailable',
                    'grant_seconds':allowance,'lineage':lineage,'vocal_absence_certified':False}
        artifact=run_worker(Path(lineage['derivative']['path']),self.folder/f'voice-{index}',
            module='djai.veracity_activity_worker',result_name='voice-activity.json',parameters={},
            timeout_seconds=allowance,memory_mib=3072)
        # Fatal worker failures propagate; no retry, score substitution or success fallback.
        artifact_ref=self.retain(artifact['result_path'])
        self.retain(artifact['canonical']['path'],artifact['canonical'])
        if artifact_ref['bytes']>16*1024**2 or json.loads(Path(artifact['result_path']).read_bytes())!=artifact:
            raise ValueError('Returned detector evidence differs from original saved result.')
        worker_folder=Path(artifact['result_path']).parent
        worker_records={leaf:self.retain(worker_folder/leaf) for leaf in ('job.json','job-status.json')}
        residual=query_voice_activity(artifact,source_sha256=lineage['derivative']['sha256'],start_seconds=0,end_seconds=30)
        original=report['analysis'].get('dedicated_voice_activity')
        original_query=None
        if original is not None:
            original_query=query_voice_activity(original,source_sha256=report['source']['sha256'],start_seconds=0,end_seconds=30)
            if original['model']!=artifact['model']:raise ValueError('Original/residual detector model differs.')
        count=artifact['frame_count'];frames=artifact['canonical']['frames']
        boundary={'raw_nominal_support_canonical_samples':[-18467,18466],
            'smoothed_nominal_support_canonical_samples':[-27287,26971],
            'artificial_crop_end_affected_smoothed_indices':[k for k in range(count) if k*315+26971>=frames],
            'start_is_original_recording_edge':True,'end_is_artificial_crop':True,
            'resampler_support_calibrated':False,'frame_bins_are_vocal_intervals':False}
        result={'schema':POLICY,'status':'residual_detector_observations_only','lineage':lineage,
            'voice_artifact':artifact_ref,'residual_query':residual,'original_mixture_query':original_query,
            'worker_records':worker_records,
            'context_boundary':boundary,'grant_seconds':allowance,'pending_obligations_at_grant':pending_obligations,
            'comparison_scope':'Original mixture had full recording context; residual has an artificial30s edge and separate canonical downmix/resampling. Score differences are descriptive, not a causal leakage measurement.',
            'worker_resources':deepcopy(artifact['resources']),'original_deadline':self.identity[1],
            'analysis_deadline':self.identity[1]-90,'vocal_absence_certified':False,
            'entry_eligible':False,'arabic_accuracy_verified':False,'production_activation':False}
        output=self.folder/f'residual-observation-{index}.json';proof=None
        try:
            self.guard()
            proof=_queue_publish(output,result)
            self.proofs[output]=proof
            self.final()
            return result
        except BaseException as primary:
            try:
                if proof is not None and self.file_identity(output)==proof:output.unlink()
            except BaseException as secondary:
                primary.add_note('Owned observation cleanup failed: '+str(secondary))
            raise
