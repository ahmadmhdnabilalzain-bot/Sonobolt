# Stem models: what exists, who made it, what it does on our songs

Written 5 November 2026. The owner decided not to pay for training with no guaranteed result, and on the same day settled the question of outside models: use the numbers of already-trained models and build on top. Nothing here trained anything or spent anything. Companion to `docs/STEM-SEPARATION-STUDY.md` on branch `claude/own-stems-20261105`, which explains the science.

**Marks.** [M] measured by a party other than the checkpoint's maker. [U] measured by us, here, on our songs. [C] claimed by the maker or uploader. NOT VERIFIED: we tried and could not confirm. "Multisong" is the MVSEP quality checker. It computes the score from uploaded output, and the label on an entry is the submitter's word. ZFTurbo publishes there, so it isn't arm's-length for his own models. Bleedless and fullness are its leak and fullness numbers. Higher bleedless means less of other stems inside this one. We didn't read its formal definition.

## 8 November 2026: every downloadable model against real stems (DJAI-195)

**In one paragraph.** 45 separators, 5 cascades and 3 post-models ran on one RTX A5000 against real stems. **The owner's target is not reached by any combination:** world/funk and metal stay at 7.0 to 7.7 on the judge whatever is combined. **On the 20 MUSDB clips, which the recipes were not ranked on, the gains over today's launch set (judge 8.29) are small.** Taking the top recipe out of 93 is still a selection on these clips, so the leader needs a fresh check on tracks nobody has used. The stems-upgrade work is running that on the MUSDB train split.

| Recipe | MUSDB judge | Change |
|---|---|---|
| ep_17 drums, SYH Mel-Band Big v1 vocals | **8.44** | +0.15. Top of 93, and within noise of the next row |
| ep_17, unwa Revive v1 | 8.41 | +0.12 |
| gilliaan drums on mix minus vocals, Mega53 vocals | 8.37 | +0.08 |
| SW, unwa Revive v1 | 8.19 | below the launch set |

