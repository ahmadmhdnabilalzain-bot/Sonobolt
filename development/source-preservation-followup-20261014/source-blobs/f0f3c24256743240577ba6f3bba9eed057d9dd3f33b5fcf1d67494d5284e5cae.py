"""Pure strict publisher metadata mapping; no title search or audio inference."""
import re
import unicodedata

def exact_text(value):
    if not isinstance(value,str) or not value.strip():
        raise ValueError('Required publisher identity text missing')
    return ' '.join(unicodedata.normalize('NFC',value).casefold().split())

def select_original(meta, row):
    tid=row['track_id']
    modern=[f for f in meta['files'] if f.get('source')=='original' and re.fullmatch(r'\d+-'+re.escape(tid)+r'-.+\.mp3',f['name'])]
    if len(modern)==1:
        file=modern[0]
        return file,int(file['name'].split('-')[0]),{'method':'publisher_original_filename_exact_track_id','track_id':tid}
    if modern:
        raise ValueError('Ambiguous original exact-track filename')
    expected=row['identity']
    album_suffix=expected['album_id'].removeprefix('album_')
    expected_item='jamendo-'+album_suffix
    release=meta.get('metadata',{})
    release_artist_prefix=exact_text(expected['artist'])+' - '
    actual_release_title=exact_text(release.get('title'))
    link_pattern=r'https?://(?:www\.)?jamendo\.com/(?:en/)?album/'+re.escape(album_suffix)+r'(?:["/\s<]|$)'
    exact_release_album=(release.get('identifier')==expected_item
                         and actual_release_title.startswith(release_artist_prefix)
                         and bool(actual_release_title[len(release_artist_prefix):].strip())
                         and re.search(link_pattern,release.get('description','')) is not None)
    matches=[]
    for file in meta['files']:
        match=re.fullmatch(r'(\d+)\.mp3',file['name'])
        if file.get('source')!='original' or not match:
            continue
        try:
            if exact_text(file.get('title'))!=exact_text(expected['title']):
                continue
            if exact_text(file.get('artist'))!=exact_text(expected['artist']):
                continue
            exact_file_album=exact_text(file.get('album'))==exact_text(expected['album'])
            if not exact_file_album and not exact_release_album:
                continue
            duration=float(file['length'])
            difference=abs(duration-float(row['genre_metadata']['duration_seconds']))
            if difference>0.75:
                continue
            ordinal=int(match[1])
            tagtrack=re.fullmatch(r'(\d+)(?:/(\d+))?',str(file.get('track','')))
            if not tagtrack or int(tagtrack[1])!=ordinal:
                continue
            if not file.get('sha1') or not file.get('external-identifier'):
                continue
            matches.append((file,ordinal,{'method':'publisher_original_legacy_exact_album_id_artist_title_duration_ordinal','track_id_from_independent_caption_record':tid,'title':file['title'],'artist':file['artist'],'raw_file_album':file['album'],'expected_album':expected['album'],'file_album_tag_exact':exact_file_album,'publisher_release_album_id_artist_and_link_exact':exact_release_album,'album_display_names_not_identity_authority':True,'publisher_release_title':release.get('title'),'publisher_release_id':release.get('identifier'),'duration_difference_seconds':difference,'maximum_duration_difference_seconds':0.75,'ordinal':ordinal,'track_tag':file['track'],'external_identifiers':file['external-identifier'],'not_same_file_hash_as_caption_excerpt':True}))
        except (ValueError,KeyError,TypeError):
            continue
    if len(matches)!=1:
        raise ValueError('No unique legacy original bound by exact album/artist/title, close full duration, ordinal and external recording identity')
    return matches[0]
