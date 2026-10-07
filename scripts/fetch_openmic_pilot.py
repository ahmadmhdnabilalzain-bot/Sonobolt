"""Acquire publisher OpenMIC archive and extract bounded metadata only."""
import hashlib,json,os,re,shutil,tarfile,time,urllib.request
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parents[1]/'benchmarks'/'openmic-pilot'
URL='https://zenodo.org/api/records/1432913/files/openmic-2018-v1.0.0.tgz/content'
SIZE=2623376754
MD5='e4ccf187e2bb5ab2e115416e8aafe7f4'
CAP=512*1024**2

def hashes(path):
    md5=hashlib.md5();sha=hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda:handle.read(4*1024**2),b''):md5.update(block);sha.update(block)
    return md5.hexdigest(),sha.hexdigest()

def main():
    ROOT.mkdir(exist_ok=True)
    archive=ROOT/'openmic-2018-v1.0.0.tgz'
    partial=ROOT/'openmic-2018-v1.0.0.tgz.partial'
    remaining=SIZE-(partial.stat().st_size if partial.exists() else 0)
    if shutil.disk_usage(ROOT).free<max(0,remaining)+CAP+1024**3:raise RuntimeError('Insufficient reserved space')
    deadline=time.monotonic()+7200
    if not archive.exists():
        failures=0
        while not partial.exists() or partial.stat().st_size<SIZE:
            if time.monotonic()>deadline:raise TimeoutError('Two-hour acquisition deadline')
            offset=partial.stat().st_size if partial.exists() else 0
            if offset>SIZE:raise ValueError('Oversized partial archive')
            request=urllib.request.Request(URL,headers={'Range':f'bytes={offset}-','Accept-Encoding':'identity'} if offset else {'Accept-Encoding':'identity'})
            try:
                with urllib.request.urlopen(request,timeout=30) as response:
                    status=response.status
                    if offset:
                        match=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',response.headers.get('Content-Range',''))
                        if status!=206 or not match or int(match[1])!=offset or int(match[3])!=SIZE or int(match[2])!=SIZE-1:raise ValueError('Invalid resume response')
                    elif status!=200:raise ValueError('Invalid initial response')
                    length=response.headers.get('Content-Length')
                    if length is not None and int(length)!=SIZE-offset:raise ValueError('Unexpected content length')
                    last=time.monotonic()
                    with partial.open('ab' if offset else 'wb') as out:
                        while True:
                            if time.monotonic()>deadline:raise TimeoutError('Acquisition deadline')
                            block=response.read(1024**2)
                            if not block:break
                            if out.tell()+len(block)>SIZE:raise ValueError('Publisher byte bound exceeded')
                            out.write(block)
                            if time.monotonic()-last>=30:
                                out.flush();print(json.dumps({'downloaded':out.tell(),'total':SIZE}),flush=True);last=time.monotonic()
                failures=0
            except (OSError,TimeoutError) as error:
                failures+=1
                print('Retryable network failure: '+str(error),flush=True)
                if failures>=6:raise
        digest,sha=hashes(partial)
        if partial.stat().st_size!=SIZE or digest!=MD5:raise ValueError('Archive checksum mismatch')
        partial.replace(archive)
    digest,sha=hashes(archive)
    if archive.stat().st_size!=SIZE or digest!=MD5:raise ValueError('Archive identity mismatch')
    print('Archive verified; extracting metadata only',flush=True)
    target=ROOT/'publisher-metadata';target.mkdir(exist_ok=True)
    total=0;inventory=[];seen=set()
    with tarfile.open(archive,'r|gz') as tar:
        for member in tar:
            path=PurePosixPath(member.name)
            if path.is_absolute() or '..' in path.parts or '\\' in member.name or ':' in member.name:raise ValueError('Unsafe tar path')
            if not(member.isfile() or member.isdir()):raise ValueError('Tar link/device rejected')
            if member.isdir():continue
            name=path.name
            wanted=(name in {'openmic-2018-aggregated-labels.csv','openmic-2018-individual-responses.csv','openmic-2018-metadata.csv','class-map.json','license-cc-by.txt','acknowledgement.md'} or 'checksums' in path.parts or 'partitions' in path.parts)
            if not wanted:continue
            if member.name in seen:raise ValueError('Duplicate metadata member')
            seen.add(member.name)
            if member.size<0 or total+member.size>CAP:raise ValueError('Metadata extraction cap exceeded')
            dest=target.joinpath(*path.parts)
            if not dest.resolve().is_relative_to(target.resolve()):raise ValueError('Extraction outside target')
            dest.parent.mkdir(parents=True,exist_ok=True)
            stream=tar.extractfile(member);written=0;h=hashlib.sha256()
            with dest.open('wb') as out:
                while block:=stream.read(1024**2):written+=len(block);out.write(block);h.update(block)
            if written!=member.size:raise ValueError('Incomplete tar member')
            total+=written;inventory.append({'member':member.name,'bytes':written,'sha256':h.hexdigest()})
    result={'status':'verified_archive_metadata_only','url':URL,'bytes':SIZE,'publisher_md5':MD5,'sha256':sha,'metadata_bytes':total,'metadata':inventory,'audio_extracted':False}
    (ROOT/'archive-acquisition.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result),flush=True)




def freeze_and_extract():
    import csv,collections,zipfile,pickle,codecs
    import numpy as np
    metadata=ROOT/'publisher-metadata/openmic-2018'
    archive=ROOT/'openmic-2018-v1.0.0.tgz'
    if archive.stat().st_size!=SIZE or hashes(archive)[0]!=MD5:raise ValueError('Archive integrity')
    npz=metadata/'openmic-2018.npz'
    if not npz.exists():
        with tarfile.open(archive,'r|gz') as tar:
            for m in tar:
                if m.name=='openmic-2018/openmic-2018.npz':
                    if not m.isfile() or m.size>250*1024**2:raise ValueError('NPZ metadata budget')
                    with npz.open('wb') as out:shutil.copyfileobj(tar.extractfile(m),out,1024**2)
                    break
    class Restricted(pickle.Unpickler):
        def find_class(self,module,name):
            allowed={('numpy.core.multiarray','_reconstruct'):np.core.multiarray._reconstruct,
                ('numpy','ndarray'):np.ndarray,('numpy','dtype'):np.dtype,('_codecs','encode'):codecs.encode}
            if (module,name) not in allowed:raise ValueError('Unsupported publisher array object')
            return allowed[module,name]
    with zipfile.ZipFile(npz) as z:
        with z.open('sample_key.npy') as f:
            if np.lib.format.read_magic(f)!=(1,0):raise ValueError('Unexpected NPY version')
            shape,fortran,dtype=np.lib.format.read_array_header_1_0(f)
            if shape!=(20000,) or dtype!=np.dtype('O') or fortran:raise ValueError('Invalid source-key array')
            keys=Restricted(f).load()
    if not isinstance(keys,np.ndarray) or keys.shape!=(20000,) or any(not isinstance(k,str) or not re.fullmatch(r'\d{6}_\d+',k) for k in keys):raise ValueError('Invalid sample identities')
    with np.load(npz,allow_pickle=False) as arrays:y=arrays['Y_true'];mask=arrays['Y_mask']
    if y.shape!=(20000,20) or mask.shape!=y.shape or mask.dtype!=bool or not np.isfinite(y).all() or np.any((y<0)|(y>1)):raise ValueError('Invalid reference matrices')
    if len(set(keys))!=20000:raise ValueError('Duplicate sample keys')
    index={k:i for i,k in enumerate(keys)}
    read=lambda f:list(csv.DictReader((metadata/f).open(encoding='utf-8',newline='')))
    rows=read('openmic-2018-metadata.csv')
    test=set((metadata/'partitions/split01_test.csv').read_text().splitlines())
    train=set((metadata/'partitions/split01_train.csv').read_text().splitlines())
    classes=json.loads((metadata/'class-map.json').read_text());names=sorted(classes,key=classes.get)
    checks=dict(list(csv.reader((metadata/'checksums/openmic-2018-audio.csv').open()))[1:])
    corrupt={'071826','071827','087435','095253','095259','095263','102144','113025','113604','138485'}
    allowed={'http://creativecommons.org/licenses/by/4.0/','http://creativecommons.org/licenses/by/3.0/','http://creativecommons.org/publicdomain/zero/1.0/'}
    seed='DJAI-OpenMIC-PANN-v1'
    candidates=[]
    for row in rows:
        key=row['sample_key']
        if key not in test or row['license_url'] not in allowed or key.split('_')[0] in corrupt:continue
        if int(key.split('_')[0])!=int(row['track_id']):raise ValueError('Source group mismatch')
        i=index[key];known=mask[i].tolist()
        if not any(known):continue
        candidates.append({'id':key,'archive_member':f'openmic-2018/audio/{key[:3]}/{key}.ogg',
            'publisher_md5':checks[key],'track_id':str(int(row['track_id'])),
            'recording_group':'fma-track:'+str(int(row['track_id'])),'artist_id':row['artist_id'],
            'artist':row['artist_name'],'title':row['track_title'],'track_url':row['track_url'],
            'license_url':row['license_url'],'license_title':row['license_title'],
            'source_start_seconds':float(row['start_time']),
            'labels':[int(y[i,c]>=.5) if known[c] else None for c in range(20)],
            'known_mask':known,'Y_true':y[i].tolist(),
            'selection_hash':hashlib.sha256((seed+key).encode()).hexdigest()})
    candidates.sort(key=lambda r:(r['selection_hash'],r['id']))
    selected=[];groups=set();artists=set();deficits={}
    for c,name in enumerate(names):
        for value,target in ((1,2),(0,1)):
            while sum(x['labels'][c]==value for x in selected)<target:
                eligible=[x for x in candidates if x['labels'][c]==value and x['recording_group'] not in groups]
                if not eligible or len(selected)>=60:break
                novel=[x for x in eligible if x['artist_id'] not in artists]
                chosen=(novel or eligible)[0];selected.append(chosen);groups.add(chosen['recording_group']);artists.add(chosen['artist_id'])
            count=sum(x['labels'][c]==value for x in selected)
            if count<target:deficits[f'{name}:{value}']={'target':target,'selected':count}
    train_groups={str(int(x['track_id'])) for x in rows if x['sample_key'] in train}
    if train_groups & {x['track_id'] for x in selected}:raise ValueError('Training source-group overlap')
    support={name:{'positive':sum(x['labels'][c]==1 for x in selected),'negative':sum(x['labels'][c]==0 for x in selected),'unknown':sum(not x['known_mask'][c] for x in selected)} for c,name in enumerate(names)}
    result={'status':'frozen_before_audio_extraction_and_inference','class_names':names,'items':selected,'seed':seed,
        'selection_policy':'Publisher class order; reach two known positive and one known negative with selected support reused; prefer unseen artists then SHA256(seed+sample_key); unique track_id; maximum60.',
        'license_policy':'Exact CC BY 4.0, CC BY 3.0 International and CC0 1.0 URLs only; other potentially permissible licenses not needed.',
        'eligible_count':len(candidates),'support':support,'unmet_targets':deficits,
        'reference_policy':'Canonical packaged Y_true/Y_mask; labels use Y_true>=0.5 only where known. CSV has244 duplicate sample/instrument pairs and is not substituted.',
        'reference_npz_sha256':hashes(npz)[1],'partition':'publisher test','source_group_train_disjoint':True,
        'limits':['Enriched case-control diagnostics, not population prevalence or precision.','Clip-level partial annotations, not activity or musical roles.','AudioSet source recording overlap unresolved.']}
    frozen=ROOT/'selection-frozen-metadata.json';frozen.write_text(json.dumps(result,indent=2),encoding='utf-8')
    wanted={x['archive_member']:x for x in selected};found=set()
    total=sum(f.stat().st_size for f in (ROOT/'publisher-metadata').rglob('*') if f.is_file())
    audio_dir=ROOT/'audio';audio_dir.mkdir(exist_ok=True)
    import soundfile as sf
    with tarfile.open(archive,'r|gz') as tar:
        for m in tar:
            if m.name not in wanted:continue
            if not m.isfile() or m.name in found or m.size<0 or total+m.size>CAP:raise ValueError('Unsafe selected audio member or budget')
            row=wanted[m.name];dest=audio_dir/(row['id']+'.ogg')
            with dest.open('wb') as out:shutil.copyfileobj(tar.extractfile(m),out,1024**2)
            md5,sha=hashes(dest)
            if dest.stat().st_size!=m.size or md5!=row['publisher_md5']:raise ValueError('Selected audio identity mismatch')
            info=sf.info(dest)
            if info.frames<=0 or info.samplerate<=0 or not 0<info.duration<=11:raise ValueError('Unexpected pilot duration')
            row.update({'audio_path':str(dest.resolve()),'source_sha256':sha,'audio_bytes':m.size,
                'duration_seconds':info.duration,'sample_rate':info.samplerate,'channels':info.channels,'frames':info.frames})
            total+=m.size;found.add(m.name)
    if found!=set(wanted):raise ValueError('Missing selected audio')
    result['status']='frozen_selected_audio_verified_no_inference';result['extracted_metadata_and_audio_bytes']=total
    result['frozen_metadata_sha256']=hashes(frozen)[1]
    (ROOT/'selection.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'selected':len(selected),'eligible':len(candidates),'bytes':total,'unmet':deficits,'support':support}),flush=True)

if __name__=='__main__':
    import sys
    freeze_and_extract() if '--select' in sys.argv else main()
