"""Bounded PJS publisher download; never handles authentication challenges."""
from pathlib import Path
import hashlib,json,shutil,time,urllib.request,urllib.parse,zipfile,stat
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[1]/'benchmarks/pjs-pilot'
URL='https://drive.google.com/uc?export=download&id=1hPHwOkSe2Vnq6hXrhVtzNskJjVMQmvN_'
CAP=512*1024**2
class Form(HTMLParser):
    def __init__(self):super().__init__();self.action=None;self.fields={}
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form' and a.get('id')=='download-form':self.action=a.get('action')
        if tag=='input' and a.get('type')=='hidden':self.fields[a['name']]=a.get('value','')
def main():
    ROOT.mkdir(exist_ok=True)
    free=shutil.disk_usage(ROOT).free
    if free<CAP+128*1024**2:raise ValueError('Disk reservation unavailable')
    target=ROOT/'PJS_corpus_ver1.1.zip'
    if target.exists():raise ValueError('Archive already exists; refuse overwrite')
    response=urllib.request.urlopen(URL,timeout=30)
    if 'text/html' in response.headers.get('Content-Type',''):
        html=response.read(65536).decode('utf-8');response.close()
        if "can't scan this file for viruses" not in html:raise RuntimeError('Unexpected access/authentication page; stop')
        form=Form();form.feed(html)
        if form.action!='https://drive.usercontent.google.com/download' or form.fields.get('id')!='1hPHwOkSe2Vnq6hXrhVtzNskJjVMQmvN_':raise ValueError('Unexpected form')
        response=urllib.request.urlopen(form.action+'?'+urllib.parse.urlencode(form.fields),timeout=30)
    if 'text/html' in response.headers.get('Content-Type',''):raise RuntimeError('Access restriction; stop')
    length=response.headers.get('Content-Length')
    if length and int(length)>CAP:raise ValueError('Oversized remote archive')
    h=hashlib.sha256();size=0;deadline=time.monotonic()+1200;last=time.monotonic()
    with response,target.with_suffix('.partial').open('wb') as out:
        while block:=response.read(1024**2):
            if time.monotonic()>deadline or size+len(block)>CAP:raise ValueError('Download bound exceeded')
            out.write(block);h.update(block);size+=len(block)
            if time.monotonic()-last>30:print(size,flush=True);last=time.monotonic()
    if length and size!=int(length):raise ValueError('Incomplete download')
    target.with_suffix('.partial').replace(target)
    inventory=[]
    with zipfile.ZipFile(target) as archive:
        for item in archive.infolist():
            p=Path(item.filename)
            mode=item.external_attr>>16
            if p.is_absolute() or '..' in p.parts or '\\' in item.filename or ':' in item.filename or stat.S_ISLNK(mode):raise ValueError('Unsafe archive member')
            inventory.append({'name':item.filename,'bytes':item.file_size,'compressed_bytes':item.compress_size,'crc32':f'{item.CRC:08x}'})
    (ROOT/'acquisition.json').write_text(json.dumps({'publisher_url':URL,'bytes':size,'content_length':length,'sha256':h.hexdigest(),'publisher_checksum':None,'free_disk_before':free,'inventory':inventory,'route':'Normal publisher Drive download form; no authentication or restriction bypass'},indent=2),encoding='utf-8')
    print(json.dumps({'bytes':size,'sha256':h.hexdigest(),'files':len(inventory)}),flush=True)



