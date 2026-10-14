"""Inactive developer controller; real child process and original canonical caps."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

if __package__ in (None,''):
    from types import ModuleType
    name='_original_source_local_tempo_controller'
    package=ModuleType(name);package.__path__=[str(Path(__file__).resolve().parent)]
    if name in sys.modules:raise ValueError('Controller private namespace occupied.')
    sys.modules[name]=package;__package__=name
from . import authority as a
SOURCE_PROOFS=a.verify_origin()
SOURCE_PROOF_BYTES=a.encoded(SOURCE_PROOFS)
from djai import mix_controller as base
from djai.mix_controller import _Cancelled,_read_json
from djai.audio import ROOT,_hidden
from djai.cache import atomic_json,file_hash
from djai.mix_execution import EXECUTION_POLICY
import psutil

TIMEOUT_SECONDS=base.TIMEOUT_SECONDS
MEMORY_MIB=base.MEMORY_MIB
AVAILABLE_FLOOR_MIB=base.AVAILABLE_FLOOR_MIB
TERMINAL={'complete_estimated_pulse_clock','unsupported','failed','cancelled'}


class LocalTempoController(base.MixController):
    def __init__(self,paths,*,duration_seconds,instructions=None,output_root):
        if len(paths)!=2:raise ValueError('This route retains exactly two original uploads.')
        from .grid_admission import admit_models
        self._grid_models,self._grid_proofs=admit_models()
        self._grid_buffer=a.encoded([self._grid_models,self._grid_proofs])
        super().__init__(paths,duration_seconds=duration_seconds,instructions=instructions,output_root=output_root)
        self._private_proofs=[];self._transport=None;self._output_owners=None
        self._state.update(candidate_scope='inactive_original_source_local_tempo',production_activation=False,
            musical_quality='unknown',meter='unknown',phrase='unknown',generated_intro=False)

    def _capture_provenance(self):
        a.verify(SOURCE_PROOFS)
        if a.encoded(SOURCE_PROOFS)!=SOURCE_PROOF_BYTES:raise ValueError('Loaded original source proof buffer changed.')
        super()._capture_provenance()
        if (not isinstance(self._sources,list) or len(self._sources)!=2
                or not isinstance(self._grid_models,list) or len(self._grid_models)!=2):
            raise ValueError('Both original uploads and ordered prepublished models are required.')
        for source,row in zip(self._sources,self._grid_models):
            model,_=a.read(row)
            identity=model['source_identity']
            if (not isinstance(source,dict) or set(source)!={'path','sha256','size'}
                    or not isinstance(identity,dict) or type(source['size']) is not int
                    or type(identity.get('bytes')) is not int or source['size']<=0
                    or source['size']!=identity['bytes'] or source['sha256']!=identity.get('sha256')):
                raise ValueError('Original uploads differ from the prepublished model sources.')
        self._private_proofs=deepcopy(SOURCE_PROOFS+self._grid_proofs)
        if a.encoded([self._grid_models,self._grid_proofs])!=self._grid_buffer:
            raise ValueError('Prepublished model admission buffer changed.')
        a.verify(SOURCE_PROOFS)
        # Bootstrap implementation authority is separate from exact114 inventory.
        archive=self.folder/'private-source';archive.mkdir()
        private=[]
        for index,row in enumerate(self._private_proofs):
            copy=archive/(str(index)+'-'+Path(row['path']).name)
            with Path(row['path']).open('rb') as source,copy.open('xb') as target:
                shutil.copyfileobj(source,target)
            saved=a.reference(copy)
            if (saved['bytes'],saved['sha256'])!=(row['bytes'],row['sha256']):
                raise ValueError('Private source archive differs from original.')
            private.extend((deepcopy(row),saved))
        self._private_proofs=private
        self._guard();a.verify(self._private_proofs)

    def _launch_extension(self):
        return {'mode':'actual_automatic_estimated_pulses','private_authorities':deepcopy(self._private_proofs),
            'grid_model_references':deepcopy(self._grid_models)}

    def _verify_provenance_files(self,*,resource_checks=False):
        if a.encoded(SOURCE_PROOFS)!=SOURCE_PROOF_BYTES:raise ValueError('Loaded original source proof buffer changed.')
        a.verify(SOURCE_PROOFS)
        if a.encoded([self._grid_models,self._grid_proofs])!=self._grid_buffer:
            raise ValueError('Prepublished model admission buffer changed.')
        a.verify(self._grid_proofs)
        super()._verify_provenance_files(resource_checks=resource_checks)
        if self._private_proofs:a.verify(self._private_proofs)
        if self._transport is not None:
            from .native_admission import verify_native_authority
            for ref in self._transport['core_result'].get('asset_references',[]):
                asset,_=a.read(ref);verify_native_authority(asset['native_runtime_authority'])

    def _progress(self):
        # The original controller's core schema is not reinterpreted as success.
        self._state['candidate_worker_active']=self._process is not None and self._process.poll() is None

    def _capture_terminal_owners(self):
        """Read a finished child's ownership before any resource/provenance callback.

        This is cleanup authority only, not acceptance of its result or evidence.
        Original stdout descriptor and matching owned receipt are required.
        """
        try:
            row=a.reference(Path(self._state['stdout_path']))
            if row['physical'][:4]!=self._stdout_owner['identity'] or row['physical'][-1]!=self._stdout_owner['parents']:
                return
            value,_=a.read(row);persisted,_=a.read(a.reference(self.worker_root/'transport-result.json'))
            if value!=persisted or value.get('schema')!='original-source-local-tempo-subprocess-worker-envelope-v1':return
            owners=value['original_publication_owners'];core=value['core_result'];folder=Path(core['manifest_path']).parent
            if (not folder.is_relative_to(self.worker_root) or folder.parent!=self.worker_root
                    or not folder.name.startswith('local-tempo-') or core['manifest_path']!=str(folder/'result.json')
                    or owners['manifest']['path']!=str(folder/'result.json')):return
            if owners['output'] and not Path(owners['output']['path']).is_relative_to(folder/'render'):return
            self._output_owners=deepcopy(owners)
        except (OSError,ValueError,KeyError,TypeError):pass

    def _result(self,returncode):
        stdout=a.reference(Path(self._state['stdout_path']))
        if (stdout['physical'][:4]!=self._stdout_owner['identity']
                or stdout['physical'][-1]!=self._stdout_owner['parents']):
            raise ValueError('Original controller stdout descriptor or ancestry changed.')
        value,stdout=a.read(stdout)
        receipt_path=self.worker_root/'transport-result.json'
        receipt=a.reference(receipt_path);persisted,receipt=a.read(receipt)
        if value!=persisted or value.get('schema')!='original-source-local-tempo-subprocess-worker-envelope-v1':
            raise ValueError('Original worker transport/stdout association differs.')
        owners=value['original_publication_owners'];core=value['core_result']
        owner_folder=Path(core['manifest_path']).parent
        if (owner_folder.parent!=self.worker_root or not owner_folder.name.startswith('local-tempo-')
                or core['manifest_path']!=str(owner_folder/'result.json')
                or owners['manifest']['path']!=core['manifest_path']
                or (owners['output'] and (not Path(owners['output']['path']).is_relative_to(owner_folder/'render')
                    or owners['output']['path']!=core.get('rendered',{}).get('path')))):
            raise ValueError('Original child cleanup authority escaped its immediate owned folder.')
        self._output_owners=deepcopy(owners)
        self._retain(stdout);self._retain(receipt)
        execution=value['execution'];launch=_read_json(Path(self._state['worker_launch_path']))
        for key in ('started_monotonic','deadline_monotonic','supervisor_pid','supervisor_birth'):
            if execution[key]!=launch['execution'][key]:raise ValueError('Worker reset original controller grant.')
        if (execution['supervisor_pid']!=os.getpid() or execution['worker_pid']!=self._process.pid
                or execution['worker_birth']!=self._root_birth or execution['worker_pid']==execution['supervisor_pid']
                or execution['production_source_count']!=116):
            raise ValueError('Worker/controller process identities or full source inventory differ.')
        if execution['launch_reference']['sha256']!=self._state['worker_launch_sha256']:
            raise ValueError('Worker lost its original launch reference.')
        if value['mode']!=launch['local_connection']['mode'] or value['production_activation'] is not False:
            raise ValueError('Worker changed its explicit evidence mode.')
        core=value['core_result'];core_ref=value['core_result_reference'];core_file,core_proof=a.read(core_ref)
        manifest=Path(core['manifest_path'])
        if (core_file!=core or not manifest.is_relative_to(self.worker_root) or manifest.name!='result.json'
                or core_ref['path']!=str(manifest) or core['status']!=value['status']
                or core.get('production_activation') is not False):
            raise ValueError('Owned core result differs from worker transport.')
        owner=self._output_owners['manifest']
        if a.encoded(a.prove(owner))!=a.encoded(core_proof):
            raise ValueError('Original core publication descriptor or ancestors changed.')
        self._verify_core(core,manifest)
        if (core['status']=='complete_estimated_pulse_clock' and returncode!=0):
            raise ValueError('Actual variable execution and worker return code differ.')
        if core['status']=='unsupported' and returncode!=2:raise ValueError('Unsupported worker exit differs.')
        if core['status'] not in {'unsupported','complete_estimated_pulse_clock'}:raise ValueError('Unexpected worker terminal state.')
        for row in (stdout,receipt,core_proof):self._retain(row)
        self._transport=deepcopy(value)
        self._set(worker_manifest_path=str(manifest),returncode=returncode)
        return core['status']

    def _bind(self,row,*,owned_root=None):
        path=Path(row['path'])
        if owned_root is not None and not path.is_relative_to(owned_root):raise ValueError('Private publication escaped core folder.')
        value,proof=a.read(row);self._retain(proof)
        return value

    def _retain(self,row):
        path=Path(row['path']);previous=self._pending_authorities.get(path)
        if previous is not None and a.encoded(previous)!=a.encoded(row):
            raise ValueError('Original parent transport authority changed; no rebaseline.')
        self._pending_authorities[path]=deepcopy(row)

    def _verify_core(self,core,folder_manifest):
        from djai.automatic_analysis import verify_dependency_closure
        from djai.contracts import validate_report
        from djai.performance_contract import verify_performance_execution
        from .clock_authority import rebuild_clock,verify_assets
        from .clock.word_projection import observe_local_words,require_safe
        from .reuse import load
        C=load();folder=folder_manifest.parent
        request=self._bind(core['request_reference'],owned_root=folder)
        if (C._digest({k:v for k,v in request.items() if k!='request_sha256'})!=request['request_sha256']
                or request['target_frames']!=round(self.duration_seconds*44100)
                or request['requested_duration_seconds']!=self.duration_seconds
                or request['instructions']['text']!=(self.instructions or '')
                or [t['source_path'] for t in request['tracks']]!=[str(p) for p in self.paths]):
            raise ValueError('Original two-source request changed.')
        maps=core['map_references'];closures=core['automatic_closures'];reports=[]
        if len(maps)!=2 or len(closures)!=2:raise ValueError('Original map/closure membership differs.')
        for ref,closure,source,track in zip(maps,closures,self._sources,request['tracks']):
            verify_dependency_closure(closure)
            if closure['source_sha256']!=source['sha256'] or track['source_sha256']!=source['sha256']:
                raise ValueError('Original upload/map closure differs.')
            for dependency in closure['dependencies']:
                if not self._automatic_dependency_allowed(dependency,folder):raise ValueError('Dependency escaped actual original closure.')
                self._retain(a.prove_automatic_dependency(dependency))
            report=self._bind(ref,owned_root=folder);validate_report(report)
            original=self._bind(next(d for d in closure['dependencies'] if d['role']=='automatic_map'),owned_root=folder)
            if report!=original or report['source']['sha256']!=source['sha256']:raise ValueError('Original automatic report changed.')
            reports.append(report)
        if core['status']=='unsupported':
            if 'rendered' in core or list(folder.rglob('mix.wav')):raise ValueError('Unsupported local clock published output.')
            if 'planning_reference' in core:
                clock=self._bind(core['planning_reference'],owned_root=folder)
                if clock['status']!='unsupported' or a.encoded(rebuild_clock(clock['clock_input_reference']))!=a.encoded(clock):
                    raise ValueError('Unsupported automatic clock changed.')
            return
        if core['qualification']!='estimated_pulse_technical_execution_only' or core['generated_intro'] is not False:
            raise ValueError('Local pulse execution was promoted to intro/musical qualification.')
        clock=self._bind(core['planning_reference'],owned_root=folder)
        if a.encoded(clock)!=a.encoded(rebuild_clock(clock['clock_input_reference'])):raise ValueError('Original clock changed.')
        assets=[self._bind(ref,owned_root=folder) for ref in core['asset_references']]
        if len(assets)!=2:raise ValueError('Prepared original membership differs.')
        expected_plan={'plan_schema_version':'scheduled-performance-plan-v1','sample_rate_hz':44100,
            'target_frames':request['target_frames'],'request_sha256':request['request_sha256'],
            'master_fade_in_frames':min(441,request['target_frames']//4),'master_fade_out_frames':min(4410,request['target_frames']//4),
            'tracks':[{'track_id':e['logical_track_id'],'source_path':asset['path'],'source_sha256':asset['sha256'],
                'source_start_seconds':0.,'tempo_multiplier':1.,'start_frame':e['output_start_frame'],
                'frames':e['output_end_frame']-e['output_start_frame']} for e,asset in zip(clock['prepared_events'],assets)],
            'transitions':[{**clock['transition'],'technique':'bass_exchange'}]}
        plan=self._bind(core['render_plan_reference'],owned_root=folder)
        if a.encoded(plan)!=a.encoded(expected_plan):raise ValueError('Actual prepared assets changed global render timeline.')
        observed=observe_local_words(request,reports,clock,master_fade_in_frames=plan['master_fade_in_frames'],master_fade_out_frames=plan['master_fade_out_frames'])
        words=self._bind(core['word_observation_reference'],owned_root=folder)
        if a.encoded(observed)!=a.encoded(words):raise ValueError('Original piecewise word record differs.')
        require_safe(observed);verify_assets(clock,assets,request=request,reports=reports,original_observation=words)
        rendered=core['rendered'];verify_performance_execution(plan,rendered)
        output=a.prove(rendered['original_output_owner']);self._retain(output)
        if (not Path(output['path']).is_relative_to(folder/'render') or output['sha256']!=rendered['output_sha256']
                or rendered['frames']!=request['target_frames'] or rendered['gain_application_count']!=1):
            raise ValueError('Published original output differs from exact request.')
        for asset in assets:
            self._retain(a.prove(asset['original_publication_owner']))
            for row in asset['retained_dependencies']:
                retained=a.reference(Path(row['path']))
                if C._buffer(C._stamp(Path(row['path'])))!=C._buffer(row['physical']):
                    raise ValueError('Original native dependency was replaced before parent retention.')
                a.prove(retained);self._retain(retained)
        import soundfile as sf
        header=sf.info(output['path'])
        if (header.frames,header.samplerate,header.channels,header.subtype)!=(request['target_frames'],44100,2,'FLOAT'):
            raise ValueError('Actual output header differs from exact frame target.')
        a.verify(list(self._pending_authorities.values()))

    def _publish_verified_complete(self):
        if self._result(self._state['returncode'])!='complete_estimated_pulse_clock':raise ValueError('No verified original-source local-tempo completion.')
        self._guard();self._verify_provenance_files();a.verify(list(self._pending_authorities.values()))
        rendered=self._transport['core_result']['rendered']
        self._set(status='complete_estimated_pulse_clock',stage='complete_estimated_pulse_clock',output_path=rendered['path'],
            output_sha256=rendered['output_sha256'],frames=rendered['frames'],sample_rate_hz=44100)
        started=time.monotonic();observed=self._clock()
        self._verify_provenance_files();a.verify(list(self._pending_authorities.values()))
        if observed+time.monotonic()-started>=self._started+600:raise TimeoutError('Original controller deadline expired during publication proof.')

    def _retract(self):
        if self._output_owners:a.remove_connection_owners(self._output_owners)
        for key in ('output_path','output_sha256','frames','sample_rate_hz'):self._state.pop(key,None)

    def _run(self):
        self._started = self._clock()
        final_status = None
        try:
            self._set(status='running', stage='preparing')
            self._capture_provenance()
            self._verify_provenance()
            python = Path(sys.executable)
            if python.name.lower() == 'pythonw.exe':
                python = python.with_name('python.exe')
            parent = psutil.Process(os.getpid())
            launch = {'launch_schema_version': '1.0', 'paths': [str(p) for p in self.paths],
                'duration_seconds': self.duration_seconds, 'instructions': self.instructions,
                'output_root': str(self.worker_root), 'execution': {
                'policy_version': EXECUTION_POLICY,
                'started_monotonic': self._started, 'deadline_monotonic': self._started+TIMEOUT_SECONDS,
                'memory_mib': MEMORY_MIB, 'available_floor_mib': AVAILABLE_FLOOR_MIB,
                'worker_root': str(self.worker_root), 'supervisor_pid': parent.pid,
                'supervisor_birth': parent.create_time(), 'source_identities': deepcopy(self._sources),
                'implementation': deepcopy(self._state['implementation'])}, 'local_connection':self._launch_extension()}
            # Freeze the original transport representation before publication.
            # Physical tuples become JSON arrays without changing their values,
            # original grant, source references or controller/worker identity.
            launch = json.loads(a.encoded(launch))
            launch_path = self.folder/'worker-launch.json'
            atomic_json(launch_path, launch)
            if _read_json(launch_path) != launch:
                raise ValueError('Private worker launch changed during publication.')
            launch_identity = file_hash(launch_path)
            self._set(worker_launch_path=str(launch_path), worker_launch_sha256=launch_identity)
            args = [str(python), '-B', str(a.HERE/'worker.py'), '--launch', str(launch_path), '--sha256', launch_identity]
            environment = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8',
                               OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
            self._guard()
            with Path(self._state['stdout_path']).open('wb') as out, Path(self._state['stderr_path']).open('wb') as err:
                self._stdout_owner={'identity':(os.fstat(out.fileno()).st_dev,os.fstat(out.fileno()).st_ino,os.fstat(out.fileno()).st_mode,os.fstat(out.fileno()).st_nlink),
                    'parents':a.physical(Path(self._state['stdout_path']))[-1]}
                self._process = subprocess.Popen(args, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
                                                 stdout=out, stderr=err, **_hidden())
                with self._lock:
                    self._state.update(cleanup_complete=False, cleanup_state='active')
                try:
                    self._root_birth = psutil.Process(self._process.pid).create_time()
                    self._owned[self._process.pid] = self._root_birth
                except psutil.NoSuchProcess:
                    if self._process.poll() is None:
                        raise RuntimeError('Cannot establish identity of the launched mix process.')
                self._set(cleanup_complete=False, cleanup_state='active')
                while self._process.poll() is None:
                    self._guard()
                    self._sample()
                    self._progress()
                    self._set()
                    self._cancel.wait(.2)
                returncode = self._process.poll()
                self._set(returncode=returncode)
            self._capture_terminal_owners()
            self._guard()
            self._sample()
            self._verify_provenance()
            final_status = self._result(returncode)
        except BaseException as error:
            final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
            self._set_safe(failed_at_stage=self._state['stage'], stage='stopping',
                           error={'type': type(error).__name__, 'message': str(error)[:2000]})
        finally:
            self._set_safe(stage='stopping')
            if self._process is not None:
                try:
                    self._stop_owned()
                    self._set_safe(cleanup_complete=True, cleanup_state='verified')
                except Exception as error:
                    final_status = 'failed'
                    self._set_safe(cleanup_complete=False, cleanup_state='incomplete',
                                   cleanup_error={'type': type(error).__name__, 'message': str(error)[:2000]})
            # A terminal snapshot lets the UI close or launch another job.
            # Publish it only after owned-process termination has finished.
            if self._state.get('persistence_error'):
                final_status = 'failed'
            if final_status == 'complete_estimated_pulse_clock':
                try:
                    self._guard()
                    self._sample()
                    final_status = self._result(self._state['returncode'])
                except BaseException as error:
                    final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
                    self._set_safe(error={'type': type(error).__name__, 'message': str(error)[:2000]})
            if final_status is not None:
                if final_status == 'complete_estimated_pulse_clock':
                    try:
                        self._publish_verified_complete()
                    except BaseException as error:
                        final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
                        with self._lock:
                            for name in ('output_path', 'output_sha256', 'frames', 'sample_rate_hz'):
                                self._state.pop(name, None)
                        self._set_safe(status=final_status, stage=final_status,
                                       error={'type': type(error).__name__, 'message': str(error)[:2000]})
                else:
                    self._set_safe(status=final_status, stage=final_status)
            else:
                self._set_safe()
            if final_status not in {'complete_estimated_pulse_clock','unsupported'}:self._retract()

    def public_result(self):
        state=self.snapshot()
        if state['status'] not in TERMINAL:raise RuntimeError('Private controller is not terminal.')
        if (state['status'] in {'unsupported','complete_estimated_pulse_clock'} and state.get('cleanup_complete') is True
                and self._transport is not None and not any(state.get(k) for k in ('error','cleanup_error','persistence_error'))):
            try:
                self._check_cancellation_deadline();observed=self._clock();proof_started=time.monotonic()
                self._verify_provenance_files();a.verify(list(self._pending_authorities.values()))
                if observed+time.monotonic()-proof_started>=self._started+600:
                    raise TimeoutError('Original controller grant expired during public-result proof.')
                return {'schema':'original-source-local-tempo-subprocess-controller-result-v1','status':state['status'],
                    'worker_envelope':deepcopy(self._transport),'controller_state':state,
                    'production_activation':False,'musical_quality':'unknown','meter':'unknown','phrase':'unknown','generated_intro':False}
            except BaseException as error:
                self._retract();self._set_safe(status='failed',stage='failed',error={'type':type(error).__name__,'message':str(error)[:2000]})
                state=self.snapshot()
        self._retract()
        return {'schema':'original-source-local-tempo-subprocess-controller-result-v1','status':state['status'],
            'controller_state':state,'accepted_render':None,'production_activation':False,'musical_quality':'unknown','meter':'unknown','phrase':'unknown','generated_intro':False}


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--request',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args();request_ref=a.reference(Path(args.request))
    if request_ref['sha256']!=args.sha256:raise ValueError('Controller request differs from argv digest.')
    request,proof=a.read(request_ref)
    if request.get('schema')!='original-source-local-tempo-subprocess-controller-request-v1':raise ValueError('Unknown internal request schema.')
    if set(request)-{'schema','paths','duration_seconds','instructions','output_root','cancel_path'}:
        raise ValueError('Original customer request contains unsupported provider/cue fields.')
    controller=LocalTempoController(request['paths'],duration_seconds=request['duration_seconds'],instructions=request.get('instructions'),
        output_root=request['output_root'])
    public_receipt=None
    controller.start()
    try:
        while controller._thread.is_alive():
            cancel=Path(request['cancel_path']) if request.get('cancel_path') else None
            if cancel and cancel.exists():controller.cancel()
            controller.join(.1)
        a.prove(proof);result=controller.public_result()
        public_receipt=a.publish(controller.folder/'public-result.json',result)
        if result['status'] in {'unsupported','complete_estimated_pulse_clock'}:
            controller._guard()
            observed=controller._clock();proof_started=time.monotonic()
            a.prove(proof);controller._verify_provenance_files();a.verify(list(controller._pending_authorities.values())+[public_receipt])
            if observed+time.monotonic()-proof_started>=controller._started+600:
                raise TimeoutError('Original grant expired during final controller publication proof.')
        else:
            # Failure publication does not re-enter an acceptance cancellation
            # guard or require provenance capture to have completed. It retains
            # only the original CLI, loaded source and owned receipt authority.
            a.prove(proof);a.verify(SOURCE_PROOFS+[public_receipt])
            if a.encoded(SOURCE_PROOFS)!=SOURCE_PROOF_BYTES:
                raise ValueError('Loaded original source proof buffer changed.')
        print(json.dumps(result,ensure_ascii=False,allow_nan=False))
        return 0 if result['status']=='complete_estimated_pulse_clock' else 2 if result['status']=='unsupported' else 1
    except BaseException as error:
        if public_receipt is not None:a.remove_owned(public_receipt)
        controller.cancel();controller.join();controller._retract()
        controller._set_safe(status='failed',stage='failed',error={'type':type(error).__name__,'message':str(error)[:2000]})
        try:
            a.publish(controller.folder/'public-failure.json',{'schema':'original-source-local-tempo-subprocess-controller-result-v1',
                'status':'failed','accepted_render':None,'controller_state':controller.snapshot(),'production_activation':False})
        except BaseException as secondary:error.add_note('Failure journal unavailable: '+str(secondary)[:1000])
        raise


if __name__=='__main__':
    raise SystemExit(main())
