"""Explicit publisher-verified feature archive; frozen metadata-only pilot."""
from pathlib import Path,PurePosixPath
import hashlib,json,socket,threading,time,urllib.request,zipfile,shutil
import numpy as np
from djai.audio import ROOT
from djai.cache import atomic_json,file_hash

DEST=ROOT/'benchmarks/gtzan-features-pilot'
URL='https://zenodo.org/api/records/13922116/files/gtzan.zip/content'
SIZE=306944985
MD5='39a7dfe6a6b0a5279a94d770506db879'
ANN_COMMIT='fd9fcc0896cb78730bae735102c8753ef3a3badd'
ANN_BASE=f'https://raw.githubusercontent.com/CPJKU/beat_this_annotations/{ANN_COMMIT}/'
GENRES=['blues','classical','country','disco','hiphop','jazz','metal','pop','reggae','rock']
IDS=[f'gtzan_{genre}_{2 if genre=="jazz" else 0:05d}' for genre in GENRES]


def verify(path):
    md5=hashlib.md5()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):md5.update(block)
    if path.stat().st_size!=SIZE or md5.hexdigest()!=MD5:raise ValueError('Archive size/MD5 mismatch')
    return file_hash(path)


def acquire():
    path=DEST/'gtzan.zip'
    if path.exists():return path,verify(path)
    partial=DEST/'gtzan.zip.part'
    started=time.monotonic()
    try:
        with urllib.request.urlopen(URL,timeout=45) as response,partial.open('xb') as output:
            def expire():
                try:response.fp.raw._sock.shutdown(socket.SHUT_RDWR)
                except (AttributeError,OSError):pass
            timer=threading.Timer(600,expire);timer.daemon=True;timer.start()
            try:
                size=0
                for block in iter(lambda:response.read(65536),b''):
                    if time.monotonic()-started>600:raise TimeoutError('600-second archive deadline')
                    size+=len(block)
                    if size>SIZE:raise ValueError('Download exceeded expected size')
                    output.write(block)
            finally:timer.cancel()
        digest=verify(partial)
        partial.rename(path)
        return path,digest
    except Exception as error:
        atomic_json(DEST/'acquisition-failure.json',{'error':f'{type(error).__name__}: {error}',
            'url':URL,'received_bytes':partial.stat().st_size if partial.exists() else 0,
            'elapsed_seconds':time.monotonic()-started,'deadline_seconds':600})
        raise


