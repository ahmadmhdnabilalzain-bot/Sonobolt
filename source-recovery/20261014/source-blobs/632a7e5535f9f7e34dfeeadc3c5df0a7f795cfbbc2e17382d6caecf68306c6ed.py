"""Derive fusion diagnostics from retained JSON; unavailable media not rebound."""
import bisect
import json
import math
from pathlib import Path
import runpy

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'resolve_second_chorus.py'))
for track in ('rebound','already-there','the-vagabond'):
    base=HERE.parent/'evidence-snapshot4'/'analysis'/track
    sem=json.loads((base/'structure/result.json').read_text(encoding='utf-8'))['report']
    lyric=json.loads((base/'lyrics/result.json').read_text(encoding='utf-8'))['report']
    beat=json.loads((base/'beat/result.json').read_text(encoding='utf-8'))['report']
    sep=json.loads((base/'separation/result.json').read_text(encoding='utf-8'))['report']
    raw,unknown=R['_runs'](sem['segments'],sep['canonical_frames']/44100)
    phrases=[p for window in lyric['windows'] for p in window['segments']]
    runs,evidence=R['_fuse_chorus_recurrence'](raw,phrases,sem['segments'])
    beats,bars,bpm=R['_grid'](beat['rhythm'],sep['canonical_frames'],44100)
    tempo=R['_native_tempo'](beats,bars,44100,bpm)
    def summary(row):
        return {key:row[key] for key in ('start_seconds','end_seconds','source_segment_indices','uncertain','method','boundary_status','template_token_coverage','lexical_sequence_similarity','model_disagreement','unmatched_continuation') if key in row}
    output={'track':track,'raw_runs':[summary(row) for row in raw],'fused_runs':[summary(row) for row in runs],'template_words':len(evidence.get('template_word_references',[])),'policy':evidence.get('policy'),'matches':[summary(row) for row in evidence.get('matches',[])],'native_tempo_estimate':tempo,'media_reverified':False,'chorus_instruction_verified':False}
    if len(runs)>=2:
        endpoint,protection=R['_protected_endpoint'](runs[1]['end_seconds'],phrases)
        start=bisect.bisect_left([beats[i] for i in bars],math.ceil(endpoint*44100))
        output.update(protected_end_seconds=endpoint,endpoint_protection=protection,transition_seconds=[beats[bars[start]]/44100,beats[bars[start+4]]/44100],local_beat_steps=[bars[i+1]-bars[i] for i in range(start,start+4)])
    print(json.dumps(output,indent=2,allow_nan=False))
