"""Create a preserved successor after actual v4 collision review."""
from pathlib import Path

here = Path(__file__).resolve().parent
source = (here / 'render_v4.py').read_text()
changes = [
    ("from source_kick import extract_kick, map_events", "from source_kick import extract_kick, map_events\n    from suppress import suppression_window"),
    ("folder = root / 'remake-v4'", "folder = root / 'remake-v4-final'"),
    ("        event = {'event_id':", "        source_knots = s if len(s) == len(target_frames) else [s[0], s[-1]]\n        event = {'event_id':"),
    ("for a, b in zip(s, target_frames)]}", "for a, b in zip(source_knots, target_frames)]}"),
    ("s, target_frames)\n        for frame", "source_knots, target_frames)\n        for frame"),
    ("        for e in native_events:\n", "        collision_gain = np.ones(len(kick))\n        for e in native_events:\n"),
    ("                kick[a - lo:b - lo] = 0", "                collision_gain = np.minimum(collision_gain, suppression_window(len(kick), a - lo, b - lo, 441))"),
    ("        kick = edge_fade(kick, 441)", "        kick *= collision_gain[:, None]\n        kick = edge_fade(kick, 441)"),
    ("            cursor = next((b for b in bars if b > cursor), len(beats))\n            continue",
     "            next_index = next((b for b in bars if b > cursor), len(beats))\n            if next_index < len(beats):\n                lo, hi = beats[cursor], beats[next_index]\n                duration = hi - lo\n                donor_bar = beats[donor_index + 16] - beats[donor_index + 12]\n                if .8 <= duration / donor_bar <= 1.2 and float(np.sqrt(np.mean(native_kick[lo:hi] ** 2))) < .55 * reference_kick:\n                    add_interval(donor_index + 12, 4, [lo, hi], lo, hi)\n                    added_intervals[-1]['meter_status'] = 'unqualified missing-anchor span; affine same-song bar cadence'\n            cursor = next_index\n            continue"),
    ("'Right Now (Na Na Na) - Source Kick Groove v4.wav']",
     "'Right Now (Na Na Na) - Source Kick Groove v4.wav',\n             'Right Now (Na Na Na) - Added Source Kick Support v4.wav']"),
    ("    audio_outputs = [output, prefix, output[:80 * 44100], base, repeat_phrase(phrase_kick)]",
     "    audit_layer = np.zeros_like(output)\n    audit_layer[ingress:] = support\n    intro_layer = repeat_phrase(phrase_kick).astype('float32')\n    if pickup:\n        intro_layer[ingress:] *= (1 - p)[:, None]\n        audit_layer[ingress:prefix_frames] *= p[:, None]\n    audit_layer[:prefix_frames] += intro_layer\n    audio_outputs = [output, prefix, output[:80 * 44100], base, repeat_phrase(phrase_kick), audit_layer]"),
    ("'source_groove_events': generated_events", "'planned_source_groove_events': generated_events"),
    ("'native_attack_suppressions': suppressed", "'native_attack_suppressions': suppressed, 'collision_suppression_fade_frames': 441"),
]
for old, new in changes:
    if source.count(old) != 1:
        raise ValueError('Ambiguous successor edit: ' + old)
    source = source.replace(old, new, 1)
destination = here / 'render_v4_final.py'
with destination.open('x', encoding='utf-8') as handle:
    handle.write(source)
print('Created preserved v4 successor with smooth collision fades and source-groove cadence gap.')