def safe_member(info):
    if chr(92) in info.orig_filename:
        raise ValueError('Backslash in original ZIP member')
    name=PurePosixPath(info.filename)
    if name.is_absolute() or '..' in name.parts or '\\' in info.filename or ':' in info.filename:
        raise ValueError('Unsafe ZIP member')
    if info.file_size>900*1024**2:raise ValueError('Oversized archive member')
    return name


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    policy={'ids':IDS,'selection':'First numbered track per supplied genre; jazz 00000 and 00001 excluded before inference for documented label defects, selecting 00002.',
        'defect_source':'https://arxiv.org/html/1306.1461v2#S2.T2',
        'defects_excluded':{'gtzan_jazz_00000':'Table 2: Bernstein orchestral work labeled Jazz',
                            'gtzan_jazz_00001':'Table 2: Bernstein orchestral work labeled Jazz'},
        'defect_review':'Table 2 reviewed: selected IDs have no listed exact/recording duplicate pair or distortion. Not an exhaustive clean-data guarantee; artist overlap/cross-dataset song overlap unverified.',
        'frozen_before_predictions':True,'feature_license':'CC-BY-4.0','feature_source':URL,
        'annotation_license':'MIT','annotation_commit':ANN_COMMIT}
    frozen=DEST/'selection.json'
    if frozen.exists():
        if json.loads(frozen.read_text(encoding='utf-8'))!=policy:raise ValueError('Selection policy changed')
    else:atomic_json(frozen,policy)
    archive,digest=acquire()
    print('ARCHIVE_VERIFIED',archive,digest,flush=True)
    with zipfile.ZipFile(archive) as outer:
        entries=outer.infolist()
        for entry in entries:safe_member(entry)
        print('MEMBERS',[(v.filename,v.file_size) for v in entries[:20]],flush=True)
        bundles=[v for v in entries if v.filename.endswith('.npz')]
        if len(bundles)!=1:raise ValueError('Expected one publisher NPZ bundle')
        bundle=DEST/'gtzan.npz'
        if not bundle.exists():
            with outer.open(bundles[0]) as source,bundle.open('xb') as target:shutil.copyfileobj(source,target,1024*1024)
    items=[]
    with zipfile.ZipFile(bundle) as features:
        entries=features.infolist()
        for entry in entries:safe_member(entry)
        print('FEATURE_MEMBERS',[(v.filename,v.file_size) for v in entries[:5]],flush=True)
        for ident in IDS:
            matches=[v for v in entries if ident in v.filename and v.filename.endswith('.npy')]
            if len(matches)!=1:raise ValueError('Ambiguous/missing feature identity '+ident)
            entry=matches[0]
            if entry.file_size>16*1024**2:raise ValueError('Pilot feature exceeds size budget')
            path=DEST/(ident+'.npy')
            if not path.exists():
                with features.open(entry) as source,path.open('xb') as target:shutil.copyfileobj(source,target)
            array=np.load(path,allow_pickle=False)
            if array.ndim!=2 or not np.isfinite(array).all():raise ValueError('Invalid spectrogram')
            ann_url=ANN_BASE+f'gtzan/annotations/beats/{ident}.beats'
            ann=DEST/(ident+'.beats')
            if not ann.exists():
                with urllib.request.urlopen(ann_url,timeout=30) as response:data=response.read(65537)
                if len(data)>65536:raise ValueError('Annotation exceeds budget')
                ann.write_bytes(data)
            items.append({'id':ident,'genre':ident.split('_')[1],'feature_path':str(path),
                'feature_sha256':file_hash(path),'feature_shape':list(array.shape),'feature_dtype':str(array.dtype),
                'bundle_member':entry.filename,'bundle_crc32':entry.CRC,
                'annotation_path':str(ann),'annotation_sha256':file_hash(ann),'annotation_url':ann_url})
    for name,url in [('ANNOTATION-LICENSE',ANN_BASE+'LICENSE')]:
        if not (DEST/name).exists():
            with urllib.request.urlopen(url,timeout=30) as response:(DEST/name).write_bytes(response.read(30000))
    if not (DEST/'FEATURE-LICENSE.txt').exists():
        (DEST/'FEATURE-LICENSE.txt').write_text(
            'Publisher license: CC BY 4.0, https://creativecommons.org/licenses/by/4.0/\n'
            'Source: https://zenodo.org/records/13922116\n'
            'Attribution: Francesco Foscarin, Jan Schlueter and Gerhard Widmer, Beat This! ISMIR 2024; '
            'GTZAN by George Tzanetakis and Perry Cook.\n'
            'This declaration concerns publisher spectrograms, not original audio.\n',encoding='utf-8')
    atomic_json(DEST/'manifest.json',{'status':'complete','selection_sha256':file_hash(frozen),'items':items,
        'archive':{'path':str(archive),'bytes':SIZE,'md5':MD5,'sha256':digest,'url':URL,'license':'CC-BY-4.0',
                   'publisher_record':'https://zenodo.org/records/13922116'},'bundle_sha256':file_hash(bundle),
        'attribution':'Francesco Foscarin, Jan Schlueter and Gerhard Widmer, Beat This! (ISMIR 2024); source GTZAN by Tzanetakis and Cook.',
        'scope':'Publisher features only. No original audio acquired. GTZAN excluded at dataset level from small0 training; song overlap unknown.'})


if __name__=='__main__':main()
