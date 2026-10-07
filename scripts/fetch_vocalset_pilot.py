"""Bounded HTTP206 retrieval from official CC-BY-4.0 VocalSet audio archive."""
import io,json,time,urllib.request,zipfile,socket,threading
from pathlib import Path,PurePosixPath
import soundfile as sf
from djai.audio import ROOT
from djai.cache import atomic_json,file_hash

DEST=ROOT/'benchmarks/vocalset-pilot'
SIZE=2077087366
URL='https://zenodo.org/records/1193957/files/VocalSet.zip'
MAX_BYTES=50*1024**2


class RemoteZip(io.RawIOBase):
    def __init__(self):
        self.position=0;self.start=SIZE-131072;self.cache=(DEST/'zip-tail.bin').read_bytes()
        if len(self.cache)!=131072:raise ValueError('Incorrect retained ZIP tail')
        self.started=time.monotonic();self.transferred=131072;self.ranges=[]
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        self.position=offset if whence==0 else self.position+offset if whence==1 else SIZE+offset
        if not 0<=self.position<=SIZE:raise ValueError('Invalid ZIP seek')
        return self.position
    def read(self,n=-1):
        if n<0:n=SIZE-self.position
        if n>MAX_BYTES:raise ValueError('Unbounded archive read prohibited')
        n=min(n,SIZE-self.position)
        if not n:return b''
        position=self.position
        if not self.start<=position or position+n>self.start+len(self.cache):
            end=min(SIZE-1,position+max(n,1024**2)-1)
            if self.transferred+end-position+1>MAX_BYTES or time.monotonic()-self.started>600:
                raise ValueError('Selective archive transfer budget exceeded')
            path=DEST/f'range-{position}-{end}.bin'
            if path.exists():data=path.read_bytes()
            else:
                req=urllib.request.Request(URL,headers={'Range':f'bytes={position}-{end}'})
                with urllib.request.urlopen(req,timeout=30) as response:
                    if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {position}-{end}/{SIZE}':
                        raise ValueError('Nonexact range response')
                    def expire():
                        try:response.fp.raw._sock.shutdown(socket.SHUT_RDWR)
                        except (AttributeError,OSError):pass
                    timer=threading.Timer(max(1,600-(time.monotonic()-self.started)),expire)
                    timer.daemon=True;timer.start()
                    try:
                        data=response.read(end-position+2)
                        if time.monotonic()-self.started>600:raise TimeoutError('Archive range total deadline')
                    finally:timer.cancel()
                if len(data)!=end-position+1:raise ValueError('Truncated/oversized range')
                with path.open('xb') as output:output.write(data)
            if len(data)!=end-position+1:raise ValueError('Retained range size mismatch')
            self.transferred+=len(data)
            self.ranges.append({'start':position,'end':end,'bytes':len(data),'sha256':file_hash(path),'path':str(path)})
            self.start=position;self.cache=data
        data=self.cache[position-self.start:position-self.start+n];self.position+=len(data)
        return data


