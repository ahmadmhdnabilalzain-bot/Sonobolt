# Functional music reference: exact owned pilot and connected evaluation

## Outcome and scope

**SALAMI-1182 is the smallest already-owned accompanied full-song pilot with independently human-annotated functional choruses.** SALAMI-1078 supplies a known-region absence control; SALAMI-1054 supplies annotator disagreement. They can support an explicitly provisional private development comparison. They are **not yet qualified timing gold**, an unseen held-out evaluation, or proof that the engine can obey “after the second chorus.” No eligible independently annotated accompanied Arabic song was found among the inspected owned assets.

This packet adds no recording, model, inference, source-code change or permission flow. On 2026-10-08, a standard-library streaming inspection verified the three existing MP3 SHA256/size/publisher MD5 values and five annotation SHA256 values against their saved manifests, with physical-path and unchanged file-stamp checks. The exact paths, manifests, reference identities and hashes are retained in `owned-reference-inventory.json`. Raw acquired annotation texts remain in ignored benchmark storage, outside Git; the original metadata JSON containing texts is preserved under ignored `.runtime/cloud-reports/structure-reference-inventory-with-text.json`. These checks establish byte identity; no audio decoding or alignment was performed.

## Exact inputs and priority

| Priority | Existing source | Bytes | Reference role | Main qualification limit |
|---|---|---:|---|---|
| 1 | `benchmarks/salami-pilot/1182.mp3`, JamesHunnicutt, **Risk The Fall** | 3,241,472 | Three annotated choruses; second chorus 75.990680272–101.856530612 s | One annotator; current MP3 is a different named derivative from indexed edition |
| 2 | `benchmarks/salami-pilot/1078.mp3`, Dead Mens Hollow, **Southbound Train** | 4,065,792 | Both annotators label no chorus in their scorable coverage | Both leave the approximately161.6–177.2 s tail unknown; do not claim a whole-song absence |
| 3 | `benchmarks/salami-pilot/1054.mp3`, Cindy Woolf with the Mark Bilyeu Band, **You Done Me Wrong** | 4,420,608 | Two independent references disagree about chorus extent and the last occurrence | Already used in developmental comparisons; not newly held-out |

Source SHA256 values:

- 1182: `e63eca8c9f6a8b7da980ee16e9b7b4f243a610a21bf21ab72edac973bb9c1a44`
- 1078: `4d9cd0021ef0f97792b2d12d6202a24d626dc80e15b45ffcee37947fbc5325af`
- 1054: `fe4c1c587c19d11e6bddf5e81fd20504329041435632d9d14614102179007f7d`

