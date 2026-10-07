"""Freeze disjoint enriched OpenMIC test/calibration cohorts before extraction."""
import codecs,csv,hashlib,json,pickle,re,tarfile,zipfile
from pathlib import Path,PurePosixPath
import numpy as np
import soundfile as sf
ROOT=Path(__file__).resolve().parents[1]
PILOT=ROOT/'benchmarks/openmic-pilot'
OUT=ROOT/'benchmarks/openmic-calibration'
META=PILOT/'publisher-metadata/openmic-2018'
SEED='DJAI-OpenMIC-calibration-v1'
CAP=512*1024**2

def digest(path,kind='sha256'):
    h=hashlib.new(kind)
    with path.open('rb') as f:
        for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
    return h.hexdigest()

class Restricted(pickle.Unpickler):
    def find_class(self,module,name):
        allowed={('numpy.core.multiarray','_reconstruct'):np._core.multiarray._reconstruct,
            ('numpy','ndarray'):np.ndarray,('numpy','dtype'):np.dtype,('_codecs','encode'):codecs.encode}
        if (module,name) not in allowed:raise ValueError('Unsupported reference object')
        return allowed[module,name]

def main():
    OUT.mkdir(exist_ok=True)
    if any(OUT.glob('*-frozen.json')):raise ValueError('Cohorts already frozen; refuse overwrite')
    original=json.loads((PILOT/'selection.json').read_text())
    archive=PILOT/'openmic-2018-v1.0.0.tgz'
    acquisition=json.loads((PILOT/'archive-acquisition.json').read_text())
    if archive.stat().st_size!=2623376754 or digest(archive)!=acquisition['sha256']:raise ValueError('Archive mismatch')
    npz=META/'openmic-2018.npz'
    if digest(npz)!=original['reference_npz_sha256']:raise ValueError('Reference mismatch')
    with zipfile.ZipFile(npz) as z:
        with z.open('sample_key.npy') as f:
            if np.lib.format.read_magic(f)!=(1,0):raise ValueError('NPY version')
            shape,order,dtype=np.lib.format.read_array_header_1_0(f)
            if shape!=(20000,) or order or dtype!=np.dtype('O'):raise ValueError('NPY header')
            keys=Restricted(f).load()
    if keys.shape!=(20000,) or len(set(keys))!=20000 or any(not isinstance(k,str) or not re.fullmatch(r'\d{6}_\d+',k) for k in keys):raise ValueError('Reference keys')
    with np.load(npz,allow_pickle=False) as n:y=n['Y_true'];mask=n['Y_mask']
    if y.shape!=(20000,20) or mask.shape!=y.shape or mask.dtype!=bool or not np.isfinite(y).all() or np.any((y<0)|(y>1)):raise ValueError('Reference labels')
    index={k:i for i,k in enumerate(keys)}
    names=original['class_names']
    classes=json.loads((META/'class-map.json').read_text())
    if names!=sorted(classes,key=classes.get):raise ValueError('Class order mismatch')
    rows=list(csv.DictReader((META/'openmic-2018-metadata.csv').open(encoding='utf-8',newline='')))
    checks=dict(list(csv.reader((META/'checksums/openmic-2018-audio.csv').open()))[1:])
    allowed={'http://creativecommons.org/licenses/by/4.0/','http://creativecommons.org/licenses/by/3.0/','http://creativecommons.org/publicdomain/zero/1.0/'}
    corrupt={'071826','071827','087435','095253','095259','095263','102144','113025','113604','138485'}
    excluded_tracks={x['recording_group'] for x in original['items']};excluded_artists={x['artist_id'] for x in original['items']}
    manifests={}
    for split,partition in [('test','test'),('calibration','train')]:
        ids=set((META/f'partitions/split01_{partition}.csv').read_text().splitlines())
        candidates=[]
        for row in rows:
            key=row['sample_key'];group='fma-track:'+str(int(row['track_id']));artist=row['artist_id']
            if key not in ids or row['license_url'] not in allowed or key.split('_')[0] in corrupt or group in excluded_tracks or artist in excluded_artists:continue
            if not artist.strip():continue
            if int(key.split('_')[0])!=int(row['track_id']):raise ValueError('Track mapping')
            i=index[key];known=mask[i].tolist()
            if not any(known):continue
            candidates.append({'id':key,'archive_member':f'openmic-2018/audio/{key[:3]}/{key}.ogg','publisher_md5':checks[key],
                'recording_group':group,'track_id':str(int(row['track_id'])),'artist_id':artist,'artist':row['artist_name'],'title':row['track_title'],
                'track_url':row['track_url'],'license_url':row['license_url'],'license_title':row['license_title'],
                'source_start_seconds':float(row['start_time']),'Y_true':y[i].tolist(),'known_mask':known,
                'labels':[int(y[i,c]>=.5) if known[c] else None for c in range(20)],
                'selection_hash':hashlib.sha256((SEED+':'+split+':'+key).encode()).hexdigest()})
        candidates.sort(key=lambda x:(x['selection_hash'],x['id']))
        selected=[];tracks=set();artists=set()
        for c,name in enumerate(names):
            for value in (1,0):
                while sum(x['labels'][c]==value for x in selected)<6 and len(selected)<200:
                    item=next((x for x in candidates if x['labels'][c]==value and x['recording_group'] not in tracks and x['artist_id'] not in artists),None)
                    if item is None:break
                    selected.append(item);tracks.add(item['recording_group']);artists.add(item['artist_id'])
        support={name:{'positive':sum(x['labels'][c]==1 for x in selected),'negative':sum(x['labels'][c]==0 for x in selected),'unknown':sum(not x['known_mask'][c] for x in selected)} for c,name in enumerate(names)}
        deficits={name:{k:6-row[k] for k in ('positive','negative') if row[k]<6} for name,row in support.items() if row['positive']<6 or row['negative']<6}
        result={'status':'frozen_before_extraction_and_predictions','cohort':split,'publisher_partition':partition,'seed':SEED,
            'class_names':names,'items':selected,'support':support,'missing_quota':deficits,'eligible_candidates_before_within_cohort_uniqueness':len(candidates),
            'policy':'Test first, then calibration; original35 track/artist exclusions; calibration excludes new test too. Publisher class order, positive then negative, reuse incidental selected support, first SHA256(seed+colon+split+colon+sample_key) eligible candidate, unique track/artist, max200. Six per polarity targets, no forced filling.',
            'source_identity':{'archive_sha256':acquisition['sha256'],'reference_npz_sha256':original['reference_npz_sha256'],'original_selection_sha256':digest(PILOT/'selection.json')},
            'excluded_recording_groups':sorted(excluded_tracks),'excluded_artist_ids':sorted(excluded_artists),
            'limits':['Enriched diagnostic cohorts, not population prevalence or precision.','Partial clip labels; unknown never negative.','AudioSet training recording overlap unresolved.','Incomplete quotas are retained without label or license relaxation.']}
        manifests[split]=result
        (OUT/f'{split}-frozen.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        excluded_tracks.update(tracks);excluded_artists.update(artists)
    # Both immutable reference manifests now exist before any selected audio extraction.
    prior=sum(f.stat().st_size for folder in (PILOT/'publisher-metadata',PILOT/'audio') for f in folder.rglob('*') if f.is_file())
    total=prior;wanted={x['archive_member']:(split,x) for split,m in manifests.items() for x in m['items']};found=set()
    with tarfile.open(archive,'r|gz') as tar:
        for member in tar:
            if member.name not in wanted:continue
            path=PurePosixPath(member.name)
            if not member.isfile() or path.is_absolute() or '..' in path.parts or member.name in found or member.size<0 or total+member.size>CAP:raise ValueError('Unsafe audio member/extraction cap')
            split,row=wanted[member.name];folder=OUT/split/'audio';folder.mkdir(parents=True,exist_ok=True);dest=folder/(row['id']+'.ogg')
            with dest.open('wb') as f:
                source=tar.extractfile(member)
                while b:=source.read(1024**2):f.write(b)
            if dest.stat().st_size!=member.size or digest(dest,'md5')!=row['publisher_md5']:raise ValueError('Audio checksum mismatch')
            info=sf.info(dest)
            if info.frames<=0 or info.samplerate<=0 or not 0<info.duration<=11:raise ValueError('Audio duration')
            row.update({'audio_path':str(dest.resolve()),'source_sha256':digest(dest),'audio_bytes':member.size,
                'duration_seconds':info.duration,'sample_rate':info.samplerate,'channels':info.channels,'frames':info.frames})
            total+=member.size;found.add(member.name)
    if found!=set(wanted):raise ValueError('Missing selected audio')
    summary={'status':'both_cohorts_verified_no_predictions','prior_extracted_bytes':prior,'combined_extracted_bytes':total,'cap_bytes':CAP,'cohorts':{}}
    for split,m in manifests.items():
        m['status']='frozen_audio_verified_no_predictions';m['frozen_metadata_sha256']=digest(OUT/f'{split}-frozen.json')
        (OUT/f'{split}-selection.json').write_text(json.dumps(m,indent=2),encoding='utf-8')
        summary['cohorts'][split]={'clips':len(m['items']),'audio_bytes':sum(x['audio_bytes'] for x in m['items']),'support':m['support'],'missing_quota':m['missing_quota'],'selection_sha256':digest(OUT/f'{split}-selection.json')}
    (OUT/'acquisition-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary),flush=True)

if __name__=='__main__':main()
