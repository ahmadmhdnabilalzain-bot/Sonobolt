"""Explicit verified archive acquisition and metadata-only eight-track freeze."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import shutil
import urllib.request
import zipfile
import time
import threading
import socket
import io
import sys


class RemoteZip(io.RawIOBase):
    """Strict HTTP206 ranges; retains fetched bytes and their local hashes."""
    def __init__(self):
        self.size=ASSETS['audio_mono-mic.zip'][0]
        self.position=0
        tail_path=DEST/'archives'/'audio-central-directory.bin'
        if not tail_path.exists():
            start,end=self.size-131072,self.size-1
            url='https://zenodo.org/records/3371780/files/audio_mono-mic.zip'
            request=urllib.request.Request(url,headers={'Range':f'bytes={start}-{end}'})
            with urllib.request.urlopen(request,timeout=30) as response:
                if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {start}-{end}/{self.size}':
                    raise ValueError('Server did not return exact ZIP directory range')
                data=response.read(131073)
            if len(data)!=131072:raise ValueError('Truncated ZIP directory range')
            with tail_path.open('xb') as target:target.write(data)
        self.tail=tail_path.read_bytes()
        if len(self.tail)!=131072:raise ValueError('Invalid retained ZIP directory length')
        self.cache=b''
        self.cache_start=0
        self.ranges=[]
        self.transferred=0
        self.deadline=time.monotonic()+600
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        position=offset if whence==0 else self.position+offset if whence==1 else self.size+offset
        if not 0<=position<=self.size:raise ValueError('Invalid remoteZIP seek')
        self.position=position
        return position
    def read(self,n=-1):
        if n<0:n=self.size-self.position
        n=min(n,self.size-self.position)
        if not n:return b''
        start=self.position
        if start>=self.size-len(self.tail):
            data=self.tail[start-(self.size-len(self.tail)):start-(self.size-len(self.tail))+n]
        else:
            if not self.cache_start<=start or start+n>self.cache_start+len(self.cache):
                end=min(self.size-1,start+max(n,4*1024**2)-1)
                if self.transferred+end-start+1>64*1024**2 or time.monotonic()>self.deadline:
                    raise ValueError('RemoteZIP pilot transfer budget exceeded')
                url='https://zenodo.org/records/3371780/files/audio_mono-mic.zip'
                req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{end}'})
                with urllib.request.urlopen(req,timeout=30) as response:
                    if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {start}-{end}/{self.size}':
                        raise ValueError('Server did not return requested exact ZIP range')
                    payload=response.read(end-start+2)
                if len(payload)!=end-start+1:raise ValueError('Truncated remoteZIP range')
                self.transferred+=len(payload)
                path=DEST/'archives'/f'audio-range-{start}-{end}.bin'
                if path.exists():
                    if path.read_bytes()!=payload:raise ValueError('Stored range differs')
                else:
                    with path.open('xb') as target:target.write(payload)
                self.ranges.append({'start':start,'end':end,'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),'path':str(path)})
                self.cache,self.cache_start=payload,start
            data=self.cache[start-self.cache_start:start-self.cache_start+n]
        self.position+=len(data)
        return data
from djai.cache import atomic_json,file_hash
from djai.audio import ROOT

DEST=ROOT/'benchmarks'/'guitarset-pilot'
ASSETS={'annotation.zip':(39132574,'b39b78e63d3446f2e54ddb7a54df9b10'),
        'audio_mono-mic.zip':(656927981,'275966d6610ac34999b58426beb119c3')}
EXCLUDED={'04_BN3-154-E_comp':'reported +0.409s timing offset',
          '04_Jazz1-200-B_comp':'reported +0.309s timing offset',
          '02_Funk2-119-G_comp':'reported duplicated MIDI note'}


def verify(path,size,md5):
    digest=hashlib.md5()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            digest.update(block)
    if path.stat().st_size!=size or digest.hexdigest()!=md5:
        raise ValueError('Publisher archive verification failed: '+path.name)
    return file_hash(path)


def acquire(name):
    size,md5=ASSETS[name]
    path=DEST/'archives'/name
    path.parent.mkdir(parents=True,exist_ok=True)
    url='https://zenodo.org/api/records/3371780/files/'+name+'/content'
    if not path.exists():
        partial=path.with_suffix('.part')
        if partial.exists():
            raise FileExistsError('Existing partial download retained: '+str(partial))
        deadline=time.monotonic()+600
        try:
            with urllib.request.urlopen(url,timeout=60) as source,partial.open('xb') as target:
                count=0
                # A total deadline supplements socket inactivity timeout when a
                # server trickles bytes indefinitely. Shutdown unblocks read.
                def expire():
                    try:
                        source.fp.raw._sock.shutdown(socket.SHUT_RDWR)
                    except (AttributeError,OSError):
                        pass
                timer=threading.Timer(max(0,deadline-time.monotonic()),expire)
                timer.daemon=True
                timer.start()
                try:
                    while True:
                        if time.monotonic()>deadline:
                            raise TimeoutError('Archive acquisition exceeded600seconds')
                        block=source.read(65536)
                        if not block:
                            break
                        count+=len(block)
                        if count>size:
                            raise ValueError('Archive exceeded download budget')
                        target.write(block)
                finally:
                    timer.cancel()
            verify(partial,size,md5)
            partial.replace(path)
        except Exception as error:
            atomic_json(DEST/(name+'.failure.json'),{'url':url,'error':str(error),'type':type(error).__name__,
                        'received_bytes':partial.stat().st_size if partial.exists() else 0,
                        'deadline_seconds':600})
            raise
        finally:
            partial.unlink(missing_ok=True)
    sha=verify(path,size,md5)
    print('Verified',name,flush=True)
    return {'path':str(path),'url':url,'bytes':size,'publisher_md5':md5,'sha256':sha}


def member_map(archive,suffix):
    result={}
    for info in archive.infolist():
        name=PurePosixPath(info.filename)
        if name.is_absolute() or '..' in name.parts or chr(92) in info.filename or ':' in info.filename:
            raise ValueError('Unsafe ZIP member')
        if '__MACOSX' in name.parts or name.name.startswith('._') or not name.name.endswith(suffix):
            continue
        track=name.name[:-len(suffix)]
        if track in result:
            raise ValueError('Duplicate recording in ZIP')
        result[track]=info
    return result


def extract(archive,info,path):
    if info.file_size>64*1024**2:
        raise ValueError('Selected member exceeds extraction budget')
    if path.exists():
        with archive.open(info) as source:
            expected=hashlib.sha256()
            for chunk in iter(lambda:source.read(65536),b''):
                expected.update(chunk)
        if file_hash(path)!=expected.hexdigest():
            raise ValueError('Existing selected member differs')
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    created=False
    try:
        with archive.open(info) as source,path.open('xb') as target:
            created=True
            shutil.copyfileobj(source,target,65536)
    except BaseException:
        if created:
            path.unlink(missing_ok=True)
        raise


def main(partial_audio=False):
    annotation=acquire('annotation.zip')
    with zipfile.ZipFile(annotation['path']) as archive:
        members=member_map(archive,'.jams')
        available=sorted(set(members)-set(EXCLUDED))
        # Freeze before any audio analysis: one lexicographically first solo for
        # each performer, and first comp for performers00/01. All selection inputs
        # are filenames; no predictions or annotation outcome filtering.
        selected=[next(t for t in available if t.startswith(f'{p:02d}_') and t.endswith('_solo')) for p in range(6)]
        selected += [next(t for t in available if t.startswith(f'{p:02d}_') and t.endswith('_comp')) for p in range(2)]
        frozen=DEST/'selection.json'
        selection={'tracks':selected,'policy':'First lexical eligible solo for each performer00–05; first lexical comp for00–01.',
                   'excluded':EXCLUDED,'errata_sources':['https://github.com/marl/GuitarSet/issues/5','https://github.com/marl/GuitarSet/issues/4']}
        if frozen.exists() and json.loads(frozen.read_text(encoding='utf-8'))!=selection:
            raise ValueError('Existing frozen selection differs')
        if not frozen.exists():
            atomic_json(frozen,selection)
        for track in selected:
            extract(archive,members[track],DEST/'annotations'/(track+'.jams'))
    print('Annotations ready:',selected,flush=True)
    if partial_audio:
        remote=RemoteZip()
        audio={'url':'https://zenodo.org/records/3371780/files/audio_mono-mic.zip',
               'acquisition':'Selected ZIP members through exact HTTP206 ranges',
               'full_archive_verified':False,'expected_full_bytes':ASSETS['audio_mono-mic.zip'][0],
               'integrity':'ZIP member CRC verified on decompression; local member/range SHA256 recorded. Full archive MD5 is NOT verified.'}
        audio_source=remote
    else:
        audio=acquire('audio_mono-mic.zip')
        audio_source=audio['path']
    rows=[]
    with zipfile.ZipFile(audio_source) as archive:
        members=member_map(archive,'_mic.wav')
        for track in selected:
            path=DEST/'audio'/(track+'_mic.wav')
            extract(archive,members[track],path)
            annotation_path=DEST/'annotations'/(track+'.jams')
            parts=track.split('_')
            rows.append({'id':track,'audio_path':str(path),'audio_sha256':file_hash(path),
                         'audio_zip_member':members[track].filename,'audio_zip_crc32':f'{members[track].CRC:08x}',
                         'annotation_path':str(annotation_path),'annotation_sha256':file_hash(annotation_path),
                         'performer':parts[0],'lead_sheet_group':parts[1],
                         'performance_group':'_'.join(parts[:2]),'style':parts[-1],
                         'split':'development','training_overlap':'Unknown for future pretrained models; audit before held-out claims.'})
    if partial_audio:
        audio.update(ranges=remote.ranges,downloaded_member_range_bytes=remote.transferred,
                     central_directory_sha256=file_hash(DEST/'archives'/'audio-central-directory.bin'))
    manifest={'dataset':'GuitarSet1.1.0','status':'complete','license':'CC-BY-4.0',
              'license_source':'https://zenodo.org/api/records/3371780',
              'attribution':'Qingyang Xi, Rachel M. Bittner, Johan Pauwels, Xuzhou Ye, Juan P. Bello. GuitarSet: A Dataset for Guitar Transcription. ISMIR2018. DOI10.5281/zenodo.3371780.',
              'annotation_method':'Hexaphonic per-string recordings support automated pitch/note annotation; provided JAMS preserved unchanged.',
              'archives':[annotation,audio],'selection':selection,'items':rows,
              'limitations':['Eight metadata-selected acoustic guitar examples do not establish broad music or Arabic coverage.',
                            'Lexical selection selects the same BN1-129-Eb lead sheet for all eight recordings; this pilot measures performer/texture variation, not style diversity.',
                            'Soloing recordings may have overlapping sustained strings; per-frame reference polyphony must be handled.',
                            'Same lead sheets recur across performers; group related compositions and capture variants when splitting.']}
    atomic_json(DEST/'manifest.json',manifest)
    print('Completed eight-track GuitarSet pilot',flush=True)


if __name__=='__main__':
    main(partial_audio='--partial-audio' in sys.argv)
