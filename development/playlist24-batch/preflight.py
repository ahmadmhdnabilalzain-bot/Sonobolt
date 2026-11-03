"""Read-only MVSEP schema preflight. No separation, upload or account mutation."""
import argparse
from collections import Counter
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import time
import urllib.parse

API = 'https://de2.mvsep.com'
ENDPOINTS = frozenset(('/api/app/user', '/api/app/queue/summary',
    '/api/app/algorithms', '/api/separation/get'))
JSON_CAP = 2*1024*1024
SCHEMA_KEYS = frozenset(('success','status','data','name','email','api_token',
    'premium_minutes','premium_enabled','long_filenames_enabled','current_queue',
    'queued','processing','ahead','estimated_wait_seconds','throughput_per_min',
    'queue','plan','in_process','premium','registered','unregistered','count',
    'render_id','orientation','price_coefficient','algorithm_fields','options',
    'algorithm_group','algorithm_group_id','audio_widget','order_id','usage','rating',
    'hash','link','message','files','input_file','algorithm','algorithm_description',
    'output_format','tags','date','queue_count','current_order','finished_chunks',
    'all_chunks','url','path','filename','file_name','type','stem','size','bytes',
    'file','download_url','download','ext','extension','format','duration','id',
    'label','title','required','default','value','key','min','max'))
STATUSES = frozenset(('not_found','waiting','processing','distributing','merging','done','failed'))


def kind(value):
    return {type(None):'null',bool:'boolean',int:'integer',float:'number',
        str:'string',list:'array',dict:'object'}.get(type(value),'unsupported')


def safe_shape(value, depth=0):
    """Never copy arbitrary keys or string values from an untrusted response."""
    result = {'type':kind(value)}
    if type(value) is dict:
        result['count'] = len(value)
        result['unknown_key_count'] = sum(key not in SCHEMA_KEYS for key in value)
        if depth < 4:
            result['fields'] = {key:safe_shape(value[key],depth+1)
                for key in sorted(SCHEMA_KEYS.intersection(value))}
    elif type(value) is list:
        result['count'] = len(value)
        result['sampled_item_types'] = dict(Counter(kind(item) for item in value[:12]))
        if depth < 4:
            result['sampled_items'] = [safe_shape(item,depth+1) for item in value[:3]]
    return result


def number(value):
    """Finite nonnegative numeric fields only; no booleans or arbitrary strings."""
    if type(value) in (int,float):
        return value if 0 <= value <= 10**12 and math.isfinite(value) else None
    if type(value) is str and len(value) <= 32 and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',value):
        parsed = float(value)
        return parsed if math.isfinite(parsed) and parsed <= 10**12 else None
    return None


def project_response(endpoint, payload):
    if endpoint not in ENDPOINTS:
        raise ValueError('endpoint_not_allowed')
    root = payload if type(payload) is dict else {}
    data = root.get('data')
    result = {'shape':safe_shape(payload),
        'api_success':root.get('success') if type(root.get('success')) is bool else None}
    if endpoint == '/api/app/user':
        data = data if type(data) is dict else {}
        enabled = data.get('premium_enabled')
        enabled = (int(enabled) if type(enabled) is bool else number(enabled))
        queue = data.get('current_queue')
        result.update(premium_enabled=enabled if enabled in (0,1) else None,
            premium_minutes=number(data.get('premium_minutes')),
            current_queue_count=len(queue) if type(queue) is list else number(queue),
            current_queue_shape=safe_shape(queue))
    elif endpoint == '/api/app/queue/summary':
        data = data if type(data) is dict else root
        result['queue'] = {key:number(data.get(key)) for key in
            ('queued','processing','ahead','estimated_wait_seconds','throughput_per_min')}
    elif endpoint == '/api/app/algorithms':
        rows = payload if type(payload) is list else data if type(data) is list else []
        matches = [row for row in rows if type(row) is dict and number(row.get('render_id')) == 63]
        result['model63_match_count'] = len(matches)
        result['model63'] = ({'render_id':63,'orientation':number(matches[0].get('orientation')),
            'price_coefficient':number(matches[0].get('price_coefficient')),
            'algorithm_fields_shape':safe_shape(matches[0].get('algorithm_fields'))}
            if len(matches) == 1 else None)
        # Avoid sampling unrelated algorithm names or option dictionaries.
        result['shape'] = {'type':kind(payload),'array_rows':len(rows)}
    else:
        data = data if type(data) is dict else {}
        status = root.get('status')
        result['job_status'] = status if type(status) is str and status in STATUSES else None
        result['output_format_numeric'] = number(data.get('output_format'))
        result['input_file_shape'] = safe_shape(data.get('input_file'))
        result['files_shape'] = safe_shape(data.get('files'))
    return result


def existing_hash(private_inputs):
    """Optional known saved source URL only; unsupported descriptors are skipped."""
    try:
        value = json.loads(private_inputs)
        if type(value) is not dict or type(value.get('source')) is not str:
            return None
        url = urllib.parse.urlsplit(value['source'])
        if url.scheme != 'https' or url.netloc != 'de2.mvsep.com' or url.fragment:
            return None
        match = re.fullmatch(r'/storage/temp/([0-9a-f]{2})/([^/]+)',url.path)
        if not match:
            return None
        name = urllib.parse.unquote(match[2])
        job = re.fullmatch(r'[0-9]{14}-([0-9a-f]{10})-[A-Za-z0-9][A-Za-z0-9_.-]*\.mp3',name)
        query = urllib.parse.parse_qs(url.query,strict_parsing=True)
        if not job or job[1][:2] != match[1] or set(query)-{'dl'} or any(len(v)!=1 for v in query.values()):
            return None
        return name
    except (ValueError,TypeError):
        return None


