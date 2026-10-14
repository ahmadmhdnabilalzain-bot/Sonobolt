"""Distinct natural admission over shared component, timemap and PCM kernels.

This module performs no analysis twice and accepts no caller-qualified flag.
The decision is compiled from original reports and the protected application
catalogue. Current empty calibration releases refuse before preparing/rendering.
"""
from copy import deepcopy
from pathlib import Path
import math
import time
from . import intro_contract as C, authority as a
from . import component_deck as D
from importlib import import_module
R = import_module(__package__ + '.render_set')
from .decision_authority import unique_original_proofs
from .natural_render_contract import compile_render_contract


class _NaturalDecision:
    def __init__(self, request, reports, entries, program, catalogue_reference):
        self.contract = compile_render_contract(request, reports, entries, program,
            application_catalogue_reference=catalogue_reference)
        if self.contract['status'] != 'planned_natural_contract':
            raise ValueError('Natural roles are not admitted by application calibration.')
        self.clock = {**deepcopy(program), 'status':'planned_natural_contract',
                      'retained_dependencies':deepcopy(self.contract['retained_dependencies'])}
        self._sealed = C._buffer([self.contract,self.clock])
        self._bindings = (compile_render_contract,C._verify,C._buffer)
    def require_clock(self, clock):
        if (self._bindings != (compile_render_contract,C._verify,C._buffer)
                or C._buffer([self.contract,self.clock]) != self._sealed
                or C._buffer(clock) != C._buffer(self.clock)):
            raise ValueError('Original natural decision or program changed.')
        C._verify(unique_original_proofs(self.contract['retained_dependencies']))
        return deepcopy(self.contract['retained_dependencies'])
    def require_event(self, event):
        self.require_clock(self.clock)
        matched=[e for e in self.clock['prepared_events'] if e['event_id']==event.get('event_id')]
        if len(matched)!=1 or C._buffer(matched[0])!=C._buffer(event):
            raise ValueError('Natural event is not the original admitted program.')
        return deepcopy(self.contract['retained_dependencies'])


def require_natural_decision(value):
    if type(value) is not _NaturalDecision:
        raise ValueError('Original compiled natural decision required.')
    value.require_clock(value.clock)
    return value


def prepare_natural_components(entry, destination, closure):
    """Reuse genuine aligned full-source separation; no TEST manifest or sum."""
    from djai.automatic_analysis import verify_dependency_closure
    verify_dependency_closure(closure)
    original=C._buffer([entry,closure])
    ref=entry['separation_reference']; separation,proof=C._read(ref)
    if (separation.get('status')!='complete'
            or separation.get('source_sha256')!=entry['source_reference']['sha256']
            or closure['source_sha256']!=entry['source_reference']['sha256']):
        raise ValueError('Separation belongs to another original source.')
    by_path={r['path']:r for r in closure['dependencies']}
    if ref['path'] not in by_path or any(by_path[ref['path']][k]!=ref[k] for k in ('bytes','sha256')):
        raise ValueError('Separation is not in the original automatic closure.')
    endpoints=entry['canonical_boundary_frames']; first,last=endpoints[0],endpoints[-1]
    C._integer(first,'prepared source start',0); C._integer(last,'prepared source end',first+1,separation['canonical_frames'])
    proofs=[proof]; rows=[]
    # Retain the excluded vocal stem too; energy is never absence authority.
    stems=separation['stems']
    if len(stems)!=4 or {r['name'] for r in stems}!={'drums','bass','other','vocals'}:
        raise ValueError('Complete original four-stem separation required.')
    for stem in stems:
        dep=by_path.get(stem['path'])
        if (dep is None or dep['sha256']!=stem['sha256']
                or stem['frames']!=separation['canonical_frames']
                or stem['sample_rate_hz']!=D.RATE or stem['channels']!=2
                or stem['time_origin_seconds']!=0 or type(stem['time_origin_seconds']) is bool
                or stem['normalization_applied'] is not False):
            raise ValueError('Original separation alignment or closure differs.')
        row={**deepcopy(stem),'bytes':dep['bytes'],'source_start_frame':first,'source_end_frame':last}
        proofs.append(C._source(row))
        if stem['name']!='vocals': rows.append(row)
    rows.sort(key=lambda row:['drums','bass','other'].index(row['name']))
    verify_dependency_closure(closure)
    if C._buffer([entry,closure])!=original:
        raise ValueError('Natural separation/selected entry changed.')
    window={'source_start_frame':first,'source_end_frame':last,
            'canonical_boundary_frames':deepcopy(endpoints)}
    window['window_sha256']=C._digest(window)
    packed=D._pack_components(entry,destination,generated={'window':window},rows=rows,
        proofs=proofs+[C._code_proof()],publication_schema='natural-component-pack-v1',
        publication_status='complete_aligned_components',lineage_reference=ref,
        vocal_quality_status='excluded_separated_component_not_absence')
    verify_dependency_closure(closure)
    return packed


