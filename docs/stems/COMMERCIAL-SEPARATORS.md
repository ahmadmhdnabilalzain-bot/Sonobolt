# Stem separators we may use commercially: audit and recommendation (step 1, report only)

Sonobolt (code name DJAI). Written 4 December 2026 for the owner's decision of 4 Dec (to be recorded in the ledger by the ledger session, #346): our own stem model is
on hold; for now use whatever separation is allowed for commercial use. **No product code is changed by this page.**
It is not legal advice, and nobody has read it as a lawyer (DJAI-336: no lawyer reviews; this is documented research).

## How to read the marks

- **commercial OK (explicit)**: a licence sentence, written by the weights' author or uploader, that allows commercial
  use of *those weights*. Where the only statement is a Hugging Face metadata tag or a GitHub comment, that is said.
- **unstated**: no licence sentence about the weights anywhere we read.
- **non-commercial**: the weights are written as non-commercial.
- A second question is separate and is **not** answered by any weights licence: what the model was trained on
  ("training-data caveat"). The cascade's models fail it, in different ways; see the table.
- **Source dates.** "Read 4 Dec" = fetched in this session. "Repo record" = taken from earlier research in this
  repository (dates given) and **not re-read today**. Today's network could not reach `huggingface.co`, `zenodo.org`,
  `mvsep.com`, `www.lalal.ai`, `www.audioshake.ai`, `music.ai`, `moises.ai` or `www.gaudiolab.com` (DNS refused for each);
  the Firecrawl account was out of credits. Nothing from those hosts is guessed here.

## 1. Paths in the product today

| Path | Where | State |
|---|---|---|
| `cascade` (default) | `stems_local.py` `RECIPES["cascade"]`, `SETTINGS["recipe"]` | SYH Mel-Band Big v1 vocals on the mix, then ep_17 drums on mix minus vocals, Mega53 bass. Local, no audio leaves the machine. |
| `launch` | same file | ep_17 + Mega53 (vocals blended 0.75/0.25). Kept for comparison. |
| `htdemucs` | `web/stems.py` `DJAI_STEMS_BACKEND=htdemucs` | Demucs weights; the fallback named in the code. |
| `sonobolt` (opt-in) | `stems_sonobolt.py`, `SETTINGS["sonobolt_ckpt"]` | Mega53's trunk with three heads, **untrained** surgery (S1). Same licence position as Mega53. On hold with the own model (owner decision of 4 Dec). |
| `own` | `stems_own/` (reference code) | No weights, never default. Not a separator we can use. |
| MVSEP (hosted) | `web/mvsep.py`, `analyze.import_mvsep`, `cli.py --mvsep-root`, `tools/qa/mvsep_release.py` | Off unless `MVSEP_ENABLED=1` and a key. Never for customer songs (DJAI-110, Terms 9.5). Model: BS-Roformer SW 6-stem. |
| `tools/qa/stems_*`, `tools/stemlab`, `tools/stemtrain` | measurement only | Scoreboard, held-out and split tools. They *score* models; they are not a product path. Their rows are listed in section 3. |

## 2. Per-model audit (weights licence, code licence, data caveat)

All quotes are verbatim. "Read 4 Dec" rows were fetched today; the rest are repo record.

