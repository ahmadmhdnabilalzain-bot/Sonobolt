"""Transport four fixed completed public corpus artifacts. No inference or DSP."""
import argparse
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import re
import shutil
import stat
import subprocess
import time
import zipfile

REPO='ahmadmhdnabilalzain-bot/djai-engine'
PARENT='ea0e610872faec342d6ba76d0e427f8063b432ce'
QUALIFIED='8994e3b9d9f7501951bf69232c6539e4cd85d370'
RUN=38577791288
SOURCE='03af27c8cbc09c3c9e008c934ac7973e4816e5e8'
CATALOG_SHA='4677f24629158a7fe0d147eefc44ec08cd2461f172e7ce3e5fdf4f35be4b4ba8'
ARTIFACTS=[(0,11904335629,973173100,'2cf80dcf4d8a7c8592d6926114a8d04ea7836330df0cbf1150abed21055d40ef'),
           (1,11902947554,911615937,'2de5bac2946e8cdf171c3343fe9a4f891173babe52746cece9c5b35f8448c118'),
           (2,11905016665,720744696,'081c88e8710746070819728ac9be9c80edf77a641876842f00611970e84cf994'),
           (3,11906035794,964189030,'3b7d6667755af76278e31b78c69ceaef7c8608d4059828cbe881f81b1761d01c')]
FIRST_RENDERS={'jamendo-168941-track-01','jamendo-271537-track-01'}
RENDERS=FIRST_RENDERS|{'jamendo-157912-track-01','archive-uyirinvali'}
PATHS={'.github/workflows/natural-corpus-artifact-report.yml','development/natural-corpus-artifact-report/report.py'}
MAX_METADATA=64*1024**2
MAX_DELIVERY=128*1024**2

