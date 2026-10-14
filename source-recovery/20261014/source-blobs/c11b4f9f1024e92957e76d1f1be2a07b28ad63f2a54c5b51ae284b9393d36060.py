"""Pack an already-clean owned TEST entry without generating a second prefix."""
from copy import deepcopy
from contextlib import ExitStack
import os
from pathlib import Path
from . import authority as A
from .intro_contract import _buffer,_window,_source,_proof,_verify
from .next_engine.component_deck import _ref,COMPONENT_LAYOUT,RATE


def pack_reused_entry(source_reference,window,destination,*,separation_reference):
    import numpy as np
    import soundfile as sf
    original=_buffer([source_reference,window,separation_reference])
    proofs=_window(window)
    if window['source_reference']!=source_reference or window['bar_count']!=8:
        raise ValueError('Reuse requires the original complete eight-bar source-bound entry.')
    from .intro_contract import _read,POLICY_ID
    profile,p=_read(window['bar_profile_reference']);proofs.append(p)
    if profile.get('intro_status')!='qualified_existing_clean_TEST':
        raise ValueError('A generated-entry profile cannot authorize clean-entry reuse.')
    proofs.append(_source(source_reference));proofs.append(_proof(_ref(Path(__file__).resolve())))
    if source_reference['sample_rate_hz']!=RATE or source_reference['channels']!=2:
        raise ValueError('Clean TEST reuse requires the original native stereo clock.')
    first,last=window['source_start_frame'],window['source_end_frame']
    separation,p=_read(separation_reference);proofs.append(p)
    if (separation.get('status')!='complete' or separation.get('source')!=source_reference['path']
            or separation.get('source_sha256')!=source_reference['sha256']
            or separation.get('canonical_path')!=source_reference['path']
            or separation.get('canonical_sha256')!=source_reference['sha256']
            or separation.get('canonical_frames')!=source_reference['frames']
            or abs(separation.get('duration_seconds',-1)-source_reference['frames']/RATE)>1e-6
            or separation.get('producer')!={'kind':'owned_aligned_test_stems','policy_id':POLICY_ID}):
        raise ValueError('Reuse requires original same-source aligned TEST components, not a natural separation claim.')
    rows=separation.get('stems')
    if (not isinstance(rows,list) or len(rows)!=4 or any(not isinstance(row,dict) for row in rows)
            or {row.get('name') for row in rows}!={'drums','bass','other','vocals'}):
        raise ValueError('Reuse requires all four original broad stems.')
    ordered=[next(row for row in rows if row['name']==name) for name in ('drums','bass','other','vocals')]
    paths=set()
    for row in ordered:
        if (row.get('frames')!=source_reference['frames'] or row.get('sample_rate_hz')!=RATE
                or row.get('channels')!=2 or row.get('time_origin_seconds')!=0
                or isinstance(row.get('time_origin_seconds'),bool) or row.get('normalization_applied') is not False):
            raise ValueError('Original reuse component alignment differs.')
        proof=_proof(row);proofs.append(proof)
        if proof['path'] in paths or proof['path']==source_reference['path']:
            raise ValueError('Original component names must have distinct stem paths.')
        paths.add(proof['path']);header=sf.info(proof['path'])
        if (header.frames,header.samplerate,header.channels,header.subtype)!=(source_reference['frames'],RATE,2,'FLOAT'):
            raise ValueError('Original reuse component header differs.')
        with sf.SoundFile(proof['path']) as reader:
            for block in reader.blocks(blocksize=16384,dtype='float64',always_2d=True):
                if block.shape[1]!=2 or not np.isfinite(block).all() or np.max(np.abs(block),initial=0)>1e6:
                    raise ValueError('Original reuse component contains invalid PCM.')
    target=Path(destination);manifest_path=target.with_suffix(target.suffix+'.components.json')
    target_owner=None;manifest_owner=None
    def verify_originals():
        _verify(proofs)
        if _buffer([source_reference,window,separation_reference])!=original:raise ValueError('Original clean-entry authority changed.')
        if target_owner is not None:
            now=A.physical(target)
            if now[:4]!=target_owner['identity'] or A.encoded(now[-1])!=A.encoded(target_owner['parents']):
                raise ValueError('Original clean-entry output owner changed.')
    try:
        # Keep the original exclusive descriptor through libsndfile writes.
        parents=tuple((str(q),q.lstat().st_dev,q.lstat().st_ino,q.lstat().st_mode) for q in target.parents)
        if not target.is_absolute() or any(q.resolve()!=q or q.is_symlink() or not q.is_dir() for q in target.parents):
            raise ValueError('Reuse destination or ancestor is indirect.')
        with target.open('x+b') as handle:
            s=os.fstat(handle.fileno())
            target_owner={'path':str(target),'identity':(s.st_dev,s.st_ino,s.st_mode,s.st_nlink),'parents':parents}
            verify_originals()
            with ExitStack() as stack, sf.SoundFile(handle,'w',samplerate=RATE,
                    channels=6,format='WAV',subtype='FLOAT',closefd=False) as writer:
                reader=stack.enter_context(sf.SoundFile(source_reference['path']))
                stems=[stack.enter_context(sf.SoundFile(row['path'])) for row in ordered]
                for opened in [reader,*stems]:opened.seek(first)
                remaining=last-first
                while remaining:
                    count=min(16384,remaining);block=reader.read(count,dtype='float64',always_2d=True)
                    if block.shape!=(count,2) or not np.isfinite(block).all() or np.max(np.abs(block),initial=0)>1e6:
                        raise ValueError('Original clean source PCM is incomplete/nonfinite.')
                    parts=[opened.read(count,dtype='float64',always_2d=True) for opened in stems]
                    if any(part.shape!=(count,2) or not np.isfinite(part).all()
                           or np.max(np.abs(part),initial=0)>1e6 for part in parts):
                        raise ValueError('Original reuse component changed during packing.')
                    if np.any(parts[3]!=0):
                        raise ValueError('Selected reused entry has an actual nonzero vocal component.')
                    if np.max(np.abs(block-sum(parts[:3])),initial=0)>2e-7:
                        raise ValueError('Original reused stereo differs from aligned accompaniment reconstruction.')
                    writer.write(np.concatenate(parts[:3],axis=1));remaining-=count
            handle.flush();os.fsync(handle.fileno());verify_originals()
        header=sf.info(target)
        if (header.frames,header.samplerate,header.channels,header.subtype)!=(last-first,RATE,6,'FLOAT'):
            raise ValueError('Clean-entry component packing changed its native clock.')
        output=_proof(_ref(target));proofs.append(output);verify_originals()
        value={'schema':'generated-component-pack-v1','status':'complete_test_control',**_ref(target),
            'entry_kind':'reuse_existing_clean_TEST','frames':last-first,'sample_rate_hz':RATE,'channels':6,
            'channel_layout':deepcopy(COMPONENT_LAYOUT),'window':deepcopy(window),
            'original_source_reference':deepcopy(source_reference),'generated_intro_manifest_reference':None,
            'separation_reference':deepcopy(separation_reference),
            'component_references':[{**deepcopy(row),'source_start_frame':first,'source_end_frame':last} for row in ordered[:3]],
            'excluded_vocal_reference':deepcopy(ordered[3]), 'retained_dependencies':deepcopy(proofs),
            'normalization_applied':False,'vocal_quality_status':'known_clean_owned_TEST_source_only',
            'packing_semantics':'original_aligned_drums_bass_other_pairs_no_new_prefix',
            'reconstruction_maximum_absolute_error':2e-7,'selected_vocal_samples_identically_zero':True,
            'added_stereo_prefix':False,'production_activation':False}
        manifest_owner=A.publish(manifest_path,value)
        reread,observed=A.read(manifest_owner)
        if A.encoded(reread)!=A.encoded(value):raise ValueError('Original clean pack publication readback differs.')
        A.verify([manifest_owner,observed]);verify_originals()
        result={**_ref(target),'frames':last-first,'sample_rate_hz':RATE,'channels':6,
            'channel_layout':deepcopy(COMPONENT_LAYOUT),'window_sha256':window['window_sha256'],
            'component_manifest_reference':{k:manifest_owner[k] for k in ('path','bytes','sha256')}}
        A.verify([manifest_owner]);verify_originals()
        return result
    except BaseException as error:
        for owner in (manifest_owner,target_owner):
            if owner is not None:
                try:A.remove_owned(owner)
                except BaseException as cleanup:error.add_note('Original-only clean pack cleanup: '+str(cleanup)[:500])
        raise
