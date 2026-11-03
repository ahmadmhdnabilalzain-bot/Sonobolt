"""Cloud software seams only; genuine acoustic kernel has six separate controls."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import forced_vocal_pilot as C

def fixture(tmp_path,monkeypatch,*,fault=None):
    archive=tmp_path/'native/extracted';archive.mkdir(parents=True);root=tmp_path/'pilot';code=tmp_path/'code.py';code.write_text('# controlled software seam\n')
    roles=C.G.ROLES;native={r:('native-'+r).encode() for r in roles};wave={r:('common-'+r).encode() for r in roles}
    def bp(b):
        import hashlib
        return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    old={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length','sample_rate_hz':44100,'channels':2,'common_frames':30*44100,
        'files':{r:{'input_identity':bp(native[r]),'output_identity':bp(wave[r]),'native_geometry':{'frames':30*44100},'common_geometry':{'frames':30*44100}} for r in roles}}
    n=tmp_path/'N.json';ref=tmp_path/'reference.json';packet=tmp_path/'private.json';expected=tmp_path/'expected.json';C.G.save(n,old);C.G.save(ref,{'sections':[]})
    q={'order':5,'not_for_git':True,'original_source_identity':bp(native['source']),'reference_identity':C.G.identity(ref),'normalization_identity':C.G.identity(n),'vocal_identity':bp(wave['vocals']),'source_span_frames':[7*44100,20*44100]}
    C.G.save(packet,q);C.G.save(expected,{'files':[dict(order=5,**bp(native['source']))]})
    member=archive/'_temp/playlist24-acquisition/stems/05/source.mp3';member.parent.mkdir(parents=True);member.write_bytes(native['source'])
    C.G.save(archive.parent/'SELECTED-ARTIFACT-ADMISSION.json',{'schema':'playlist24-selected-native-content-admission-v1','status':'selected_native_content_verified','order':5,'selected_files_CRC_and_SHA_verified':True,'full_archive_SHA_computed':False,'all_members_CRC_verified':False,'selected_file_identities':{str(member.relative_to(archive)):C.G.identity(member)}})
    monkeypatch.setattr(C,'PRIVATE_SHA',C.G.identity(packet)['sha256']);monkeypatch.setattr(C,'NORMALIZATION_SHA',C.G.identity(n)['sha256']);calls=[];cleanup=[]
    def restore(_,out,**kw):
        calls.append('restore');out.mkdir();files={}
        for r,b in native.items():p=out/(r+'.mp3');p.write_bytes(b);files[r]=dict(bp(b),path=str(p))
        p=out/'PRIVATE-LOCAL-STEMS.json';C.G.save(p,{'order':5,'files':files});return p,{}
    def normalize(_,out):
        calls.append('normalize');out.mkdir();fresh=copy.deepcopy(old);fresh['fresh_path']=str(out)
        for r,b in wave.items():(out/(r+'.wav')).write_bytes(b)
        if fault=='PCM':fresh['files']['drums']['output_identity']['sha256']='0'*64
        C.G.save(out/'NORMALIZATION-RESULT.json',fresh);C.G.save(out/'PRIVATE-COMMON-STEMS.json',{})
        return fresh
    def clean(out):
        cleanup.append(True)
        for p in (out/'analysis/common').glob('*.wav'):p.unlink()
        if fault=='cleanup':raise ValueError('PRIVATE cleanup detail')
        return []
    modules={'launch':SimpleNamespace(__file__=str(code),restore_saved_stems=restore),'normalize':SimpleNamespace(__file__=str(code),normalize=normalize),'batch_render':SimpleNamespace(__file__=str(code),cleanup_owned_intermediates=clean)}
    monkeypatch.setattr(C.G,'local',lambda name:modules[name])
    def probe(vocal,reference,normalization,private,private_sha,nsha,model,out):
        calls.append('probe');assert Path(normalization)==n and C.G.identity(vocal)==old['files']['vocals']['output_identity'];out.mkdir()
        p=out/'LOG-PROBABILITIES.npy';p.write_bytes(b'controlled emission array')
        result={'status':'forced_alignment_diagnostic_complete','emission_calls':1,'all_text_hypotheses_share_exact_emissions':True,'all_inputs_unchanged':True,'known_line3_clock_crosscheck':{},'emission_identity':C.G.identity(p),'distinction':{'status':'UNSUPPORTED','supported_against_decoys':False},**C.F.FALSE}
        if fault=='activation':result['renderer_activation']=True
        C.G.save(out/'FORCED-ALIGNMENT-RESULT.json',result)
        if fault=='mutation':packet.write_bytes(b'PRIVATE secret mutation')
        return result
    monkeypatch.setattr(C.F,'probe',probe)
    if fault=='packet_pin':monkeypatch.setattr(C,'PRIVATE_SHA','0'*64)
    return (archive,expected,n,ref,packet,tmp_path/'model',root),calls,cleanup

def test_connected_pilot_uses_retained_N_fresh_bound_PCM_once_and_preserves_unsupported_result(tmp_path,monkeypatch):
    args,calls,cleanup=fixture(tmp_path,monkeypatch);q=C.work(*args)
    assert q['status']=='case05_forced_vocal_pilot_complete' and calls==['restore','normalize','probe'] and cleanup==[True]
    assert q['acoustic_evidence_status']=='UNSUPPORTED' and q['supported_against_fixed_decoys'] is False
    assert q['all_inputs_unchanged_before_cleanup'] is True and q['fresh_seven_PCM_match_retained_normalization'] is True
    assert all(q[k] is False for k in C.F.FALSE) and not list((args[-1]/'analysis/common').glob('*.wav'))
    assert (args[-1]/'analysis/source.mp3').is_file() and (args[-1]/'probe/LOG-PROBABILITIES.npy').is_file()

def test_wrong_packet_or_PCM_and_late_mutation_activation_cleanup_refuse_without_truth_claims(tmp_path,monkeypatch):
    for fault in ('packet_pin','PCM','mutation','activation','cleanup'):
        d=tmp_path/fault;d.mkdir()
        with monkeypatch.context() as patch:
            args,calls,cleanup=fixture(d,patch,fault=fault);q=C.work(*args)
        assert q['status']=='case05_forced_vocal_pilot_refused' and cleanup==[True]
        assert all(q[k] is False for k in C.F.FALSE) and 'secret' not in json.dumps(q).lower()
        if fault=='packet_pin':assert calls==[]
        if fault=='PCM':assert calls==['restore','normalize']
