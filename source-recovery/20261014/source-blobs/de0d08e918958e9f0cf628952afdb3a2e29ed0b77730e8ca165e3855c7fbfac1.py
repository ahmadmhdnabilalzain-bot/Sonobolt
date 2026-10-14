"""Retain closed receipts and record the revised user requirements and delivery."""
import hashlib
import json
from pathlib import Path
import zipfile

here = Path(__file__).resolve().parent
root = here.parents[1]
archive = here / 'REMAKE-EVIDENCE-V2.zip'
expected = '465d1d7ef6b5d4bf7ad738255213c60c9d257f67a41d18738d47e619cd820b18'
if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
    raise ValueError('Closed remake evidence transfer differs.')
destination = here / 'final-evidence'
destination.mkdir(exist_ok=False)
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('EVIDENCE-MANIFEST.json'))
    if set(z.namelist()) != {'EVIDENCE-MANIFEST.json', 'GUARD-SUMMARY.json', *(r['name'] for r in manifest)}:
        raise ValueError('Closed evidence inventory differs.')
    for row in manifest:
        if row['name'].startswith('/') or '..' in Path(row['name']).parts:
            raise ValueError('Unsafe evidence path.')
        content = z.read(row['name'])
        if len(content) != row['bytes'] or hashlib.sha256(content).hexdigest() != row['sha256']:
            raise ValueError('Original closed evidence member differs.')
        path = destination / row['name']
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    (destination / 'GUARD-SUMMARY.json').write_bytes(z.read('GUARD-SUMMARY.json'))
result = json.loads((destination / 'remake-v2-full/RESULT.json').read_text())
receipt = json.loads((root / 'demo-output/right-now-energy-remake-v2/RECEIPT.json').read_text())
if len(result['decisions']) != 138 or any(d['transform']['returncode'] != 0 or d['transform']['tail_correction_frames'] != 0 for d in result['decisions']):
    raise ValueError('Actual complete native transform evidence differs.')
progress = root / 'docs/PROGRESS.md'
text = progress.read_text(encoding='utf-8')
heading = '## 2026-10-13 — Right Now energetic remake v2 delivered'
if heading in text:
    raise ValueError('Remake progress entry already exists.')
text = text.rstrip() + '\n\n' + heading + '\n\n'
text += ('The user rejected the280ms intro handoff and clarified that preparation must produce an energetic remake '
         'with kick AND bass through weak sections. The user also selected incoming entry in the final4–8bars '
         'of the outgoing second chorus, completing that chorus, with restrained incoming melodic mids/highs '
         'and complementary bass exchange. Requirements are recorded in `docs/DJ-REMAKE-ENERGY-POLICY.md` and PLAN.md; '
         'the revised two-song scheduling policy is not claimed as executed by this single-song delivery.\n\n'
         'Actual v2 retains the eight-bar13.9s generated intro, applies approximately mid−6dB/high−3dB '
         'to instrumental melodic/percussion content while retaining lowband and the bass stem, and replaces '
         'the pickup-sized musical handoff with four locally supported predicted bars at output15.28–22.26s '
         '(source1.66–8.64s,6.98s). Real separated drum attacks provide kick-focused support on predicted beats. '
         'Real own-song bass phrases are selected by per-beat bass/harmonic chroma comparison, '
         'retimed by the unchanged native component kernel and balanced to a bounded measured target. '
         'Independent complementary ownership retains strong native lows and permits support to re-enter weak sections.\n\n'
         'Support runs across the source through239.96s with a final bar release; full original source frame coverage '
         'and original ending retained. Main duration remains254.36448979591836s. '
         'All138actual native donor transforms completed return0 with exact target frame counts and zero tail correction. '
         'Final full render guard completed0 in197.982765949s, peak2547MiB under the existing3072MiB/600s/CPU2guard. '
         'Final classifier/export guard completed0 in25.321553184s. Four MP3 encoders and full decoders returned0 '
         'without error diagnostics. WAV truepeak−1.1dBFS, integrated−14.5LUFS; one global attenuation0.9278974901.\n\n'
         'Measured median25–260Hz RMS over the first30source seconds is3.7627813074times v1; '
         'this is frequency-band amplitude evidence, not a musical-quality score. '
         'Selected bass RMS/target median1.0, minimum0.7993462705. '
         'Harmonic comparison score median0.7608841198, minimum0.6462139820, uncalibrated. '
         'Ending identity comparison maximum error4.6552780728e−10. '
         'Prepared-intro CNN6 maximum vocal score0.0268454086; no ASR executed and residual voice remains unknown.\n\n'
         'Standalone sources under `.runtime/right-now-intro-v2-20261013/` remain experimental and unpublished; '
         'original production source unchanged. Provisional opening-only renders are preserved separately and were '
         'superseded by the complete full-track deliverable. Eleven focused signal/receipt tests pass. '
         'All71listening archive members, all732final metadata members and seven local audio files match original hashes. '
         'Local WAV clocks: main11217474frames, intro612990frames, preview3528000frames, FLOAT32stereo44100Hz. '
         'Delivery: `demo-output/right-now-energy-remake-v2/` with main/intro/80s preview, previous-opening comparison and A/B page.\n\n'
         f'Final evidence archive SHA256:`{expected}`. '
         'Perceived smoothness, chord suitability, exact executed musical pitch/phase, residual vocal absence, '
         'unseen-song generalization and full engine/CI readiness remain unverified. '
         'No commit, push, merge or new model/service installation occurred. Original MP3 and v1 delivery unchanged.\n')
progress.write_text(text, encoding='utf-8')
print(json.dumps({'final_evidence_members_verified': len(manifest), 'native_transforms_verified': len(result['decisions']),
                  'ending_identity_error': result['post_support_original_identity_max_error'],
                  'all_mp3_export_returncodes': [[e['encoder_returncode'], e['decoder_returncode']] for e in receipt['exports']],
                  'guard_summary_path': str(destination / 'GUARD-SUMMARY.json')}, indent=2))
