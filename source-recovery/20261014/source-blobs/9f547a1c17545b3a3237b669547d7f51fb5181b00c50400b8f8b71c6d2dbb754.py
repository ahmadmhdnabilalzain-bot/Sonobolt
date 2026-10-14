"""Independent metadata checks; no target imports, audio or model execution."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
OUT = ROOT / '.runtime/three-song-second-chorus-demo/analysis_driver/review'
RENDER = ROOT / '.runtime/three-song-second-chorus-demo/render_driver'
proposal_path = RENDER / 'SOURCE-PROPOSAL.json'
body = proposal_path.read_bytes()
assert len(body) == 6206 and hashlib.sha256(body).hexdigest() == '405c7e007933a2556e227101ca507daccb06ae4d61a5bbfb606f5ee912eb6d20'
proposal = json.loads(body)
for row in proposal['files']:
    data = Path(row['path']).read_bytes()
    assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256']
    if row['path'].endswith('.py'):
        ast.parse(data)
receipt = {'status': 'CLEAR_SOURCE_FOR_EXPERIMENTAL_THREE_SONG_RENDER_ONLY',
           'proposal': {'path': str(proposal_path.relative_to(ROOT)), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()},
           'files': proposal['files'],
           'findings': [
               'Three real separated eight-bar instrumental prefixes and three modified-track exports are implemented; the final mix ends after the protected estimated second chorus plus four-bar fade.',
               'Local supported_bars checks every actual downbeat in used eight-bar copies, two-bar returns and six-bar approach/exit windows; irregular raw anchors elsewhere are retained.',
               'Original source frame zero pickup is preserved under its own instrumental after previous original ends; predicted first downbeat aligns to intro end. Incompatible long pickup refuses execution.',
               'Incoming instrumental excludes vocal stem and follows smoothstep bass gain; outgoing original applies complementary low EQ plus full fade over four bars. Residual voice leakage remains unverified.',
               'Resolver worker leaf and driver stage references are distinct; protected_end_frame is used. Cue frozen transition must agree with selected actual source bar anchors.',
               'Experimental derivative preserves existing owner/source/header/timemap and true-peak physics, adds explicit same-track pickup envelope and initial/final edges without changing production kernels.',
               'Actual checks handle file-edge anchors without reading nonexistent adjacent samples, retain transition clips, verify full finite output and exact frames; planned phase is not reported as executed transient truth.'
           ],
           'checks': {'all_proposal_file_sizes_sha_and_AST': 'exit 0', 'author_reported_stdlib_controls': '11 schedule + 3 adapter PASS; not rerun here',
                      'reviewer_target_or_audio_imports': 0, 'reviewer_numerical_or_cloud_actions': 0},
           'unverified': ['Actual native backend dispatch and full three-song render', 'All actual semantic cues and used predicted bar regions',
                          'Executed pitch/beat phase, residual vocal overlap and listening quality', 'Full engine, CI or merge readiness']}
path = OUT / 'RENDER-SOURCE-REVIEW.json'
path.write_text(json.dumps(receipt, indent=2)+'\n', encoding='utf-8')
lyrics_path = ROOT / '.runtime/three-song-second-chorus-demo/evidence-snapshot2/analysis/rebound/lyrics/result.json'
lyrics_body = lyrics_path.read_bytes()
stage = json.loads(lyrics_body)
assert stage['status'] == 'complete' and stage['stage'] == 'lyrics'
windows = stage['report']['windows']
assert len(windows) == 6
phrases = [phrase for window in windows for phrase in window['segments']]
word_rows = [word for phrase in phrases for word in phrase.get('words', [])]
terminal = [word for word in word_rows if word['text'].strip().lower().rstrip('.,?!') == 'rebound' and 95 < word['start_seconds'] < 110]
assert len(terminal) == 1 and terminal[0]['end_seconds'] == 104.5
crossing = [phrase for phrase in phrases if phrase['start_seconds'] < 108.74 < phrase['end_seconds']]
assert len(crossing) == 1 and crossing[0]['end_seconds'] == 112.28
reference = {
    'status': 'INDEPENDENT_REFERENCE_CORROBORATION_PARTIAL',
    'reference': {'title': 'Rebound - Josh Woodward official song page', 'url': 'https://www.joshwoodward.com/song/Rebound',
                  'access': 'Official-domain indexed search content retrieved; direct open returned HTTP403.',
                  'use': 'Evaluation only. Reference text and evaluated timestamps are not supplied to the resolver.'},
    'actual_lyrics_stage': {'path': str(lyrics_path.relative_to(ROOT)), 'bytes': len(lyrics_body), 'sha256': hashlib.sha256(lyrics_body).hexdigest()},
    'corroboration': [
        'Official reference prints initial hook followed by two chorus reprise markers separated by second verse and bridge.',
        'Actual accepted ASR phrases follow first hook opening/question material, second verse, second hook opening/question material, terminal title token, bridge, then third hook.',
        'The terminal title token in second occurrence is timestamped to104.50 seconds inside model second interval86.24-108.74. Model interval therefore includes the recognized terminal hook word.',
        'First hook terminal repeated title/tag is absent from ASR. Missing words cannot prove complete first-hook coverage or absent vocals.',
        'Crossing ASR segment100.98-112.28 includes both terminal second hook and next bridge. Protecting to112.28 conservatively retains bridge material; it is not verified chorus-last-word timing.',
        'Model second start86.24 overlaps ASR opening-word duration84.34-86.70, illustrating unqualified boundary timing. The mix keeps earlier original material rather than entering the second hook at that cue.'
    ],
    'conclusion': 'Song order and recognized text independently corroborate second-hook identity for Rebound; exact complete chorus boundaries, ASR alignment and waveform vocal behavior remain unverified.',
    'lyrics_verbatim_words_in_this_receipt': 0,
    'checks': {'saved_json_and_word_endpoint_consistency': 'exit 0', 'reviewer_audio_listening_or_target_execution': 0},
    'does_not_grant': ['Universal or other-song semantic accuracy', 'Vocal absence or full first-hook recognition', 'Full engine or merge readiness']}
reference_path = OUT / 'REBOUND-REFERENCE-CORROBORATION.json'
reference_path.write_text(json.dumps(reference, indent=2)+'\n', encoding='utf-8')
for destination in (path, reference_path):
    data = destination.read_bytes()
    print(json.dumps({'path': str(destination), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}))
