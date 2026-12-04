# Stem separators we may use commercially: audit and recommendation (step 1, report only)

Sonobolt (code name DJAI). Written 4 December 2026 for the owner's decision of 4 Dec (DJAI-338): our own stem model is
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
| `sonobolt` (opt-in) | `stems_sonobolt.py`, `SETTINGS["sonobolt_ckpt"]` | Mega53's trunk with three heads, **untrained** surgery (S1). Same licence position as Mega53. On hold with the own model (DJAI-338). |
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
