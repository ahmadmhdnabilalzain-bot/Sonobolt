"""Bounded listening exports of actual experimental WAVs; originals stay authoritative."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import subprocess
import time

BASE=Path('/tmp/djai-three-song-demo-20261013')
RUN=BASE/'demo/run-v1'
FFMPEG=Path('/usr/bin/ffmpeg')
FFPROBE=Path('/usr/bin/ffprobe')
ATTRIBUTION=('Music: Josh Woodward — Rebound, Already There, The Vagabond. '
             'Source: https://www.joshwoodward.com/ . Licensed CC BY 4.0: '
             'https://creativecommons.org/licenses/by/4.0/ . '
             'DJAI experimental edits: instrumental prefixes, tempo/EQ transitions and mix arrangement.')


def remaining(deadline):
    value=deadline-time.monotonic()
    if not math.isfinite(value) or value<=0:raise TimeoutError('Original export570s grant expired.')
    return value


def stamp(path):
    item=path.lstat()
    if (path.resolve()!=path or path.is_symlink() or not path.is_absolute()
            or not stat.S_ISREG(item.st_mode) or item.st_nlink!=1):
        raise ValueError('Export dependency must be a direct original regular single-link file.')
    parents=[]
    for parent in path.parents:
        meta=parent.lstat()
        if parent.resolve()!=parent or parent.is_symlink() or not stat.S_ISDIR(meta.st_mode):
            raise ValueError('Export dependency ancestor is indirect.')
        parents.append([str(parent),meta.st_dev,meta.st_ino])
    return [item.st_dev,item.st_ino,item.st_size,item.st_mtime_ns,item.st_ctime_ns,item.st_nlink,parents]


def file_reference(path,deadline,expected=None,*,allow_empty=False):
    before=stamp(path)
    if not (0 if allow_empty else 1)<=before[2]<=2*1024**3:
        raise ValueError('Export file must meet declared size bounds.')
    digest=hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda:handle.read(1024*1024),b''):
            remaining(deadline);digest.update(block)
    result={'path':str(path),'bytes':before[2],'sha256':digest.hexdigest(),'physical':before}
    if stamp(path)!=before:raise ValueError('Export file changed while hashing.')
    if expected is not None:
        if any(result[k]!=expected[k] for k in ('path','bytes','sha256')) or result['physical']!=expected['physical']:
            raise ValueError('Original rendered source authority changed.')
    return result


def owned_json(path,value):
    body=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as handle:handle.write(body)
    finally:os.close(fd)


def bounded_json(path,deadline):
    proof=file_reference(path,deadline)
    if proof['bytes']>16*1024**2:raise ValueError('ResultJSON exceeds16MiB.')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=proof['sha256']:raise ValueError('ResultJSON changed while reading.')
    value=json.loads(raw);json.dumps(value,allow_nan=False)
    return value,proof


def observe(command,deadline,folder,stem):
    stdout=folder/(stem+'.stdout');stderr=folder/(stem+'.stderr')
    with stdout.open('xb') as out,stderr.open('xb') as error:
        completed=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=out,stderr=error,
                                 check=False,timeout=remaining(deadline))
    if stdout.stat().st_size>1024*1024 or stderr.stat().st_size>1024*1024:
        raise ValueError('Export command diagnostics exceed1MiB.')
    return completed.returncode,stdout,stderr


def probe(path,deadline,folder,stem):
    command=[str(FFPROBE),'-v','error','-protocol_whitelist','file,pipe','-show_entries',
             'format=duration:stream=codec_name,codec_type,sample_rate,channels,duration,start_time',
             '-of','json',str(path)]
    code,out,error=observe(command,deadline,folder,stem)
    if code or error.stat().st_size:raise ValueError('ffprobe emitted errors for actual media.')
    value=json.loads(out.read_bytes());json.dumps(value,allow_nan=False)
    duration=float(value['format']['duration'])
    streams=[s for s in value['streams'] if s['codec_type']=='audio']
    if not math.isfinite(duration) or duration<=0 or len(streams)!=1:
        raise ValueError('Actual media requires one positive-duration audio stream.')
    return value,duration,{'command':command,'returncode':code,
        'stdout':file_reference(out,deadline,allow_empty=True),
        'stderr':file_reference(error,deadline,allow_empty=True)}


def source_proof(row):
    matches=[p for p in row['retained_dependencies'] if p['path']==row['path']]
    if len(matches)!=1 or any(matches[0][k]!=row[k] for k in ('path','bytes','sha256')):
        raise ValueError('Actual rendered output lacks one original kernel output proof.')
    return matches[0]


def main():
    started=time.monotonic();deadline=started+570
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--include-transition-clips',action='store_true')
    args=parser.parse_args()
    for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
        if os.environ.get(key)!='2':raise ValueError('Existing enclosing CPU2 resource guard required.')
    code_proof=file_reference(Path(__file__).resolve(),deadline)
    binaries=[file_reference(FFMPEG,deadline),file_reference(FFPROBE,deadline)]
    result,result_proof=bounded_json(RUN/'result.json',deadline)
    if (result.get('status')!='complete_experimental_estimated_demo'
            or result.get('production_activation') is not False
            or result.get('chorus_instruction_verified') is not False):
        raise ValueError('Actual terminal experimental render result required.')
    if Path(result['path'])!=RUN/'demo.wav':raise ValueError('Authoritative mix path differs from fixed run.')
    rows=[('DJAI-experimental-full-mix',result,source_proof(result))]
    modified=result['modified_tracks']
    if len(modified)!=3:raise ValueError('Three actual modified tracks required.')
    for index,entry in enumerate(modified):
        if entry.get('status')!='complete_experimental_native_intro_edit' or entry.get('production_activation') is not False:
            raise ValueError('Actual native experimental edit result required.')
        rows.append(('DJAI-modified-track-'+str(index+1),entry,source_proof(entry)))
    if args.include_transition_clips:
        edges=result['controls']['transitions'];clips=result['actual_render_checks']['transition_clips']
        for index,edge in enumerate(edges):
            if edge.get('edge_kind') in ('initial_instrumental_entry_from_silence','final_four_bar_ending_after_protected_second_chorus'):
                continue
            found=[c for c in clips if c['transition_index']==index+1]
            if len(found)!=1:raise ValueError('Inter-song transition lacks exact actual clip join.')
            proof=found[0]['clip_reference']
            rows.append(('DJAI-transition-'+str(index),proof,proof))
        if len(rows)!=6:raise ValueError('Exactly two genuine inter-song clips expected.')
    folder=RUN/'listening-mp3';folder.mkdir(exist_ok=False)
    receipt={'status':'preparing','experimental':True,'production_activation':False,
             'chorus_instruction_verified':False,'attribution':ATTRIBUTION,
             'source_result':result_proof,'implementation':code_proof,'binaries':binaries,'exports':[],
             'limitations':['MP3 is a lossy listening derivative; original WAV remains waveform authority.',
                            'MP3 container duration includes encoder delay/padding; no trimming or duration repair occurs.',
                            'Successful export does not verify chorus identity, phase, pitch or residual vocal isolation.']}
    sources=[];outputs=[];diagnostics=[]
    try:
        for name,row,original_proof in rows:
            source=Path(row['path'])
            if not source.is_relative_to(RUN) or source.suffix.lower()!='.wav':
                raise ValueError('Export source must be an actual WAV inside fixed run.')
            original=file_reference(source,deadline,expected=original_proof);sources.append(original)
            source_probe,source_duration,source_probe_receipt=probe(source,deadline,folder,name+'-source-probe')
            destination=folder/(name+'.mp3')
            fd=os.open(destination,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            output_owner=os.fstat(fd);os.close(fd)
            command=[str(FFMPEG),'-nostdin','-v','error','-y','-protocol_whitelist','file,pipe',
                     '-i',str(source),'-map','0:a:0','-vn','-sn','-dn','-c:a','libmp3lame',
                     '-b:a','320k','-threads','2','-metadata','artist=Josh Woodward',
                     '-metadata','title='+name,'-metadata','comment='+ATTRIBUTION,
                     '-metadata','copyright=Josh Woodward; CC BY 4.0; DJAI experimental modification',str(destination)]
            exitcode,stdout,stderr=observe(command,deadline,folder,name+'-encode')
            if exitcode or stderr.stat().st_size:raise ValueError('ActualMP3 encoding emitted an error.')
            current=destination.lstat()
            if (current.st_dev,current.st_ino,current.st_nlink)!=(output_owner.st_dev,output_owner.st_ino,1):
                raise ValueError('Owned MP3 output replaced.')
            exported=file_reference(destination,deadline)
            outputs.append(exported)
            export_probe,export_duration,export_probe_receipt=probe(destination,deadline,folder,name+'-export-probe')
            stream=next(s for s in export_probe['streams'] if s['codec_type']=='audio')
            if stream['codec_name']!='mp3' or int(stream['channels'])!=2:
                raise ValueError('Actual listening output is not stereoMP3.')
            decode_command=[str(FFMPEG),'-nostdin','-v','error','-protocol_whitelist','file,pipe',
                            '-i',str(destination),'-map','0:a:0','-threads','2','-f','null','-']
            decode_exit,decode_stdout,decode_stderr=observe(decode_command,deadline,folder,name+'-decode-check')
            if decode_exit or decode_stderr.stat().st_size:raise ValueError('Full exportedMP3 decoder reported errors.')
            delta=export_duration-source_duration
            if not -.001<=delta<=.2:raise ValueError('Actual duration difference exceeds declared MP3 encoder-delay bound.')
            file_reference(source,deadline,expected=original)
            logs=[file_reference(p,deadline,allow_empty=True) for p in (stdout,stderr,decode_stdout,decode_stderr)]
            diagnostics.extend(logs+[source_probe_receipt['stdout'],source_probe_receipt['stderr'],
                                      export_probe_receipt['stdout'],export_probe_receipt['stderr']])
            receipt['exports'].append({'source':original,'mp3':exported,'source_probe':source_probe,
                'export_probe':export_probe,'source_duration_seconds':source_duration,
                'mp3_container_duration_seconds':export_duration,'duration_difference_seconds':delta,
                'command':command,'encoder_returncode':exitcode,'encoder_stdout':str(stdout),'encoder_stderr':str(stderr),
                'source_probe_command':source_probe_receipt,'export_probe_command':export_probe_receipt,
                'full_decode_command':decode_command,'full_decoder_returncode':decode_exit,
                'full_decoder_stdout':str(decode_stdout),'full_decoder_stderr':str(decode_stderr),
                'native_diagnostic_references':logs,
                'no_t_pad_trim_filter':True})
        for original in sources+outputs+[result_proof,code_proof]+binaries:
            file_reference(Path(original['path']),deadline,expected=original)
        for original in diagnostics:
            file_reference(Path(original['path']),deadline,expected=original,allow_empty=True)
        receipt['status']='complete_experimental_listening_exports'
    except BaseException as error:
        receipt['status']='failed';receipt['error']=type(error).__name__+': '+str(error)
        raise
    finally:
        receipt['elapsed_seconds']=time.monotonic()-started
        owned_json(folder/'EXPORT-RECEIPT.json',receipt)
    remaining(deadline)
    print(json.dumps({'status':receipt['status'],'receipt':str(folder/'EXPORT-RECEIPT.json'),
                      'exports':len(receipt['exports']),'production_activation':False}))


if __name__=='__main__':main()