The fixed annotation edition is SALAMI2.0, repository commit `8e4f95d18a3ab628c53011fa5a43e9d3be27965d`. SALAMI reports one or two human listeners and supplies separate functional layers. Its CC0 dedication applies to the annotation dataset; its README explicitly says it cannot share the recordings. This is a genuine annotation source, separate from recording permissions. [Fixed publisher README](https://raw.githubusercontent.com/DDMAL/salami-data-public/8e4f95d18a3ab628c53011fa5a43e9d3be27965d/readme.md)

For1182, the three chorus intervals are26.004580498–51.750884353,75.990680272–101.856530612 and134.364195011–173.830249433 s. Preserve unknown introductions/tails and silence. For1054, annotator1 distinguishes chorus from postchorus, while annotator2 extends chorus into those regions; annotator1 identifies a later third chorus that annotator2 calls outro. Score each independently. The retained raw texts preserve simultaneous instrumental/solo labels and all disagreements.

## Rights: three different questions

1. **Private exploratory analysis:** The missing saved artist statement is not an automatic software-execution prohibition. This packet neither determines its legal status nor creates a new approval requirement. Existing files remain preserved. An exploratory result must retain its rights and edition uncertainty.
2. **Commercial corpus reuse or further distribution:** Public download does not establish this scope. Internet Archive describes Live Music Archive circulation as noncommercial, says artists retain copyrights, and directs users to each band's collection Rights section for restrictions. A private cloud copy is not silently deemed commercially licensed by this packet. [Official Archive guidance](https://archivesupport.zendesk.com/hc/en-us/articles/360016553532-Live-Music-Archive-etree-org)
3. **Accuracy gold qualification:** Permission and technical alignment are independent. Even an explicitly licensed recording is not timing gold until its exact edition matches the annotation timeline.

The saved manifests identify these exact items:

- [1182 original item](https://archive.org/details/jameshunnicutt2009-06-13), MP3`jameshunnicutt20090613d01t15.mp3`, derived from namedFLAC.
- [1078 original item](https://archive.org/details/dmh2005-05-19.flac16), MP3`dmh2005-05-19d1t02.mp3`, derived from namedFLAC.
- [1054 original item](https://archive.org/details/cindywoolf2006-02-01.shnf), MP3`cindywoolf2006-02-01d1t02.mp3`, derived from namedSHN.

These exact item/detail and primary metadata URLs were inaccessible through the web reader in the bounded investigation. Fresh bounded artist/Rights searches returned no source. Their manifests contain no explicit CC recording license and retain no item-specific artist permission statement. Therefore the specific scope is **unverified**, not proven forbidden or permitted. No messages, audio downloads or repeated blocked requests were made. Do not replace the missing item-level statement with the CC0 annotation license.

## Why the current editions are not qualified gold

`scripts/fetch_salami_pilot.py` originally indexed the former `_vbr.mp3` URLs, then selected current `.mp3` derivatives when those names were unavailable. It checked the current publisher MD5; that proves the acquired edition's bytes, not equivalence with the edition heard by annotators. The original lossless filename and song identity do not establish encoder delay, omitted talk/applause, trimming, or offset drift.

The smallest next qualification is a retained exact recording-lineage/timeline record: publisher old/new derivative relationship where available, full decoded frame authority, annotation-end versus duration, and independent timing anchors covering early, middle and late music. A global offset must not be fitted solely to the engine's predicted sections; that would make the measured model its own gold. Duration agreement alone is insufficient. Any offset or piecewise mapping must be independently supported and saved as a separate derived alignment, leaving raw annotations unchanged. If no such correspondence is obtainable, this owned edition remains provisional and a different rights-cleared original recording with independently matched labels is needed. No new media is proposed for immediate acquisition here.

## Smallest connected experiment using the current APIs

### Bound one full recording, one outer allowance

Start with1182; preserve the full file and full annotation context rather than a chorus excerpt. Start the existing600-second/3072MiB/floor256 allowance **before** preflight, decoding, separation and model discovery. Hash original audio, original references, code, model/notice/runtime assets and all selected receipts. Track one deadline; pass remaining time into every worker. Never call the public default1800-second structure allowance as a new budget. Record genuine unavailable/resource failures; do not widen limits to obtain a score.

### Reuse real separation and structure routes

Public `djai.structure.analyze_structure(audio, owned_output, separation_path=bound_separation_result, timeout_seconds=remaining, model='fold0', window_seconds=180)` delegates to the existing `jobs.run_worker` and `djai.structure_worker`. It accepts2–1200 seconds. The worker binds source SHA, complete separation stems, canonical frame count, model weights, activations and segment output. A~177-second file permits the existing180-second window without the developmental60-second context substitution. Actual decoded duration must first confirm this assumption.

The public HDemucs separation route accepts normal decoded audio inputs. The new isolated Spleeter candidate requires an original WAV geometry contract and currently cannot honestly take this MP3 directly. Reuse a genuine already-bound HDemucs full-source separation if the exact source/model/output closure still verifies, or separately earn a decoded MP3→canonical derivative contract retaining original identity, complete frame mapping and unchanged gain before connecting Spleeter. Do not rename Spleeter output to `hdemucs`, bypass model bandwidth uncertainty, or pretend the full-PJS WAV protocol covers MP3.

Keep genuine supervision and final dependencies: source/canonical/stems, raw separation and decorated publication, model/config/checkpoint/notices, source-code identity, runtime/external assets where applicable, `activations.npz`, raw and decorated structure result, request/status and the saved report. Use `fusion.attach_derived(..., separation=..., semantic_structure=...)` and `contracts.validate_report` for the existing0.1.0/0.2.0 report contract. Functional output remains **estimated/uncalibrated**, with unknown passages retained. In evaluation-only Spleeter orchestration, use its extended `capture_evaluation_closure` so generic automatic closure cannot omit isolated selection/runtime dependencies.

### Freeze prediction, then score independent labels

Do not supply gold labels to inference, ASR prompts, section proposals or transition selection. Bind/freeze the prediction and all dependencies first; only the scorer reads annotations afterward. Reuse `structure_evaluation.parse_function_reference` and `evaluate_functions`, or the existing `scripts/evaluate_structure_pilot.py` entrypoint with a fresh output path and `--labels guarded`. Raw labels can be a separately marked diagnostic, not an acceptance replacement.

The existing scorer supplies0.1-second-grid functional accuracy, guarded coverage, chorus precision/recall/F1 and0.5-second boundary matching. Unknown reference regions are excluded; unknown predictions remain uncovered/incorrect. It preserves alternate/simultaneous labels and does not merge postchorus into chorus. This developmental scorer does not itself close rights, edition alignment or final-publication integrity.

Add only the missing customer-target measurements in a separate bound evaluator: occurrence count and ordered occurrence matching; second-chorus interval/end error; wrong-occurrence selection; unknown/abstention; false second-chorus claim in1078's known coverage. Keep per-annotator results, explicit timing tolerance and unknown tails. Do not turn a mismatch in1054 into a single invented consensus label. For an end-of-second-chorus instruction, missing/misordered occurrences must remain unsupported rather than selecting a repeated lyric stanza. No acceptance threshold is fabricated by this readiness packet.

### Required connected regression packet before evaluator implementation

- Genuine complete result + frozen independent labels yields a per-annotator score record with all original identities.
- Changed audio edition/reference/checkpoint or late activation/stem/report mutation rejects publication independently of failure-journal success.
- Unknown prediction and unknown reference tail remain distinct;1078 does not count unknowntail as a negative label.
- A high chorusF1 but wrong second occurrence fails instruction compliance; duplicated labels cannot increase occurrence count by splitting one contiguous chorus.
- Different annotator chorus extent remains separate; model probabilities do not resolve gold disagreement.
- Exhausted shared budget after separation prevents structure launch; unavailable stems/model cannot become supported functional evidence.

## Training overlap and Arabic coverage

The All-In-One paper reports training on Harmonix and an8-fold6/1/1 split; that suggests these SALAMI sources are outside its named training corpus, **not** an identity-level proof for the particular folded checkpoint. Cross-dataset song/version identity and checkpoint training manifest remain unknown. Old1054/1078 developmental use also makes them unsuitable for an unseen-transfer claim. Treat this as development comparison until overlap is closed. [Primary paper](https://arxiv.org/html/2307.16425v1)

Harmonix has human functional annotations for912Western-pop tracks, but its repository does not grant rights to the music and alternate recording sources need timeline alignment. Its separately obtainable representation is not already owned audio. It is therefore a future corpus option, not an immediate substitute. [Publisher repository](https://github.com/urinieto/harmonixset)

The owned JamALT **Rxbyn Bad Side** full recording has explicitCCBY3.0 attribution and matched lyric-line references, but no independent functional section/chorus labels; lyrics cannot fabricate that gold. Owned Arabic FLEURS items are speech. No accompanied Arabic full song with independent functional roles was identified in the owned benchmark inventory.

The MTG Arab-Andalusian line corpus instead annotates repertoire forms such asMuassa'/Mahzuz/Insiraf, vocal/instrumental regions and sanaa/verse layers. These must not be translated automatically into Western verse/chorus or “second chorus.” Its audio is not currently acquired, and separate rights/edition/annotation scope needs review. This is a distinct later culturally appropriate structural evaluation, not current Arabic chorus evidence. [Fixed primary annotation guide](https://raw.githubusercontent.com/MTG/arab-andalusian-music/7cd85192bec35b1bd319e0de9967f2073fbdd3ad/annotations/line-segmentation/README.md)

## Decision

Proceeding with preserved local exploratory analysis does not require inventing a new permission question. **Functional accuracy acceptance requires independent exact-edition timing qualification; universal/Arabic capability and expert-DJ judgment remain unproved.** The next bounded build step is the connected evaluator regression packet and independent edition qualification, retaining these uncertainties. No ordinary passing forward tensor or soloPJS execution can close this music-role target.