That last recipe reads 8.74 on our seven windows, but the recipes were ranked on those same windows, so 8.74 is an optimistic figure, and its EDM gain from 6.8 to 9.0 is one song. Truth-based SDR picks other winners: BS-Roformer SW for drums (12.39 dB against ep_17's 11.22) and anvuew's ft1 for vocals (11.95 against Mega53's 11.14). Of the ways to combine, only running drums on the mix minus vocals helped on both measures. **The judge agrees with SDR on the order of single models** (Spearman 0.79 drums, 0.60 vocals), **but it disagrees on ensembles:** averaging adds 0.3 to 0.4 dB (in-sample) and the judge marks it down. On the true MUSDB stems the judge itself scores only 9.07 on average, so a 9 mean is close to its ceiling. Spend: **US$1.23 of the US$3.00**.

### Spend

| Pod | What happened | Seconds billed, estimated | US$ |
|---|---|---|---|
| 1 | Install refused: a pinned `rotary-embedding-torch` clashed with our constraints | 312 | 0.03 |
| 2 | Four models separated, then 127 judge processes (the host's CPU count, not the pod's) ran it out of memory | 3,742 | 0.30 |
| 3 | Complete | 11,600 | 0.93 |
| | **Balance 14.8368 before, 13.6063 after** (RunPod's own reading) | | **1.23** |

All three were Secure Cloud RTX A5000 at US$0.27/h. Every pod deleted itself and the driver confirmed it. The final cleanup listed no pods. Two earlier attempts cut the MUSDB clips on a GitHub runner, and both runners were cancelled minutes after the 22.7 GB zip passed its checksum, so no pod started either time. The clips are now cut on the pod, which spends about 41 min of each run (about US$0.18) on Zenodo's download.

**Check that the numbers are real.** ep_17 on clip m09 gave vocals, drums, bass and other SDR of 15.66, 19.84, 17.38 and 10.14 dB on the pod. The same run on this PC's CPU gave 15.67, 19.85, 17.39 and 10.14. Today's launch set rebuilt through MSST scores our windows 9.3, 9.6, 9.6, 6.9, 6.8, 9.5 and 6.8 (mean 8.36). stems_local's published figures are 9.1, 9.6, 9.6, 7.0, 7.0, 9.4 and 6.7 (8.34). That is within 0.2 per window; the two differ in overlap settings.

### Every model side by side

SDR is the mean over the 20 MUSDB clips, in dB. In the judge columns, the model supplies one stem and the launch set supplies the other: its drums with Mega53's vocals, or ep_17's drums with its vocals. Each column gives the mean over our 7 windows, then over the 20 MUSDB clips. Speed is inference minutes per audio minute on the A5000, without the load. Every model ran at its own config's chunk, overlap and batch size; each one's settings are in `docs/stems-lab/s11/results.json`. A blank cell is a stem the model doesn't make.

| Model | Vocals | Drums | Bass | Other | Instr. | Judge, its drums | Judge, its vocals | Speed | Licence as written |
|---|---|---|---|---|---|---|---|---|---|
| **jarredou BS-Roformer SW 6-stem** | 11.17 | **12.39** | 10.95 | 1.64 | 18.03 | 8.4 / 8.1 | 8.4 / 8.2 | 0.098 | `unknown` (mirror) |
| gilliaan BS-Roformer drums v1 | | 12.07 | | | | **8.5 / 8.3** | | 0.086 | CC BY-NC-SA 4.0 |
| ep_17 BS-Roformer 4-stem (in use) | 9.80 | 11.22 | 8.89 | 7.32 | 16.68 | 8.4 / 8.3 | 8.4 / 8.3 | 0.076 | MIT |
| SCNet XL IHF | 10.24 | 11.08 | 9.53 | 7.58 | 17.32 | 8.1 / 8.2 | 8.1 / 8.1 | 0.145 | MIT |
| SCNet masked XL IHF | 9.90 | 11.05 | 9.12 | 7.43 | 16.92 | 8.0 / 8.1 | 7.9 / 8.1 | 0.144 | MIT |
| SYH BS-Roformer 4-stem FT | 8.97 | 10.56 | 6.89 | 5.91 | 15.85 | 8.0 / 8.0 | 8.1 / 8.2 | 0.162 | apache-2.0 |
| SCNet XL | 10.08 | 10.37 | 9.08 | 6.81 | 17.08 | 7.9 / 8.1 | 8.1 / 8.1 | 0.075 | MIT |
| SYH Mel-Band 4-stem large | 9.77 | 10.22 | 8.45 | 7.09 | 16.63 | 7.9 / 8.0 | 8.4 / 8.3 | 0.102 | apache-2.0 |
| BS Conformer | 9.81 | 9.98 | 8.33 | 6.61 | 16.58 | 6.9 / 8.2 | 7.2 / 8.2 | 0.086 | MIT |
| SubRoformer base 4-stem | 11.87 | 9.96 | 8.59 | **8.34** | 18.77 | 8.3 / 8.0 | 8.4 / 8.3 | 0.219 | MIT |
| HTDemucs ft, drums | | 9.61 | | | | 7.4 / 7.8 | | 0.032 | MIT (code) |
| Mega53 (in use) | 11.14 | 9.54 | **10.99** | | 18.02 | 6.2 / 7.7 | 8.4 / 8.3 | 0.182 | MIT |
| HTDemucs 4-stem | 8.13 | 9.45 | 8.90 | 5.87 | 14.97 | 7.5 / 7.9 | 7.8 / 7.7 | 0.030 | MIT (code) |
| SCNet large | 9.83 | 9.37 | 8.29 | 6.34 | 16.61 | 7.6 / 8.1 | 7.9 / 8.2 | 0.064 | MIT |
| Aname Mel-Band 4-stem large | 9.06 | 9.28 | 7.13 | 6.49 | 16.02 | 8.0 / 8.0 | 8.4 / 8.2 | 0.126 | apache-2.0 |
| HTDemucs 6-stem | 8.36 | 8.72 | 8.34 | 1.47 | 15.26 | 7.3 / 7.6 | 7.7 / 7.6 | 0.032 | MIT (code) |
| MDX23C MUSDB 4-stem | 8.44 | 6.79 | 5.39 | 5.37 | 15.30 | 6.5 / 7.1 | 7.3 / 7.7 | 0.084 | MIT |
| DTTNet drums / bass | | 6.54 | 7.69 | | | 6.5 / 7.5 | | 0.039 | MIT |
| HTDemucs ft, bass / other / vocals | 8.51 | | 9.27 | 5.86 | 15.36 | | 7.8 / 7.8 | 0.03 | MIT (code) |
| **anvuew BS-Roformer vocals ft1** | **11.95** | | | | **18.81** | | 8.3 / 8.4 | 0.147 | GPL-3.0 |
| unwa BS Leap vocals | 11.60 | | | | 18.67 | | 8.4 / 8.2 | 0.132 | none found |
| unwa BS Revive v1 | 11.42 | | | | 18.47 | | 8.5 / 8.4 | 0.125 | none found |
| becruily deux | 11.41 | | | | 17.48 | | 8.1 / 8.2 | 0.103 | CC BY-NC 4.0 |
| viperx BS-Roformer ep_368 | 11.36 | | | | 18.37 | | 8.4 / 8.3 | 0.251 | none found |
| viperx BS-Roformer ep_317 | 11.29 | | | | 18.30 | | 8.5 / 8.3 | 0.112 | none found |
| unwa BS Resurrection vocals | 11.28 | | | | 18.15 | | 8.4 / 8.3 | 0.090 | none found |
| unwa Big Beta 6x | 11.06 | | | | 17.92 | | 8.5 / 8.3 | 0.130 | none found |
| KimberleyJSN Mel-Band | 11.05 | | | | 17.91 | | 8.4 / 8.3 | 0.059 | `mit` |
| unwa Kim FT | 10.97 | | | | 17.83 | | 8.5 / 8.2 | 0.263 | none found |
| BS PolarFormer | 10.92 | | | | 17.79 | | 8.4 / 8.3 | 0.123 | MIT |
| Aname Duality v1 | 10.88 | | | | 17.74 | | 8.3 / 8.4 | 0.135 | apache-2.0 |
| SYH Mel-Band Big v1 | 10.84 | | | | 17.70 | | 8.5 / 8.4 | 0.060 | `mit` |
| Gabox voc fv6 | 10.62 | | | | 17.48 | | 8.2 / 8.2 | 0.025 | none found |
| becruily vocals | 10.57 | | | | 17.57 | | 8.2 / 8.3 | 0.062 | none found |
| UVR MDX23C InstVoc HQ | 10.38 | | | | 17.24 | | 8.2 / 8.2 | 0.163 | none found |
| Gabox inst fv9 | 10.37 | | | | 17.24 | | 8.2 / 8.1 | 0.059 | none found |
| becruily instrumental | 9.83 | | | | 16.71 | | 8.3 / 8.2 | 0.061 | none found |
| unwa inst v1e | 9.82 | | | | 16.70 | | 8.2 / 8.1 | 0.060 | none found |
| viperx BS-Roformer ep_937 other | | | | -0.09 | | | | 0.074 | none found |

- **Duplicates.** noblebarkrr's Mega53 drums, bass and vocal files give exactly Mega53's numbers. They are its heads split out, so they are not counted again.
- **Not measured.** Aname Huge-SCNet v1.2, bleedless and fullness. Their checkpoint holds a `defaultdict` that torch's safe loader would not rebuild as a stand-in. `pod.py` has been fixed since, and v1.2 now loads here with all keys matched, but none of the three was run again. All 133 catalogued entries, including 82 not scheduled (mostly more Gabox and pcunwa variants, and karaoke, de-reverb and other post-models), are in `tools/stemlab/models.json`.
- **EDM vocals read low for every model** (3 to 7 dB). Two of its four clips have vocals 17 to 23 dB under the mix. SDR punishes a quiet source, so those numbers say little about the ear.

### Best single model per stem, per MUSDB genre

| Genre (clips) | Vocals | Drums | Bass | Other |
|---|---|---|---|---|
| EDM/electronic (4) | SubRoformer 6.63 | **gilliaan 13.41** (SW 10.3) | SYH Mel 4-stem large 8.38 | SubRoformer 5.35 |
| Metal/rock (5) | unwa Leap 10.67 | SW 10.94 | SW 9.12 | SubRoformer 9.15 |
| Pop/ballad (3) | unwa Revive 9.52 | SW 11.30 | SW 14.20 | SCNet XL 8.90 |
| Rap/hip-hop (3) | SubRoformer 16.26 | SW 17.53 | SW 16.95 | SubRoformer 8.77 |
| Reggae, standing in for Latin (2) | anvuew 18.85 | gilliaan 13.66 | DTTNet 11.20 | SubRoformer 7.42 |
| World/funk, our reading (3) | anvuew 17.52 | SW 12.87 | SW 15.77 | SubRoformer 10.72 |
| R&B | **no MUSDB test track** | | | |

Two to five clips per genre is too few to trust these winners on their own. The routing rule below tests that.

### The four ways to combine, as rules with their numbers

All in dB SDR, mean of the 20 MUSDB clips.

| Stem | Best single | (a) Routed by genre, leave one out | One model for all, leave one out | (b) Average top 2 | Average top 3 | (c) Best band mix | Cascade |
|---|---|---|---|---|---|---|---|
| Vocals | anvuew 11.95 | 11.41 | 11.56 | **12.35** | 12.29 | 12.06 | |
| Drums | SW 12.39 | 10.54 | 12.39 | **12.67** | 12.61 | 12.44 | 12.66 (SW on mix minus vocals and bass) |
| Bass | Mega53 10.99 | 10.54 | 10.27 | 10.99 | **11.34** | 11.03 | 11.01 (SW on mix minus vocals) |
| Other | SubRoformer 8.34 | 6.41 | 8.34 | 8.35 | 8.19 | | |

1. **(a) Don't route by genre.** Chosen on the other clips of the genre, the routed model loses to one model for everything: drums 10.54 against 12.39, vocals 11.41 against 11.56, other 6.41 against 8.34. Bass is the only exception (10.54 against 10.27). With two to five clips per genre, the pick follows noise. Even one model for everything, chosen leave one out, loses against the in-sample best: −0.39 dB on vocals (11.56 against 11.95) and −0.72 on bass (10.27 against 10.99). The "best single" column is therefore optimistic too. This could change with MoisesDB's larger genre counts.
2. **(b) Averaging raises SDR and lowers the judge.** Top 2 adds 0.40 dB on vocals and 0.28 on drums; top 3 adds 0.35 on bass. These gains are **in-sample**: the top 2 and top 3 were picked on the same clips. Mean of SubRoformer and anvuew vocals with gilliaan drums: judge 8.17 on our windows, against 8.51 with anvuew alone. EDM falls from 8.3 to 6.9. Each model leaks something different, so their average carries both models' leaks. That matches the landscape research: averaging lowers bleedless. Rule: average for fidelity only. It does not help a stem played solo.
3. **(c) Band mixing adds almost nothing.** The best is 0.05 dB on drums (SW above 300 Hz, gilliaan below) and 0.04 on bass (Mega53 below 150 Hz, SW above). Rule: not worth the extra model run.
4. **Cascading: run drums on the mix minus the best vocals. This is the one rule both measures support.** "Best vocals" here was the top source by SDR, which was the average of anvuew ft1 and SubRoformer; "and bass" took out the top-3 bass average as well. gilliaan's drums go from 12.07 to 12.46 dB, and SW's from 12.39 to 12.65. Taking bass out as well gives 12.66 for SW. Judge, gilliaan cascade with Mega53 vocals: 8.74 on our windows, but only 8.37 on the MUSDB clips (+0.08 over the launch set), and its EDM 9.0 is one song. The landscape research's published +0.3 dB holds here (+0.26 to +0.39).
5. **Post-models lower SDR.** Bleed suppressor on anvuew's instrumental: −0.42 dB (18.81 to 18.39). Gabox denoise-debleed: −0.30. Apollo on the averaged vocals: −2.0 (12.35 to 10.33). Nobody has listened, and these models target artefacts SDR may not count. On these numbers, rule them out.

### Judge on our seven windows: the best recipes

93 drums × vocals recipes, all of them in `docs/stems-lab/s11/tables.md`. **These rows are ranked on the same seven windows they are reported on, so the top of this table is optimistic. The MUSDB judge column is less biased:** the rows weren't ranked on it. Its maximum is still a pick from 93, so it needs a fresh check. Each genre is one song. Drums SDR here is after stems_local's cleanup. Melody is mix minus drums minus vocals, scored against bass plus other.

| Recipe: drums / vocals | Ballad | Rap | R&B | World/funk | Metal | Reggaeton | EDM | Mean | Lowest | MUSDB judge | Drums / vocals / melody SDR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **gilliaan on mix−vocals / Mega53** | 9.3 | 9.7 | 9.9 | 7.0 | 7.0 | 9.3 | **9.0** | **8.74** | 7.0 | 8.37 | 12.39 / 11.14 / 12.21 |
| SW / unwa Revive | 9.0 | 9.8 | 9.7 | 7.6 | 7.1 | 9.6 | 6.9 | 8.53 | 6.9 | 8.19 | 12.31 / 11.42 / 11.79 |
| gilliaan / anvuew | 9.0 | 8.9 | 9.9 | 7.5 | 6.9 | 9.1 | 8.3 | 8.51 | 6.9 | 8.36 | 12.02 / 11.95 / 12.31 |
| ep_17 / unwa Revive | 9.3 | 9.6 | 9.6 | 7.7 | 7.0 | 9.6 | 6.7 | 8.50 | 6.7 | 8.41 | 11.16 / 11.42 / 11.14 |
| ep_17 / SYH Mel-Band Big v1 | 9.2 | 9.6 | 9.6 | 7.7 | 7.0 | 9.6 | 6.7 | 8.49 | 6.7 | **8.44** | 11.16 / 10.84 / 10.97 |
| gilliaan / Mega53 | 9.0 | 9.0 | 9.9 | 6.9 | 6.8 | 9.1 | 8.6 | 8.47 | 6.8 | 8.32 | 12.02 / 11.14 / 12.15 |
| SW on mix−vocals / Mega53 | 9.1 | 10.0 | 9.8 | 6.8 | 7.0 | 9.6 | 6.7 | 8.43 | 6.7 | 8.20 | 12.56 / 11.14 / 11.80 |
| SW / SW | 9.1 | 10.0 | 9.7 | 6.6 | 7.1 | 9.4 | 6.7 | 8.37 | 6.6 | 8.15 | 12.31 / 11.17 / 11.86 |
| **ep_17 / Mega53 (launch set)** | 9.3 | 9.6 | 9.6 | 6.9 | 6.8 | 9.5 | 6.8 | **8.36** | 6.8 | 8.29 | 11.16 / 11.14 / 11.13 |

- **Is the target reached? No.** No recipe has every window at 8 or above. The best mean on our windows is 8.74, but that figure is optimistic, and two windows sit at 7.0. On the MUSDB clips, no recipe passes 8.44, and metal stays at 7.5 to 7.7 for every recipe. Taking each window's best recipe after the fact gives a mean of 8.99. That pick is tuned on the windows it scores, so it is a ceiling, not a result: ballad 9.4, rap 10.0, R&B 9.9, **world/funk 7.7**, **metal 7.2**, reggaeton 9.7, EDM 9.0.
- **The gap per genre.** Best recipe, then the best any recipe reached:

  | Genre | Best recipe | Gap to 8 | Best any recipe | Gap to 8 |
  |---|---|---|---|---|
  | World/funk | 7.0 | 1.0 | 7.7 | 0.3 |
  | Metal | 7.0 | 1.0 | 7.2 | 0.8 |
  | EDM | 9.0 | none | | |
  | Ballad, rap, R&B, reggaeton | 9.3 to 9.9 | none | | |

  On MUSDB, metal also stays lowest for every recipe (judge 7.5 to 7.7).
- **The SDR that goes with the target.** Across all 1,860 recipe × MUSDB-clip scores, clips judged 8 to 8.5 have a median drums SDR of 11.0 dB and vocals of 12.9. Clips judged 9 and over have 12.9 and 14.3. The launch set averages 11.2 and 11.1 dB. The best recipe reaches 12.4 drums and 11.1 vocals, and metal drums stay at 9.5 to 11.0 dB for every model.

### The world/funk window's leak breakdown, launch set

dB re the stem; lower is better. The judge warns at −38 and fails at −28 for leaks into drums, and warns at −30 and fails at −20 for the rest.

| Window | Score | Vocals in drums | Melody in drums | Vocals in melody | Drums in melody | Drums in vocals | Melody in vocals | Top findings |
|---|---|---|---|---|---|---|---|---|
| **World/funk (25)** | 6.9 | **−29** | −35 | **−21** | −28 | **−26** | −27 | vocals in drums 0.52, vocals in melody 0.51, drums in vocals 0.36 |
| Metal (26) | 6.8 | −32 | **−25** | −25 | −25 | −31 | −24 | melody in drums 0.63, melody in vocals 0.42 |
| EDM (30) | 6.8 | **−24** | −25 | −35 | −28 | −24 | −34 | vocals in drums 0.66, melody in drums 0.62 |

World/funk fails on the **vocal** boundary in both directions, metal on **guitar inside drums**, and EDM on both drum leaks. EDM is the one the cascade fixes: gilliaan run on mix minus vocals reaches 9.0. On these numbers no single swap moves world/funk's vocal leaks or metal's melody in drums past the fail line.

### How well the judge agrees with SDR

| Comparison | Spearman ρ | n |
|---|---|---|
| Drums models: SDR vs judge, same MUSDB clips | **0.79** | 19 |
| Drums models: MUSDB SDR vs judge on our windows | 0.73 | 19 |
| Vocals models: SDR vs judge, same MUSDB clips | 0.60 | 36 |
| Vocals models: MUSDB SDR vs judge on our windows | 0.62 | 36 |
| Every recipe × clip: mean of drums, vocals, melody SDR vs judge | 0.44 | 1,860 |

All p < 0.001. **They agree on which single model is better, strongly for drums and moderately for vocals. They disagree on ensembles:** the judge marks averaging down while SDR marks it up. Per clip, the agreement is weak (0.44).

**The judge on perfect stems.** The true MUSDB drums, vocals and bass+other were fed to the judge: mean **9.07**, lowest 6.4. EDM averages 8.82, metal 9.34, rap 9.20, reggae 9.25, world/funk 8.43 and ballad 9.33. On perfect stems it still fires on things that aren't separation errors:

- `drums_sustained_partials` on at least 7 of 20 real drum tracks, mostly world/funk and reggae (up to 0.70);
- `chopped_hits` 0.80 on a real rap kit;
- `sum_residual` on a track whose mixture isn't the sum of its stems (mastering). This can't happen in the product, where melody is the remainder.

**What we'd change in the judge, and why. Not edited here, per instruction.** (1) Recalibrate `drums_sustained_partials` and `chopped_hits` on MUSDB truth, so true stems sit near 10. World/funk's 8.43 on perfect stems means part of that window's gap is the judge's floor, not the separator. (2) Add an SDR column where truth exists, since the judge cannot see fidelity. (3) Treat any per-genre target above about 9 as unreachable on this judge, because the true stems themselves average 9.07.

### Licences, and the best recipes without non-commercial models (Sonobolt is paid)

Licences are quoted as written at the source, at the commit the run used. **A code licence is not a weight licence.** The owner accepted general weight-licence risk (DJAI-182, 185). An explicit non-commercial licence is a direct prohibition, so those models are excluded. Nobody has read any of this as a lawyer.

| Model | Where it wins | Weights, as written | Tier |
|---|---|---|---|
| gilliaan BS-Roformer drums v1 | judge's drums | [CC BY-NC-SA 4.0](https://huggingface.co/gilliaan/Stem-Separation-Models/blob/62fe7d8e363e7285d1d24aaaab87351ebc566bae/LICENSE) | **non-commercial: excluded** |
| becruily deux | vocals 11.41 | [CC BY-NC 4.0](https://huggingface.co/becruily/mel-band-roformer-deux/blob/402dd9a19baaed8c6f1b54458ce6ae2ae19f354e/README.md) | **non-commercial: excluded** |
| anvuew BS-Roformer ft1 | vocals 11.95 | [GPL-3.0](https://huggingface.co/anvuew/BS-RoFormer/blob/24988f47270cb3529b62c4f3bbb8234f4586de9b/README.md) | weight licence allows commercial use, with copyleft conditions |
| KimberleyJSN Mel-Band | vocals 11.05 | [`mit`](https://huggingface.co/KimberleyJSN/melbandroformer/blob/ac9b0614ab3cd7f77219e18ba494dfd93956c348/README.md), maker's tag | weight licence allows |
| SYH Mel-Band Big v1 | vocals 10.84 | `mit`, maker's tag (`tools/stemlab/models.json`) | weight licence allows |
| SYH / Aname 4-stem Mel-Band large | | `apache-2.0` tags | weight licence allows |
| ep_17 BS-Roformer 4-stem | drums in use | **No licence stated.** The repository code is [MIT](https://github.com/ZFTurbo/Music-Source-Separation-Training/blob/ab30c8d8f1d7579161ad097ba3a7c26a63329859/LICENSE), and the author called the file MIT in an issue comment (#254). It was **trained on MUSDB18-HQ, which is research-only data** | no weight licence |
| Mega53 | vocals and bass in use | **No licence stated.** The code is MIT; the author's issue comment says commercial use is at your own risk; the data is undisclosed | no weight licence |
| SubRoformer base 4-stem | other 8.34 | **No licence stated.** The code is MIT | no weight licence |
| BS-Roformer SW 6-stem | drums 12.39 | [`unknown` on the mirror](https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed/blob/a443a2985534b3bc815ef54a5d446c6a0390f974/README.md); the uploader's account is gone | no weight licence |
| unwa BS Revive v1, BS Leap | vocals 11.42, 11.60 | [none found](https://huggingface.co/pcunwa/BS-Roformer-Revive/tree/3f912884cdf9cbe8549297ce465f86a38572236c) | no weight licence |
| noblebarkrr Mega53 bass (the bass winner, the same numbers as Mega53) | bass 10.99 | [none found](https://huggingface.co/noblebarkrr/BS-Roformer-MVSep-Mega-53-stems/tree/0677941f9cdfd891a6bc3336229244e197035327) | no weight licence |

**The best recipes per tier, from the same run, with no new spend.** A recipe's tier is that of its weakest part, including the models inside a cascade or an average. The rows were ranked on the seven windows. The MUSDB judge column wasn't used to rank them, but its top is a pick from 93 and needs a fresh check.

| Recipe: drums / vocals | Tier | Ballad | Rap | R&B | World/funk | Metal | Reggaeton | EDM | Windows mean | Lowest | **MUSDB judge** | Drums / vocals / melody SDR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gilliaan on mix−vocals / Mega53 | **excluded** | 9.3 | 9.7 | 9.9 | 7.0 | 7.0 | 9.3 | 9.0 | 8.74 | 7.0 | 8.37 | 12.39 / 11.14 / 12.21 |
| **ep_17 / SYH Mel-Band Big v1** | no weight licence (ep_17) | 9.2 | 9.6 | 9.6 | 7.7 | 7.0 | 9.6 | 6.7 | 8.49 | 6.7 | **8.44** | 11.16 / 10.84 / 10.97 |
| ep_17 / unwa Revive v1 | no weight licence | 9.3 | 9.6 | 9.6 | 7.7 | 7.0 | 9.6 | 6.7 | 8.50 | 6.7 | 8.41 | 11.16 / 11.42 / 11.14 |
| SW / unwa Revive v1 | no weight licence | 9.0 | 9.8 | 9.7 | 7.6 | 7.1 | 9.6 | 6.9 | 8.53 | 6.9 | 8.19 | 12.31 / 11.42 / 11.79 |
| Best SDR: SW on mix−vocals−bass / anvuew | no weight licence (SW) | 9.1 | 10.0 | 9.9 | 7.2 | 6.7 | 9.6 | 6.2 | 8.39 | 6.2 | 8.26 | **12.58 / 11.95 / 12.37** |
| SYH Mel-Band 4-stem large, both stems | **weight licence allows** | 8.6 | 9.3 | 9.2 | 6.4 | 6.3 | 9.4 | 6.9 | 8.01 | 6.3 | 8.15 | 10.17 / 9.77 / 10.05 |
| ep_17 / Mega53 (launch set) | no weight licence | 9.3 | 9.6 | 9.6 | 6.9 | 6.8 | 9.5 | 6.8 | 8.36 | 6.8 | 8.29 | 11.16 / 11.14 / 11.13 |

- **What dropping gilliaan costs.**
  - **On the MUSDB judge: nothing measurable.** ep_17 with SYH Big v1 scores 8.44 (ep_17 with Revive 8.41, within noise), against 8.37 for gilliaan's cascade and 8.29 for the launch set.
  - **On our windows:** 8.74 falls to 8.49. All of that is EDM, which falls from 9.0 to 6.7, and EDM is one song.
  - **On SDR: nothing.** The non-NC best are drums 12.66, vocals 12.35 and bass 11.34, against 12.46 for gilliaan's cascade drums.
- **Every part with a stated weight licence:** the best is SYH's Mel-Band 4-stem large on both stems. It scores 8.15 on MUSDB and 8.01 on the windows, **below today's launch set**. Our current models themselves have no weight licence.
- **Gap to the target, without non-commercial models.** Top MUSDB recipe, ep_17 with SYH Big v1: the windows mean is 8.49, just under 8.5. The lowest window is EDM at 6.7. Gaps to 8: world/funk 0.3 (7.7), metal 1.0 (7.0), EDM 1.3 (6.7).

### What this changes, and what it doesn't

- **This PR no longer changes `stems_local.py`.** The 5 November `vocal_blend` 0.25 to 0 change described below was taken out of this PR on 9 November; the stems upgrade PR owns `stems_local.py` now. `src/djai/lean/` is otherwise untouched.
- **Leading candidate without non-commercial models, still to be confirmed on unused tracks:** ep_17 drums with SYH Mel-Band Big v1 vocals, or with unwa Revive, within noise of it. It scores 8.44 on MUSDB against 8.29 for the launch set, which is +0.15 and small. That would swap Mega53's vocals for a `mit`-tagged model. gilliaan is out for a paid service.
- **Not settled:** world/funk and metal. Every model and combination leaves them under 8.

### How it was measured

- **Truth.** [MUSDB18-HQ](https://zenodo.org/records/3338373), downloaded from Zenodo (MD5 `12d4f2ec…63103` matched). Its licence is `other-nc`: academic and research use only. It isn't committed, uploaded or kept on the pod. The local copy is in `DJAI-lean/datasets/musdb18hq/`. Only the 50-track **test split** was used, so the models trained on MUSDB18 never saw these tracks. Community models don't say what they trained on, and some may have seen them; a high score from an undisclosed-data model could be memory.
- **MoisesDB was not used.** Its download page asks for full name, e-mail, organisation and a justification. That is a personal-data form, and filling it is the owner's step. With it, the per-genre counts below would be much better.
- **Genres.** These are SigSep's own labels from [`tracklist.csv`](https://github.com/sigsep/website/blob/HEAD/content/datasets/assets/tracklist.csv). The test split has Electronic 4, Heavy Metal 4, Rap 3, Reggae 2, Rock 1 and Pop/Rock 36. **It has no R&B, no Latin or reggaeton, and nothing labelled World.** Reggae stands in for Latin: it is a different genre and is flagged as such. World/funk is our reading of three tracks labelled Pop/Rock: Tamil, Irish-language and funk. Pop/ballad is the three Pop/Rock tracks with the quietest drums in their window, a rule fixed before any model ran. Twenty tracks in all (`tools/stemlab/clips.py`).
- **Windows.** One 30 s window per track, picked on the truth stems before any separation: the window whose quietest stem is loudest, so no stem is silent and SDR stays defined. Our own seven 60 s song windows (Arabic out) come from the draft release, as in every earlier table. Those have no truth, so they get the judge only.
- **SDR.** Global SDR over the clip, both channels: 10·log10(Σs² / Σ(s−ŝ)²). This is the MDX/MVSEP "uSDR", not museval's frame-median SDR, so these numbers are a little different from SiSEC tables. SI-SDR is stored alongside. "Instrumental" is scored against drums + bass + other. Melody, our remainder stem, is scored against bass + other.
- **Judge.** `ears/stemcheck` was not changed and gets no word timings. It runs on stems_local's own cleanup (tonal cut and de-echo on drums), with melody as mix minus drums minus vocals, which is how the product builds them. A drums model is judged with Mega53's vocals, and a vocals model with ep_17's drums, so one stem changes at a time against today's launch set.
- **Models.** Every runnable checkpoint goes through ZFTurbo's MSST at commit `ab30c8d8`, each at **its own config's** chunk size, overlap, batch size and sample rate. Those settings are recorded per model in the results. The catalogue `tools/stemlab/models.json` lists 133 runnable entries and 86 that MSST cannot run (UVR MDX-Net ONNX, VR-arch, Demucs v1–v3, HiDolen safetensors), each with its licence exactly as written at the source. 48 separators and 3 post-models were scheduled in priority order.
- **Loading.** Every checkpoint was loaded with torch's `weights_only` loader. A class it refuses (Demucs's model class, OmegaConf objects in Apollo) is replaced by an inert stand-in that holds data and runs nothing. Each stand-in is listed per model. Checkpoint SHA-256s were checked where the source publishes one.
- **Combinations, picked by numbers only.** The top 3 per stem by mean SDR on the MUSDB clips were fed to the combinations. (a) Routing: per genre and stem, the model best on the *other* clips of that genre, scored on the held-out clip (leave one out). (b) Averaging ensembles of the top 2 and top 3. (c) Band mixes: below 150 Hz or 300 Hz from one top-3 model, above it from another. (d) Cascades, after the landscape research: the top drums and bass models run again on the mix minus the best vocals source by SDR (which was the top-2 average), and the best drums model also on mix minus those vocals minus the best bass source. (e) Post-models (bleed suppressor, denoise-debleed, Apollo) on the best stem they're made for. The judge then ran a matrix of the best drums sources × the best vocals sources, plus each genre's routed pair.
- **Compute.** A RunPod Secure Cloud A5000, or its 20 GB sibling the A4500 when no A5000 is in stock. Started by `tools/stemlab/driver.py`, which is `tools/qa/gpu_test/driver.py` with its safety rules unchanged: no GitHub token on the pod, a throwaway SSH key, self-deletion, and cleanup by name. A hard US$3.00 cap from the balance read before the run (US$14.8368). Only the MUSDB clips and our test songs went to the pod. Numbers came back, no audio.

## 5 November 2026: the short answer

**The best set among models with a stated licence is what we already run, minus the vocal blend, with the data caveats in the risk table below. Nothing we were allowed to measure beat it clearly.** The proposed setting is `vocal_blend` from 0.25 to 0 in `stems_local.py`. (On 9 November that change was taken out of this PR; the stems upgrade PR owns `stems_local.py`.) No new model, no new licence, no added time.

| Stem | Launch set | Trained by |
|---|---|---|
| Drums | BS-Roformer 4-stem ep_17 | ZFTurbo |
| Vocals | Mega53 alone | ZFTurbo / MVSEP |
| Bass | Mega53 | ZFTurbo / MVSEP |
| Melody | Mix minus drums minus vocals | Ours |

| Window, judge score | Before | After |
|---|---|---|
| EDM | 6.1 | **6.7** |
| Metal | 7.0 | 7.0 |
| Funk/world | 6.7 | 7.0 |
| Pop ballad | 9.3 | 9.1 |
| Rap | 9.4 | 9.6 |
| R&B | 9.6 | 9.6 |
| Reggaeton | 9.4 | 9.4 |
| Mean of 7 | 8.21 | 8.34 |

- **What that costs:** known-stem vocals 19.9 to 19.5 dB, melody 17.8 to 17.5 dB, on a synthetic voice. The ballad drops 0.2. No verdict changes: EDM and metal still read REVISE. The judge reads leak and not overall fidelity, so this trade favours what the judge can see. **Nobody has listened to it, and the owner's ear outranks the judge.**
- **Drums:** three other families. None raised the EDM and metal scores together. EDM's melody-in-drums improved with SCNet (-34 against -25 dB) while vocals in drums and drums in melody got worse. On metal, melody in drums stays at -24 to -25 dB for every drum model that ran it cleanly. No swap we can use fixes that.
- **Vocals:** Mel-Band Roformer alone reads 8.40 against Mega53's 8.34. It adds a third model, an estimated 40-50% more CPU time and 913 MB for 0.06, so it stays an owner option.
- **Combining:** no blend beat a single model on the three hard windows. Taking the smaller value of two drum models per spectrogram cell added nothing either. We stopped there, as instructed: more candidates and more combinations weren't improving results.
- **The judge wasn't touched.**

## Does every company train its own, or do they license or use open models?

**No. All three routes exist, and the largest group says nothing.** 42 products counted, classified by us from what we could read. Web reading only, many pages through an extraction tool, and installed apps' acknowledgement screens couldn't be read, so "unknown" means not found here, not proof of anything.

| Route | Count | Who |
|---|---|---|
| Vendor silent or unknown | 16 | Logic Pro, rekordbox, FL Studio, CapCut, Fadr, RipX, Cubase, Bitwig, DaVinci Resolve, BandLab, Spotify, YouTube, Udio, Klangio, Songstems, Studio One's native engine |
| Open models | 11 | Audacity's Intel plugin (Demucs), StemRoller (Demucs), Ultimate Vocal Remover and its wrappers, StemSplit (HTDemucs), hosted Demucs on Replicate and fal, Vocali.se, Splitter.ai (Spleeter), Acapella-extractor (Spleeter), Stems (directory listing only, weak) |
| Clearly in-house | 5 | Moises, LALAL.AI, AudioShake, Deezer, Serato (weak: the press report and the vendor's page don't agree on the wording) |
| Mixed or conflicted | 5 | iZotope RX, SpectraLayers, VirtualDJ, Algoriddim djay, MVSEP |
| Licensed from another vendor | 4 | Ableton Live 12.3 from Music AI, Traktor from iZotope (same group), Acon Remix from HANCE, SoundCloud through Moises |
| Regenerates rather than separates | 1 | Suno |

The evidence worth reading first:

- **Licensed, stated by the buyer:** [Ableton](https://www.ableton.com/en/stem-separation-in-ableton-live/) says Live's stems run algorithms from Music AI, the makers of Moises. [Native Instruments](https://native-instruments.com/en/press-area/djing/traktor-pro-4) says Traktor uses iZotope's RX technology.
- **Open models, stated by the vendor:** [Intel's Audacity plugin](https://github.com/intel/openvino-plugins-ai-audacity) runs Demucs v4. [Splitter.ai](https://splitter.ai) says it is based on Spleeter.
- **Started open, then built their own:** [Moises](https://music.ai/case-studies/education/moises-uses-music-ai-to-empower-millions/) says it launched on Spleeter and now trains in-house. [Steinberg's developer](https://forums.steinberg.net/t/unmix-feature/154044) said on its forum that SpectraLayers 7-era unmixing was based on Deezer's Spleeter training and that other processes were trained in-house. Deezer's [README](https://github.com/deezer/spleeter) lists iZotope RX 8, SpectraLayers 7, Acoustica 7, VirtualDJ and Algoriddim as users; that list is undated.
- **Training data:** only [Moises](https://thenextweb.com/news/ai-app-moises-separates-instruments-from-songs-drumming) and [AudioShake](https://www.audioshake.ai/products/data-services) say their separation data is licensed. Both are vendor statements, neither names licensors, and we found no independent audit of any vendor. Universal, Warner and Disney are AudioShake's customers on what we read, not shown licensors of its training data.
- **Four things we expected and could not support:** FL Studio stating that it uses Demucs (staff [declined to answer](https://forum.image-line.com/viewtopic.php?p=1892056)); AudioShake and SoundCloud (SoundCloud's deal is with Moises); Algoriddim clearly on its own model ([CDM](https://cdm.link/?p=98852) reports early Spleeter use, our study found AudioShake's page naming itself as supplier, and nothing states the current engine); AudioShake's label deals being training licences.

**On the training-data question for open weights.** No commercial vendor we read addresses MUSDB directly. The clearest statement is the Demucs author's, in a [README change of 26 October 2026](https://github.com/adefossez/demucs/commit/829d2189): the licence of the weights is "not clear", and he says he can't grant one. Many wrappers run those weights anyway. We found no lawsuit or takedown aimed at a separation model or dataset (dockets not searched), and no court, regulator or law firm deciding whether non-commercial dataset terms carry into a model. The nearest cases concern copyright in generative models and point different ways: [Getty v Stability](https://www.williamfry.com/?p=158350) (UK, weights held not to be infringing copies; permission to appeal granted, outcome not found) and [GEMA v OpenAI](https://cm.twobirds.com/en/insights/2025/landmark-ruling-of-the-munich-regional-court-(gema-v-openai)-on-copyright-and-ai-training) (Munich, memorisation is reproduction, not final). Treat the question as open.

**Patent.** [US12542148B2](https://patents.google.com/patent/US12542148B2/en), band-split transformers, assignee Lemon Inc. after ByteDance, granted 3 February 2026, expiry shown as 2044 (Google's status is its assumption). Claim 1 as summarised by Google's text: band split, per-band MLPs, interleaved time and frequency transformers, complex mask, inverse STFT. We found no enforcement and no licensing programme. Whether it reaches any given model is a question for a patent attorney.

## How the best separators work, from reading their code

All of this was read at pinned commit `f0b52773` of [ZFTurbo's training repo](https://github.com/ZFTurbo/Music-Source-Separation-Training) (MIT) or in our vendored copy. All of them take a complex spectrogram and return one spectrogram per stem. What differs is where they spend parameters.

| | BS-Roformer | Mel-Band Roformer | SCNet | BS Conformer |
|---|---|---|---|---|
| Frequency split | Fixed hand-set bands, finer at the bottom | Overlapping mel bands; overlapping masks averaged | Three regions, each downsampled by its own stride | Same as BS-Roformer |
| Modelling | Alternating time and frequency attention | Same | BiLSTM along frequency then time, FFT along time on alternate layers | Same alternation, with a convolution inside each block |
| Output | Complex mask per band, multiplied on the mix | Same | **Direct complex output**: nothing forces it to be a function of the mix | Complex mask |
| STFT in the configs we ran | 2048 / 441 (ep_17, 10 ms hop), 2048 / 512 (Mega53) | 2048 / 441 | 4096 / 1024 (23 ms hop) | 2048 / 512 |

Published numbers show a pattern the owner's complaints fit: on Multisong drums, SCNet variants score fuller and leakier (bleedless 23-26), BS-Roformer and BS Conformer cleaner and thinner (bleedless 37-38) [M, C]. That's a general leak number and nothing in it tests melody in drums.

Two more findings from reading files, for anyone integrating these:

- Mega53's author says its stems [don't sum to the mix](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21). Ours always do, because melody is the remainder.
- `huge_scnet_4stems_bleedless.ckpt` is a training checkpoint holding `bitsandbytes` and scheduler objects, so `weights_only=True` refuses it. We read it with the stock safe loader and inert stand-ins for those objects, nothing from them was imported or run, and we used the model tensors only.

## The models

One row per checkpoint that matters. The full census (659 Hugging Face weight files, 41 ZFTurbo release assets, with bytes, hash and tag) is in the working notes and isn't committed. Licences are as written at the source. "Tag" means a Hugging Face metadata label by the uploader, which is the thinnest kind of statement: for identical Demucs weights we found `mit`, `cc-by-nc-4.0` and `creativeml-openrail-m` on different re-uploads, so a re-uploader's tag proves nothing. Code licences: lucidrains BS-RoFormer MIT, ZFTurbo repo MIT, SCNet official MIT, Demucs MIT.

### Drums-capable (4 or more stems)

| Checkpoint | Maker | Multisong drums SDR / bleedless | Vocals SDR | Bytes | Weights licence as written | Training data |
|---|---|---|---|---|---|---|
| [BS-Roformer ep_17](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.12) (in use) | ZFTurbo | 11.29 / 37.28 [M] | 9.19 | 527,385,512 | MIT, [author's statement for this file](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/254), as-is | MUSDB18-HQ |
| [Mega53](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.21) (in use) | ZFTurbo / MVSEP | NOT VERIFIED, no entry found | NOT VERIFIED | 1,368,919,887 | MIT, [author's statement](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/245). He doesn't hold copyright in all the audio; commercial use at your own risk | Undisclosed; question open in #255 |
| [Huge-SCNet bleedless](https://huggingface.co/Aname-Tommy/Huge-SCNet-4stems) | Aname-Tommy | 11.82 / 25.61 [M, label maps via a re-upload's filename] | 9.58 | 395,602,493 | `apache-2.0` tag by uploader; README is only that tag | Undisclosed, starting checkpoint undisclosed |
| [SCNet XL IHF](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.15) | ZFTurbo | 11.58 / 24.45 [M] | 9.69 | 214,063,778 | Repo MIT; general "same answer" only, specific requests #262, #264 unanswered | MUSDB18 |
| [BS Conformer](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.18) | ZFTurbo | 10.74 / 37.62 [C] | 8.76 [M] | 149,464,276 | Repo MIT; general statement only | MUSDB18-HQ |
| [Mini-BS-RoFormer V2.5](https://huggingface.co/HiDolen/Mini-BS-RoFormer-V2.5-46.2M) | HiDolen | 10.48 on MUSDB val [C] | 10.97 val [C] | 92,409,096 | `mit` tag by maker | MUSDB18-HQ |
| [SYH 4-stem FT](https://huggingface.co/SYH99999/bs_roformer_4stems_ft) | SYH99999 | 9.25 / 33.43 [M, uncertain label] | 8.11 | 527,245,586 | `apache-2.0` tag | Undisclosed |
| [htdemucs_ft](https://github.com/adefossez/demucs) | Meta, Défossez | 11.24-11.41 [M] | 8.33 | 84,141,271 per stem | Author: "The license of the weights is not clear" | MUSDB-HQ + 800 songs |
| [htdemucs](https://github.com/adefossez/demucs) | same | 10.89 [M] | 8.25 | 84,141,911 | same | same |
| [htdemucs_6s](https://github.com/adefossez/demucs) | same | 10.22 [C] | 8.05 | 54,996,327 | Author: likely CC non-commercial | Meta internal |
| [Open-Unmix umxhq](https://zenodo.org/records/3370489) | SigSep | 6.04 [C] | 6.25 | 35,637,796 x 4 | MIT on Zenodo | MUSDB18-HQ |
| [X-UMX-HQ](https://zenodo.org/records/4740378) | Sony / Asteroid | 6.47 [C] | 6.61 | 142,537,840 | CC BY 4.0 on Zenodo | MUSDB18-HQ |
| [Open-Unmix umxl](https://zenodo.org/records/5069601) | SigSep | 7.15 [C] | 7.21 | 113,101,348 x 4 | CC BY-NC-SA 4.0 | Private |
| [Spleeter 4 stems](https://github.com/deezer/spleeter) | Deezer | 6.89 [M] | 5.69 | 146,308,147 | [Paper](https://github.com/deezer/spleeter/blob/master/paper.md) says MIT for models, current README says code only; issues 898, 957 unanswered | Private |
| [Masked SCNet XL IHF](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases) | ZFTurbo | 11.29 / 23.36 [M] | 9.33 | 214,143,287 | Repo MIT; general only | MUSDB18 |
| [Aname Mel-Band 4-stem](https://huggingface.co/Aname-Tommy/melbandroformer4stems) | Aname-Tommy | 9.72 / 30.77 [M] | | 3,764,030,874 (over the limit) | `apache-2.0` tag | Undisclosed |

### Vocals only

| Checkpoint | Maker | Multisong vocals SDR / bleedless | Bytes | Weights licence as written | Data |
|---|---|---|---|---|---|
| [MelBandRoformer](https://huggingface.co/KimberleyJSN/melbandroformer) | KimberleyJSN | 10.98 / 36.99 [M] | 913,106,900 | `mit` tag by maker; code repo has no licence file | Undisclosed |
| [Big SYH FT V1](https://huggingface.co/SYH99999/MelBandRoformerBigSYHFTV1Fast) | SYH99999 | 10.91 / 36.26 [M] | 1,479,738,496 | `mit` tag | Undisclosed |
| [Duality v1](https://huggingface.co/Aname-Tommy/Mel-Band-Roformer_Duality) | Aname-Tommy | 10.83 / 33.79 [M] | 913,043,907 | `apache-2.0` tag | Undisclosed |
| [BS PolarFormer](https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.20) | ZFTurbo | 10.93 / 36.29 [M] | 102,410,301 | Repo MIT; general only; DJ-app question #259 unanswered | Undisclosed |
| [ResUNet143 vocals](https://zenodo.org/records/5804160) | ByteDance | 8.7 MUSDB [C] | 414,046,363 | CC BY 4.0 on Zenodo | MUSDB18 |

### Refused here

| Model | Why |
|---|---|
| **BS-Roformer SW** | No licence at its host ([`unknown`](https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed)), `mit` on other re-uploads, and an unverified claim of Apple origin. Owner's rule. Not measured and not recommended. Drums 14.11 [M] on Multisong, for context only |
| gilliaan drums, xlance drums | A community guide says both derive from SW. gilliaan's own tag is CC BY-NC-SA |
| unwa Leap and HyperACE, becruily vocals, GaboxR67, viperx ep_317 | Vocals 10.8-11.8 [M], licence absent at source |
| becruily deux, delimit | CC BY-NC 4.0 |
| anvuew BS-RoFormer ft1 | 11.47 [M], GPL-3.0 tag. Not permissive, and how GPL applies to weights in a closed product isn't settled here |
| MDX23C InstVoc HQ, UVR Voc_FT, Kim Vocal 2 | 9.7-10.2 [M]. No licence file; UVR's README only asks for credit under MIT. Data undisclosed |
| LarsNet | CC BY-NC 4.0, and a kit-piece splitter, not a drums extractor. Same for DrumSep (v1 and v2 tagged MIT, v1 data undocumented) |
| Banquet, BandIt | CC BY-NC-SA, CC BY-NC weights |
| SAM Audio | Needs a gated account, so not tried (no sign-ups). Custom licence |
| Moises-Light | Paper only, [no released weights found](https://arxiv.org/abs/2510.06785) |

## What was measured, per genre

**Method.** One model at a time on this PC's CPU, 7 threads, using `stems_local`'s own `overlap_add`, tonal cut and de-echo. 60 s windows from `stemlab/s9/final/windows.json`, Arabic left out by owner decision. `ears.stemcheck` unchanged. Hard windows first (EDM, metal, funk/world); only the recipes that beat today's went on to the other four. The rebuild reproduces today's published scores exactly on all seven windows. Window scores read lower than full songs, so treat them as relative.

**Known-stem bench.** `tools/qa/stembench`, songs 0 and 1: CC0 drums, synthesised everything else, and a formant synth instead of a real voice. Separators find it easier than real songs. It reads fidelity, which the judge doesn't.

**Not used, on purpose.** BS-Roformer SW and MVSEP stems (SW per `docs/stems-lab/BUILD-REPORT.md`) were not measured or compared. The older `chimera` test wasn't used because its vocals and melody came from MVSEP. **One leftover:** word timings for windows 05, 14 and 18 came from speech recognition run on MVSEP vocals, as in the existing baseline. Timings only, no audio. Every recipe scored the same with word timings removed, so no ranking depends on them.

### Judge score per window [U]

Vocal recipes below all use ep_17 drums. Drum recipes all use Mel-Band vocals alone.

| Window | Before: 75% Mega53 + 25% ep_17 | **After: Mega53 alone** | Mel-Band alone | 75% Mel-Band + 25% ep_17 | 50% Mel-Band + 50% Mega53 | SCNet XL vocals | Huge-SCNet vocals |
|---|---|---|---|---|---|---|---|
| EDM (30) | 6.1 | **6.7** | 6.7 | 6.2 | 6.7 | 6.7 | 6.3 |
| Metal (26) | 7.0 | **7.0** | 7.1 | 7.0 | 7.0 | 6.6 | 6.7 |
| Funk/world (25) | 6.7 | **7.0** | 7.2 | 6.9 | 6.1 | 6.2 | 5.9 |
| Pop ballad (05) | 9.3 | **9.1** | 9.1 | | | | |
| Rap (14) | 9.4 | **9.6** | 9.6 | | | | |
| R&B (18) | 9.6 | **9.6** | 9.6 | | | | |
| Reggaeton (28) | 9.4 | **9.4** | 9.5 | | | | |
| Mean of 7 | 8.21 | **8.34** | 8.40 | | | | |

| Window | ep_17 drums | SCNet XL drums | Huge-SCNet drums | BS Conformer drums | Smaller of ep_17 and SCNet XL per cell |
|---|---|---|---|---|---|
| EDM (30) | 6.7 | 6.1 | 5.0 | 6.8 | 6.6 |
| Metal (26) | 7.1 | 6.6 | 6.6 | 4.0 | 6.7 |
| Funk/world (25) | 7.2 | 6.7 | 6.4 | not run | 6.6 |

The BS Conformer's metal result is an outlier we did not explain: melody in drums read -8 dB and the judge's `misaligned` finding fired. Its config names one option, `sage_attention: false`, that the code at our pinned commit doesn't have, and we dropped that key. So its 4.0 may not represent the model. It was already behind on the bench, so we did not chase it. On EDM it is the only drum model that lowered both drum leaks, for 0.1 on the score.

### Leak in dB re the stem, lower is better [U]

| Window, recipe | Vocals in drums | Melody in drums | Vocals in melody | Drums in melody | Drums in vocals | Melody in vocals |
|---|---|---|---|---|---|---|
| EDM, before | -25 | -25 | -27 | -28 | -22 | -26 |
| EDM, after (Mega53 alone) | -24 | -25 | -37 | -28 | -24 | -34 |
| EDM, Mel-Band vocals | -24 | -25 | -51 | -28 | -24 | -36 |
| EDM, SCNet XL drums + Mel-Band | -22 | -34 | -21 | -21 | -24 | -43 |
| EDM, BS Conformer drums + Mel-Band | -28 | -29 | -40 | -24 | -26 | -32 |
| Metal, before | -33 | -25 | -25 | -25 | -31 | -24 |
| Metal, after (Mega53 alone) | -33 | -25 | -25 | -25 | -31 | -25 |
| Metal, Mel-Band vocals | -33 | -25 | -26 | -25 | -31 | -25 |
| Metal, SCNet XL drums + Mel-Band | -30 | -24 | -27 | -24 | -29 | -25 |

The judge warns at -38 and fails at -28 for leaks into drums, and warns at -30 and fails at -20 for the others.

### Known-stem SDR in dB, mean of songs 0 and 1 [U]

| Recipe | Drums | Vocals | Melody |
|---|---|---|---|
| Before | 19.3 | 19.9 | 17.8 |
| **After: Mega53 alone** | 19.3 | 19.5 | 17.5 |
| Mel-Band vocals | 19.4 | 20.3 | 17.2 |
| 50% Mel-Band + 50% Mega53 vocals | 19.4 | 21.0 | 17.8 |
| SCNet XL vocals | 19.3 | 20.2 | 17.8 |
| Huge-SCNet vocals | 19.3 | 17.5 | 16.4 |
| SCNet XL drums + Mel-Band | **21.5** | 20.3 | 18.6 |
| Huge-SCNet drums + Mel-Band | 20.4 | 20.3 | 17.9 |
| Smaller of ep_17 and SCNet XL + Mel-Band | 19.9 | 20.3 | 17.5 |
| BS Conformer drums + Mel-Band, song 0 only | 18.6 (ep_17: 20.7) | 19.7 | 16.7 |

**Bass, against the bench's known melody below 120 Hz:** Mega53 24.5 and 24.4 dB, ep_17 14.3 and 7.4 dB. That's why Mega53 can't simply be dropped to save time.

### What the numbers say

- **SCNet's drums are closer to the truth and leak more.** +2.1 dB on known stems, and the judge marks them down. That fits the published pattern (bleedless 24 against 37), and it's the same disagreement the study warned about: the judge reads leak, SDR reads fidelity. Both are real, neither wins by itself. Mel-Band vocals with today's drums also lost 0.8 on the judge on bench song 1 (9.7 to 8.9), and its melody lost 0.6 dB against the old blend.
- **The old blend came from SDR and from different songs.** It was set on the tuning songs, where the judge showed no gain from it either (7.87 with, 7.90 without, song set 06, 19, 22) and known-stem vocals rose a little. On those three songs and these seven windows the judge gives no reason to keep it, and most of the gain here is EDM's. Only the known-stem bench does, and its voice is a formant synth.
- **Why blends lost, as far as we can reason:** the judge scores coherent leak, and each model leaks differently. A blend carries both models' leaks. EDM's vocals-in-melody reads -51 with Mel-Band alone and -28 with a quarter of ep_17 mixed in. Blending does raise SDR, which is why it looked good on the bench. [I]
- **Metal's melody-in-drums didn't move with architecture.** Attention, RNN and direct output all read -24 to -25. Our inference: distorted guitars share the drums' broadband attack, and these models' training sets are small and light on metal. A tonal cut can't catch it, because distorted guitar isn't a stable partial, and `sustained` read -90 dB there. [I, unproven]
- **Published genre evidence barely exists.** Nothing measured on melody leak for EDM, metal or world was found in any source. A community guide says drum models bleed bass and 808 into drums, and that metal-specific models have no stated licence. Claims, not measurements.

### Speed on this PC, wall seconds per 60 s window [U]

Core Ultra 7 155H, 7 threads, no GPU. Judge scoring sometimes ran alongside.

| Model | Params | Wall s | Note |
|---|---|---|---|
| Mel-Band Roformer (vocals) | 228 M | 230-393 | |
| SCNet XL IHF | 53 M | 301-381 | |
| Huge-SCNet | 65 M | 373-421 | |
| BS Conformer | 74 M | 357-502 | 20 s chunks |
| ep_17, all heads (earlier report) | | 338-409 | |
| Mega53, 9 heads (earlier report) | | 257-368 | |

No GPU was used, and nothing here is a GPU figure.

## Recommended set for launch

The table at the top. **Proposed for `stems_local.py`, and no longer in this PR (see above):** `vocal_blend` 0.25 to 0, with a test. Real weights through the changed module on the EDM window: judge 6.8 REVISE (the lab read 6.7 from cached outputs), stems sum to the mix within 1.2e-7, 783 s wall on 7 threads for the 60 s window. The BS-Roformer `vocals` head still runs, a small cost we did not time, so the setting can be turned back.

A full song measured slower on CPU: 20 minutes per audio minute (song 06, 4683 s for 3:54, 7 shared threads). Use that figure for planning, and the 60 s window figure only to compare recipes.

**What it would take to adopt the one option, Mel-Band vocals, if the owner wants it after listening:**

1. Vendor `mel_band_roformer.py` from ZFTurbo's repo (MIT, derived from lucidrains, MIT) next to `bs_roformer/`, with the same two small changes, the notice kept and the changes listed. `librosa`, which it needs, is already a core dependency.
2. Teach `load_model` to pick the class per model and add a `"kj"` entry to `MODELS` pinned to the hash below. About 60 lines plus tests.
3. Keep Mega53 for bass. Raise `CPU_MINUTES_PER_AUDIO_MINUTE` from 20 to about 30, then measure it on a full song: that figure is an estimate from the window timings, and it directly limits how many songs a job takes on a CPU server.
4. Update `third_party/bs-roformer/NOTICE.md`.

It would not raise EDM or metal to a pass.

## Weights downloaded and verified

Checkpoints and two configs are stored under `DJAI-lean/stemlab/weights/`; the BS Conformer and Mel-Band configs under `stemlab/s10/tp/`. None is committed. All four checkpoints match the published hash. Only the stock `weights_only=True` loader was used, and each pickle's imports were listed first without running it.

| File | Source | Bytes | SHA-256 | Published hash from |
|---|---|---|---|---|
| fused_model_bs_conformer_sdr_9.18.ckpt | ZFTurbo v1.0.18 | 149464276 | d2daaccc2842c64e7e7538a88964148a51cd4f9694af1b57ed61805f7d02e62e | GitHub digest |
| config_musdb18_bs_conformer_infer.yaml | same | 4516 | 0097037c00f701f05017455eaeac78d718c50e62fb9def16e84826f8d0048bea | GitHub digest |
| model_scnet_ep_36_sdr_10.0891.ckpt | ZFTurbo v1.0.15 | 214063778 | ac25975f0f5704f3d1a3c3c251505b7a0f417a22eafe82773440ee4f7e14b74f | GitHub digest |
| config_musdb18_scnet_xl_more_wide_v5.yaml | same | 5906 | 54ddcb8aeeae85c8d0e148741e7d87b0fbd38bd21cffa5d59ba124fe1e672f40 | GitHub digest |
| huge_scnet_4stems_bleedless.ckpt | Aname-Tommy, HF rev 1d9ae509 | 395602493 | 9c4a00f4dd9517402d41bfc7e95f544c5f65c805e5106bbd21263a683d649d28 | HF LFS |
| config.yaml | same | 1084 | 5b27c0992b755dc37ff6afbffd510b12490957df60147fab496632dfdb453144 | Not published; ours |
| MelBandRoformer.ckpt | KimberleyJSN, HF rev ac9b0614 | 913106900 | 87201f4d31afb5bc79993230fc49446918425574db48c01c405e44f365c7559e | HF LFS |
| config_vocals_mel_band_roformer_kj.yaml | ZFTurbo repo at f0b52773 | 1721 | f63f38eb1e6e40a7db0dade714a5ae257555dd8748f4e774eae8679275a81926 | Not published; ours |

`weights/scnetxl`, `spleeter` and `sw` were deleted from that folder by something other than this work at 19:52 on 5 November, while the downloads above were finishing. We don't know what removed them. SCNet XL was fetched again from its release and matched its hash. The `sw` folder dated from 4 November, before this work. It was not fetched again and nothing from it was loaded here.

The working scripts are in `stemlab/s10/` (`infer2.py`, `evalw.py`, `export_huge.py`), outside the repository, as for earlier stem work.

## Licence risk per model, in plain words

This is our reading, not legal advice, and no lawyer has read it.

| Used | Code | Weights | Data behind it | Risk in plain words |
|---|---|---|---|---|
| **ep_17, in use** | MIT | MIT, in the author's own comment on this file, as-is | MUSDB18-HQ: [`other-nc`, educational use](https://zenodo.org/records/3338373) | Best paper trail and a known problem. The author told an asker with a paid closed app that the release is MIT, and also that the dataset question is yours to check. Owner accepted this risk on 5 November |
| **Mega53, in use** | MIT | MIT, in the author's own comment | Undisclosed | He says he doesn't hold copyright in all the audio, gives no guarantee, and leaves commercial use at your own risk. We can't tell what it was trained on. Owner accepted this risk on 5 November |
| Mel-Band Roformer, option | MIT, ZFTurbo's copy; maker's own repo has no licence file | `mit` tag by the maker; README is only the tag | Undisclosed | Permission is one metadata word from the person who made it. Nothing written about the data. A little better on the judge, thinner paper trail than ep_17 |
| Huge-SCNet, not used | MIT | `apache-2.0` tag; README is only the tag | Undisclosed, starting checkpoint undisclosed | If it started from someone else's weights, the tag may not be theirs to give. We can't tell |
| SCNet XL IHF, not used | MIT | General "same answer" only; three specific questions unanswered | MUSDB18 | Same dataset problem as ep_17, weaker statement. Others say in the issues that they ship it; that's their conduct, not a grant |
| BS Conformer, not used | MIT | General statement only | MUSDB18-HQ | As SCNet XL IHF |

**Patent:** both Roformers and the Mel-Band sit in or near the band-split transformer family of US12542148B2. Whether SCNet does isn't something we read; its title and design differ. No patent attorney has read any of this. **Replacing a licence risk with an undisclosed-data risk isn't an improvement:** a tag on a README that says nothing else tells you less than ZFTurbo's written statement that names its MUSDB data, even though that names the problem.

**The notices stay.** `third_party/bs-roformer/` keeps every licence text, and NOTICE.md names each model, its author statement and its data. Nothing was removed.

## What's ours and what isn't

| Part | Whose |
|---|---|
| The trained numbers in every model | **Not ours.** Their makers', on the terms above |
| Model code in `src/djai/lean/bs_roformer/` | **Not ours.** ZFTurbo and lucidrains under MIT, notices kept, changes listed |
| The pipeline: chunking, per-stem choice, blend, sum rule, melody as remainder, tonal cut, de-echo, limits, the judge, this bench | **Ours** |

No code was rewritten to hide where it came from.

## Options not run

**Head-only fine-tune on our own stems** keeps someone else's backbone and retrains the output head. BUILD-REPORT estimated 15-30 GPU hours from measured step times and an assumed 30-60x GPU ratio; at the A5000's US$0.27/h that's about US$4-8 of compute. It could target exactly what EDM and metal fail on, if we had real stems of those genres to train on, and we hold none we may use. It also keeps the original weights' data caveat. **Not run: no paid training, by owner decision.**

**Our own separator** (`stems_own`, branch `claude/own-stems-20261105`) stays what `docs/OWN-STEMS-PLAN.md` on that branch says it is: about US$120, with an estimated 3% chance of the owner's bar on public data alone. No documented method gets there with no training at all: the best non-learned entry at SiSEC 2018 reached 2.30 dB on vocals against 7.16 for trained networks and 9.43 for the oracle (section 3.2 of the study on branch `claude/own-stems-20261105`); [Deep Audio Prior](https://arxiv.org/abs/1912.10292), which fits a fresh network to one mixture, scored -1.58 dB SDR on two-sound mixes; [a later prior design](https://arxiv.org/abs/2104.07161) scored 0.61 dB on drums from drum-and-piano mixes.
