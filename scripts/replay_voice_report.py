"""Fuse saved whole-source voice scores into a matching base map; no inference."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import uuid

from djai.audio import ROOT
from djai.cache import atomic_json, file_hash
from djai.contracts import validate_report
from djai.fusion import attach_derived
from djai.report import write_html


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-report', required=True, type=Path)
    parser.add_argument('--voice-artifact', required=True, type=Path)
    parser.add_argument('--source-audio', required=True, type=Path)
    parser.add_argument('--output-parent', type=Path, default=ROOT/'outputs')
    parser.add_argument('--node', type=Path, default=Path('C:/Program Files/nodejs/node.exe'))
    args = parser.parse_args()
    paths = [args.base_report.resolve(), args.voice_artifact.resolve(), args.source_audio.resolve(),
             Path(__file__).resolve(), *sorted((ROOT/'src/djai').glob('*.py'))]
    before = {str(path): file_hash(path) for path in paths}
    base, artifact = read(args.base_report), read(args.voice_artifact)
    validate_report(base)
    if before[str(args.source_audio.resolve())] != base['source']['sha256']:
        raise ValueError('Playback source does not match the base analysis identity.')
    # Attachment rechecks the entire frame clock, raw logits/sigmoid, median
    # smoothing, model/configuration and source identity. A saved "complete"
    # verdict alone is insufficient.
    fused = attach_derived(base, dedicated_voice_activity=artifact)
    folder = args.output_parent.resolve()/('voice-report-replay-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    result = {'status': 'running', 'input_hashes_captured_for_this_replay': before,
              'output_directory': str(folder), 'limitations': [
                  'Saved scores are reused without new model inference.',
                  'Hashes captured now do not establish historical capture integrity or replay original model execution.',
                  'Node syntax and DOM fixture checks do not establish browser rendering or musical accuracy.',
                  'Scores remain uncalibrated; no production lyric gate changes.']}
    atomic_json(folder/'results.json', result)
    try:
        atomic_json(folder/'analysis.json', fused)
        write_html(fused, folder/'music-map.html', audio_path=args.source_audio)
        html = (folder/'music-map.html').read_text(encoding='utf-8')
        payload_match = re.search(r'<script id="report-data" type="application/json">(.*?)</script>', html, re.S)
        scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
        if not payload_match or len(scripts) != 1:
            raise ValueError('Unexpected report script structure.')
        shown = json.loads(payload_match.group(1))
        branch = shown['analysis']['dedicated_voice_activity']
        envelope = branch.pop('display_envelope')
        if shown != fused or envelope is None:
            raise ValueError('HTML payload differs from fused evidence or display is unavailable.')
        curve_bins = {name: len(rows) for name, rows in envelope['curves'].items()}
        if any(count > 1000 for count in curve_bins.values()):
            raise ValueError('Display exceeds bounded curve size.')
        extrema = {}
        for name in ('raw_scores', 'author_smoothed_scores'):
            relevant = [value for t, value in zip(artifact['frame_centers_seconds'], artifact[name])
                        if t < min(artifact['canonical']['duration_seconds'], base['source']['duration_seconds'])
                        or t == artifact['canonical']['duration_seconds'] <= base['source']['duration_seconds']]
            displayed = [row[key] for row in envelope['curves'][name] for key in ('min', 'max')]
            displayed += [point[name] for point in envelope['terminal_center_scores']]
            if relevant and (not displayed or min(relevant) != min(displayed) or max(relevant) != max(displayed)):
                raise ValueError('Score extrema were lost in the bounded display.')
            extrema[name] = {'min': min(displayed), 'max': max(displayed)} if displayed else None
        (folder/'display.js').write_text(scripts[0], encoding='utf-8')
        if not args.node.is_file():
            raise ValueError('Node runtime required for the declared syntax check.')
        syntax = subprocess.run([str(args.node), '--check', str(folder/'display.js')],
                                capture_output=True, text=True, timeout=30)
        if syntax.returncode:
            raise ValueError('Generated report JavaScript syntax failed: '+syntax.stderr[:2000])
        after = {str(path): file_hash(path) for path in paths}
        if before != after or sorted((ROOT/'src/djai').glob('*.py')) != paths[4:]:
            raise ValueError('Replay inputs or source inventory changed.')
        result.update(status='complete', current_replay_inputs_unchanged=True,
                      attachment_validated=True, html_payload_roundtrip_exact=True,
                      generated_javascript_syntax_checked=True, curve_bin_counts=curve_bins,
                      displayed_extrema=extrema, terminal_center_count=len(envelope['terminal_center_scores']),
                      unknown_tail_seconds=envelope['unknown_tail_seconds'],
                      artifact_semantic_sha256=branch['whole_source_query']['artifact_semantic_sha256'],
                      output_hashes={name: file_hash(folder/name) for name in ('analysis.json', 'music-map.html', 'display.js')})
    except Exception as exc:
        result.update(status='failed', error_type=type(exc).__name__, error=str(exc)[:2000])
        atomic_json(folder/'results.json', result)
        raise
    atomic_json(folder/'results.json', result)
    print(folder/'results.json')


if __name__ == '__main__':
    main()
