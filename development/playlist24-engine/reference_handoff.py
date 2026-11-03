"""Reference-based pre-master outro checks; no meter, model or taste claim."""
import hashlib
import json
import math

import numpy as np

POLICY='source_bound_observed_grid_handoff_v1_candidate'
EPSILON=float(np.finfo(np.float32).eps)
ROUNDING_MULTIPLIER=16.
ENERGY_FLOOR_DB=-3.


class Unsupported(ValueError):
    pass


def _pcm(value):
    if (not isinstance(value,np.ndarray) or value.dtype!=np.float32 or value.ndim!=2
            or value.shape[1]!=2 or not len(value) or not np.isfinite(value).all()
            or np.max(np.abs(value))>1e6):
        raise Unsupported('invalid_native_FLOAT32_stereo_PCM')


def _identity(value):
    return {'frames':len(value),'channels':2,'dtype':'FLOAT32',
        'PCM_sha256':hashlib.sha256(np.asarray(value,dtype='<f4').tobytes()).hexdigest()}


def _anchors(values,frames):
    if (not isinstance(values,(list,tuple)) or len(values)<2
            or any(type(x) is not int or not 0<=x<=frames for x in values)
            or any(b<=a for a,b in zip(values,values[1:]))):
        raise Unsupported('invalid_supplied_observed_downbeats')
    return list(values)


def _difference(actual,expected,magnitude,origin=0):
    error=np.abs(actual.astype(np.float64)-expected.astype(np.float64))
    bound=ROUNDING_MULTIPLIER*EPSILON*np.maximum(1.,magnitude)
    bad=np.any(error>bound,axis=1)
    indices=np.flatnonzero(bad)
    return {'matched':not bool(len(indices)),'mismatched_frames':int(len(indices)),
        'first_mismatched_frame':origin+int(indices[0]) if len(indices) else None,
        'maximum_absolute_error':float(np.max(error,initial=0.)),
        'maximum_error_to_numeric_bound':float(np.max(error/bound,initial=0.)),
        'numeric_bound_method':'16_FLOAT32_epsilon_times_max1_sum_participating_absolute_components'}


def _energy(value):
    squares=np.sum(value.astype(np.float64)**2,axis=0)
    return {'frames':len(value),'per_channel_sum_squares':squares.tolist(),
        'RMS':math.sqrt(float(np.sum(squares))/(len(value)*2)) if len(value) else None}


def _reference(source,vocals,bed,effect,entry,previous,end_fade):
    width=entry-previous;end=entry+len(bed)
    outgoing=(source[previous:entry].astype(np.float64)-vocals[previous:entry].astype(np.float64))
    incoming=bed[np.arange(-width,0)%len(bed)].astype(np.float64)
    phase=np.linspace(0.,np.pi/2,width)
    out_gain,in_gain=np.cos(phase)**2,np.sin(phase)**2
    out_gain[0],out_gain[-1],in_gain[0],in_gain[-1]=1.,0.,0.,1.
    dry=outgoing*out_gain[:,None]+incoming*in_gain[:,None]
    voice=vocals[previous:entry].astype(np.float64)
    wet=dry+voice+effect.astype(np.float64)
    result=np.empty((end,2),np.float32);scale=np.empty((end,2),np.float64)
    result[:previous]=source[:previous];scale[:previous]=np.abs(source[:previous])
    result[previous:entry]=wet.astype(np.float32)
    scale[previous:entry]=(np.abs(outgoing*out_gain[:,None])+np.abs(incoming*in_gain[:,None])
        +np.abs(voice)+np.abs(effect.astype(np.float64)))
    post=bed.astype(np.float64);post_scale=np.abs(post)
    overlap=len(source)-entry
    post[:overlap]+=vocals[entry:].astype(np.float64)
    post_scale[:overlap]+=np.abs(vocals[entry:].astype(np.float64))
    if end_fade:
        gain=np.cos(np.linspace(0.,np.pi/2,end_fade))**2;gain[-1]=0.
        # Match the producer's intentional FLOAT32 write before the ending fade.
        post=post.astype(np.float32).astype(np.float64)
        post[-end_fade:]*=gain[:,None];post_scale[-end_fade:]*=gain[:,None]
    result[entry:]=post.astype(np.float32);scale[entry:]=post_scale
    return result,scale,{'outgoing':outgoing,'incoming':incoming,'dry':dry,'voice':voice,
        'weighted_outgoing':outgoing*out_gain[:,None],'weighted_incoming':incoming*in_gain[:,None]}


