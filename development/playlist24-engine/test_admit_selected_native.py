"""Cloud-only synthetic ZIP/HTTP controls; no real audio or remote transfer."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import zipfile
import pytest
import admit_selected_native as C


def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def fixture(tmp_path,monkeypatch,*,zip64=False,extra=None,duplicate=False):
    roles=C.ROLES;media={r:(r+'-native-bytes').encode() for r in roles};pins={r:pin(b) for r,b in media.items()}
    manifest={'schema':'playlist24-private-saved-stems-v1','order':1,'source_bytes_verified_before_stems':True,
        'sample_clock_decoded_alignment_verified':False,'original_source':dict(pins['source'],path='/old/source.mp3'),
        'files':{r:dict(v,path='/old/'+r+'.mp3') for r,v in pins.items()}}
    done={'status':'done','order':1,'source_sha256':pins['source']['sha256'],'source_bytes':pins['source']['bytes'],
        'outputs':{r:{'bytes':pins[r]['bytes'],'format':'mp3'} for r in roles[1:]}|{'instrum':{'bytes':4,'format':'mp3'}}}
    ledgers={'INTENT.json':b'{"status":"intent"}','ACCEPTED.json':b'{"status":"accepted"}','DONE.json':json.dumps(done).encode(),'POLL-0001.json':b'{"status":"done"}'}
    stem='_temp/playlist24-acquisition/stems/01/';provider='_temp/playlist24-acquisition/provider/01/'
    leaves={stem+r+'.mp3':b for r,b in media.items()};raw=json.dumps(manifest).encode();leaves[stem+'PRIVATE-LOCAL-STEMS.json']=raw
    leaves.update({provider+k:v for k,v in ledgers.items()});leaves['unselected/payload.bin']=b'x'*(2*1024**2)
    if extra:leaves.update(extra)
    archive=io.BytesIO()
    with monkeypatch.context() as patch:
        if zip64:patch.setattr(zipfile,'ZIP64_LIMIT',1)
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
            for name,b in leaves.items():z.writestr(name,b)
            if duplicate:
                with pytest.warns(UserWarning,match='Duplicate name'):z.writestr(stem+'source.mp3',media['source'])
    blob=archive.getvalue();monkeypatch.setattr(C.A,'SIZE',len(blob));monkeypatch.setattr(C.A,'DIGEST',hashlib.sha256(blob).hexdigest())
    norm={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length','sample_rate_hz':44100,'channels':2,'common_frames':44100,
        'files':{r:{'input_identity':v} for r,v in pins.items()}}
    recovery={'schema':'playlist24-analysis-recovery-v1','status':'seven_saved_stems_recovered_exactly','order':1,'files':pins,
        'raw_manifest_identity':pin(raw),'preserved_ledger_identities':{k:pin(v) for k,v in ledgers.items()}}
    n=tmp_path/'n.json';r=tmp_path/'r.json';e=tmp_path/'expected.json'
    n.write_text(json.dumps(norm));r.write_text(json.dumps(recovery));e.write_text(json.dumps({'schema':'playlist24-original-source-pins-v1','files':[dict(order=1,**pins['source'])]}))
    monkeypatch.setattr(C,'authority',lambda state:'https://productionresultsfixture.blob.core.windows.net/fixed?private=not_logged')
    calls=[]
    def fetch(start,end,etag,timeout):
        calls.append((start,end,etag));return blob[start:end+1],'"stable-blob"'
    args=(1,n,r,e,tmp_path/'out')
    kw={'normalization_sha256':pin(n.read_bytes())['sha256'],'recovery_sha256':pin(r.read_bytes())['sha256'],'fetch':fetch}
    return args,kw,media,calls,blob


def test_selected_members_zip64_and_real_restore_preserve_exact_structure_without_full_claim(tmp_path,monkeypatch):
    for mode in (False,True):
        case=tmp_path/str(mode);case.mkdir();args,kw,media,calls,blob=fixture(case,monkeypatch,zip64=mode)
        q=C.admit_selected(*args,**kw)
        assert q['status']=='selected_native_content_verified' and q['selected_files_CRC_and_SHA_verified'] is True
        assert q['full_archive_SHA_computed'] is q['all_members_CRC_verified'] is False
        assert q['transported_bytes']<len(blob) and q['selected_member_count']==12
        assert all(etag=='"stable-blob"' for _,_,etag in calls[1:])
        s=importlib.util.spec_from_file_location('selected_launch',Path(C.__file__).with_name('launch.py'));L=importlib.util.module_from_spec(s);s.loader.exec_module(L)
        source=pin(media['source']);_,report=L.restore_saved_stems(args[4]/'extracted',case/'restore',order=1,expected_source_sha256=source['sha256'],expected_source_bytes=source['bytes'])
        assert report['status']=='seven_saved_stems_recovered_exactly' and report['files']=={k:pin(v) for k,v in media.items()}


def test_wrong_authority_missing_duplicate_traversal_or_crc_refuses_without_publication(tmp_path,monkeypatch):
    for fault in ('N_pin','ledger_missing','unsafe_path','duplicate_path','CRC'):
        case=tmp_path/fault;case.mkdir();extra={'../escape.json':b'{}'} if fault=='unsafe_path' else None
        args,kw,media,calls,blob=fixture(case,monkeypatch,extra=extra,duplicate=fault=='duplicate_path')
        if fault=='N_pin':kw['normalization_sha256']='0'*64
        elif fault in ('ledger_missing','duplicate_path','CRC'):
            old=kw['fetch']
            def changed(start,end,etag,timeout,old=old,fault=fault):
                raw,tag=old(start,end,etag,timeout)
                if fault=='CRC':
                    at=blob.find(media['drums'])
                    if start<=at<=end:raw=raw[:at-start]+bytes([raw[at-start]^1])+raw[at-start+1:]
                return raw,tag
            kw['fetch']=changed
            if fault=='ledger_missing':
                r=json.loads(args[2].read_bytes());r['preserved_ledger_identities']['MISSING.json']=pin(b'{}');args[2].write_text(json.dumps(r));kw['recovery_sha256']=pin(args[2].read_bytes())['sha256']
        with pytest.raises((ValueError,zipfile.BadZipFile)):C.admit_selected(*args,**kw)
        assert not (args[4]/'extracted').exists() and not (args[4]/'SELECTED-ARTIFACT-ADMISSION.json').exists()


def test_storage_requests_never_forward_auth_and_refuse_changed_etag_range_or_redirect(monkeypatch):
    seen=[]
    class Response:
        status=206
        headers={'Content-Range':f'bytes 2-4/{C.A.SIZE}','Content-Length':'3','ETag':'"same"'}
        def read(self,n):return b'abc'
        def __enter__(self):return self
        def __exit__(self,*a):pass
    class Opener:
        def open(self,request,timeout):seen.append(request);return Response()
    monkeypatch.setenv('GH_TOKEN','PRIVATE_TOKEN_NOT_FOR_STORAGE');monkeypatch.setattr(C.urllib.request,'build_opener',lambda *a:Opener())
    url='https://productionresultsfixture.blob.core.windows.net/fixed?private=not_logged'
    assert C.storage_fetch(url,2,4,'"same"',1)==(b'abc','"same"')
    assert seen[-1].get_header('Authorization') is None and seen[-1].get_header('If-match')=='"same"'
    for fault in ('etag','range','redirect'):
        with monkeypatch.context() as patch:
            if fault=='etag':patch.setitem(Response.headers,'ETag','"different"')
            elif fault=='range':patch.setitem(Response.headers,'Content-Range','bytes 1-3/9')
            else:patch.setattr(Response,'status',302)
            with pytest.raises(ValueError):C.storage_fetch(url,2,4,'"same"',1)


def test_metadata_mutation_deadline_and_selected_sha_mismatch_fail_closed(tmp_path,monkeypatch):
    args,kw,media,calls,blob=fixture(tmp_path,monkeypatch);old=kw['fetch'];done=[]
    def mutate(start,end,etag,timeout):
        value=old(start,end,etag,timeout)
        if not done:done.append(True);args[1].write_text('{}')
        return value
    kw['fetch']=mutate
    with pytest.raises(ValueError):C.admit_selected(*args,**kw)
    assert not (args[4]/'extracted').exists()
    state=C.State();state.deadline=state.clock()-1
    with pytest.raises(ValueError):C.RangeReader(lambda *a:pytest.fail('expired request attempted'),state).fetch_bytes(0,3)
    assert json.loads((args[4]/'SELECTED-ARTIFACT-FAILED.json').read_bytes())['full_archive_SHA_computed'] is False
    assert 'private=not_logged' not in (args[4]/'SELECTED-ARTIFACT-FAILED.json').read_text()
    case=tmp_path/'wrong_SHA';case.mkdir();args,kw,_,_,_=fixture(case,monkeypatch)
    n=json.loads(args[1].read_bytes());r=json.loads(args[2].read_bytes())
    n['files']['drums']['input_identity']['sha256']=r['files']['drums']['sha256']='0'*64
    args[1].write_text(json.dumps(n));args[2].write_text(json.dumps(r))
    kw.update(normalization_sha256=pin(args[1].read_bytes())['sha256'],recovery_sha256=pin(args[2].read_bytes())['sha256'])
    with pytest.raises(ValueError):C.admit_selected(*args,**kw)
    assert not (args[4]/'extracted').exists()
    old=tmp_path/'existing';old.mkdir();(old/'keep.json').write_text('{}')
    argv=['admit_selected_native.py','--order','1','--normalization',str(args[1]),'--recovery',str(args[2]),'--expected-sources',str(args[3]),'--output',str(old),'--normalization-sha256',kw['normalization_sha256'],'--recovery-sha256',kw['recovery_sha256']]
    monkeypatch.setattr('sys.argv',argv);assert C.main()==2 and sorted(p.name for p in old.iterdir())==['keep.json']