def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(data)
def dump(path,obj):write(path,(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
def safe(text):return re.sub(r'https?://\S+','[URL omitted]',str(text))[:1600]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if head!=os.environ.get('GITHUB_SHA') or head!=os.environ.get('APPROVED_SOURCE_SHA'):
        raise ValueError('Exact approved source head required')
    if subprocess.check_output(['git','rev-parse','HEAD^'],cwd=root,text=True).strip()!=PARENT:
        raise ValueError('Exact reviewed direct source parent required')
    if subprocess.check_output(['git','rev-parse',PARENT+'^'],cwd=root,text=True).strip()!=QUALIFIED:
        raise ValueError('Separate qualified software ancestry differs')
    if set(subprocess.check_output(['git','diff','--name-only',QUALIFIED,PARENT],cwd=root,text=True).splitlines())!=PATHS:
        raise ValueError('Original two-path source baseline differs')
    if subprocess.check_output(['git','diff','--name-only',QUALIFIED,head,'--','src','tests'],cwd=root,text=True).strip():
        raise ValueError('Canonical source or tests changed')
    if set(subprocess.check_output(['git','diff','--name-only',PARENT,head],cwd=root,text=True).splitlines())!=PATHS:
        raise ValueError('Unexpected source changes')
    subprocess.run(['git','diff','--check',PARENT,head],cwd=root,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    work=args.work_root.absolute()
    if work.exists() or work.is_symlink():raise FileExistsError('Fresh exclusive work root required')
    work.mkdir(parents=True,exist_ok=False)
    export=work/'export';export.mkdir()
    started=time.monotonic();stage='admission'
    report={'schema':'fixed-public-corpus-artifact-transport-v1','status':'preparing','helper_head':head,
            'direct_source_parent':PARENT,'qualified_software_parent':QUALIFIED,'selected_run_id':RUN,'selected_run_attempt':1,'selected_source_head':SOURCE,
            'models_inference_audio_processing':False,'engine_rerun':False,'holdouts_processed':False,
            'scope':'four original six-case development artifacts; original large ZIPs remain on this runner until job end',
            'original_console_logs_refetched':False,
            'original_console_log_status':'not refetched; original console logs already retained separately on PC; no API log dependency',
            'metadata_scope':'all original JSON/TXT/LOG members, including retained analysis/model/voice/word/selection/refusal evidence; omitted producer fields remain unavailable and are never reconstructed',
            'original_linux_physical_owners_not_reestablished':True,'artifacts':[]}
    def remaining():
        value=550-(time.monotonic()-started)
        if value<=0:raise TimeoutError('Bounded transport deadline exceeded')
        return value
    def api(endpoint):
        result=subprocess.run(['gh','api','repos/'+REPO+endpoint],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=remaining())
        if result.returncode:raise RuntimeError('Read-only official metadata request failed')
        if len(result.stdout)>2*1024**2:raise ValueError('Official metadata exceeds bound')
        return result.stdout
    def space(label,required):
        usage=shutil.disk_usage(work.parent)
        row={'stage':label,'parent':str(work.parent.resolve()),'filesystem_device':work.parent.stat().st_dev,
             'total_bytes':usage.total,'free_bytes':usage.free,'used_bytes':usage.used,'required_bytes':required,'no_cleanup':True}
        report.setdefault('filesystem',[]).append(row)
        dump(export/('FILESYSTEM-'+label+'.json'),row)
        if usage.free<required:raise ValueError('Insufficient measured transport capacity')
    try:
        space('before',8*1024**3)
        run_raw=api('/actions/runs/'+str(RUN));run=json.loads(run_raw)
        if run['id']!=RUN or run['head_sha']!=SOURCE or run['run_attempt']!=1 or run['event']!='workflow_dispatch':
            raise ValueError('Original selected run differs')
        write(export/'ORIGINAL-RUN-API.json',run_raw)
        jobs_raw=api('/actions/runs/'+str(RUN)+'/jobs?per_page=100');jobs=json.loads(jobs_raw)['jobs']
        write(export/'ORIGINAL-JOBS-API.json',jobs_raw)
        # Full checkout includes the published source branch. This is an exact Git blob, not new media.
        catalog_raw=subprocess.check_output(['git','show',SOURCE+':development/natural-intro-corpus-current/catalog.json'],cwd=root)
        if hashlib.sha256(catalog_raw).hexdigest()!=CATALOG_SHA:raise ValueError('Original fixed catalogue differs')
        catalog=json.loads(catalog_raw)['tracks']
        if len(catalog)!=30 or sum(r['split']=='development' for r in catalog)!=24 or sum(r['split']=='holdout' for r in catalog)!=6:
            raise ValueError('Original thirty-case denominator differs')
        write(export/'ORIGINAL-CATALOG.json',catalog_raw)
        source_rows={r['id']:r for r in catalog};development=[r['id'] for r in catalog if r['split']=='development']
        metadata_bytes=delivery_bytes=0;observed_sources={};rendered=set();deliveries=[]
        for shard,artifact_id,size,digest in ARTIFACTS:
            stage='artifact-'+str(artifact_id);remaining()
            raw=api('/actions/artifacts/'+str(artifact_id));record=json.loads(raw)
            expected_name=f'natural-corpus-dev-{shard}-{RUN}-1'
            if (record['id']!=artifact_id or record['name']!=expected_name or record['size_in_bytes']!=size
                    or record.get('digest')!='sha256:'+digest or record['expired']
                    or record['workflow_run']['id']!=RUN or record['workflow_run']['head_sha']!=SOURCE):
                raise ValueError('Original official artifact identity differs')
            write(export/('ORIGINAL-ARTIFACT-'+str(artifact_id)+'-API.json'),raw)
            job=next(j for j in jobs if j['name']==f'development ({shard})')
            if job['status']!='completed':raise ValueError('Selected job is not complete')
            zip_path=work/(str(artifact_id)+'.zip')
            with zip_path.open('xb') as output:
                result=subprocess.run(['gh','api','repos/'+REPO+'/actions/artifacts/'+str(artifact_id)+'/zip'],cwd=root,
                                      stdout=output,stderr=subprocess.PIPE,timeout=remaining())
            if result.returncode:raise RuntimeError('Official artifact download failed; no automatic retry')
            if zip_path.stat().st_size!=size or sha(zip_path)!=digest:raise ValueError('Original ZIP size/server digest differs')
            row={'artifact_id':artifact_id,'shard':shard,'zip_bytes':size,'zip_sha256':digest,'server_digest_verified':True,'original_job_id':job['id'],'exports':[]}
            report['artifacts'].append(row)
            with zipfile.ZipFile(zip_path) as z:
                infos=z.infolist();names=z.namelist()
                if len(names)!=len(set(names)) or len(names)>10000 or sum(i.file_size for i in infos)>8*1024**3:
                    raise ValueError('Original ZIP membership/expanded bound differs')
                for info in infos:
                    p=PurePosixPath(info.filename)
                    if p.is_absolute() or any(v in ('..','.') or ':' in v or '\\' in v for v in p.parts) or stat.S_ISLNK(info.external_attr>>16):
                        raise ValueError('Unsafe original ZIP member')
                    if p.suffix.lower() in ('.pt','.pth','.bin','.ckpt','.safetensors'):raise ValueError('Unexpected model weights')
                if z.testzip() is not None:raise ValueError('Original ZIP CRC failure')
                row.update(member_count=len(names),uncompressed_bytes=sum(i.file_size for i in infos),all_member_CRC_verified=True,
                           original_members=[{'name':i.filename,'bytes':i.file_size,'CRC32':i.CRC} for i in infos])
                summaries=[n for n in names if n.endswith('/compact/SUMMARY.json')]
                if len(summaries)!=1:raise ValueError('Original summary is not unique')
                summary_name=summaries[0];prefix=summary_name[:-len('compact/SUMMARY.json')]
                summary=json.loads(z.read(summary_name));expected_ids=development[shard*6:(shard+1)*6]
                if (summary['source_commit']!=SOURCE or summary['development_shard']!=shard or summary['completed_cases']!=6
                        or summary['execution_case_ids']!=expected_ids or summary['frozen_case_denominator']!=30
                        or summary['phase_case_denominator']!=24 or summary['execution_case_denominator']!=6):
                    raise ValueError('Original fixed shard summary differs')
                manifest=json.loads(z.read(prefix+'RETURN-MANIFEST.json'))['files']
                for relative,r in manifest.items():
                    member=prefix+'compact/'+relative
                    if member not in names or z.getinfo(member).file_size!=r['bytes']:raise ValueError('Original compact membership differs')
                    with z.open(member) as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
                    if actual!=r['sha256']:raise ValueError('Original compact hash differs')
                row['compact_original_hashes_verified']=True
                for case in summary['cases']:
                    cid=case['case_id'];declared=source_rows[cid]
                    if cid not in expected_ids:raise ValueError('Unexpected case/holdout')
                    member=prefix+'cases/'+cid+'/source.mp3';info=z.getinfo(member)
                    s1=hashlib.sha1();s256=hashlib.sha256()
                    with z.open(member) as source:
                        while block:=source.read(1024**2):s1.update(block);s256.update(block)
                    if (info.file_size!=declared['expected_bytes'] or s1.hexdigest()!=declared['published_source_hash']['value']
                            or s256.hexdigest()!=case['source_sha256']):raise ValueError('Original source identity differs')
                    if s256.hexdigest() in observed_sources:raise ValueError('Identical observed recordings in fixed twenty-four')
                    observed_sources[s256.hexdigest()]=cid
                    if case['status']=='rendered_engineering_only':
                        if cid not in RENDERS:raise ValueError('Unexpected render export scope')
                        rendered.add(cid)
                        for basename in ('prepared.mp3','intro.wav','preview.wav'):
                            member=prefix+'compact/'+cid+'/'+basename;info=z.getinfo(member)
                            deliveries.append({'artifact_id':artifact_id,'case_id':cid,'basename':basename,'member':member,
                                               'bytes':info.file_size,'sha256':manifest[cid+'/'+basename]['sha256']})
                for info in infos:
                    if info.is_dir() or PurePosixPath(info.filename).suffix.lower() not in ('.json','.txt','.log'):continue
                    if info.file_size>4*1024**2 or metadata_bytes+info.file_size>MAX_METADATA:
                        report['metadata_bound_refusal']={'artifact_id':artifact_id,'original_member':info.filename,
                            'member_bytes':info.file_size,'already_exported_original_metadata_bytes':metadata_bytes,
                            'metadata_leaf_limit_bytes':4*1024**2,'metadata_total_limit_bytes':MAX_METADATA}
                        raise ValueError('Small metadata bound exceeded')
                    data=z.read(info);metadata_bytes+=len(data)
                    output=export/'original-metadata'/str(artifact_id)/Path(*PurePosixPath(info.filename).parts);write(output,data)
                    row['exports'].append({'original_member':info.filename,'output':str(output.relative_to(export)),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
                row['original_summary']=summary
            print(json.dumps({'artifact_id':artifact_id,'server_digest_CRC_original_hashes_verified':True,'case_counts':summary['counts']},sort_keys=True),flush=True)
        if rendered!=RENDERS or len(observed_sources)!=24:raise ValueError('Exact selected render/source scope differs')
        if len(deliveries)!=12 or len({(d['case_id'],d['basename']) for d in deliveries})!=12:
            raise ValueError('Exact existing derivative membership differs')
        all_fit=all(d['bytes']<=40*1024**2 for d in deliveries) and sum(d['bytes'] for d in deliveries)<=MAX_DELIVERY
        selected=RENDERS if all_fit else FIRST_RENDERS
        chosen=[d for d in deliveries if d['case_id'] in selected]
        if any(d['bytes']>40*1024**2 for d in chosen) or sum(d['bytes'] for d in chosen)>MAX_DELIVERY:
            raise ValueError('Fixed first-two deliveries exceed unchanged bound')
        stage='existing-deliveries'
        # Select the whole delivery scope only after every original ZIP/compact/source proof passed.
        for artifact_id in sorted({d['artifact_id'] for d in chosen}):
            remaining()
            with zipfile.ZipFile(work/(str(artifact_id)+'.zip')) as z:
                for d in chosen:
                    if d['artifact_id']!=artifact_id:continue
                    data=z.read(d['member'])
                    if len(data)!=d['bytes'] or hashlib.sha256(data).hexdigest()!=d['sha256']:
                        raise ValueError('Original delivery bytes changed')
                    output=export/'delivery'/d['case_id']/d['basename'];write(output,data);delivery_bytes+=len(data)
                    row=next(r for r in report['artifacts'] if r['artifact_id']==artifact_id)
                    row['exports'].append({'original_member':d['member'],'output':str(output.relative_to(export)),
                                           'bytes':len(data),'sha256':d['sha256']})
        space('after',0)
        report.update(status='complete',elapsed_seconds=time.monotonic()-started,metadata_bytes=metadata_bytes,delivery_bytes=delivery_bytes,
                      actual_twenty_four_source_sha256_distinct=True,full_twenty_four_source_byte_joins_verified=True,
                      original_case_source_sha256={cid:digest for digest,cid in observed_sources.items()},
                      rendered_original_ids=sorted(rendered),rendered_delivery_ids=sorted(selected),
                      delivery_scope='all four original renders' if all_fit else 'fixed original first two; all four derivatives exceed unchanged total or leaf bound',
                      musical_qualified=False)
        remaining();dump(export/'REPORT.json',report)
        print(json.dumps({'status':'complete','artifacts':len(report['artifacts']),'selected_cases':24,'renders_exported':len(selected),'musical_qualified':False}),flush=True)
    except BaseException as error:
        report.update(status='failed',failed_stage=stage,error_type=type(error).__name__,
                      error='Bounded transport/refusal; original files and partials retained, no automatic retry',elapsed_seconds=time.monotonic()-started)
        dump(export/'FAILED-REPORT.json',report)
        raise RuntimeError('Fixed original-artifact transport did not complete; safe report retained') from None

if __name__=='__main__':main()