| Model (where used) | Code licence | **Weights licence, exact sentence and URL** | Mark | Training-data caveat |
|---|---|---|---|---|
| **BS-Roformer ep_17** 4-stem (cascade drums; `launch`) | MIT, ZFTurbo repo (`.../Music-Source-Separation-Training/blob/main/LICENSE`, "Copyright (c) 2024 Roman Solovyev (ZFTurbo)"). Read 4 Dec | Author, 30 Sep 2026: "I released this checkpoint under the MIT license, so you are welcome to use it. However, please note that it is provided as-is, without any warranty." https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/254 (read 4 Dec). The repo has no licence file for weights. | **commercial OK (explicit)**, as an issue comment only | Same comment: "the model was trained on the MUSDB18-HQ dataset. I do not know if the dataset's license imposes any restrictions on the commercial use of models trained on it, so you will need to verify that on your end." MUSDB18-HQ's Zenodo page is educational use (repo record; Zenodo unreachable today). **Known problem, named by the author.** |
| **Mega53** 53-stem (cascade bass; `launch`; the trunk of `sonobolt`) | MIT, as above | Author, 25 Sep 2026: "I have released the model weights for 53-stem model under the MIT License. This license fully permits all the points you listed. However, please note that I do not hold the copyright to all audio data used to train this model." and "...any commercial integration is done at your own risk." https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/245 (read 4 Dec) | **commercial OK (explicit)**, as an issue comment, with a stated risk | Undisclosed. Issue 255 asks for the data (opened 2 Oct); as of 4 Dec nothing from the author. A third party in that thread says MUSDB18 is "educational purposes only" and MoisesDB / MedleyDB are CC BY-NC-SA; whether a model trained on them is a derivative "is argued, not settled" (his words, not the author's). |
| **SYH Mel-Band Roformer Big v1** (cascade vocals) | MIT (ZFTurbo's `mel_band_roformer.py`, vendored; derived from lucidrains, MIT) | Model card is only `license: mit` (the whole 24-byte README). https://huggingface.co/SYH99999/MelBandRoformerBigSYHFTV1Fast. **Repo record (9 Nov, commit 96f4ae8e); not re-read today, host blocked.** | **commercial OK (explicit)**, as a metadata tag only; no licence text, no named holder | Undisclosed. |
| **SYH Mel-Band 4-stem large** (not in product; best part-set with a stated licence on the scoreboard) | MIT (as above) | `apache-2.0` tag; README is only the tag (`docs/STEM-MODELS-RESEARCH.md` licence table, 9 Nov; `tools/stemlab/models.json` `licence_source`). Repo record, not re-read. **The exact repo for this row needs confirming before use:** `models.json` lists the Mel-Band 4-stem large only as `Aname-Tommy/melbandroformer4stems` (3.76 GB, over the loader's limit per the research), and a separate `SYH99999/bs_roformer_4stems_ft`. | **commercial OK (explicit)**, tag only | Undisclosed; starting checkpoint undisclosed, so the tag may not be the uploader's to give (research, same page). |
| **Demucs / htdemucs, htdemucs_ft** (`htdemucs` fallback) | MIT: "Demucs is released under the MIT license as found in the LICENSE file." https://github.com/facebookresearch/demucs (read 4 Dec) | Maintained fork: "The license of the weights is not clear: MusDB contains some data that were only usable for research purpose. I sadly cannot help granting a license, both coming from Meta custom data, or from the original MusDB data." and for 6-source: "likely means CC-NC-BY license is applicable". https://github.com/adefossez/demucs (read 4 Dec). Earlier, 23 May 2022: "The model weights are not covered by the MIT license, and are provided only for scientific purposes." https://github.com/facebookresearch/demucs/issues/327#issuecomment-1134828611 (repo record, `third_party/hdemucs-musdb/NOTICE.md`) | **unstated** (author says "not clear"); `htdemucs_6s` is **likely non-commercial** by the author's own words | htdemucs, htdemucs_ft: "Trained on MusDB + 800 songs" (README); 6s: Meta internal data. |
| **Spleeter** (not in product; scoreboard row) | MIT: "The code of Spleeter is MIT-licensed." https://github.com/deezer/spleeter (read 4 Dec) | README says nothing about the weights; LICENSE is the plain MIT text. The README lists commercial software that uses the models and says to "make sure you get proper authorization from right owners beforehand" for copyrighted material. Also a "Spleeter Pro (Commercial version)" section. | **unstated** | Private Deezer data. Older paper said MIT for models (research page, not re-read). Quality is far below the others (section 3). |
| **Open-Unmix umxl** (not in product) | MIT | "**Note, that the weights are only licensed for non-commercial use (CC BY-NC-SA 4.0).**" https://github.com/sigsep/open-unmix-pytorch (read 4 Dec) | **non-commercial** | Private stems of compressed audio. |
| Open-Unmix umx, umxhq | MIT | No weights sentence in the README (read 4 Dec). Zenodo: MIT (repo record; Zenodo blocked today). | **unstated** on the README; MIT on Zenodo per record | MUSDB18 / MUSDB18-HQ. |
| **Beat This** (beat tracker, not a separator; listed because the owner named it) | MIT | "The code and the published model weights are released under the MIT license. Note that some of the training files are fully copyrighted or under limited Creative Commons licenses, and it is up to the user to assess whether this may impact their use case." https://github.com/CPJKU/beat_this (read 4 Dec) | **commercial OK (explicit)** | The sentence above is the caveat. |
| BS-Roformer SW 6-stem (MVSEP's; the model `web/mvsep.py` asks for) | n/s | No licence at the host (`unknown`); re-uploads `unknown` or `mit` (research, 8 Nov). | **unstated** | Undisclosed; claim of Apple origin unverified. |
| gilliaan drums, becruily deux, LarsNet, Banquet, BandIt, delimit | n/s | CC BY-NC-SA 4.0 / CC BY-NC 4.0 and similar, as in `docs/STEM-MODELS-RESEARCH.md` licence table (9 Nov) | **non-commercial** | Excluded already. gilliaan drums scored best on EDM (9.0) but is excluded. |

## 3. What each costs in quality (repo scoreboards only; no new numbers)

Source: `docs/STEM-MODELS-RESEARCH.md` (held-out judge on 7 song windows plus 20 MUSDB test clips; ears `stemcheck`
judge 0 to 10, a heuristic, **not a probability**). The `docs/stems/SCOREBOARD.md` table that would replace it
(`eval-scoreboard`, licence-safe clips) has **no numbers yet**. Nobody has listened to any of these. SDR in dB, MUSDB
test clips; "Windows" = mean of the 7 genre windows.

| Recipe (drums / vocals / bass) | Licence reading | MUSDB judge | Windows mean | Lowest window | Drums / vocals / melody SDR |
|---|---|---|---|---|---|
| ep_17 / SYH Big v1 / Mega53 (**today's cascade**) | author-stated MIT x2, tag x1; MUSDB and undisclosed data | 8.44 | 8.49 | EDM 6.7 | 11.16 / 10.84 / 10.97 |
| SYH Mel-Band 4-stem large, all stems | `apache-2.0` tag; data undisclosed | 8.15 | 8.01 | metal 6.3 | 10.17 / 9.77 / 10.05 |
| gilliaan drums / Mega53 | **non-commercial** | 8.37 | 8.74 | metal 7.0 | 12.39 / 11.14 / 12.21 |
| SW / unwa Revive | unstated | 8.19 | 8.53 | EDM 6.9 | 12.31 / 11.42 / 11.79 |
| Per-model bass on the same bench | | | | | Mega53 10.99, SCNet XL IHF 9.53, ep_17 8.89, SYH Mel 4-stem large 8.45, Spleeter below the others |
| HTDemucs 4-stem | unstated | judge drums 7.5 / 7.9, vocals 7.8 / 7.7 | | | drums 9.45, vocals 8.13, bass 8.90 |

**Quality lost by moving from today's cascade to an all-explicit-tag set (SYH Mel-Band 4-stem large):** judge -0.29
(MUSDB), windows mean -0.48, lowest window 6.3 instead of 6.7, and about -1.0 dB SDR on drums, vocals and melody and
-2.5 dB on bass (8.45 vs 10.99). The judge's own noise is not stated at that size, so the gap is small to modest on the
judge and clear on SDR. These are the research's measurements on 7 windows; the target stays "no genre below 8".

## 4. Hosted commercial APIs

**None of the vendors' own pages could be read today** (hosts blocked; Firecrawl out of credits). So the table has no
quoted clauses of ours. Where we have a clause it is from `docs/legal/LEGAL-BRIEF.md` (read 4 Nov, five weeks old).
Prices below are **third-party search snippets, unverified**, and must be re-read at the vendor before any decision.

| Vendor | Price per audio minute | Terms and commercial-use clause | Retention, residency |
|---|---|---|---|
| **MVSEP API** (https://mvsep.com/terms) | Credits: standard models cost the full minutes (6:20 = 6 credits), ensembles multiply; at least 1 credit a job (MVSEP credits page via search snippet). Third-party sites quote a US$1,000 pack for 110,000 credits, about US$0.009 per standard minute (**unverified**). Our `web/mvsep.py` guard assumed US$10 per 600 credits = US$0.0167 per credit (4 Nov). Credits page shows a "Security incident (October 2026)" notice (snippet). | Repo record (4 Nov): outputs "usable commercially if you hold the rights"; CC BY-NC models are website-only; the user warrants rights in everything sent; reselling "not addressed either way". The exact sentences were not copied then. | Upload deleted after 1 day, outputs after 3 days plus up to 24 h. Sole proprietor in Tashkent, Uzbekistan; Uzbek law; they state no SCCs and no Art. 28 DPA. |
| **LALAL.AI** | Billing unit: duration x number of stems. G2 lists Lite US$9.99 monthly, Pro US$19.99 monthly; minute top-ups of 750 / 3,000 / 5,000 without a subscription (snippets). **No public API rate found.** | Repo record: user "solely responsible", indemnity, "no resale of the service without agreement". Business deployment on own server or AWS offered, 3-month minimum (old blog, may be out of date). | Operator OmniSale GmbH; processing location not read. |
| **AudioShake** | No public price. Third parties say about US$1 per minute on demand (**unverified, conflicting**). Contact sales. | Not read. Says its separation data is licensed (vendor statement, `docs/STEM-MODELS-RESEARCH.md`). | Not read. |
| **Music.AI / Moises** | No public API rate; "Get a Demo". Moises third-party snippets: US$0.10 a minute (unverified). | Repo record: user warrants rights, indemnity, personal licence with commercial output "with limits"; Utah law, AAA arbitration. | Not read. |
| Others seen in search, not read | Fadr US$0.05 per minute (docs page), Gaudio US$0.065 per minute, StemSplit US$0.10 to 0.17, Pixazo US$0.30 | Not read | Not read |

**Conflict with product promises, whichever vendor:** every hosted path sends customers' songs to a third party. That
contradicts Terms 9.5 ("We do not send your audio to any outside stem-separation provider"), the 24 h deletion promise
(DJAI-157) and DJAI-110 (the owner does not hold commercial rights to customers' songs). The owner's 4 Dec decision says
"allowed for commercial use"; it does not lift DJAI-110. **UAE data residency:** no vendor's processing location could be
read. MVSEP is in Uzbekistan with no DPA; whether the UAE's PDPL cross-border transfer rules (DJAI legal pack:
`docs/legal/PDPL-RECORD.md`) allow any of them is unchecked. A hosted API also needs a signed enterprise agreement to be a
real commercial licence for end-customer content (AudioShake, Music.AI); the public consumer terms (MVSEP, LALAL.AI, Moises)
rest on the user's warranty of rights, which Sonobolt cannot truthfully give for customers' songs (LEGAL-BRIEF, 4 Nov).

## 5. Recommendation

1. **Stay local.** Hosted APIs add a processor, a country and a retention period that the Terms and DJAI-110 rule out,
   and none of their licences could be read today. Do not enable MVSEP.
2. **Rank rule applied (explicit beats unstated, then measured quality):**
   - explicit and measured: today's cascade (ep_17, SYH Big v1, Mega53), 8.44 MUSDB / 8.49 windows;
   - explicit tag and measured: SYH Mel-Band 4-stem large, 8.15 / 8.01;
   - unstated: Demucs, Spleeter, SW. Below on licence even when SW is better on SDR.
3. **Interim default: keep the cascade as it is**, because every part of it carries a written "MIT" from its author,
   it is the best measured explicit set, and the owner already accepted its data risk (DJAI-182, 185). Add, as the fixed
   fallback if the owner or coordinator wants *no* MUSDB-trained weights in the path, **SYH Mel-Band 4-stem large**
   (`apache-2.0` tag, undisclosed data, -0.29 judge, -0.48 windows, -2.5 dB bass). That swap removes the author-named
   MUSDB-HQ problem (ep_17) and the author-admitted unknown audio (Mega53), but replaces them with undisclosed data
   behind a tag, which the research itself calls "an undisclosed-data risk, not an improvement" in kind. **That is a
   coordinator and owner call; I do not recommend the swap on quality grounds.**
4. **Do not ship** `htdemucs_6s`, Open-Unmix umxl, or anything marked non-commercial. Treat Demucs / Spleeter as
   "unstated" and below the cascade.
5. **Needed before this is final:** re-read the SYH and Aname model cards (Hugging Face), Zenodo MUSDB18-HQ, and each
   hosted vendor's terms and price page from a machine that can reach them (the owner's PC, DJAI-099), or allow those hosts
   for the session. Pin the exact repo and commit for "SYH Mel-Band 4-stem large". The scoreboard (`eval-scoreboard`)
   has not produced numbers; its licence-safe held-out table should replace section 3 when it does.

## 6. Limits

Quotes marked "read 4 Dec" come from GitHub pages read through a fetcher agent today; the others are earlier repo research
and may have changed. Search snippets are not primary sources. SDR and the judge are not listening (owner's ear
outranks, DJAI working rules). Nothing here was run on audio; no money was spent.

## 7. Selection method and automated benchmark (owner's criteria, relayed 4 Dec; nothing built or run yet)

This is the method for choosing among the separators that section 2 allows. **It is a specification. No code for it
exists, no separator has been run through it, and the thresholds in A are the owner's; those in B and C marked
"proposed" are mine.** DJAI-352 ("acceptance is automated only; the owner verifies or listens to nothing", ledger PR #346, not yet
on `main`) applies: every step below is an automated number, and the ranking ends in an automated order.

### 7.1 Candidates and where they run

| Candidate | Why in | RunPod today |
|---|---|---|
| R0 cascade (ep_17, SYH Big v1, Mega53 bass) | today's default | `own3_eval.py` already runs it (`own3-baseline`, never run yet) |
| R0c Mega53 alone, one pass (drums, bass, vocal heads) | one model, one pass, lower cost | same job |
| SYH Mel-Band 4-stem large (apache-2.0 tag) | explicit-tag fallback (section 5) | in `tools/stemlab/pod.py` list; repo to pin |
| Demucs htdemucs_ft, BS-Roformer SW | reference rows only, unstated licence; not eligible as the product | `eval-competitors` set |

Cost: `own3-baseline` is estimated at US$1 to 2 for two systems on 15 clips (own estimate in `tools/runpod/jobs.json`,
not a measurement). Adding two more systems and the metrics below is a few more dollars; CPU time for museval's SIR and
SAR is the unknown (see 7.3).

### 7.2 Ground truth: usable, with limits

The 15 held-out clips of `tools/qa/stems_split.py` (list in `docs/stems/TUNING.md`: 7 EDM, 5 indie/folk from one album,
1 other, 2 rock/metal) come from `licence_safe_index.json`, whose 30 tracks are all CC0-1.0 (8), CC-BY-4.0 (18) or
CC-BY-3.0 (4). CC BY needs attribution (kept in `third_party/licence-safe-music/NOTICE.md`). That makes them
**commercially clean as evaluation truth; MUSDB18 stays out (DJAI-212, DJAI-240).** Limits that matter for these gates:

- Vocal truth exists only where the track has vocals (17 of the 30 do, fewer of the 15). Vocal SDR, SIR and the vocal-in-drum
  gates cannot be scored on the instrumental tracks.
- 16 of the 30 tracks are lossy MP3 or Ogg stems (`LICENCE-SAFE-SET.md`), which lowers SDR and SIR ceilings for everyone alike.
- No trap or 808 track with true stems qualified (`LICENCE-SAFE-SET.md`), so the owner's 808 thresholds are tested only
  on synth bass in EDM; nothing here measures a real 808 in a rap mix.
- Role mapping can be wrong: on `jcmac` the "drums" file is a single drum take (SDR -4.2 dB for every recipe,
  `HELDOUT-LICENCE-SAFE.md`). That track is excluded from drum and vocal gates unless its roles are fixed.
- Clips are 30 s windows chosen by a fixed rule; 15 clips from about 11 producers is a small sample and the intervals will be wide.
- The cloud session cannot reach archive.org or Zenodo; the pod fetches them (`licence_safe_fetch.py`, sha256-checked).

### 7.3 A. With ground truth (per clip, per stem)

Metric: museval BSS-eval **SDR, SIR, SAR**. The repo today computes only global SDR (MDX style, `bench.py`: "as museval's
global SDR with no distortion filter") and the judge; **museval is not used anywhere in `tools/`, so SIR and SAR are new
code and a new dependency.** Report museval's per-frame median (its convention) and the repo's global SDR, and say
which is which. The owner's numbers, as relayed:

| Stem | Pass | Notes |
|---|---|---|
| Drums | SDR > 6.5 dB **and** SIR > 12 dB | SIR is the lead number for intros ("a slightly dull drum stem beats one with vocal bleed") |
| Bass / 808 | SDR > 5.5 dB | |
| Every stem | SAR > 7 dB | |
| Any stem | SDR under 4.5 dB = unusable | hard fail |

Where it stands against the first gate (existing numbers, global SDR, **3 clips, 20 s, not museval**): cascade drums
6.83, launch 6.73 (`HELDOUT-LICENCE-SAFE.md`). That is a thin pass over 6.5 on 3 clips, SIR unmeasured. Gate 0's EDM
windows had 10 of 13 with a melody or vocal leak into drums at -28 dB or louder and a median judge score of 5.9
(`SCOREBOARD.md`), which is the failure SIR is meant to catch.

Reading: a model must clear every row on every scored clip, or be reported as "passes N of M clips". Mean and a 95 %
track bootstrap are reported beside the pass counts, as in `stems_scoreboard.py`.

### 7.4 B. Without ground truth (also per-song runtime gates in the intro builder)

All computed on the separator's **raw outputs** (before any "melody = mix - drums - vocals" completion; otherwise
check 1 passes by construction: the listening baseline's sum residual was -123.6 to -128.9 dB for that reason).

1. **Sum to original.** Residual r = (sum of the model's stems) - mix. Pass: RMS of r below -25 dBFS, full song. Also
   (proposed) the energy below 120 Hz of the stem sum within 1 dB of the mix's, to catch kick or 808 cancellation. If
   `stems_bands` rules drop the vocal's sub-80 Hz part, add it back before the check, as the owner says.
2. **Vocal in drums.** Band-pass 300 Hz to 3 kHz on the vocal and drum stems, RMS envelope (proposed: 20 ms window, 10 ms
   hop), Pearson r over frames where either stem is above -60 dBFS. Pass: r < 0.15. **Caveat:** real vocals and drums are
   musically correlated; run the same metric on the true stems of the 15 clips and report it. If the truth already sits
   above 0.15 on some songs, the threshold cannot be met there and the gate must be a delta against truth instead. Rule
   (coordinator, 4 Dec): keep 0.15 as the absolute line; where the true stems of a held-out song exceed it, that song's line
   becomes the truth value + 0.05, recorded as a measured exception and not a new default (`vocal_drum_corr(..., limit=)`).
3. **Kick versus 808.** Sub-bass events (proposed: onset in the 30 to 120 Hz band, duration to -20 dB of the peak).
   Under 200 ms: at least 80 % (proposed) of the event's energy in drums. Over 300 ms: at least 80 % in bass. 200 to
   300 ms: reported, not gated. Flag an 808 tail whose energy share flips between the two stems inside one note
   (proposed: more than 30 % swing across the tail).

### 7.5 C. The owner's "DJ ear test" as automated proxies

Each proxy is computed on the clip and, where truth exists, on the true stems too. **The owner gave no thresholds for
these, and none are invented here:** a pass line is fixed from the true-stem values on the tune half before any model's
held-out number is read (the repo's rule, `docs/stems/TUNING.md`). A proxy is a heuristic, not listening, and not a
probability. Implemented definitions are in `src/djai/lean/stem_gates.py`; where they differ from this table the code wins.

| Listening check | Proxy (proposed) |
|---|---|
| Vocal syllables in the drum gaps | Find hits from the drum stem's onset envelope. In each inter-hit gap (120 ms after a hit to 20 ms before the next), score the drum stem's 300 Hz to 3 kHz level in dB relative to the vocal stem's level in the same gaps (`leak_db`, higher = leakier), and report the envelope correlation between the two inside the gaps. As built, no 3 to 8 Hz modulation analysis: gaps of 100 to 300 ms are too short for it. |
| 808 sustain continuity in bass | For each sub-bass note found in the mix's 30 to 120 Hz band, compare the bass stem's envelope with the mix's. Score: the largest dip (dB) inside the note that the mix does not have; also the fraction of note length where the stem is under the mix by more than 6 dB. |
| Snare, hi-hat transients and 5 to 12 kHz sibilance in vocals | Score A: 5 to 12 kHz energy in the vocal stem in +/-20 ms windows at drum-stem onsets, dB below the vocal stem's 5 to 12 kHz level elsewhere. Score B: correlation of the vocal stem's 5 to 12 kHz envelope with the drum stem's onset flux. |
| Melody transient loss vs the mix | Take the 2 to 8 kHz transient-to-body ratio (spectral flux peaks over the RMS) at melody onsets in the mix minus true drums and vocals (truth) or minus the separated drums and vocals (no truth). Score: how many dB the melody stem's ratio falls below that reference. |

### 7.6 Ranking and recommendation rule

0. Scope, 4 Dec: the museval wrapper and the C proxies are built but deferred until the own model resumes; the intro tests use the B gates on the songs the owner supplies (DJAI-386, 387), with today's cascade.
1. Eligibility: licence mark from section 2 (explicit only; "unstated" and "non-commercial" rows are reference rows, not candidates).
2. Gate A (7.3) pass count over scored clips.
3. Rank the survivors by **drum SIR first** (mean over drum-scored clips with its 95 % interval), then by the number of B gates
   passed, then by C proxies against the true-stem line, then by cost per song. A model under 4.5 dB SDR on any stem is out.
4. No listening step: acceptance is automated only (DJAI-352). The order above, over the 15 clips, is the recommendation.

### 7.7 What is built (4 Dec 2026, separate PR)

- `src/djai/lean/stem_gates.py` (numpy and scipy only, importable by the intro builder): B1 `sum_residual`, B2 `vocal_drum_corr`,
  B3 `kick_808`, `check_b`, the four C proxies and `proxies_c`, `calibrate_lines`, `passes_c`. Each constant says whether
  it is the owner's number or my proposal.
- `tools/stemlab/gates_eval.py`: the museval wrapper `bss`, `gate_a`, `calibrate` (tune half, true stems), `evaluate`
  (held-out half), `rank`. It reuses `own3_eval.clips`, `ids_of`, `make_system` and `stems_split`.
- **museval 0.4.1 is MIT** (PyPI metadata `License: MIT`, read 4 Dec). It imports `musdb` at the top level (MIT, PyPI
  metadata), which pulls `stempeg` and `ffmpeg-python`; `stempeg`'s PyPI licence field is **empty** and I did not read its
  repository licence (blocked). It is an evaluation-time extra (`pip install .[stem-eval]`) for the pod or the PC, never
  imported by the product.
- Tests on synthetic signals only. **Nothing has run on real clips:** the licence-safe audio is on archive.org and
  Zenodo, which this session cannot reach, so the pass lines of the C proxies are **not yet calibrated** and no separator
  has a number. `gates_eval.py calibrate` writes them on the pod or the PC from the 15 tune-half tracks' true stems.
- Known limits of the metrics: B2 compares against 0.15 as the owner stated; true stems may already exceed it (section
  7.4). The sub-bass event detector uses a causal filter and fixed thresholds that were set on synthetic notes; real 808s
  with glides and overlapping kicks need a check on true stems before the B3 numbers mean anything. museval's SIR and SAR on
  30 s clips of lossy stems carry the stems' own coding noise.

## 8. Option: no separation when the song already has a drum break

Idea (coordinator's, 4 Dec): for a song that already contains a section of full drums and no vocals, use that section
as it is. No separator runs, so there is no weights licence to read and no GPU cost. **This is a design note only. Nothing
is built, no song has been scanned, and I do not know how many songs contain such a section.**

### 8.1 How it would find the section

1. **Bars.** Beat This beats and downbeats from `grid.py` (`estimate_beats`, `Grid.bars()`), already in the analysis path.
   Candidate windows are 4 bars starting on a downbeat, stepped one bar at a time.
2. **No vocal, no melody.** The repo has no vocal-band detector for a *mix*: `analysis/clean_edit.vocal_activity` and
   `downbeat.vocal_phrase_starts` read a separated vocal stem, which is what we are avoiding. So this needs a new
   measure on the mix, and a plain "300 Hz to 3 kHz energy near zero" will not work: kick and snare bodies, toms, and
   the lower hat and snare crack all put energy in that band. Use the **harmonic** part instead (librosa HPSS, harmonic
   output): sustained, pitched mid-band energy is a voice, a lead or a pad, and drums contribute little of it. Pass
   (proposed): harmonic 300 Hz to 3 kHz energy in the window at least 20 dB (proposed) below the song's loudest window's.
3. **Full drums.** A kick on the beat grid (30 to 120 Hz onsets, at least 3 of 4 beats per bar), a snare or clap on the
   backbeat, and the percussive fraction of the window's energy above a floor fixed from true-stem clips first.
4. **Seams.** The window must start and end on a downbeat and not be mid-fill or mid-riser: reuse the `intro.py` and
   `fills.py` checks rather than a new rule.

### 8.2 What it gives and what it cannot

- It yields **drums plus bass plus whatever else is quiet**, not a drum stem. Bass is harmonic and low: its 30 to 120 Hz
  body and its 300 to 600 Hz overtones are in the same window, so the section is a rhythm-section loop. For an intro bed
  that may be fine; for the benchmark's drum SIR it is not comparable, and it cannot supply vocals or any other stem.
- A **breakdown with a lead or pad** fails step 2; a **vocal-only break** is the opposite. Pop and rap with a continuous vocal or melody may have no
  qualifying section at all. EDM, house and drum-and-bass often do (drum intros, drop-outs); that is expectation, not a
  count.
- Only the song's own audio is used, so the customer's copyright position is unchanged. It removes the model-licence
  question but not the customer-rights one.
- **To measure before building:** run the detector on the 30 licence-safe tracks, where true vocal and melody stems exist,
  and check that every window it picks has true vocal and melody energy below a set line; count how many of the 30 have one.
  The 25 songs with cached MVSEP stems can serve as an extra reference check (reference only, section 2).

### 8.3 HPSS plus mid/side as a licence-free fallback

- **What is in the repo:** `energy.py` already falls back to `librosa.decompose.hpss` for a percussive source when no
  drum stem exists (`drum_src = "hpss"`), used for energy features only; `ears/transition_judge.py` also calls HPSS. Nobody
  has used HPSS output as audio, and no score for it exists. librosa is already a core dependency (ISC licence; the
  method is a published algorithm, not weights).
- **HPSS alone:** the percussive output keeps kick and snare transients and drops sustained tones, so it is a rough drum
  extract. Its failures are structural: consonants, plosives and sibilance are transient and land in the percussive part
  (vocal in drums, the very leak SIR measures); sustained 808s and tonal toms land in the harmonic part; reverb tails
  and noise-like hats smear across both.
- **Mid/side:** vocals are usually centred, so side = L - R removes them. But **kick, snare, bass and often the lead
  are centred too**, so centre cancellation removes the drums with the vocal; what remains in the side signal is wide
  material (stereo hats, reverb, pads), which is not the drum stem. Keeping the mid instead keeps the vocal. Pushing
  HPSS-percussive through a "side-weighted" mix would keep wide hats and lose the kick and snare, so the result is
  worse for drums than HPSS alone. It also does nothing on mono sources (side is zero).
- **Bottom line (unmeasured):** expect HPSS (with or without mid/side) to fail the drum SIR > 12 dB gate and to
  leak vocal consonants; it is useful only as a cheap CPU baseline row in the section 7 benchmark, so that number is on
  record instead of an opinion. I have not run it.

## 9. DEFERRED: own model planned before launch (DJAI-382, 385). Paid hosted separators at up to US$0.10 a track (owner, 4 Dec: "i dont mind paying 0.1 usd per track if the quality is good")

**Deferred by the owner (4 Dec): before launch this question is solved by our own model; for now intro tests use today's cascade, nothing from it is shipped, and no trial keys are taken. What follows is what was found before the deferral, kept as is and not to be acted on.**

The budget in per-minute terms: a typical 3.5 minute (210 s) track at US$0.10 is **US$0.029 per audio minute**. All vendor
sites except GitHub and PyPI were unreachable today and Firecrawl had no credits, so **every vendor fact below is from a
search snippet or from this repo's 4 Nov research, marked as such, and none is a quoted term.** "Unverified" means: do not rely on it.

| Vendor | (a) Price per 3.5 min track | (b) Hosted or on-prem | (c) Data terms | (d) 4-stem with bass | (e) Trial key |
|---|---|---|---|---|---|
| **LALAL.AI** | Unit: "minutes = file duration x number of selected stem types" (its own help text, snippet). Drums + bass + vocals = 3 x 3.5 = 10.5 min; all four = 14 min. Consumer plans quoted by G2 (Feb 2026, snippet): Lite US$9.99/month for 90 Fast min, Pro US$19.99/month for 250 Fast min, so US$0.06 (annual billing) to 0.11 (monthly) per minute: **about US$0.84 to 1.55 per 4-stem track, US$0.63 to 1.17 for 3 stems, 6 to 15 times the budget.** Enterprise or pay-as-you-go prices unknown. | Hosted API v1 (upload, split, check, download, delete; licence key). A B2B on-server or AWS deployment exists (older blog, 3 months minimum, may be out of date). | Retention period: not found. A delete call exists. Business page says "no data is shared with third parties" (snippet). DPA, region, no-training: not read. Repo record (4 Nov): operator OmniSale GmbH, user "solely responsible", indemnity, no resale of the service. | Yes: presets list vocals, drums, bass, other (snippet). | Docs say a licence key; whether a free trial key exists: not found. |
| **AudioShake** | Billing: credits, by source length and target model, partial minutes rounded up (developer.audioshake.ai/billing, snippet). **Rate not found.** A third-party site says about US$1 a minute (unverified); at that rate US$3.50 a track, 35 times the budget. Enterprise: contact sales. | "API & SDK" product; on-device and on-prem availability: not read. | Says its separation data is licensed (vendor statement, `docs/STEM-MODELS-RESEARCH.md`). Retention, DPA, region, no-training: not read. | Not read (marketing lists vocals, drums, bass, other). | Dashboard purchase of credits; free credits: not found. |
| **Music.AI** (Moises' B2B platform) | Pay-as-you-go tier "free", "per-minute pricing on all modules", Professional plan US$25/month with a US$25 credit (xpay.sh aggregator read May 2026, secondhand). **No rate found.** Moises' consumer API: US$0.10 a minute on SourceForge (unverified) = US$0.35 a track. | Hosted; "Get a Demo" path. | Aggregator lists **48 h temporary storage** (secondhand): over our 24 h promise unless deleted by API; DPA, region, no-training: not read. Repo record (4 Nov): Moises terms, Utah law, AAA arbitration, user warrants rights, commercial output "with limits". Says its separation data is licensed (vendor statement). | Stem separation is a module; bass and 4-stem set: not read. | Free pay-as-you-go account per aggregator (unverified). |
| **MVSEP API** | Credits: standard models cost the whole minutes (3 credits for 3:30), minimum 1 (credits page, snippet). At US$0.0167 per credit (our guard in `web/mvsep.py`, 4 Nov) = **about US$0.05 a track**; at third-party US$0.0091 per credit about US$0.03. **Inside the budget.** | Hosted only. | **Fails c today:** Uzbek sole proprietor, upload kept 1 day and outputs 3 days plus 24 h, no SCCs, no Art. 28 DPA (repo record 4 Nov). Credits page also shows a "Security incident (October 2026)" notice (snippet), unread. | Yes (SW 6-stem: drums, bass, vocals, other, guitar, piano). The SW weights' own licence is unstated (section 2). | Free tier limited API access (snippet). |
| **Fadr** | US$0.05 a minute (fadr.com/docs/api-billing, snippet) = US$0.175 a track, 1.75x the budget. | Hosted | Not read | Not read | Not read |
| **Gaudio (GSEP)** | US$0.065 a minute (gaudiolab.com developers pricing, snippet) = US$0.23 a track | Hosted | Not read; vendor does not release weights (research) | Not read | Not read |
| StemSplit, Pixazo | US$0.10 to 0.17 a minute; US$0.30 a minute (snippets) = US$0.35 to 1.05 a track | Hosted | Not read | Not read | Not read |

**Reading.** On the snippets, only MVSEP's credit pricing fits US$0.10 a track, and it fails the data-terms criterion (no DPA, 3-day
retention, Uzbekistan). Fadr and Gaudio are about 2 times over, Music.AI/Moises and StemSplit 3 to 4 times over, LALAL.AI 6 to
15 times, AudioShake about 35 times at the unverified rate. A budget of US$0.10 does not buy a vendor with explicitly licensed
training data (AudioShake, Music.AI) at consumer or list rates; enterprise volume pricing could change that and only the
vendor can say. **No vendor can be called passing until it clears the section 7 benchmark on the 15 clean clips (DJAI-383)**;
a paid trial run is the only way to get its stems, so the benchmark needs a key first.

**Prerequisites for any hosted vendor (not done, none is built):**
1. A Terms 9.5 and Privacy change: today they say "We do not send your audio to any outside stem-separation provider". The owner's
   4 Dec decision to pay supersedes DJAI-110 for this question; it still leaves the customer-rights warranty (their songs
   leave our server) and the 24 h deletion promise.
2. The vendor must delete the upload and outputs at once (a delete endpoint, as LALAL.AI documents) or within our 24 h; a
   2 or 3 day retention contradicts the promise.
3. A processor agreement or equivalent, and the processing region (UAE PDPL cross-border transfer, `docs/legal/PDPL-RECORD.md`);
   no vendor's region could be read.
4. A written statement that uploads are not used for training; none could be read.
5. An enterprise or API agreement where the public terms only rest on the user's warranty of rights (MVSEP, LALAL.AI, Moises).
6. `MVSEP_ENABLED` and `web/stems.py` already hold a hosted backend; a vendor needs the same shape plus a cost guard
   (`web/mvsep.py` has one). Not touched here.

**Pages the owner, or a run with these hosts allowed, must read** (exact clauses, price, region, retention, DPA, no-training, trial):
- LALAL.AI: https://www.lalal.ai/api/ , https://www.lalal.ai/api/v1/docs/ , https://www.lalal.ai/pricing/ , https://www.lalal.ai/terms-and-conditions/ , https://www.lalal.ai/privacy-policy/ , https://www.lalal.ai/business-solutions/
- AudioShake: https://developer.audioshake.ai/billing , the Models page of the same docs (per-model rates), https://www.audioshake.ai/features/ai-stem-separation , its terms and privacy pages, and a sales quote request
- Music.AI and Moises: https://music.ai/pricing , https://music.ai/docs/getting-started/introduction/ , https://music.ai/terms , https://moises.ai/terms/ , https://developer.moises.ai
- MVSEP: https://mvsep.com/terms , https://mvsep.com/privacy-policy , https://mvsep.com/credits , https://mvsep.com/full_api , and the October 2026 security notice
- Fadr: https://fadr.com/docs/api-billing ; Gaudio: https://www.gaudiolab.com/developers/resources/pricing
