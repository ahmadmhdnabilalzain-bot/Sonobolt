# DJAI — Claude engineering handover, 16 October 2026

## Goal

Build a service that accepts ordinary songs and a requested total duration, then produces a convincing DJ mix with musical transitions. The immediate unfinished milestone is dependable preparation of eight-bar instrumental intros and matching outros. Real three-song mixing, with each switch after the second chorus, comes after that preparation works reliably.

The user asked Codex to continue engineering until **19:00 Asia/Dubai on 16 October 2026**, begin this handover at that time, synchronize the work to GitHub, remove safely recoverable project clutter from the laptop, and then stop. Feature work was frozen before the cutoff; this final handover pass began after the clock read **15:00:09 UTC / 19:00:09 Dubai**, reusing already existing recovery utilities where appropriate. Do not interpret this document as permission to keep the Codex development run active.

The one-time cutoff automation **`djai-claude-handover-cutoff` is disabled (`PAUSED`)**. The app update and configuration readback were verified at 15:54:25 UTC. This prevents another scheduled wake; it does not cancel the explicitly running handover verification jobs.

## Current status

### Authoritative source

- Private repository: [ahmadmhdnabilalzain-bot/djai-engine](https://github.com/ahmadmhdnabilalzain-bot/djai-engine).
- Latest engineering branch: **`codex/playlist24-outro-window-20261016`**.
- Frozen engineering commit: **`6d6b218a3216499b88836afcb1b71a736015a585`**.
- Handover branch: **`codex/claude-handover-20261016`**, based on that commit. Its later commits contain recovery tools, manifests, evidence and this document; they do not upgrade musical qualification.
- **`main` is older.** Do not start from default-branch assumptions.
- [PR #101](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/pull/101) remains **draft, open, without automatic merge**. Codex has not merged it. Green source CI alone is insufficient clearance.

Use an authenticated GitHub connection, then clone the handover branch. No key or password belongs in this document, a prompt, Git source or logs.

```sh
git clone --branch codex/claude-handover-20261016 --single-branch https://github.com/ahmadmhdnabilalzain-bot/djai-engine.git
cd djai-engine
git rev-parse HEAD
git merge-base --is-ancestor 6d6b218a3216499b88836afcb1b71a736015a585 HEAD
```

The laptop checkout at `C:/Users/Opera/Projects/DJAI` is historical and dirty: branch `codex/generated-intro-paired-verification`, commit `0153f549fd9794feb34e17ad878e98252a030c6b`, with **15 staged paths and one unstaged path** at freeze. Its dirty state is recovery material, not the current product authority. Do not reset it or apply its patches over the newer branch. GitHub recovery preservation is separate from activation of old source.

The single-branch clone above is sufficient for current source. Before verifying the inactive five-commit recovery bundle, fetch the full published prerequisites with `git fetch origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*'`, then use the qualified recovery instructions. The preservation workflow performs that fetch; do not confuse missing local prerequisite objects with a corrupt bundle.

### Readiness, honestly

There are **22 distinct historical engineering exports** in the supplied 30-song playlist. That is **not 22 accepted tracks**, and the whole cohort has not passed fresh checks at the frozen commit. Eight cases have no engineering export: **03, 11, 13, 22, 27, 28, 29, 30**. Earlier user-approved versions of individual private songs are separate evidence, not approval of every newer render or every song.

There is no demonstrated universal track support, professionally calibrated listening critic, automatic reliable third-chorus outro for all songs, production customer application, or accepted three-real-song second-chorus mix. Do not claim parity with Rekordbox or a professional audio engineer. A finite test batch cannot establish support for every recording on the planet.

## Completed

### Most recent actual audio results

These are bounded engineering checks on cloud-rendered files. They do not substitute for listening acceptance. Each run must be associated with its exact commit, not merely a green badge on a different head. Intro/outro pairs below are momentary/short-term loudness **changes in LU**, not absolute peak levels; **dBTP** denotes the separate true-peak measurement.

| Case / change | Actual Ubicloud run | Result and practical limitation |
| --- | --- | --- |
| 04, I Adore You, short-opening fade | [38902507053](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38902507053), head `1486401b20d2ea9e9b3868f91547a5bb66d96fbe` | Success; 131 relevant checks. A two-second fade in the last intro bar, with zero extra lift, reduced the measured seam problem. Both saved WAV/MP3 intro momentary/short-term changes +1.6/−2.3; outro −0.3/+1.3; peaks −3.2 dBTP. |
| 14, Sapés, refined intro | [38906346780](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38906346780), head `45ed43f6accdcff28c318f0946c76638a30c36ce` | Success; 135 checks. A 1.485-second final-bar fade passed intro +2.1/−2.7. **Outro −5.2/−1.5 remained outside the ±3 seam gate**, retained as an advisory in that older path. |
| 16, Say It Right, preceding-bar pickup | [38909087052](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38909087052), head `8c9574b73469d480a15cb64cb8fa18598ca43b9a` | Success; 160 checks. Cue stays 22.98 s, onset 22.70 s, preserving a 0.28 s vocal pickup with observed preceding-bar evidence. Eight bars last 16.42 s. Both saved formats pass the measured joins and −3.2 dBTP. This is not independent proof of every word or bar label. |
| 05, automatic minimum tested outro gain | [38917179067](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38917179067), frozen head `6d6b218a3216499b88836afcb1b71a736015a585` | Success; **180 relevant checks**, including real FFmpeg synthetic checks. First passing tested gain was **+5.5 dB** after 12 trials. Both WAV and MP3 intro +1.7/+0.6 and outro −1.4/−2.9, both peaks −3.1 dBTP. The single final master gain is −12.9 dB: **the song body becomes 4.0 dB quieter than the zero-outro-lift version**. No compression or limiting was added. Technical candidate, not musical acceptance. |
| 14, automatic outro gain search | [38914442842](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38914442842), head `0ff2895b3a13465d657d4fc6429bb267c855b61e` | **Failure, correctly retained.** All 13 tested gains 0–6 dB failed the momentary seam criterion. Momentary change stayed approximately −5.2 to −5.0. The engine refused `automatic_outro_no_passing_tested_gain`; no chosen gain, master or export. Raising a threshold to make this green would hide the unresolved musical problem. |

Case14's earlier run [38912761364](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38912761364) failed before rendering at native source admission. A diagnostic caller retained the same public admission function and guards. The generic failure did not recur; its precise cause is **unknown**, not proved to be a network fault. The later render reached a real gain-search refusal.

### Implementation at the frozen commit

- `src/djai/intro_preparation.py`: opt-in final-bar fade candidates for short openings, using actual candidate PCM and existing level/peak checks. The canonical helper defaults to false; the current playlist adapter automatically opts eligible short openings into this refinement. This is not a new required customer setting. No source body, grid or cue was silently rewritten.
- `development/playlist24-engine/runner.py`: automatic outro gain search for eligible full-EOF `reference_engineering` jobs. It tests 0–6 dB in 0.5 dB increments and selects the first **tested** pass. This is a bounded lattice search, not a continuous optimum or taste judgment. Unknown/non-finite/unavailable measurements refuse. Zero-lift raw PCM identity was independently checked against controls.
- `development/playlist24-engine/test_automatic_outro_level.py`: the integrated policy's useful negative controls and real-FFmpeg synthetic checks. Unrelated implementation-mirroring tests are not acceptance evidence.
- The case16 pickup path requires actual adjacent observed-bar evidence, a strict producer integer-zero count and unchanged earlier-voice guards. Cases with distant preceding activity remain refused; no arbitrary multi-bar backward jump was enabled.
- Both saved formats are measured on the new automatic path, including true peak and both joins. Older unresolved-intro/advisory routes retain their old qualification limits; do not say that every available output path enforces every new strict gate.
- The one canonical intro-helper source change was rebound in three explicit pYIN/discovery epoch maps. **Nine broader optional qualification maps still refer to older source epochs and remain unqualified.** Do not relabel them as current.

### Diagnostic waveform

[Actual waveform run 38890415917](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38890415917), head `0dde692b1b9acb6715821965df2e80f7a315d55a`, passed 106 checks and eight guards, with actual Chromium execution and three inspected screenshots. It provides three frequency bands (20–250 Hz, 250 Hz–2 kHz, 2 kHz–Nyquist), a multiresolution envelope from 256-frame windows, a 4096-point FFT / 1024-hop spectrogram with 128 logarithmic rows, stem activity, native grid and source/output body mapping. Zoom, pan and seeking were checked. Keyboard and seam-target interaction coverage is incomplete.

This is a **diagnostic viewer**. It is not proof of a fused canonical per-upload analysis, correct downbeats, key or chorus labels, nor of superiority to commercial DJ software.

## Validation

### Exact source CI and independent checks

Frozen-head source CI [38917182689](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38917182689) passed Linux and Windows. The actual case05 run above passed separately. Independent review checked the exact seven-file publication, source inventory, guard receipts, native selected-member admission, raw zero-control PCM, saved WAV/MP3 meters, body/reference comparison, viewer/readbacks and cleanup records. The case05 native source-admission proof covers **23 selected members**. Separate handover preservation checks whole opaque ZIP identity/CRC; it does not rerun or extend all native source-admission or musical qualification checks.

The final case05 independent receipt is 49,529 bytes, SHA-256:

`d7dd8c9ab96758d0323182f28743f81749fd042483b124999b992e52db92095e`

Its compact metadata Actions artifact is **12053765902**. Audio/viewer artifact **12053092254**, 122,389,987 bytes, SHA-256:

`75b2231f978b42498eb31ccf1e1f10ea908932c8776d37e6adb67f9404a28f4a`

Full receipts and recovery mapping, rather than abbreviated hashes in old chat, are the authority. All 600-second / 3072-MiB guarded application steps remain in force. A successful packaging or source CI run is not a new music render or listening decision.

### Recovery and cleanup closure

**Durable preservation and the reviewed narrow cleanup passed.** The source ZIP and all 32 required Actions archives were independently verified after full private-release download readbacks. The guarded cleanup completed with exit **0**, removing **19,722 exact duplicate files: 19,551 published source copies and 171 published-head bundles**, totaling **707,402,488 logical bytes**. Physical reclaimed disk space was not measured. There were **zero selected files retained by an error** and **zero recursive subtree removals**.

The [independent post-cleanup review](evidence/handover/20261016/final/cleanup-independent-post-review.json), **27,176 bytes**, SHA `c66a2c9a592388cdcadb1843920f312ba2863725e220c02431fcd5f487c05add`, freshly checked all 19,722 paths absent, all 32 deliberately retained source copies present with exact baseline hashes, and the protected checkout's 16 working-file / 15 index-file identities unchanged. The existing **15 staged paths and one unstaged path** remain intact. Twelve unpublished or otherwise ineligible bundles were also retained. Recordings, model weights, credentials, Git databases, the `.venv`, shared runtimes and necessary recovery material were outside this removal list. This is a scoped cleanup, not a claim that every local project file was removed or transferred.

The full plan (**8,380,111 bytes**, SHA `463fe9f127ccbb747a0a7d2fc06fdaa53525ba39f3cf1d6a3b6f3223dd195227`) and completed receipt (**4,884,240 bytes**, SHA `f9123a494a0c82b82e08a1d142ee879b6f0d2d08c1697c03f89fa59c0339c0dc`) are preserved in private release asset **648020925**, **`djai-handover-cleanup-audit.zip`**, **2,066,212 bytes**, SHA `0108055b9e88574808b48df3e637d0f31bdef44b6b4e5e75edcad0a3e2b184d4`. Its 27 exact source/metadata files passed CRC/member hashes and full remote ZIP readback. Logical paths `cleanup/plan.json` and `cleanup/receipt.json` contain the complete removal records; `inactive-upstream/bandit.py`, `inactive-upstream/ebase.py` and `inactive-upstream/LICENSE.md` preserve the two exact licensed upstream sources and their MIT notice. The [compact cleanup summary](evidence/handover/20261016/final/cleanup-summary.json) and [audit publication receipt](evidence/handover/20261016/final/cleanup-audit-publication.json) are committed beside this document.

An initial PowerShell cleanup attempt refused **before deleting anything** because PowerShell 7.6.5 automatically converted an ISO timestamp to a date object. The independently reviewed successor adds only `-DateKind String` to that preservation JSON read; the same freshness, identity, activity, path and receipt guards remain. That refusal and exact repair review are retained. Cleanup is finished; the archived Windows utilities are historical evidence, not instructions to rerun them or delete the retained dependencies.

After final commit readback and exact-head source CI pass, root publishes the source readback, CI and final source-review records in the same private draft release as **`djai-handover-final-verification.json`**. Require that exact named asset and its pinned final commit before treating handover verification as closed. This post-publication record avoids a self-referential commit/CI cycle; it does not replace the earlier engine qualification or the source records below.

The destination is private draft release **415087261**, tag **`djai-claude-handover-20261016`**. The recovery design preserves a source ZIP, the five unpublished historical commits with verified prerequisites, exact dirty-state metadata, and 32 required Actions archives totaling **4,753,079,081 bytes**. The portable input map preserves original producer identity and later release identity separately. It does **not** activate runtime fallback; current consumers that hardcode Actions artifact IDs need a separately reviewed recovery update after those Actions artifacts expire.

The source-only asset is **`djai-source-recovery.zip`**, asset **647739694**, **37,926,369 bytes**, SHA-256 **`377c22fbcbcb5ecb89c558f8555c6eba86b6bc04b48b879d762857a6272548e2`**. It contains **5,620 logical files / 4,436 unique blobs**, including the five-commit bundle and separate staged/worktree/index recovery. The bundle SHA is `9fd7be671d49180b75e62552bcf08ac13d17ac02b8d2ba0245b3fa86f612fc0e`. Its recovery manifest SHA is `4eab7419572276d382e75551c66dc4e3fe3fdfc2f2d09a08c44c97606eee4929`. Local and complete remote source-ZIP readback passed. The first cloud preservation run restored this source and verified all five bundle heads plus **19,583 duplicate records / 5,129 published Git blobs**, then failed before copying any Actions archive.

That failed run, [38924078558](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38924078558), is retained. Its generic error did not record an HTTP status. A separate no-redirect/no-audio request to the same first artifact endpoint returned HTTP415 for octet-stream and HTTP302 for GitHub's JSON Accept header. The successor changes only that download routing and safe failure diagnostics; release downloads retain octet-stream. This follows [GitHub's documented artifact-download API](https://docs.github.com/en/rest/actions/artifacts#download-an-artifact). It does not relax content, privacy, source, CRC, hash, no-overwrite or remote-readback checks.

The corrected-header run [38925130994](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38925130994), head `1356a30e58e3b522dc6de8259b3ac55dbefca246`, passed source restoration, five-commit verification and published-blob readback again, then hit the **1,200-second first Actions download timeout**. Zero Actions assets were uploaded. Independent actual review is 6,058 bytes, SHA `d7d561f4fffd693149b5f4a28678122ece511b563ec274cc140b4410435aa4a6`. The exact underlying transfer-stall cause and received byte count were not recorded. Both Linux and Windows source CI [38925130945](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38925130945) passed at that head. This is a source/recovery transport outcome, not an audio-quality test or a completed durable audio copy.

The final bounded preservation run [38929189959](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38929189959), exact head `74b53a479d87bbb26ae5dce65e0db17efacd4406`, **passed**. It reused the already qualified four-range downloader, with an opaque range probe, unchanged 900-second per-archive bound, stable ETag and complete archive SHA verification. All **32 archives / 4,753,079,081 bytes** passed whole-ZIP CRC/path checks, private upload and **complete remote-download SHA readback**. The source ZIP and five expected heads in its one history bundle passed restoration again. Both Linux and Windows source CI [38929190085](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/38929190085) passed at that same head. These are preservation/source results, not additional musical acceptance.

The independent [actual preservation review](evidence/handover/20261016/final/preservation-actual-review.json) is **87,247 bytes**, SHA `e0689deca0c40c3b1b74dd67e28717426d5608a9d5d6ad7d12da346fb6f73be5`. The [verified portable map](evidence/handover/20261016/final/verified-portable-input-map.json) is **25,120 bytes**, SHA `20423de28eacc03c486768ecc712194ea089185c529967e70e67cc56e7488253`; it lists all 32 release asset IDs, names, lengths and SHA values while retaining original producer runs, heads and attempts. The exact cloud report is **33,455 bytes**, SHA `1e767c2e02de9830c7d7afbc74c4480ad57ea0ecebc69b2e59961c0843343c27`. Maximum complete range transfer was **426.428 seconds**; total helper time was **1,795.407 seconds**, within its 3,000-second command bound. Official private draft release metadata joined the source asset plus all 32 uploaded archives. Runtime fallback remains unactivated.

The earlier private input release **414007390**, tag **`djai-private-playlist24-inputs-20261015`**, is retained because current consumers still reference it. Do not remove its original 30-song transfer assets merely because the new archive copies exist. Recovery preservation and a qualified consumer migration are separate steps.

Source exclusions are explicit. The qualified ZIP omits 66 pending risk/private records and 37 freshly classified policy exclusions. A separately reviewed **inactive supplement** preserves 22 permitted plain source/metadata files under short numbered Git aliases, two exact MIT notices and an original-path/provenance manifest. Two additional licensed upstream source files retain their exact original bytes in the private cleanup-audit ZIP, rather than changing their whitespace for Git. No upstream source transformation or application activation is implied. Eight newly reviewed files remain local: two PaSST files needing a complete notice/provenance closure, four copied upstream documents not included in the approved supplement, and two NUL-separated stage-list outputs. Actual private lyric transcriptions and uncertain old web material remain excluded. Model manifests are preserved as metadata; model weights and a fresh complete model acquisition/rebuild are not proved by this source archive.

No recording, model weight, credential or private lyric transcription belongs in Git source. Audio is private release/artifact material. The preservation helper checks repository privacy and draft state, full archive hashes/CRC/safe paths, uploaded asset identity and complete remote-download hashes. Recovery files must not overwrite current source or silently activate obsolete commits.

For source recovery, download the exact asset with authenticated, binary-safe tooling and verify its SHA before extraction. Then use the qualified extractor into a fresh directory:

```sh
gh release download djai-claude-handover-20261016 --repo ahmadmhdnabilalzain-bot/djai-engine --pattern djai-source-recovery.zip --dir FRESH_DOWNLOAD_DIRECTORY

python -B development/github-recovery/recovery_archive.py --zip djai-source-recovery.zip --sha256 377c22fbcbcb5ecb89c558f8555c6eba86b6bc04b48b879d762857a6272548e2 --extract-to FRESH_RECOVERY_DIRECTORY
git bundle verify FRESH_RECOVERY_DIRECTORY/git-history/five-unpublished-commits.bundle
git bundle list-heads FRESH_RECOVERY_DIRECTORY/git-history/five-unpublished-commits.bundle
```

Pass the resulting ZIP's actual path to `--zip`; the example assumes the command runs beside it. Fetch full published prerequisites first, as described above. Extraction restores logical source files; the ZIP's `RECOVERY-MANIFEST.json` remains the authoritative content/path inventory. Verifying the bundle does not import its refs or apply the old staged/worktree patches. Current source is already on the handover branch; historical recovery is optional and inactive. The draft release requires repository authorization and must remain private.

## Next steps

1. Read the requirements ledger and the actual failed case14 evidence before changing policy. Focus on a musically justified donor/phase or join policy with negative controls. All 13 tested gains failed. Prior `45ed43f` 100 ms meter context suggests a recurring groove-level dip; that context is not a current-raw absolute LUFS measurement and does not identify an exact instrument cause. Do not increase gain range, change the ±3 gate or flatten dynamics merely to produce a green result.
2. Reconcile reliable rhythm/downbeat analysis, sustained vocal onset, credible labelled lyric sections and edition-specific word alignment into one per-track evidence record. A lyrics page is a useful structural reference; its timestamps cannot be copied onto an arbitrary edit. Preserve ambiguity and refusal when the actual audio does not support a match.
3. Complete dependable source-derived eight-bar intro/outro preparation across the full 30 supplied songs, with every failure retained in the denominator. A clean instrumental loop, correct cue and actual musical continuity matter more than further reviewer infrastructure.
4. Implement the requested third-chorus outro using verified section boundaries. Existing **full-EOF** behavior is a distinct mode and does not satisfy the requested third-chorus rule by itself.
5. Only after those gates, demonstrate three real songs with final-4–8-bar second-chorus transitions, no simultaneous lead vocals, phrase/beat alignment, complementary bass exchange and gradual nearby tempo change. Do not call generic synthetic crossfading evidence a finished DJ performance.
6. Integrate the working preparation path into the canonical supervised worker and customer flow. Current engineering adapters are not automatically a production deployment. Clean lyric versions and deployment design come later unless explicitly reprioritized.

Use independent agents for separable tasks, with explicit file ownership. Preserve exact run/head/artifact attribution and review the integrated result. Avoid duplicate workflows and long unchanged polling. Do not burn time building a new reviewer unless it resolves an observed musical failure.

## Risks/blockers

### Requirements and supersessions

The authoritative instruction ledger is [`docs/USER-REQUIREMENTS-LEDGER.md`](docs/USER-REQUIREMENTS-LEDGER.md), stable IDs DJAI-001–DJAI-048. Read the full ledger; the following are the especially consequential constraints:

- Intro: **at most eight musical bars**; prefer one clean eight-bar pattern, or repeat the same four bars twice. Use the track's own kick/groove and full-range drum detail. Remove vocals; reduce competing melody/mids/highs. Do not replace the kick with a random sound or regularize a syncopated pattern to four-on-the-floor.
- Last-bar sweep/roll must be timed inside the existing bar, with no gap between intro bar8 and song bar9. Preserve needed vocal pickups and enter the first main vocal bar, rather than replaying the whole original instrumental opening.
- The earlier “always add kicks through the song” request was superseded by **case-by-case body treatment**. Preserve the song body by default; do not ruin identity to force constant energy.
- Outro: approved intro bed reused as eight bars. Requested default is **after chorus3**, with sweep in the last half of the chorus's last bar, and another in the last half of outro bar8.
- Master: raise or lower **one uniform gain** to approach, and never exceed, **−3 dB true peak**, including FX and encoded exports. Preserve dynamics; no compression or limiting. Equal peak does not imply equal perceived loudness. The case05 4 dB body-level tradeoff remains explicit.
- Later transitions finish in the **final4–8 bars of chorus2**, letting the chorus finish. Only one lead vocal at a time. Incoming low end starts reduced, then gradually trades places with outgoing bass. Nearby tempos can meet at a midpoint and return gradually; no forced distant-tempo pairing.
- Accepted reduced stem scope is vocals / melody / rhythm; bass, drums and snare may be combined. Do not apply a blanket 30–500 Hz filter to hats/snare/clap. The MVSEP example's quality was accepted; AudioShake was rejected for price and Music.ai was declined.
- Stem separation must cost at most **US$0.10 for a complete 3–6-minute song**, not a 30-second sample quote. The previous comparison is not a verified production SLA or long-term cost guarantee; verify actual model/credit costs before commercial use.
- Labelled lyric references plus audio alignment should distinguish verse, chorus, pre-chorus and bridge. A repeated verse or refrain is possible; do not hard-code “every repeated line is a chorus.” The user's four bars above −15 dB is a cue heuristic, not universal vocal truth.
- Future clean versions mute explicit **vocal words**, retaining accompaniment; initial requested clean-language scope excludes Arabic. Not completed.
- Run app builds/tests/DSP/inference on **Ubicloud**. GitHub-hosted Windows source checks are the sole approved exception. No local/OneDrive build authority. Do not ask routine Ubicloud spending-limit questions again; provider-specific budget and audio-destination permissions remain separate.
- GitHub is source of truth. Never merge without fully green, exact-head applicable checks and independent verification. Retain originals, only copies, keys and unrelated runtimes during cleanup.
- Continue authorized work without routine permission questions, correct faulty assumptions, and persist new instructions in the ledger. Do not depend on the user repeatedly hearing obvious defects for basic quality control.

No model changes its weights by reading this repository or knowledge notes. A large corpus, many tests or multiple LLM roles do not establish musical expertise. Numerical gates can catch clipping, gaps and some seam failures, but cannot by themselves establish groove, taste, correct section labels or perceptual separation quality.

### Known technical boundaries

- Some songs have ambiguous or insufficient observed bar/vocal evidence; refusals remain open work. Do not coerce an eight-bar answer from uncertain tempo/meter.
- Case14 automatic outro refusal is unresolved. Case05's pass carries a global loudness tradeoff.
- Word/section alignment prototypes do not yet provide complete reliable labels for every supplied track or arbitrary editions/languages.
- Models, provider accounts, permissions and optional dependency qualifications are separate from source presence. Do not install/acquire new models or copy private audio to a new destination merely because this document mentions a tool.
- Expiring Actions artifacts need durable recovery mapping and reviewed consumer support. A saved map alone is not executable fallback.
- Local cleanup cannot safely remove retained models, private originals, uncertain upstream documents or unpreserved evidence merely to meet a “nothing local” phrase. Any retained dependency is reported explicitly rather than deleted speculatively.

## Files/context

### Source paths to inspect first

| Path | Role |
| --- | --- |
| `AGENTS.md` | Repository execution and external-action rules; apply current user supersessions above. |
| `docs/USER-REQUIREMENTS-LEDGER.md` | Persistent user instructions and conflict history. |
| `src/djai/jobs.py` | Canonical supervised worker boundary. |
| `src/djai/intro_preparation.py` | Canonical intro preparation helper and level-review candidates. |
| `development/playlist24-engine/runner.py` | Current real playlist preparation adapter; experimental integration boundary. |
| `development/playlist24-engine/test_automatic_outro_level.py` | Latest outro-gain controls and actual synthetic media checks. |
| `.github/workflows/playlist24-retained-clock-replay.yml` | Guarded actual cloud replay. Inspect actual job/order/head: some GitHub display names retain older case labels. |
| `.github/workflows/verify.yml` | Applicable source CI, including approved Windows exception. |
| `evidence/playlist24/20261016/` | Recent committed actual evidence, including failed gain search and diagnosis. |
| `development/lyric-section-agent/` | Labelled lyric/reference alignment experiments; not a completed universal agent. |
| `development/github-recovery/` | Qualified portable source recovery and private artifact preservation tools. |

Do not execute copied laptop job paths on another machine. The current adapter CLI shape is:

```sh
python -B development/playlist24-engine/runner.py --job JOB.json --work-root FRESH_OUTPUT --review-policy reference_engineering --tail-policy terminal_endpoint --grid-policy local_observed
```

There is no `render` subcommand or `--output` argument in that command. Use the reviewed Ubicloud workflow, correct source inventories and a fresh job manifest. Some manifests are parent-bound and single-attempt; rerunning attempt2 may properly refuse. Never waive those checks for convenience.

Python requirement is **3.11–3.12**. Use the repository lock/setup files, not guessed upgrades. Installed historical metadata and README version labels are not current optional-provider qualification. Standard canonical public `create-mix` technical synthetic tests do not prove the requested three-real-song chorus-aware performance.

### Credentials

Repository secret **names only**, as recorded in the existing configuration: `MVSEP_API_KEY`, `MVSEP_ELHARAKA_INPUTS_JSON`, `MVSEP_ELHARAKA_OUTRO_INPUTS_JSON`, `AUDIOSHAKE_PILOT_API_KEY`, `ROEX_PILOT_API_KEY`, `ROEX_PILOT_RECIPIENT_PUBLIC_PEM`. Their existence does not authorize new provider purchases or transfers. No key values are included here. Local personal key files are outside cleanup scope.

### Receiving engineer checklist

- Confirm private repository access, branch and frozen engine ancestry.
- Read the final recovery/cleanup receipts and independent reviews before relying on any deleted local file being recoverable.
- Recover inactive historical material only when needed; do not apply it over current code.
- Recheck PR draft/unmerged state and exact CI at the commit you propose to change.
- Preserve the failed case14 and the case05 body-gain tradeoff as negative controls.
- Continue one bounded musical problem at a time. Report implementation, actual verification and listening acceptance separately.