def audit():
    import re,xml.etree.ElementTree as ET
    import soundfile as sf
    archive=ROOT/'PJS_corpus_ver1.1.zip'
    metadata=json.loads((ROOT/'acquisition.json').read_text())
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=metadata['sha256']:raise ValueError('Archive identity')
    seed='DJAI-PJS-reference-v1'
    ids=sorted([f'pjs{i:03d}' for i in range(1,101)],key=lambda x:hashlib.sha256((seed+x).encode()).hexdigest())[:6]
    (ROOT/'selection-frozen.json').write_text(json.dumps({'seed':seed,'sentence_ids':ids,'policy':'First6 SHA256(seed+ID), before predictions','archive_sha256':metadata['sha256']},indent=2))
    total=0;inventory=[];items=[]
    with zipfile.ZipFile(archive) as z:
        members=[i for i in z.infolist() if not i.is_dir() and (any('/'+key+'/' in i.filename for key in ids) or i.filename.endswith('/README.md'))]
        if sum(i.file_size for i in members)>128*1024**2:raise ValueError('Extraction cap')
        for member in members:
            dest=ROOT/'original'/Path(member.filename)
            if not dest.resolve().is_relative_to((ROOT/'original').resolve()):raise ValueError('Path bound')
            dest.parent.mkdir(parents=True,exist_ok=True)
            data=z.read(member) # verifies member CRC
            dest.write_bytes(data);total+=len(data)
            inventory.append({'path':str(dest.relative_to(ROOT)),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'publisher_zip_crc32':f'{member.CRC:08x}'})
    base='https://raw.githubusercontent.com/UtaUtaUtau/pjs-manual-labels/cc08bead6bf2b06e88608a8ece12555bcc720ec9/'
    corrected=ROOT/'corrected';corrected.mkdir(exist_ok=True)
    for file in ['README.md','LICENSE']+['lab/'+i+'.lab' for i in ids]:
        data=urllib.request.urlopen(base+file,timeout=25).read(100000)
        dest=corrected/Path(file).name;dest.write_bytes(data);total+=len(data)
        inventory.append({'path':str(dest.relative_to(ROOT)),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'source_url':base+file})
    for key in ids:
        folder=ROOT/'original/PJS_corpus_ver1.1'/key
        audio={}
        for kind in ('song','speech'):
            path=folder/f'{key}_{kind}.wav';info=sf.info(path)
            audio[kind]={'audio_path':str(path.resolve()),'duration_seconds':info.duration,'frames':info.frames,'sample_rate':info.samplerate,'channels':info.channels,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        observations={}
        for kind,path in [('original',folder/(key+'.lab')),('corrected',corrected/(key+'.lab'))]:
            rows=[line.split() for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
            previous=0;issues=[]
            for a,b,phone in rows:
                start=int(a)/1e7;end=int(b)/1e7
                if start<previous-1e-7 or end<start:issues.append('unordered_or_overlapping')
                previous=end
            if previous>audio['song']['duration_seconds']+.001:issues.append('label_end_after_song')
            observations[kind]={'path':str(path.resolve()),'segments':len(rows),'last_end_seconds':previous,'units':'HTK100ns ticks converted /10000000','song_tail_seconds':audio['song']['duration_seconds']-previous,'issues':sorted(set(issues))}
        root=ET.fromstring((folder/(key+'.musicxml')).read_bytes());syllables=[node.text or '' for node in root.findall('.//lyric/text')]
        items.append({'id':key,'recording_group':key,'audio':audio,'annotations':observations,'score_kana_syllables':syllables,'orthographic_transcript':None,'transcript_status':'unavailable:txt is composition metadata; score kana is not orthographic transcript','composition_text_utf8_valid':True})
    if total>128*1024**2:raise ValueError('Total extraction budget')
    result={'status':'audio_and_phoneme_reference_audited_transcript_gap','items':items,'extracted_bytes':total,'license':'CC-BY-SA-4.0','inventory':inventory,'limitations':['One singer,6sentence pairs; no multilingual/Arabic generalization','No independent orthographic transcript yet','Phoneme timing candidates checked structurally, not word timing or human-audited accuracy','Whisper training overlap unknown']}
    (ROOT/'reference-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'ids':ids,'bytes':total,'annotations':[(x['id'],x['annotations']) for x in items]}),flush=True)
if __name__=='__main__':
    import sys
    audit() if '--audit' in sys.argv else main()
