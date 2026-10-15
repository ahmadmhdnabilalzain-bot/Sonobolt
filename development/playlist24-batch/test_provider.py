"""Independent cloud-only provider controls; every HTTP action is a fake seam."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


spec=importlib.util.spec_from_file_location('playlist_provider_control',Path(__file__).with_name('provider.py'))
P=importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
TOKEN='SYNTHETIC-NOT-A-REAL-KEY'
HASH='20261015123456-0123456789-clip.mp3'


def user(balance=20,queue=0,enabled=1):
    return dict(success=True,data=dict(premium_minutes=balance,current_queue=queue,
                                      premium_enabled=enabled,email=TOKEN,api_token=TOKEN))


def algorithms():
    return [dict(render_id=63,orientation=0,price_coefficient=1)]


def completed(job_hash=HASH):
    return dict(success=True,status='done',data=dict(
        algorithm='BS Roformer SW (vocals, bass, drums, guitar, piano, other)',
        output_format='mp3 (320 kbps)',input_file=dict(url='https://de2.mvsep.com/storage/temp/01/'+job_hash),
        files=[dict(type=role.upper(),bytes=1234,url='https://de2.mvsep.com/storage/processed/01/'+
                    job_hash[:-4]+'_bs6stem_mt_0_'+role+'.mp3') for role in sorted(P.ROLES|{'instrum'})],
        tags=[TOKEN],message=TOKEN))


def copy(value):
    return json.loads(json.dumps(value))


def test_numbers_and_JSON_reject_boolean_nonfinite_duplicate_or_injected_fields():
    assert P.number('12.5')==12.5 and P.number(0)==0
    for value in (True,None,-1,float('nan'),float('inf'),'1e4',' 1 ','1\n',TOKEN,10**10):
        with pytest.raises(P.Refused):
            P.number(value)
    for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}',b'not-json'):
        with pytest.raises(P.Refused):
            P.decode(raw)


def test_account_requires_existing_enabled_credit_mode_and_empty_queue_without_identity_copy():
    projected=P.account(user(balance='20.5',queue=[]),require_empty=True)
    assert projected==dict(balance_credits=20.5,premium_enabled=1,current_queue_count=0)
    assert TOKEN not in json.dumps(projected)
    for payload in (user(enabled=0),user(enabled=True),user(queue=1),user(queue=.5),
                    dict(success=False,data={}),dict(success=True,data=[])):
        with pytest.raises(P.Refused):
            P.account(payload,require_empty=True)
    assert P.account(user(queue=[TOKEN]),require_empty=False)['current_queue_count']==1


def test_model_requires_unique_standard63_at_observed_coefficient_one():
    assert P.model(algorithms())==dict(render_id=63,orientation=0,price_coefficient=1,output_format=0)
    assert P.model(dict(data=algorithms()))['render_id']==63
    for rows in ([dict(render_id=63,orientation=1,price_coefficient=1)],
                 [dict(render_id=63,orientation=0,price_coefficient=2)],algorithms()*2,
                 [dict(render_id=62,orientation=0,price_coefficient=1)],{},None):
        with pytest.raises(P.Refused):
            P.model(rows)


def test_full_song_cost_uses_published_complete_minutes_and_never_exceeds_ten_cents():
    for duration,credits in ((1,1),(59.99,1),(180,3),(240,4),(300,5),(360,6),(419.99,6)):
        plan=P.cost_plan(duration)
        assert plan['credits']==credits and plan['coefficient']==1
        assert plan['maximum_usd_at_10_for_600']==credits/60<=.10
        assert plan['duration_seconds']==duration
    for duration in (True,0,-1,float('nan'),float('inf'),'240',420,600,600.1):
        with pytest.raises(P.Refused):
            P.cost_plan(duration)


def test_create_requires_explicit_success_and_private_valid_handle_without_replay_inference():
    assert P.created(dict(success=True,data=dict(hash=HASH,message=TOKEN)))==HASH
    for payload in (dict(success=False,data=dict(hash=HASH)),dict(success=True,data={}),
                    dict(success='true',data=dict(hash=HASH)),dict(success=True,data=dict(hash=True)),
                    dict(success=True,data=dict(hash='https://evil.invalid/x')),
                    dict(success=True,data=dict(hash='with space'))):
        with pytest.raises(P.Refused):
            P.created(payload)


def test_output_capabilities_are_tied_to_exact_HTTPS_job_role_path_without_query_or_auth():
    good='https://de2.mvsep.com/storage/processed/01/'+HASH[:-4]+'_bs6stem_mt_0_vocals.mp3'
    assert P.output_url(good,HASH,'vocals')==good
    for url in (good.replace('https:','http:'),good.replace('de2.mvsep.com','de2.mvsep.com.evil'),
                good.replace('de2.mvsep.com','user@de2.mvsep.com'),good+'?api_token='+TOKEN,
                good+'#fragment',good.replace('_vocals.mp3','_bass.mp3'),
                good.replace('/01/','/../'),good.replace('/01/','/%30%31/')):
        with pytest.raises(P.Refused):
            P.output_url(url,HASH,'vocals')


def test_completed_projection_retains_only_typed_seven_private_outputs_not_acceptance():
    result=P.result_projection(completed(),HASH)
    assert result['status']=='done' and set(result['outputs'])==P.ROLES|{'instrum'}
    assert result['media_bytes_downloaded'] is False and result['output_native_clock_verified'] is False
    assert TOKEN not in json.dumps(result)
    assert all(set(row)=={'url','bytes','format'} for row in result['outputs'].values())
    for state in ('waiting','processing','merging','distributing','failed','not_found'):
        assert P.result_projection(dict(success=True,status=state,message=TOKEN),HASH)=={'status':state}
    for status in (TOKEN,[],True,None):
        with pytest.raises(P.Refused):
            P.result_projection(dict(success=True,status=status),HASH)


def test_completed_projection_refuses_wrong_format_duplicates_extent_and_storage_prefix():
    variants=[]
    for key,value in [('algorithm','foreign model'),('output_format','wav')]:
        bad=copy(completed());bad['data'][key]=value;variants.append(bad)
    bad=copy(completed());bad['data']['files']=bad['data']['files'][:-1];variants.append(bad)
    bad=copy(completed());bad['data']['files'][1]=dict(bad['data']['files'][0]);variants.append(bad)
    for extent in (True,0,100*1024**2+1):
        bad=copy(completed());bad['data']['files'][0]['bytes']=extent;variants.append(bad)
    bad=copy(completed());bad['data']['files'][0]['url']=bad['data']['files'][0]['url'].replace('/01/','/02/');variants.append(bad)
    bad=copy(completed());bad['success']=False;variants.append(bad)
    for payload in variants:
        with pytest.raises(P.Refused):
            P.result_projection(payload,HASH)


def test_observed_debit_must_stay_within_plan_and_equal_it_at_completion():
    before=P.account(user(balance=20),require_empty=True)
    for balance in (20,18,16):
        after=P.account(user(balance=balance),require_empty=False)
        assert P.observed_spend(before,after,4,terminal=False)['observed_spent_credits']==20-balance
    assert P.observed_spend(before,P.account(user(balance=16),require_empty=True),4,terminal=True)['planned_credits']==4
    for balance,terminal in ((21,False),(15,False),(18,True),(20,True)):
        with pytest.raises(P.Refused,match='observed_charge_unknown_or_above_plan'):
            P.observed_spend(before,P.account(user(balance=balance),require_empty=False),4,terminal=terminal)


def fake_client(monkeypatch,*,body=b'{}',status=200,error=None):
    calls=[]
    class Response:
        status_code=status
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def iter_content(self,size):
            assert size==65536
            yield body
    class Session:
        trust_env=True
        def mount(self,prefix,adapter):calls.append(('mount',prefix,adapter))
        def request(self,method,url,**kwargs):
            calls.append((method,url,kwargs))
            if error is not None:raise error
            return Response()
    session=Session()
    monkeypatch.setitem(sys.modules,'requests',SimpleNamespace(Session=lambda:session,
        adapters=SimpleNamespace(HTTPAdapter=lambda **kwargs:kwargs)))
    client=P.Client(' \n'+TOKEN+'\t')
    return client,session,calls


def test_client_fixed_endpoints_key_scope_no_redirect_no_retry_and_full_body_upload(monkeypatch):
    client,session,calls=fake_client(monkeypatch)
    assert session.trust_env is False and calls==[('mount','https://',{'max_retries':0})]
    for endpoint in ('/api/app/user','/api/app/algorithms','/api/separation/get'):
        client.call('GET',endpoint,job_hash=HASH)
    client.call('POST','/api/separation/create',body=b'complete original bytes',ordinal=2)
    requests=calls[1:]
    assert all(row[1].startswith(P.ORIGIN+'/api/') and row[2]['allow_redirects'] is False for row in requests)
    assert requests[0][2]['params']=={'api_token':TOKEN}
    assert 'params' not in requests[1][2]
    assert requests[2][2]['params']=={'hash':HASH,'mirror':'0'}
    upload=requests[3][2]
    assert upload['data']==dict(api_token=TOKEN,sep_type='63',output_format='0',is_demo='0')
    filename,stream,mime=upload['files']['audiofile']
    assert filename=='playlist24-02.mp3' and stream.getvalue()==b'complete original bytes' and mime=='audio/mpeg'
    assert upload['timeout']==(10,120)


def test_client_refuses_other_actions_bounds_and_unknown_POST_outcome_without_retry(monkeypatch):
    client,session,calls=fake_client(monkeypatch)
    for method,endpoint in [('PUT','/api/separation/create'),('POST','/api/app/user'),
                            ('GET','https://evil.invalid'),('POST','/api/app/premium')]:
        with pytest.raises(P.Refused):client.call(method,endpoint)
    for body,ordinal in ((b'',1),(b'x',True),(b'x',31),(b'x'*(20*1024**2+1),1)):
        with pytest.raises(P.Refused):client.call('POST','/api/separation/create',body=body,ordinal=ordinal)
    assert len(calls)==1
    client,session,calls=fake_client(monkeypatch,error=RuntimeError(TOKEN))
    with pytest.raises(P.Refused,match='provider_transport_unknown_outcome') as failure:
        client.call('POST','/api/separation/create',body=b'x',ordinal=1)
    assert TOKEN not in str(failure.value) and len(calls)==2
    client,session,calls=fake_client(monkeypatch,status=302)
    with pytest.raises(P.Refused,match='provider_http_not_200'):client.call('GET','/api/app/algorithms')
    client,session,calls=fake_client(monkeypatch,body=b'x'*(P.CAP+1))
    with pytest.raises(P.Refused,match='provider_json_body_limit'):client.call('GET','/api/app/algorithms')


def row_fixture():
    body=b'controlled complete original bytes'
    return dict(order=1,path=Path('unused-synthetic-original.mp3'),bytes=len(body),
                sha256=hashlib.sha256(body).hexdigest(),header=dict(duration_seconds=240)),body


class SerialClient:
    def __init__(self,root,*,states=None,post_error=False,balance_after_create=16):
        self.root=Path(root);self.states=list(states or ['processing'])
        self.post_error=post_error;self.balance_after_create=balance_after_create
        self.calls=[];self.user_calls=0
    def call(self,method,endpoint,**kwargs):
        self.calls.append((method,endpoint,kwargs))
        case=self.root/'01'
        if endpoint=='/api/app/algorithms':return algorithms()
        if endpoint=='/api/app/user':
            self.user_calls+=1
            if self.user_calls==1 and not (case/'ACCEPTED.json').exists():return user(balance=20)
            if (case/'ACCEPTED.json').exists():
                accepted=P.decode((case/'ACCEPTED.json').read_bytes())
                assert accepted['hash']==HASH
            return user(balance=self.balance_after_create)
        if method=='POST':
            intent=P.decode((case/'INTENT.json').read_bytes())
            assert intent['automatic_replay_allowed'] is False and intent['POST_may_have_happened'] is True
            assert intent['cost_plan']['credits']==4 and kwargs['body']==row_fixture()[1]
            if self.post_error:raise P.Refused('provider_transport_unknown_outcome')
            return dict(success=True,data=dict(hash=HASH))
        assert endpoint=='/api/separation/get' and kwargs['job_hash']==HASH
        state=self.states.pop(0) if len(self.states)>1 else self.states[0]
        return completed() if state=='done' else dict(success=True,status=state)


def reset_clock(monkeypatch,*,resuming=False):
    counter=iter([0.,301.] if resuming else [0.,0.,301.])
    monkeypatch.setattr(P.time,'monotonic',lambda:next(counter,302.))


def run_fixture(monkeypatch,root):
    row,body=row_fixture()
    monkeypatch.setattr(P,'intake_rows',lambda *args:([row],SimpleNamespace()))
    monkeypatch.setattr(P,'check_body',lambda *args:(body,P.cost_plan(240)))
    # Force pending to return after its first real poll without wall-clock sleeping.
    reset_clock(monkeypatch)
    monkeypatch.setattr(P.time,'sleep',lambda *args:pytest.fail('test must not sleep'))
    return row


def test_first_POST_intent_and_accepted_handle_are_durable_before_charge_then_pending_GET_resume(monkeypatch,tmp_path):
    root=tmp_path/'serial';row=run_fixture(monkeypatch,root)
    client=SerialClient(root)
    result=P.run(client,'unused-local','unused-intake',root,max_new_jobs=1,max_poll_seconds=300)
    assert result['status']=='known_job_pending_GET_resume_only' and result['new_jobs']==1
    assert sum(method=='POST' for method,endpoint,kwargs in client.calls)==1
    assert (root/'01/INTENT.json').exists() and (root/'01/ACCEPTED.json').exists()
    assert (root/'01/CHARGE-AFTER-CREATE.json').exists() and (root/'01/POLL-0001.json').exists()
    resumed=SerialClient(root)
    reset_clock(monkeypatch,resuming=True)
    result=P.run(resumed,'unused-local','unused-intake',root,max_new_jobs=0,max_poll_seconds=300)
    assert result['new_jobs']==0 and not any(method=='POST' for method,endpoint,kwargs in resumed.calls)
    assert (root/'01/POLL-0002.json').exists()
    assert HASH not in json.dumps(result) and 'https://' not in json.dumps(result)


def test_uncertain_POST_outcome_or_partial_intent_permanently_blocks_automatic_replay(monkeypatch,tmp_path):
    root=tmp_path/'serial';run_fixture(monkeypatch,root)
    first=SerialClient(root,post_error=True)
    with pytest.raises(P.Refused,match='provider_transport_unknown_outcome'):
        P.run(first,'unused','unused',root)
    assert (root/'01/INTENT.json').exists() and not (root/'01/ACCEPTED.json').exists()
    second=SerialClient(root)
    with pytest.raises(P.Refused,match='existing_intent_without_known_hash_never_replay'):
        P.run(second,'unused','unused',root)
    assert not any(method=='POST' for method,endpoint,kwargs in second.calls)


def test_overplan_charge_preserves_known_handle_and_cannot_trigger_another_POST(monkeypatch,tmp_path):
    root=tmp_path/'serial';run_fixture(monkeypatch,root)
    first=SerialClient(root,balance_after_create=15)
    with pytest.raises(P.Refused,match='observed_charge_unknown_or_above_plan'):
        P.run(first,'unused','unused',root)
    assert (root/'01/ACCEPTED.json').exists() and not (root/'01/DONE.json').exists()
    resumed=SerialClient(root)
    reset_clock(monkeypatch,resuming=True)
    result=P.run(resumed,'unused','unused',root,max_new_jobs=0)
    assert result['new_jobs']==0 and not any(method=='POST' for method,endpoint,kwargs in resumed.calls)


def test_completed_job_requires_exact_debit_and_future_runs_skip_it_without_POST(monkeypatch,tmp_path):
    root=tmp_path/'serial';row=run_fixture(monkeypatch,root)
    client=SerialClient(root,states=['done'])
    result=P.run(client,'unused','unused',root)
    done=P.decode((root/'01/DONE.json').read_bytes())
    assert done['charge']['observed_spent_credits']==4 and set(done['outputs'])==P.ROLES|{'instrum'}
    assert done['media_bytes_downloaded'] is False and done['output_native_clock_verified'] is False
    assert 'https://' not in json.dumps(result) and HASH not in json.dumps(result)
    again=SerialClient(root)
    result=P.run(again,'unused','unused',root,max_new_jobs=0)
    assert result['new_jobs']==0 and len(again.calls)==1 and again.calls[0][1]=='/api/app/algorithms'


def test_failed_known_job_and_budget_arguments_cannot_create_duplicate_or_purchase(monkeypatch,tmp_path):
    root=tmp_path/'serial';run_fixture(monkeypatch,root)
    client=SerialClient(root,states=['failed'])
    with pytest.raises(P.Refused,match='known_job_failed_no_automatic_replay'):
        P.run(client,'unused','unused',root)
    again=SerialClient(root,states=['failed'])
    with pytest.raises(P.Refused,match='known_job_failed_no_automatic_replay'):
        P.run(again,'unused','unused',root,max_new_jobs=0)
    assert not any(method=='POST' for method,endpoint,kwargs in again.calls)
    for arguments in (dict(max_new_jobs=True),dict(max_new_jobs=31),dict(max_poll_seconds=0),dict(max_poll_seconds=301)):
        with pytest.raises(P.Refused,match='serial_budget_arguments_invalid'):
            P.run(again,'unused','unused',root,**arguments)
    assert all(endpoint in ('/api/app/algorithms','/api/app/user','/api/separation/create','/api/separation/get')
               for method,endpoint,kwargs in client.calls+again.calls)


def test_intake_rows_bind_30_owned_original_hashes_headers_and_recheck_full_body_before_upload(monkeypatch,tmp_path):
    inputs=tmp_path/'inputs';inputs.mkdir()
    local=[];public=[]
    header=dict(duration_seconds=240.,sample_rate_hz=44100,channels=2,codec='mp3',
                duration_authority='ffprobe_header_not_decoded_frame_count')
    for order in range(1,31):
        body=f'explicit-synthetic-original-{order}'.encode();digest=hashlib.sha256(body).hexdigest()
        path=inputs/f'{order:02d}-{digest}.mp3';path.write_bytes(body)
        local.append(dict(order=order,source=dict(path=str(path),sha256=digest),**header))
        public.append(dict(order=order,sha256=digest,bytes=len(body),**header))
    local_path,result_path=tmp_path/'PRIVATE-LOCAL-INPUTS.json',tmp_path/'INTAKE-RESULT.json'
    local_path.write_text(json.dumps(dict(schema='playlist24-private-local-inputs-v1',files=local)),encoding='utf-8')
    result=dict(schema='playlist24-cloud-private-intake-v1',status='all30_original_assets_hash_verified',file_count=30,files=public)
    result_path.write_text(json.dumps(result),encoding='utf-8')
    rows,intake=P.intake_rows(local_path,result_path)
    assert len(rows)==30 and [row['order'] for row in rows]==list(range(1,31))
    monkeypatch.setattr(intake,'probe_media',lambda path:dict(header))
    body,plan=P.check_body(rows[0],intake)
    assert hashlib.sha256(body).hexdigest()==rows[0]['sha256'] and plan['credits']==4
    rows[0]['path'].write_bytes(b'changed synthetic source')
    with pytest.raises(P.Refused,match='original_upload_bytes_changed'):P.check_body(rows[0],intake)
    public[0]['sha256']='0'*64
    result_path.write_text(json.dumps(result),encoding='utf-8')
    with pytest.raises(P.Refused,match='intake_source_hash_binding_mismatch'):P.intake_rows(local_path,result_path)


def test_linux_serial_lock_excludes_another_owner_and_releases_after_refusal(tmp_path):
    root=tmp_path/'owned'
    with P.serial_lock(root):
        with pytest.raises(P.Refused,match='another_serial_client_owns_work_root'):
            with P.serial_lock(root):
                pytest.fail('second serial owner admitted')
    with P.serial_lock(root):
        assert (root/'SERIAL.lock').exists()
