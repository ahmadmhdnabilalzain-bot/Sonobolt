"""Read saved v4 PCM; never change delivered files or infer listening acceptance."""
import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf

ROOT = Path('C:/Users/Opera/Projects/DJAI')
OUT = ROOT / 'demo-output/right-now-original-kick-v4'
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '.runtime/right-now-intro-v4-20261013'))
from source_kick import extract_kick

r = json.loads((OUT / 'RENDER-RESULT.json').read_text())
support, rate = sf.read(OUT / 'Right Now (Na Na Na) - Added Source Kick Support v4.wav', always_2d=True)
donor, _ = sf.read(OUT / 'Source - four-bar-kick-focused.wav', always_2d=True)
mixed, _ = sf.read(OUT / 'Right Now (Na Na Na) - Opening Preview v4.wav', always_2d=True)
intro, _ = sf.read(OUT / 'Right Now (Na Na Na) - Source Kick Groove v4.wav', always_2d=True)
ingress = r['original_ingress_frame']
gain = r['global_constant_attenuation']
rows=[]
for i,d in enumerate(r['kick_donor_intervals'][:8]):
    a,b = ingress+d['target_start_frame'], ingress+d['target_end_frame']
    audio = support[a:b]
    _, events = extract_kick(audio, rate)
    actual = np.asarray([e['frame'] for e in events['events']])
    expected=np.asarray([e['frame']-d['target_start_frame'] for e in r['planned_source_groove_events'] if e['interval']==i])
    delta=[float(actual[np.argmin(abs(actual-e))]-e)/rate*1000 for e in expected] if len(actual) else []
    knots=np.asarray(d['target_beat_frames'])
    steps=np.diff(knots)/rate
    ratios=np.diff(knots)/np.diff(d['source_beat_frames']) if len(knots)==len(d['source_beat_frames']) else []
    rows.append({'interval':i,'output_seconds':[a/rate,b/rate],
        'support_peak':float(abs(audio).max()),'support_rms':float(np.sqrt(np.mean(audio**2))),
        'fullmix_rms':float(np.sqrt(np.mean(mixed[a:min(b,len(mixed))]**2))),
        'support_gain':d['support_gain'],'actual_candidate_count':len(actual),
        'planned_candidate_count':len(expected),'actual_nearest_minus_planned_ms':delta,
        'beat_step_min_max_ms':[float(steps.min()*1000),float(steps.max()*1000)],
        'piecewise_local_stretch_min_max': [float(np.min(ratios)),float(np.max(ratios))] if len(ratios) else None})

result={'schema':'read-only-independent-v4-timing-review', 'intro_end_seconds':r['intro_frames']/rate,
    'original_ingress_seconds':ingress/rate,
    'original_first_detected_beat_seconds':(r['intro_frames']-ingress)/rate,
    'first_complete_bar_original_seconds':r['kick_donor_intervals'][1]['target_start_frame']/rate,
    'first_complete_bar_output_seconds':(r['kick_donor_intervals'][1]['target_start_frame']+ingress)/rate,
    'first_complete_downbeat_after_intro_seconds':(r['kick_donor_intervals'][1]['target_start_frame']+ingress-r['intro_frames'])/rate,
    'donor_rms_unmastered':float(np.sqrt(np.mean(donor**2))),
    'intro_kick_rms_published':float(np.sqrt(np.mean(intro**2))),
    'global_master_gain_db':float(20*np.log10(gain)), 'intervals':rows,
    'observations':['Actual donor channel order is drumsL/drumsR/bassL/bassR/otherL/otherR.',
        'Intro end aligns detected pickup beat; first complete target downbeat is 1.38 seconds later.',
        'Mapped event checks below use original detector and do not independently certify actual song bar phase.',
        'Predicted anchors vary; local stretch ratio may introduce audible timing modulation.',
        'Copied kick is re-extracted after whole drum stretch; low-energy candidate threshold causes inconsistent attack inclusion.']}
HERE.mkdir(parents=True,exist_ok=True)
(HERE/'TIMING-REVIEW.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
