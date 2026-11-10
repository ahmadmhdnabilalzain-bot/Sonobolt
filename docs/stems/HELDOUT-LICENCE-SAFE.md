# Stem recipes on licence-safe tracks: launch against cascade (held-out, partial)

DJAI-212 replaced the MUSDB18 held-out check (PROGRESS.md, 9 November: 10 test clips, cascade over launch by +0.09 on
the judge) with CC0 and CC BY tracks. Tool: `tools/qa/stems_heldout.py OUT_DIR` (CPU, the real `stems_local.separate`
with its clean-up, judge `ears.stemcheck` without word timings, global SDR in dB, melody against bass + other). Clips:
every 8th track of `licence_safe_index.json` in id order, cut to the 20 s window whose quietest true stem is loudest:
`albumdb-01-extraordinary`, `albumdb-09-great-british-summer`, `jcmac-let-me-get-a-drink`, `wainwright-fdt-y`. The
reference mix is the sum of the stems. No recipe was chosen on these tracks.

## What ran, and what did not

**3 of 4 clips are complete (all six arms). Clip 4 (`wainwright-fdt-y`, instrumental house) was stopped after one
arm, on 10 November, because the laptop was overloaded; it will run later on trimmed 20 s windows only.** Nothing was
run on RunPod and nothing was spent. No speed figures were taken (the CPU was shared with the calibration jobs, so
they would not mean anything).

**Only two of the three clips can be read for SDR.** On `jcmac`, drums SDR is -4.2 dB and vocals SDR -0.2 dB for every
recipe alike. The role rules (file names) gave that song one file as "drums" and one take as "vocals", which cannot be
the whole drum kit or the whole vocal, so those two SDRs say nothing about the models. Its melody and bass SDR and the
judge scores are still usable. The two AlbumDB clips are one album by one band.

**Where clip 4 comes from (checked 10 November 2026).** `wainwright-fdt-y` is the Internet Archive item
`andrewrichardwainwright_hotmail_Mix_20170420` ("FDT Y stems", uploader andrewrichardwainwright@hotmail.co.uk,
licence URL http://creativecommons.org/licenses/by/3.0/, description "Funky EDM stems ... 140bpm, all uses
permitted"), read from https://archive.org/metadata/andrewrichardwainwright_hotmail_Mix_20170420. The five stems the
index uses are the item's original VBR MP3s, about 6 MB each, 30.4 MB in all:
`https://archive.org/download/andrewrichardwainwright_hotmail_Mix_20170420/stem%20bass.mp3`, and the same with
`stem%20combi%201.mp3`, `stem%20combi%202.mp3`, `stem%20drums.mp3`, `stem%20keys.mp3` (the item's `mix.mp3` is the
master and is not used; its Ogg and PNG files are archive.org's derivatives). The index pins each file's sha256;
archive.org publishes MD5 and SHA-1 only, so the match is checked after download. The cloud session cannot reach
archive.org; `python tools/qa/stembench/licence_safe_fetch.py fetch ROOT --tracks wainwright-fdt-y` fetches and
checks them on any machine that can (a RunPod pod, a GitHub runner, the owner's PC). The source calls it "Funky EDM",
140 BPM; the index says "electronic" and this page said "house": nobody has listened.

## Results (mean of the 3 complete clips; judge out of 10, SDR in dB)

| Recipe | Judge | Drums | Vocals | Melody | Bass |
|---|---|---|---|---|---|
| launch (4 Nov) | 8.20 | 6.73 | 9.24 | 11.41 | 11.85 |
| **cascade (current default)** | 8.67 | 6.83 | 9.47 | 11.55 | 11.85 |
| cascade with Revive vocals | 8.80 | 6.84 | 10.77 | 11.95 | 11.85 |
| SYH vocals, drums on the plain mix | 8.70 | 6.73 | 9.47 | 11.46 | 11.85 |
| Revive vocals, drums on the plain mix | 8.93 | 6.73 | 10.77 | 11.85 | 11.85 |
| SYH plain, with launch's 25% vocal blend | 8.23 | 6.73 | 9.40 | 11.43 | 11.85 |

Paired against launch (mean difference, standard error over clips, clips better): cascade judge +0.47 (SE 0.48, 2 of
3), drums +0.10 (SE 0.06, 3 of 3), vocals +0.23 (SE 0.07, 3 of 3), melody +0.14 (SE 0.07, 3 of 3). Per clip, judge
launch against cascade: `albumdb-01` 8.5 / 8.3, `albumdb-09` 8.4 / 8.6, `jcmac` 7.7 / 9.1. Revive vocals gain +1.5 dB
on vocals over launch, but its weights state no licence (FINETUNE-PLAN).

## What this does and does not show

- **No winner is claimed.** Three clips, two of them one album: the judge difference is not resolved (SE about as big as
  the effect), and the SDR differences, though all in the cascade's favour, are 0.1 to 0.2 dB.
- It points the same way as the MUSDB check (cascade at or above launch), on different music, and the 25% vocal blend
  again does not help (judge +0.03 over launch).
- Not covered: Arabic or trap material (none qualifies, LICENCE-SAFE-SET.md), instrumental house (clip 4), lossy stems
  other than `jcmac`'s MP3.
- **Follow-up:** run clip 4 and four more tracks of the 30, as trimmed 20 s windows, on RunPod Secure, and re-state
  the table at n = 8. The MUSDB-based `docs/PROGRESS.md` entry of 9 November is historical and still names MUSDB.