def prepare_natural_clock_asset(source, destination, *, event, backend_reference, decision):
    decision=require_natural_decision(decision)
    started=D.NATIVE_CLOCK(); allowance=C._number(backend_reference['execution_budget_seconds'],'original remaining allowance',1e-12,600)
    original=C._buffer([source,event,backend_reference])
    source_proof=C._source(source)
    proofs=decision.require_event(event)+[C._code_proof(),source_proof,C._proof(backend_reference)]
    if (backend_reference['path']!='/usr/bin/rubberband' or backend_reference['sha256']!=D.BACKEND_SHA256
            or backend_reference.get('version')!='3.1.2'
            or backend_reference.get('version_output_sha256')!=D.VERSION_SHA256
            or backend_reference.get('help_output_sha256')!=D.HELP_SHA256
            or backend_reference.get('capability')!='rubberband_offline_timemap'):
        raise ValueError('Natural clock backend differs from the admitted native executable.')
    if source!=event['source_reference'] or source['sample_rate_hz']!=D.RATE:
        raise ValueError('Natural event source differs from its original program.')
    if event['asset_kind']=='generated_intro':
        manifest,mproof=C._read(source['component_manifest_reference']); proofs.append(mproof)
        if (manifest.get('schema')!='natural-component-pack-v1'
                or manifest.get('status')!='complete_aligned_components'
                or manifest.get('channel_layout')!=D.COMPONENT_LAYOUT
                or manifest.get('normalization_applied') is not False
                or source['channels']!=6
                or any(manifest[k]!=source[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels'))):
            raise ValueError('Natural component publication/lineage differs.')
        proofs+=deepcopy(manifest['retained_dependencies'])
    elif source['channels']!=2:
        raise ValueError('Original natural source must be stereo.')
    knots=event['source_to_output_keyframes']
    C._integer(knots[0]['source_frame'],'source start',0,source['frames'])
    C._integer(knots[-1]['source_frame'],'source end',knots[0]['source_frame']+1,source['frames'])
    C._verify(unique_original_proofs(proofs))
    if D.NATIVE_CLOCK()>=started+allowance: raise TimeoutError('Original natural allowance expired during admission.')
    return D._execute_clock_asset(source,destination,event=event,backend_reference=backend_reference,
        source_proof=source_proof,proofs=unique_original_proofs(proofs),
        deadline=started+allowance,original=original)


def render_natural_set(decision, assets, destination):
    decision=require_natural_decision(decision); clock=deepcopy(decision.clock)
    proofs=R._verify_assets(clock,assets)
    decision.require_clock(clock)
    return R._render_verified(clock,assets,destination,proofs=proofs,
        completion_status='complete_natural_set',limitations=[
            'Musical roles are calibrated estimates within explicit applicability, not universal truth.',
            'Natural waveform, selection and customer acceptance require independent connected evaluation.'])


class NaturalCompletion:
    def __init__(self,result,request,reports,context,decision,proofs,owner):
        self._bytes=C._buffer([result,request,reports]); self._proofs=deepcopy(proofs)
        self._context=(context.started,context.deadline,context.clock,context._supervisor_guard,
                       context.memory_mib,context.available_floor_mib,context._launch)
        self.decision=decision; self.owner=deepcopy(owner)
        self._component_proofs=unique_original_proofs(result['rendered']['retained_dependencies'])
        self._proof_bytes=C._buffer([self._proofs,self._component_proofs,self.owner])
    def retract_owned_output(self): a.remove_owned(self.owner)
    def verify(self,result,request,reports,context):
        identity=lambda:(context.started,context.deadline,context.clock,context._supervisor_guard,
                         context.memory_mib,context.available_floor_mib,context._launch)
        if identity()!=self._context: raise ValueError('Natural whole-job grant changed.')
        observed=context.clock(); started=time.monotonic()
        if type(observed) not in (int,float) or not math.isfinite(observed): raise ValueError('Invalid original final clock.')
        if identity()!=self._context or C._buffer([result,request,reports])!=self._bytes:
            raise ValueError('Original natural completion changed after clock callback.')
        context.verify_dependencies(); self.decision.require_clock(self.decision.clock)
        if C._buffer([self._proofs,self._component_proofs,self.owner])!=self._proof_bytes:
            raise ValueError('Original natural completion proof buffers changed.')
        a.verify(self._proofs); C._verify(self._component_proofs)
        elapsed=time.monotonic()-started
        if identity()!=self._context or elapsed<0 or observed+elapsed>=context.deadline:
            raise TimeoutError('Original natural deadline expired during final proof.')


def execute_from_reports(request,reports,closures,folder,context,compiled,*,guard,publish):
    """Every first/incoming asset once, original inherited deadline, one render."""
    decision=_NaturalDecision(request,reports,compiled['source_entries'],compiled['program'],
                              compiled['application_catalogue_reference'])
    clock=decision.clock; guard()
    rendered=render_natural_set(decision,prepare_all_events(decision,compiled,closures,folder,context,guard),folder.parent/'render'/'mix.wav')
    owner=deepcopy(rendered['original_output_owner'])
    result={'schema':'prepared-natural-set-execution-v1','status':'complete_natural_set',
            'rendered':rendered,'planning':deepcopy(decision.contract),'completed_analyses':len(reports),
            'prepared_entry_count':len(request['tracks']),'map_references':deepcopy(compiled['map_references']),
            'estimated_quality_not_guaranteed_truth':True,'production_activation':False}
    try:
        output_proof=a.reference(Path(rendered['path']))
        if output_proof['physical'][:4]!=tuple(owner['identity']) or C._buffer(output_proof['physical'][-1])!=C._buffer(owner['parents']):
            raise ValueError('Original natural master owner changed before publication.')
        guard()
        receipt=publish(folder/'natural-result.json',result); result['result_reference']=receipt
        completion=NaturalCompletion(result,request,reports,context,decision,[output_proof,a.prove(receipt)],owner)
        completion.verify(result,request,reports,context)
        return result,completion
    except BaseException:
        if 'receipt' in locals():a.remove_owned(receipt)
        a.remove_owned(owner); raise


def prepare_all_events(decision,compiled,closures,folder,context,guard):
    # Prepared entries already belong to the admitted program. Recreating a
    # different derivative here would invalidate residual method input hashes.
    entries=compiled['source_entries']; prepared={}
    for entry,closure in zip(entries,closures):
        guard()
        from djai.automatic_analysis import verify_dependency_closure
        verify_dependency_closure(closure)
        source=entry['prepared_asset_reference']; C._source(source)
        manifest,proof=C._read(source['component_manifest_reference'])
        if manifest['lineage_reference']!=entry['separation_reference']:
            raise ValueError('Prepared entry belongs to another original separation.')
        C._verify([proof]+unique_original_proofs(manifest['retained_dependencies']))
        prepared[entry['track_id']]=source
    assets=[]
    for index,event in enumerate(decision.clock['prepared_events']):
        guard(); backend=deepcopy(compiled['backend_reference'])
        remaining=context.deadline-context.clock()
        if not math.isfinite(remaining) or remaining<=0:raise TimeoutError('Original natural whole-job allowance expired.')
        backend['execution_budget_seconds']=min(600.,remaining)
        source=event['source_reference']
        if event['asset_kind']=='generated_intro' and source!=prepared[event['logical_track_id']]:
            raise ValueError('Copied occurrence differs from original prepared entry.')
        asset=prepare_natural_clock_asset(source,folder/('natural-event-'+str(index)+'.wav'),
            event=event,backend_reference=backend,decision=decision)
        guard(); assets.append(asset)
    return assets


def verify_public_receipt(prepared,request,reports,closures,*,owned_root):
    """Parent-side natural schema/decision/master checks after genuine worker."""
    root=Path(owned_root)
    if (prepared.get('schema')!='prepared-natural-set-execution-v1'
            or prepared.get('status')!='complete_natural_set'
            or prepared.get('completed_analyses')!=len(request['tracks'])
            or len(reports)!=len(request['tracks']) or len(closures)!=len(reports)):
        raise ValueError('Incomplete natural original-report coverage.')
    receipt=a.prove(prepared['result_reference'])
    if not Path(receipt['path']).is_relative_to(root):raise ValueError('Natural receipt escaped original worker root.')
    saved,_=a.read(receipt)
    if C._buffer(saved)!=C._buffer({k:v for k,v in prepared.items() if k!='result_reference'}):
        raise ValueError('Natural original receipt differs from worker result.')
    from djai.automatic_analysis import verify_dependency_closure
    original_transport=[]
    for closure in closures:
        verify_dependency_closure(closure)
        original_transport += [a.prove_automatic_dependency(row) for row in closure['dependencies']]
    contract=prepared['planning']
    decision=_NaturalDecision(request,reports,contract['source_entries'],contract['program'],
                              contract['application_catalogue_reference'])
    if C._buffer(decision.contract)!=C._buffer(contract):raise ValueError('Natural compiled result differs from original application decision.')
    rendered=prepared['rendered']
    if (rendered['status']!='complete_natural_set' or rendered['clock_sha256']!=C._digest(decision.clock)
            or rendered['frames']!=request['target_frames'] or rendered['channels']!=2
            or rendered['sample_rate_hz']!=44100 or not Path(rendered['path']).is_relative_to(root)):
        raise ValueError('Natural master/program exact output differs.')
    R._verify_assets(decision.clock,rendered['assets'])
    C._verify(unique_original_proofs(rendered['retained_dependencies']))
    C._source(rendered)
    a.verify(original_transport+[receipt])
    return {Path(row['path']):row['sha256'] for row in original_transport+[receipt]+rendered['retained_dependencies']}