def safe(info):
    p=PurePosixPath(info.filename)
    if p.is_absolute() or '..' in p.parts or ':' in info.filename or chr(92) in info.orig_filename:
        raise ValueError('Unsafe ZIP member')
    return p


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    if not (DEST/'publisher-audio-record.json').exists():
        with urllib.request.urlopen('https://zenodo.org/api/records/1193957',timeout=30) as response:
            metadata=json.load(response)
        if metadata['metadata']['license']['id']!='cc-by-4.0':raise ValueError('Audio license not verified')
        atomic_json(DEST/'publisher-audio-record.json',metadata)
    metadata=json.loads((DEST/'publisher-audio-record.json').read_text(encoding='utf-8'))
    if metadata['metadata']['license']['id']!='cc-by-4.0':raise ValueError('Permissive audio license not verified')
    if not (DEST/'acquisition-decision.json').exists():
        atomic_json(DEST/'acquisition-decision.json',{'audio_record':'https://zenodo.org/records/1193957',
            'verified_audio_license':'CC-BY-4.0','archive_bytes':SIZE,'max_transfer_bytes':MAX_BYTES,
            'max_local_bytes':128*1024**2,'max_seconds':600,'inference_memory_mib':3072,
            'inference_seconds_per_clip':300,'scope':'Protocol singing positives, no lyric or framewise accuracy.'})
    if not (DEST/'zip-tail.bin').exists():
        start=SIZE-131072
        request=urllib.request.Request(URL,headers={'Range':f'bytes={start}-{SIZE-1}'})
        with urllib.request.urlopen(request,timeout=30) as response:
            if response.status!=206 or response.headers.get('Content-Range')!=f'bytes {start}-{SIZE-1}/{SIZE}':
                raise ValueError('Nonexact ZIP tail response')
            data=response.read(131073)
        if len(data)!=131072:raise ValueError('Wrong ZIP tail size')
        (DEST/'zip-tail.bin').write_bytes(data)
    with RemoteZip() as remote,zipfile.ZipFile(remote) as archive:
        entries=[v for v in archive.infolist() if v.filename.lower().endswith('.wav') and '__MACOSX' not in v.filename]
        for v in entries:safe(v)
        selected=[]
        for index,singer in enumerate(['female1','female2','female3','male1','male2','male3']):
            task='long_tones' if index%2==0 else 'scales'
            candidates=sorted([v for v in entries if v.filename.startswith(f'FULL/{singer}/{task}/straight/')
                               and v.filename.endswith('_a.wav')],key=lambda v:v.filename)
            if not candidates:raise ValueError('No protocol-matching clip for '+singer)
            selected.append((singer,task,candidates[0]))
        policy={'selection':'Publisher singer identities female1..3 and male1..3; alternate long_tones/scales by listed index; straight technique, vowel a; first lexical matching member.',
            'members':[v.filename for _,_,v in selected], 'frozen_before_predictions':True,
            'reference_task':'Clip-level positive for unaccompanied singing from recording protocol. No detailed vocal activity timestamps or lyric reference.',
            'training_overlap':'PANNs uses AudioSet; exact VocalSet overlap unverified.',
            'inference_policy':'Existing content_candidate thresholds unchanged. Whole-clip proportions descriptive only; majority >50% vocal_only diagnostic predeclared.'}
        frozen=DEST/'selection.json'
        if frozen.exists():
            if json.loads(frozen.read_text(encoding='utf-8'))!=policy:raise ValueError('Frozen selection changed')
        else:atomic_json(frozen,policy)
        items=[]
        for singer,task,entry in selected:
            if entry.file_size>8*1024**2:raise ValueError('Selected audio exceeds per-file extraction bound')
            path=DEST/(singer+'-'+task+'.wav')
            if not path.exists():
                with archive.open(entry) as source,path.open('xb') as output:
                    while True:
                        block=source.read(65536)
                        if not block:break
                        output.write(block)
            import zlib
            if path.stat().st_size!=entry.file_size or zlib.crc32(path.read_bytes())!=entry.CRC:
                raise ValueError('Extracted selected member size/CRC mismatch')
            info=sf.info(path)
            if not 0<info.duration<=120:raise ValueError('Selected clip outside inference bounds')
            items.append({'id':singer+'-'+task,'singer':singer,'task':task,'technique':'straight','vowel':'a',
                'audio_path':str(path),'audio_sha256':file_hash(path),'zip_member':entry.filename,
                'zip_crc32':entry.CRC,'bytes':entry.file_size,'duration_seconds':info.duration,
                'frames':info.frames,'sample_rate':info.samplerate,'channels':info.channels})
        atomic_json(DEST/'manifest.json',{'status':'complete','items':items,'license':'CC-BY-4.0',
            'audio_record':'https://zenodo.org/records/1193957','publisher_record_sha256':file_hash(DEST/'publisher-audio-record.json'),
            'selection_sha256':file_hash(frozen),'script_sha256':file_hash(Path(__file__)),
            'attribution':'Julia Wilkins, Prem Seetharaman, Alison Wahl, Bryan Pardo. VocalSet: A Singing Voice Dataset, ISMIR 2018.',
            'acquisition':{'type':'verified HTTP206 ZIP member extraction','url':URL,'complete_archive_acquired':False,
                'complete_archive_md5_verified':False,'publisher_archive_md5':'c44f60d34b8724b9a6f6d15e0a3158a9',
                'archive_bytes':SIZE,'max_requested_bytes':MAX_BYTES,'retained_ranges':remote.ranges,
                'tail':{'path':str(DEST/'zip-tail.bin'),'start':SIZE-131072,'end':SIZE-1,
                        'bytes':131072,'sha256':file_hash(DEST/'zip-tail.bin')},
                'accounted_range_bytes':remote.transferred,
                'integrity':'Exact Content-Range and lengths; complete selected ZIP entry CRCs; local SHA256. Full archive MD5 is published metadata only.'},
            'limits':policy})
        (DEST/'LICENSE.txt').write_text('Audio publisher declares CC BY 4.0: https://creativecommons.org/licenses/by/4.0/\nSource https://zenodo.org/records/1193957\nVocalSet by Julia Wilkins, Prem Seetharaman, Alison Wahl and Bryan Pardo, ISMIR 2018.\n',encoding='utf-8')
        print('COMPLETE',[(r['id'],r['duration_seconds']) for r in items],'RANGE_BYTES',remote.transferred,flush=True)


if __name__=='__main__':main()
