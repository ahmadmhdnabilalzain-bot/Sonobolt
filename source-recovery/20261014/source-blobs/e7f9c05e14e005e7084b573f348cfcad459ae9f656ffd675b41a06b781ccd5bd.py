import json, urllib.request
url = 'https://zenodo.org/api/records/19683000'
with urllib.request.urlopen(url, timeout=25) as response:
    raw = response.read(1024*1024+1)
assert len(raw) <= 1024*1024
record = json.loads(raw)
assert int(record['id']) == 19683000
metadata = record['metadata']
print(json.dumps({'record_id':record['id'],'title':metadata.get('title'),'publication_date':metadata.get('publication_date'),'license':metadata.get('license'),'access_right':metadata.get('access_right'),'doi':metadata.get('doi'),'files':[{'key':f['key'],'bytes':f['size'],'checksum':f.get('checksum'),'links':f.get('links')} for f in record.get('files',[])],'media_downloaded':False}, indent=2))
