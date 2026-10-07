"""Explicit small SALAMI development reference acquisition; never inference traffic."""
import hashlib
import requests
import argparse
import csv
from urllib.parse import urlparse,unquote
from pathlib import Path
from djai.cache import atomic_json,file_hash

parser=argparse.ArgumentParser()
parser.add_argument('--id',type=int,default=1054,choices=[1054,1078,1182,964])
args=parser.parse_args()
root=Path('benchmarks/salami-pilot').resolve()
root.mkdir(parents=True,exist_ok=True)
with (root/'id_index_internetarchive.csv').open(encoding='utf-8-sig',newline='') as source:
    row=next(r for r in csv.DictReader(source) if r['SONG_ID']==str(args.id))
parsed=urlparse(row['URL'])
if parsed.hostname not in {'archive.org','www.archive.org'}:
    raise ValueError('Unexpected recording host.')
parts=unquote(parsed.path).split('/')
identifier=parts[2]
indexed_filename='/'.join(parts[3:])
filename=indexed_filename
response=requests.get('https://archive.org/metadata/'+identifier,timeout=30)
response.raise_for_status()
metadata=response.json()
entry=next((f for f in metadata['files'] if f['name']==filename),None)
if entry is None:
    filename=filename.replace('_vbr.mp3','.mp3')
    entry=next(f for f in metadata['files'] if f['name']==filename)
size=int(entry['size'])
if size>8*1024**2:
    raise ValueError('Pilot recording exceeds the explicit 8 MiB acquisition limit.')
url=f'https://archive.org/download/{identifier}/{filename}'
audio=root/f'{args.id}.mp3'
if not audio.exists():
    with requests.get(url,stream=True,timeout=60) as stream:
        stream.raise_for_status()
        total=0
        with audio.open('xb') as output:
            for block in stream.iter_content(65536):
                total+=len(block)
                if total>size:
                    raise ValueError('Audio exceeds publisher metadata size.')
                output.write(block)
if audio.stat().st_size!=size or hashlib.md5(audio.read_bytes()).hexdigest()!=entry['md5']:
    raise ValueError('Audio differs from publisher metadata digest.')
revision_response=requests.get('https://api.github.com/repos/DDMAL/salami-data-public/commits/master',timeout=30)
revision_response.raise_for_status()
revision=revision_response.json()['sha']
annotations=[]
for number in (1,2):
    reference=f'https://raw.githubusercontent.com/DDMAL/salami-data-public/{revision}/annotations/{args.id}/parsed/textfile{number}_functions.txt'
    content=requests.get(reference,timeout=30)
    if content.status_code==404:
        continue
    content.raise_for_status()
    target=root/f'{args.id}-functions-{number}.txt'
    if target.exists() and target.read_bytes()!=content.content:
        raise ValueError('Existing annotation differs; preserve the original pilot.')
    target.write_bytes(content.content)
    annotations.append({'annotator':number,'path':str(target),'sha256':file_hash(target),'url':reference,'license':'CC0'})
if not annotations:
    raise ValueError('No functional references found.')
record={'status':'development-only','source_id':f'SALAMI-{args.id}','source_family':identifier,
        'path':str(audio),'sha256':file_hash(audio),'bytes':size,'publisher_md5':entry['md5'],'url':url,
        'title':row['TITLE'],'creator':row['ARTIST'],
        'source_collection':'Internet Archive Live Music Archive',
        'audio_license':metadata['metadata'].get('licenseurl','No explicit CC license in item metadata; publicly provided Live Music Archive recording, not redistributed by DJAI.'),
        'edition_note':f'SALAMI indexed {indexed_filename}; current archive file is {filename}. Encoder/timeline equivalence is not independently proven.',
        'archive_original':entry.get('original'),
        'annotations':annotations,'training_overlap':'unknown',
        'limits':['Exact audio/annotation alignment must be checked before scoring.',
                  'Two annotations can disagree on function and boundaries; score them separately.']}
manifest_path=root/f'{args.id}-manifest.json'
if manifest_path.exists():
    raise ValueError('Existing manifest preserved; choose an unacquired pilot ID.')
atomic_json(manifest_path,record)
print(record['path'])
