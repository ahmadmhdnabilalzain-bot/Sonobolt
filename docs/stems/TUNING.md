# Stems: parameter tuning, pre-registered (16 November 2026)

Sonobolt (code name DJAI). DJAI-297: the owner asked for our system's parameters tuned to the optimum, with every number
measured by us. This page fixes the rule **before** the tuning run (`eval-scoreboard`) has produced any number. Code:
`tools/qa/stems_split.py` (the halves), `tools/stemlab/pod.py` (`STEMLAB_SET`, `variants`), `tools/stemtrain/tune.py`
(the search), `tools/qa/stems_scoreboard.py --split held-out` (the table). Tests: `tests/test_lean_stems_tune.py`,
`tests/test_lean_stems_scoreboard.py`, `tools/stemlab/test_stemlab.py`.

## The two halves

Every clip of the scoreboard (20 MUSDB18-HQ test windows, evaluation only, and one 30 s window of each of the 30
licence-safe tracks) belongs to one track, and each track to one half: **tune** or **held-out**. Rule
(`stems_split.assign`): within each (set, genre) group the tracks are ordered by sha256("sonobolt-stems-tune-20261116:"
+ track) and alternate held-out, tune, ...; groups are taken in sorted order, and a group of odd size makes the next
start on the other side. The halves are computed over the whole intended set, so a track that fails to download moves
no other track.

- **Choices see the tune half only**: pod.py's ranking (the combinations' top 3, the cascades' vocals, which model gets
  the overlap and chunk variants) and every parameter of `tune.py`.
- **The tuned configuration is reported on the held-out half only.** Its tune-half means are kept in `tune.json` for the
  record, marked as such; they are optimistic because many configurations were compared there.

Licence-safe tracks (15 tune, 15 held-out):

| Half | Tracks |
|---|---|
| tune | arteshtorm-out-of-control, opticalnoise-mirage, wainwright-death-of-ase, wainwright-hardcore-1, wainwright-trance-17, wainwright-under-the-over (EDM); jcmac-let-me-get-a-drink (hip-hop); albumdb-01, -03, -04, -07 (indie/folk); pick-a-side (other); van-klimen-cabeza-de-platino (pop); arteshtorm-dull-jungle (rock/metal); vasas-living-room-floor (world/funk) |
| held-out | arteshtorm-baussea, deadrobot-orion, deadrobot-web-crawler, pascoe-file-bomb, wainwright-fdt-y, wainwright-sizzle, wainwright-zopiclone (EDM); albumdb-02, -05, -06, -08, -09 (indie/folk); ten-letters-into-the-light (other); arteshtorm-mirage-or-quantum, arteshtorm-welcome-to-paradtise (rock/metal) |

MUSDB18-HQ test tracks (10 tune, 10 held-out; the three pop/ballad tracks are picked from the audio when the clips are
cut, so their sides follow from the rule then):

| Half | Tracks |
|---|---|
| tune | Girls Under Glass - We Feel Alright, PR - Oh No (EDM); Hollow Ground - Ill Fate, James Elder & Mark M Thompson - The English Actor (rock/metal); M.E.R.C. Music - Knockout (rap); The Sunshine Garcia Band - For I Am The Moon (reggae); Sambasevam Shanmugam - Kaathaadi, Enda Reilly - Cur An Long Ag Seol (world/funk); 2 of the 3 pop/ballad picks |
| held-out | PR - Happy Daze, Skelpolu - Resurrection (EDM); Timboz - Pony, We Fell From The Sky - Not You, Angels In Amplifiers - I'm Alright (rock/metal); Little Chicago's Finest - My Own, Side Effects Project - Sing With Me (rap); Arise - Run Run Run (reggae); Moosmusic - Big Dummy Shake (world/funk); 1 of the 3 pop/ballad picks |

## What is tuned

Candidates are only sources whose weights' licence allows a commercial product (`pod.eligible`: MIT or Apache as
recorded in `tools/stemlab/models.json`; "none found", GPL, share-alike and non-commercial are not candidates). Other
public models are still measured (`eval-competitors`) and set the bar for the Sonobolt names.

| Parameter | Values searched | Chosen by |
|---|---|---|
| Model per stem (vocals, drums, bass) | every eligible model, its cascade on the mix minus the best vocals (`casc:`), its variants | mean SDR on the tune half; the 4 best are combined |
| Ensemble weights | 0.1 grid, non-negative, summing to 1, over the 4 best | exact SDR from Gram statistics |
| Band-split crossovers | low from one source, high from another, at 150, 300, 600 or 2000 Hz | same |
| Per-band weights | each of 5 bands (edges 150/300/600/2000 Hz) its own 0.1-grid weights | per-band error, then exact SDR |
| Chunk and overlap | `num_overlap` 4 and 8, and twice the chunk (Roformers), for the best eligible model of each stem (`var-ov4`, `var-ov8`, `var-ck2`) | they enter as candidates |
| Melody remainder clean-up | melody = mix - vocals - drums - bass (the four sum to the mix, as in the product); drums clean-up `tonal_cut` beta off/1/2/4 x `deecho` off/6/12 dB | mean of drums and melody SDR on the tune half |

Not tuned, and why: the separation models' own weights (that is the fine-tune, `train-drums`); per-genre routing (the
owner ruled out a pick-the-best-model-per-genre copy, DJAI-241); `tonal_cut`'s band (250-2000 Hz) and frame count.

## Naming and honesty

- Every number in the tables is measured by us, with our harness, on our clips. No published score is copied.
- The tuned configuration (which models, weights, crossovers, overlaps, clean-up) is ours; the pretrained models it
  combines remain their authors' work and are named as its bases (licences and notices in `third_party/`).
- A row is called **Sonobolt Vocals / Drums / Bass / Melody** only if it is our tuned configuration or our fine-tuned
  head **and** its paired SDR difference to the best public row on the same held-out clips has a 95 % track-bootstrap
  interval above zero (DJAI-241). Choosing that best public row on the same clips favours the public side.
- SDR is a measurement on these clips, not a probability and not a listening verdict; the owner's ears decide use
  (DJAI-275).