def review_outro(source,vocals,bed,actual_outro,effect,rate,*,entry_frame,
        previous_bar_frame,observed_downbeats_frames,bed_bar_offsets_frames,end_fade_frames=4410,
        original_bed=None,generated_outro_gain=None):
    """Check declared component construction, not quality of musical decisions.

    Supplied observed anchors/donor offsets remain caller-bound estimates. The
    actual output uses source time and must be measured before global mastering.
    """
    result={'policy':POLICY,'policy_version':1,'status':'unsupported_reference_engineering_contract',
        'accepted':False,'reasons':[],'musical_acceptance':False,'professional_qualified':False,
        'legacy_M_S':{'advisory':True,'observations':None,'old_status':None,'meter_called':False},
        'mastering':{'assessed':False,'input_domain':'before_one_final_global_gain'},
        'limitations':['Reference equality does not establish a tasteful or correct musical reference.',
            'Saved vocal preservation is a declared component identity, not pure-vocal or word verification.',
            'The full-bar energy floor is a project heuristic, not an EBU or production standard.']}
    try:
        arrays={'source':source,'vocals':vocals,'bed':bed,'actual_outro':actual_outro,'effect':effect}
        for value in arrays.values():_pcm(value)
        if original_bed is not None or generated_outro_gain is not None:
            if original_bed is None or generated_outro_gain is None:
                raise Unsupported('generated_outro_gain_requires_original_bed_and_spec')
            spec=generated_outro_gain
            if (type(spec) is not dict or set(spec)!={'policy','gain_db'}
                    or spec['policy']!='generated_outro_copy_gain_v1'
                    or type(spec['gain_db']) not in (int,float)
                    or not 0<=spec['gain_db']<=12 or not math.isfinite(spec['gain_db'])):
                raise Unsupported('generated_outro_gain_invalid')
            _pcm(original_bed)
            factor=10**(spec['gain_db']/20)
            expected_bed=(original_bed.astype(np.float64)*factor).astype(np.float32)
            if original_bed.shape!=bed.shape or not np.array_equal(bed,expected_bed):
                raise Unsupported('generated_outro_bed_transform_mismatch')
            arrays['original_bed']=original_bed
            result['generated_outro_gain']={'policy':spec['policy'],'gain_db':spec['gain_db'],
                'gain_linear':factor,'original_bed_identity':_identity(original_bed),
                'gained_bed_identity':_identity(bed),'exact_stereo_linked_transform':True,
                'maximum_gain_db_engineering_bound':12.,'source_body_gain_before_global':1.,
                'saved_vocal_gain_before_global':1.,'intro_bed_and_FX_modified':False,
                'one_final_uniform_master_required':True,'automatic_selection':False}
        result['identities']={name:_identity(value) for name,value in arrays.items()}
        n=len(source);entry=entry_frame;previous=previous_bar_frame
        if (source.shape!=vocals.shape or type(rate) is not int or not 8000<=rate<=192000
                or type(entry) is not int or type(previous) is not int or not 0<=previous<entry<n):
            raise Unsupported('invalid_source_clock_or_component_geometry')
        anchors=_anchors(observed_downbeats_frames,n)
        if entry not in anchors or anchors.index(entry)==0 or anchors[anchors.index(entry)-1]!=previous:
            raise Unsupported('entry_must_follow_consecutive_observed_bar')
        offsets=bed_bar_offsets_frames
        if (not isinstance(offsets,(list,tuple)) or len(offsets)!=9 or offsets[0]!=0
                or offsets[-1]!=len(bed) or any(type(x) is not int for x in offsets)
                or any(b<=a for a,b in zip(offsets,offsets[1:]))):
            raise Unsupported('exact_eight_bar_bed_offsets_required')
        widths=np.diff(offsets);width=entry-previous;end=entry+len(bed)
        if (width<2 or width>len(bed) or effect.shape!=(width,2) or len(actual_outro)!=end
                or n>end or np.max(np.abs(widths/np.median(widths)-1))>.03
                or abs(width/float(np.median(widths))-1)>.03):
            raise Unsupported('observed_bar_bed_or_full_tail_geometry_mismatch')
        if type(end_fade_frames) is not int or not 0<=end_fade_frames<=end-n:
            raise Unsupported('endfade_must_be_entirely_after_original_EOF')
        if np.any(effect[[0,-1]]):raise Unsupported('effect_endpoints_must_be_zero')
        result['clock']={'sample_rate_hz':rate,'entry_frame':entry,'previous_bar_frame':previous,
            'source_frames':n,'output_frames':end,'observed_downbeats_frames':anchors,
            'bed_bar_offsets_frames':list(offsets),'grid_status':'supplied_estimated_not_reverified',
            'grid_and_offsets_sha256':hashlib.sha256(json.dumps([rate,anchors,list(offsets)],separators=(',',':')).encode()).hexdigest()}
        if 'generated_outro_gain' in result:
            result['generated_outro_gain']['bed_bar_offsets_frames']=list(offsets)
            result['generated_outro_gain']['reviewed_generated_range_frames']=[previous,end]
        reference,magnitude,parts=_reference(source,vocals,bed,effect,entry,previous,end_fade_frames)
        full=_difference(actual_outro,reference,magnitude)
        regions={name:_difference(actual_outro[a:b],reference[a:b],magnitude[a:b],a)
            for name,a,b in (('prefix',0,previous),('transition',previous,entry),
                ('post_entry',entry,end),('retained_vocal_tail',previous,n))}
        result['reference_PCM_sha256']=_identity(reference)['PCM_sha256']
        result['preservation']={'whole_reference':full,'regions':regions,
            'vocal_component_gain_before_global':1.,'vocal_component_retained_through_source_frame':n,
            'vocal_preservation_evidence':'actual_output_equals_reference_with_declared_unity_saved_vocal_component',
            'inserted_gap_relative_to_reference':False if full['matched'] else None,
            'end_fade_frames':end_fade_frames,'end_fade_start_frame':end-end_fade_frames}
        edges=[]
        for name,frame in (('transition_start',previous),('counted_entry',entry),('original_EOF',n)):
            if frame==0 or frame>=end:continue
            increment=(actual_outro[frame].astype(np.float64)-actual_outro[frame-1].astype(np.float64)
                -reference[frame].astype(np.float64)+reference[frame-1].astype(np.float64))
            bound=ROUNDING_MULTIPLIER*EPSILON*(np.maximum(1.,magnitude[frame])+np.maximum(1.,magnitude[frame-1]))
            a,b=max(0,frame-128),min(end,frame+128)
            edges.append({'name':name,'frame':frame,'added_increment_per_channel':increment.tolist(),
                'numeric_bound_per_channel':bound.tolist(),'matched':bool(np.all(np.abs(increment)<=bound)),
                'adjacent_samples':_difference(actual_outro[a:b],reference[a:b],magnitude[a:b],a)})
        result['phase_and_edges']={'same_periodic_bed_phase':regions['transition']['matched'] and regions['post_entry']['matched'],
            'periodic_prebar_bed_indices':[len(bed)-width,len(bed)],'edges':edges}
        dry_actual=(actual_outro[previous:entry].astype(np.float64)-parts['voice']-effect.astype(np.float64))
        energies={name:_energy(value) for name,value in {'actual_dry':dry_actual,
            'declared_dry':parts['dry'],'original_dry_prebar':parts['outgoing'],
            'same_phase_bed_prebar':parts['incoming'],'saved_vocal':parts['voice'],
            'weighted_outgoing':parts['weighted_outgoing'],'weighted_incoming':parts['weighted_incoming'],
            'effect':effect,'actual_wet':actual_outro[previous:entry]}.items()}
        floor_reference=min(energies['original_dry_prebar']['RMS'],energies['same_phase_bed_prebar']['RMS'])
        applicable=floor_reference>0
        floor=floor_reference*10**(ENERGY_FLOOR_DB/20)
        energy_pass=applicable and energies['actual_dry']['RMS']>=floor
        ratio=(20*math.log10(energies['actual_dry']['RMS']/floor_reference)
            if applicable and energies['actual_dry']['RMS']>0 else None)
        result['prebar_energy']={'applicable':applicable,'passed':energy_pass if applicable else None,
            'floor_dB':ENERGY_FLOOR_DB,'reference':'min_original_source_minus_saved_vocals_and_same_phase_bed_prebar_RMS',
            'reference_RMS':floor_reference,'minimum_RMS':floor,'actual_to_reference_dB':ratio,
            'effect_and_saved_vocal_excluded_from_actual_music':True,'energies':energies,
            'declared_cross_term_per_channel':(np.asarray(energies['declared_dry']['per_channel_sum_squares'])
                -np.asarray(energies['weighted_outgoing']['per_channel_sum_squares'])
                -np.asarray(energies['weighted_incoming']['per_channel_sum_squares'])).tolist(),
            'cancellation_possible':True,'RMS_is_not_LUFS':True}
        windows=[]
        for index in range(2):
            a,b=entry+offsets[index],entry+offsets[index+1]
            windows.append({'kind':'complete_reused_donor_bar_estimate','bar_ordinal':index+1,
                'start_frame':a,'end_frame':b,'actual':_energy(actual_outro[a:b]),
                'reference':_energy(reference[a:b]),'preservation':_difference(actual_outro[a:b],reference[a:b],magnitude[a:b],a)})
        result['post_entry_bar_windows']=windows
        observed=[]
        position=anchors.index(entry)
        for a,b in list(zip(anchors[position:],anchors[position+1:]))[:2]:
            observed.append({'kind':'complete_supplied_observed_source_bar_estimate',
                'start_frame':a,'end_frame':b,'actual':_energy(actual_outro[a:b]),
                'reference':_energy(reference[a:b]),'preservation':_difference(actual_outro[a:b],reference[a:b],magnitude[a:b],a)})
        result['post_entry_observed_source_bar_windows']=observed
        result['source_terminal_partial']={'start_frame':anchors[-1],'end_frame':n,
            'frames':n-anchors[-1],'is_complete_observed_bar':False}
        if not full['matched']:result['reasons'].append('actual_PCM_differs_from_declared_component_reference')
        if not applicable:result['reasons'].append('dry_prebar_energy_reference_inapplicable')
        elif not energy_pass:result['reasons'].append('dry_prebar_energy_deficit_below_project_floor')
        if any(not x['matched'] or not x['adjacent_samples']['matched'] for x in edges):
            result['reasons'].append('added_boundary_discontinuity_or_adjacent_sample_defect')
        result['inputs_unchanged']=all(_identity(value)==result['identities'][name] for name,value in arrays.items())
        if not result['inputs_unchanged']:result['reasons'].append('input_PCM_changed_during_review')
        result['accepted']=not result['reasons']
        result['status']=('passed_reference_engineering_contract' if result['accepted'] else
            'unsupported_reference_engineering_contract' if not applicable and full['matched'] else
            'failed_reference_engineering_contract')
        return result
    except Unsupported as error:
        result['reasons']=[str(error)]
        return result