def get_json(endpoint, token=None, params=None):
    """Fixed-origin GET with no redirects/retries and bounded decoded JSON."""
    if endpoint not in ENDPOINTS:
        raise ValueError('endpoint_not_allowed')
    if importlib.metadata.version('requests') != '2.34.2':
        raise ValueError('requests_version_mismatch')
    import requests
    query = dict(params or {})
    if set(query)-{'hash','mirror'} or (query and endpoint != '/api/separation/get'):
        raise ValueError('query_not_allowed')
    if endpoint == '/api/separation/get' and (type(query.get('hash')) is not str
            or not 1 <= len(query['hash']) <= 512 or type(query.get('mirror')) is not int
            or query['mirror'] != 0):
        raise ValueError('query_not_allowed')
    if endpoint in ('/api/app/user','/api/app/queue/summary'):
        if not token:
            raise ValueError('key_missing_or_invalid')
        query['api_token'] = token
    elif token is not None:
        raise ValueError('key_scope_not_allowed')
    started = time.monotonic()
    with requests.Session() as session:
        session.trust_env = False
        session.mount('https://',requests.adapters.HTTPAdapter(max_retries=0))
        with session.get(API+endpoint,params=query,timeout=(10,30),allow_redirects=False,
                         stream=True,headers={'Accept':'application/json'}) as response:
            status = response.status_code
            if status != 200:
                return {'HTTP_status':status,'observation':'http_not_200'}
            body = bytearray()
            for block in response.iter_content(65536):
                body.extend(block)
                if len(body)>JSON_CAP or time.monotonic()-started>60:
                    raise ValueError('response_bound_exceeded')
            def reject_constant(value):
                raise ValueError('nonfinite_JSON')
            def unique_object(pairs):
                value = {}
                for key,item in pairs:
                    if key in value:
                        raise ValueError('duplicate_JSON_field')
                    value[key] = item
                return value
            payload = json.loads(body,parse_constant=reject_constant,object_pairs_hook=unique_object)
            return {'HTTP_status':status,'observation':'json_projected',
                **project_response(endpoint,payload)}


def run_probe(token, *, private_inputs=None, fetch=None):
    if type(token) is not str or not 1 <= len(token) <= 512 or any(ord(c)<=32 or ord(c)==127 for c in token):
        raise ValueError('key_missing_or_invalid')
    fetch = get_json if fetch is None else fetch
    observed = {}
    for label,endpoint,secret in (('user','/api/app/user',token),
            ('queue','/api/app/queue/summary',token),('algorithms','/api/app/algorithms',None)):
        try:
            observed[label] = fetch(endpoint,secret)
        except Exception as error:
            observed[label] = {'observation':'request_or_schema_failed',
                'exception_type':type(error).__name__ if type(error).__name__ in
                    ('ValueError','TypeError','Timeout','ConnectionError','SSLError','ReadTimeout','ConnectTimeout') else 'Exception'}
    task = existing_hash(private_inputs) if private_inputs is not None else None
    if task:
        try:
            observed['existing_result'] = fetch('/api/separation/get',None,{'hash':task,'mirror':0})
        except Exception:
            observed['existing_result'] = {'observation':'request_or_schema_failed'}
    else:
        observed['existing_result'] = {'observation':'not_requested' if private_inputs is None else 'unsupported_private_descriptor_skipped'}
    user,queue,algorithms = (observed[name] for name in ('user','queue','algorithms'))
    q = queue.get('queue',{})
    model = algorithms.get('model63') or {}
    eligible = (user.get('api_success') is True and user.get('premium_enabled')==0
        and queue.get('HTTP_status')==200 and queue.get('api_success') is not False
        and q.get('queued')==0 and q.get('processing')==0
        and algorithms.get('HTTP_status')==200 and algorithms.get('api_success') is not False
        and algorithms.get('model63_match_count')==1
        and model.get('orientation') in (0,1) and model.get('price_coefficient')==1)
    return {'schema':'MVSEP-read-only-preflight-v1','status':'preflight_observed',
        'endpoints':observed,'configuration_allows_free_serial_attempt':bool(eligible),
        'daily_quota_remaining':None,'separation_POST_count':0,'audio_uploads':0,
        'billing_or_account_mutations':0,
        'limitations':['Account configuration is not proof of remaining daily quota or completion of thirty jobs.',
            'Shape observations omit arbitrary keys and every raw string value.',
            'No separation, audio acquisition, output quality or native clock was tested.']}


def main(argv=None):
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--existing-result',action='store_true')
    args=parser.parse_args(argv)
    raw_key=os.environ.get('MVSEP_API_KEY','')
    key=raw_key.strip()
    try:
        result=run_probe(key,
            private_inputs=os.environ.get('MVSEP_OUTRO_INPUTS') if args.existing_result else None)
        code=0 if result['endpoints']['user'].get('HTTP_status')==200 and result['endpoints']['user'].get('api_success') is True else 2
    except Exception as error:
        result={'schema':'MVSEP-read-only-preflight-v1','status':'preflight_refused',
            'reason':'key_missing_or_invalid' if type(error) is ValueError and error.args==('key_missing_or_invalid',) else 'local_preflight_failure',
            'separation_POST_count':0,'audio_uploads':0,'billing_or_account_mutations':0}
        code=2
    result['credential_input']={'present':bool(raw_key),
        'outer_whitespace_removed':raw_key!=key}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({'status':result['status'],'exit_code':code,'separation_POST_count':0}))
    return code


if __name__=='__main__':
    raise SystemExit(main())
