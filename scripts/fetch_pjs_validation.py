from pathlib import Path
import csv,hashlib,json,unicodedata,wave,zipfile,shutil
ROOT=Path(__file__).resolve().parents[1]
PILOT=ROOT/'benchmarks/pjs-pilot'
OUT=ROOT/'benchmarks/pjs-validation'
SEED='DJAI-PJS-validation-v1'
CAP=64*1024*1024

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def save(path,obj):
 data=(json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
 if path.exists():
  if path.read_bytes()!=data:raise ValueError(f'Existing artifact differs: {path}')
 else:
  with path.open('xb') as f:f.write(data)
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKC',s) if not c.isspace() and not unicodedata.category(c).startswith('P'))
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 acquisition=json.loads((PILOT/'acquisition.json').read_text(encoding='utf-8'))
 archive=PILOT/'PJS_corpus_ver1.1.zip'
 if archive.stat().st_size!=acquisition['bytes'] or sha(archive)!=acquisition['sha256']:raise ValueError('Archive identity mismatch')
 inventory=json.loads((PILOT/'original-text/inventory.json').read_text(encoding='utf-8'))
 for item in inventory['files']:
  p=PILOT/'original-text'/item['path']
  if p.stat().st_size!=item['bytes'] or sha(p)!=item['sha256']:raise ValueError('Text identity mismatch')
 with (PILOT/'original-text/balance_sentences.txt').open(encoding='utf-8',newline='') as f: texts={'pjs'+r['sentence_id']:r for r in csv.DictReader(f,delimiter='\t')}
 with (PILOT/'original-text/sentence_id_wikipedia_urls.txt').open(encoding='utf-8',newline='') as f: urls={'pjs'+r['sentence_id']:r for r in csv.DictReader(f,delimiter='\t')}
 prior=json.loads((PILOT/'selection-frozen.json').read_text(encoding='utf-8'))['sentence_ids']
 seen={norm(texts[i]['sentence']) for i in prior}
 eligibility=[]; selected=[]
 with zipfile.ZipFile(archive) as z:
  names=z.namelist()
  if len(names)!=len(set(names)):raise ValueError('Duplicate archive names')
  for id in sorted(texts,key=lambda i:hashlib.sha256((SEED+i).encode()).hexdigest()):
   row={'id':id,'durations':{},'eligible':False}
   for kind in ('song','speech'):
    member=f'PJS_corpus_ver1.1/{id}/{id}_{kind}.wav'
    info=z.getinfo(member)
    with z.open(info) as stream,wave.open(stream) as w:
     frames=w.getnframes();rate=w.getframerate();channels=w.getnchannels()
     if rate!=48000 or channels!=1 or frames<=0 or w.getsampwidth() not in (2,3):raise ValueError('Unexpected WAV header')
     row['durations'][kind]={'frames':frames,'sample_rate':rate,'channels':channels,'duration_seconds':frames/rate}
   textkey=norm(texts[id]['sentence'])
   reason='previous_sentence' if id in prior else 'duplicate_text' if textkey in seen else 'duration_over_30_seconds' if any(v['duration_seconds']>30 for v in row['durations'].values()) else None
   row['eligible']=reason is None;row['exclusion_reason']=reason
   if reason is None and len(selected)<6:selected.append(id);seen.add(textkey)
   eligibility.append(row)
  if len(selected)!=6:raise ValueError('Insufficient eligible paired sentences')
  members=[]
  for id in selected:
   prefix=f'PJS_corpus_ver1.1/{id}/'
   members.extend(n for n in names if n.startswith(prefix) and n.endswith(('.wav','.lab','.txt','.musicxml')))
  members.extend(n for n in names if n.startswith('PJS_corpus_ver1.1/README') and not n.endswith('/'))
  total=sum(z.getinfo(n).file_size for n in members)
  if total>CAP:raise ValueError('Extraction budget exceeded')
  frozen={'seed':SEED,'selection_policy':'First six SHA256(seed+ID) among paired <=30 second WAV headers; exclude all prior IDs and NFKC/whitespace/punctuation-normalized duplicate original script text. No prediction access.','sentence_ids':selected,'excluded_prior_ids':prior,'archive_path':str(archive),'archive_sha256':acquisition['sha256'],'archive_bytes':acquisition['bytes'],'publisher_checksum':None,'text_inventory':inventory,'eligibility':eligibility,'selected_members':[{ 'name':n,'bytes':z.getinfo(n).file_size,'crc32':z.getinfo(n).CRC} for n in members],'extraction_bytes':total,'extraction_limit_bytes':CAP}
  save(OUT/'selection-frozen.json',frozen)
  extracted={}
  for n in members:
   info=z.getinfo(n)
   if '..' in Path(n).parts or '\\' in n or n.startswith('/') or (info.external_attr>>16)&0o170000==0o120000:raise ValueError('Unsafe member')
   dest=OUT/'original'/n;dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():
    with z.open(info) as src:
     digest=hashlib.sha256()
     for b in iter(lambda:src.read(65536),b''):digest.update(b)
    if dest.stat().st_size!=info.file_size or sha(dest)!=digest.hexdigest():raise ValueError('Existing extracted file changed')
   else:
    part=dest.with_name(dest.name+'.part')
    with z.open(info) as src,part.open('xb') as dst:
     count=0
     for b in iter(lambda:src.read(65536),b''):
      count+=len(b)
      if count>info.file_size:raise ValueError('Member exceeds declared size')
      dst.write(b)
    if count!=info.file_size:raise ValueError('Member truncated')
    part.rename(dest)
   extracted[n]={'path':str(dest),'sha256':sha(dest),'bytes':dest.stat().st_size,'zip_crc32':info.CRC}
 items=[]
 for id in selected:
  item={'id':id,'sentence_id':id[3:],'recording_group':id,'original_script_text':texts[id]['sentence'],'publisher_reading':texts[id]['yomi'],'publisher_monophone':texts[id]['monophone'],'wikipedia_source':urls.get(id),'audio':{},'annotations':{},'reference_scope':'Independent publisher source sentence, not human-audited exact performed transcript. No word timing reference.','word_timing_reference':None}
  for kind in ('song','speech'):
   e=extracted[f'PJS_corpus_ver1.1/{id}/{id}_{kind}.wav']
   import soundfile as sf
   import numpy as np
   with sf.SoundFile(e['path']) as audio:
    frames=audio.frames;peak=0.0;count=0
    for block in audio.blocks(blocksize=65536,dtype='float64'):
     if not np.isfinite(block).all():raise ValueError('Nonfinite audio')
     count+=len(block);peak=max(peak,float(np.max(np.abs(block))))
    if count!=frames:raise ValueError('Decoded frame mismatch')
    item['audio'][kind]={**e,'audio_path':e['path'],'frames':frames,'sample_rate':audio.samplerate,'channels':audio.channels,'duration_seconds':frames/audio.samplerate,'peak':peak}
  item['annotations']['original']=[e for n,e in extracted.items() if f'/{id}/' in n and not n.endswith('.wav')]
  item['annotations']['corrected']=None
  items.append(item)
 if sha(archive)!=acquisition['sha256']:raise ValueError('Archive changed during extraction')
 result={'status':'prepared_no_inference','items':items,'selection_sha256':sha(OUT/'selection-frozen.json'),'archive_sha256':acquisition['sha256'],'license':'CC-BY-SA-4.0','license_url':'https://creativecommons.org/licenses/by-sa/4.0/','attribution':'PJS: Junya Koguchi and Shinnosuke Takamichi. Original text: Voice Actress Corpus / Voice Statistics contributors and linked Japanese Wikipedia articles.','publisher_url':acquisition['publisher_url'],'source_text_inventory':inventory,'limitations':['One singer; paired speech and song are dependent.','New sentence IDs relative to prior six development IDs, not independently sampled singers or established model-training exclusion.','Source script may differ from performed omissions/repetitions; no exact transcript audit or word timing claim.','No new predictions, trimming, silence or controls in this cohort. Reusing earlier controls later is development reuse.','Corrected labels for these IDs are not locally available; original annotations preserved without timing accuracy claims.'],'extracted_files':extracted,'extraction_bytes':total}
 save(OUT/'selection.json',result)
 print(json.dumps({'status':result['status'],'ids':selected,'bytes':total,'selection_sha256':result['selection_sha256']},indent=2))
if __name__=='__main__':main()
