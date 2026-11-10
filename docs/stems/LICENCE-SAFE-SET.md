# Licence-safe test set for stems scoring and judge calibration

Decision DJAI-212 (9 November 2026): the owner's rule is "safe 100% legally". MUSDB18 is research-only, so no stems
scoring or calibration may use it. This page records which test music qualified instead, what was rejected, and
exactly how small the result is. Researched on 9 November 2026 from primary sources (the host's own licence field,
licence file or deed). Where a site could not be read, the set is treated as **not verified** and is not used.

**Rule for "qualifies".** The licence must say commercial use is allowed: CC0, or CC BY (3.0 or 4.0). CC BY-NC,
ND, "academic only", "research only", "education only" and "personal use" do not qualify. CC BY-SA is recorded
separately and is not counted (share-alike is a separate question). Uploader-set labels on Zenodo and the Internet
Archive are not trusted by themselves: four Zenodo records carry a CC BY label over MUSDB-derived or NC material
(see the table).

## Result in one paragraph

**30 tracks qualify and are usable, not the 50 asked for.** 17 have vocals and 13 are instrumental. Genres: indie
rock/folk 9 (one album), electronic/EDM/house/trance/drum and bass/jungle/hardcore 15, dubstep/reggae 1, funk/neo-soul
1, Spanish pop/electronic 1, two unstated band songs, and 1 hip-hop/pop song whose genre was not checked by ear.
**No Arabic or world-music multitrack and no trap/808 song with true stems qualified.** Rock/metal is thin: one
rock-leaning EDM-tool track and one orchestral-metal-leaning track, no live metal. 16 of the 30 tracks are MP3 or Ogg
stems (lossy). What this means for accuracy is in [JUDGE-CALIBRATION.md](JUDGE-CALIBRATION.md) and the limits section
below.

## Sources checked

| Source | Verdict | Licence evidence and reason | Link |
|---|---|---|---|
| **AlbumDB** (10-song indie album, Zenodo) | **Accept**: 9 songs used | Zenodo licence field CC BY 4.0. Mono stems, 13 to 35 per song, mixed-bus stems, 16-bit 44.1 kHz WAV. Song 10 has no drums and is not used. The stems do not null against the stereo masters (best-fit residual about -8 to -10 dB re the master), so the sum of stems is the reference. | https://zenodo.org/records/19683001 |
| **Internet Archive stem packs** (Pick A Side, Vasas, Van Klimen, Ten Letters, Arteshtorm x5, Pascoe, Wainwright x7) | **Accept**: 18 tracks used | Uploader-set licence in the item metadata, read again at download time; the uploader is the artist, band or label except the Wainwright account (the account name is the author's, no separate statement). Pick A Side carries `license.txt` and `attribution.txt` with the grant. | per track in `third_party/licence-safe-music/NOTICE.md` |
| **Freesound stem kits** (Opticalnoise "Mirage", deadrobotmusic "Orion" and "Web Crawler", J.C.MAC) | **Accept**: 4 tracks used | Licence read from the creativecommons.org link on each sound page. Only the 128 kbps previews can be fetched without a login, so these are MP3. | per track in the NOTICE |
| URMP (Dryad/Zenodo mirror) | Licence accepts (CC0), **not used** | Classical chamber music, no vocals, drums or bass; a 12 GB tarball with video. Out of scope for a drums/bass/vocals judge. | https://zenodo.org/records/5034983 |
| ChoraleBricks, KRAISLER | Licence accepts (CC BY 4.0), **not used** | Wind and brass chorales; piano and violin duets. No drums, bass or vocals. Downloaded and left out of the index. | https://zenodo.org/records/20849469 , https://zenodo.org/records/21082251 |
| GuitarSet, VocalSet | Licence accepts (CC BY 4.0), **not used** | Solo guitar; solo voice exercises. Not stem sets. | https://zenodo.org/records/3371780 , https://zenodo.org/records/1442513 |
| **ccMixter** | Licence accepts for 76 candidate songs (CC BY 2.5 / 3.0) and 1 CC0, **not used: not downloadable** | The file host answered every scripted download with HTTP 403 and its `robots.txt` disallows `/api/`. Nothing was bypassed. 77 songs have a mix plus at least two stems (keyword genre buckets: pop/vocal 37, electronic 30, rock 25, jazz/funk 20, hip-hop 13, "world" 6, Arabic 0). Stems are mostly MP3 "samples" that have not been shown to sum to the mix. `candidates.tsv` is kept outside Git. If the owner downloads them by hand in a browser, they can be added. | https://ccmixter.org/query-api |
| ccMixter CC BY-SA sets, MedleyDB Sample, The Spheres, SynthSOD, ChoralSynth, Freischuetz Digital Multitrack, BASS-dB | **SA, not counted** | CC BY-SA 4.0 (or SA only). Not used. | e.g. https://zenodo.org/records/1438309 |
| **Slakh2100**, BabySlakh | **Reject** | Audio is CC BY 4.0 but synthetic (MIDI rendered), no vocals, and it renders Lakh MIDI whose compositions are scraped and not separately licensed. | https://zenodo.org/records/4599666 |
| Cadenza CAD1 task 1 | **Reject** | Labelled CC BY 4.0 but the archive is `cadenza_cad1_task1_core_musdb18hq`: it carries MUSDB18-HQ's terms. | https://zenodo.org/records/13285384 |
| MUSDB-XL-train, SiSEC18 7 s excerpts, SMD-synth, HHDS | **Reject** | Zenodo says CC BY 4.0, but the content is derived from MUSDB18, Saarland (NC-SA) or DSD100/Mixing Secrets. The label is wrong. | Zenodo records |
| **MUSDB18 / MUSDB18-HQ** | **Reject** | Zenodo `other-nc`; "tracks can only be used for academic purposes". 150 tracks. | https://zenodo.org/records/3338373 |
| MedleyDB 1.0 / 2.0, MDB-Drums | **Reject** | CC BY-NC-SA 4.0; non-commercial research use only. | Zenodo (MedleyDB records) |
| MoisesDB | **Reject** | README: CC BY-NC-SA 4.0. | https://github.com/moises-ai/moises-db |
| DSD100 | **Reject** | No grant; defers to the Cambridge-MT library. | https://sigsep.github.io/datasets/dsd100.html |
| Cambridge-MT "Mixing Secrets" | **Reject (unverified)** | The terms page is behind a bot challenge and was not read; the library is understood to be for education. Not used. | https://cambridge-mt.com |
| Open Multitrack Testbed (QMUL) | **Unverified, not used** | Site returned 403/502. The AES paper says each track carries its own licence, including NC. | https://multitrack.eecs.qmul.ac.uk |
| Saraga Audiovisual, JazzSAMBA | **Ambiguous, not used** | Saraga: CC BY 4.0 field plus "made available for research purposes". JazzSAMBA: empty licence field, MIT-style text without the right to sell, jazz standards (composition rights). | https://zenodo.org/records/17405610 |
| Dagstuhl ChoirSet, ESMUC Choir, Choral Singing Dataset, Cantoria, TRIOS, Saarland MD, ENST-Drums, IDMT-SMT-Drums, MedleyVox | **Reject** | CC BY-NC, NC-SA or NC-ND. | Zenodo records |
| EnsembleSet, MedleyDB audio, URMP via Rochester | **Gated** | Login, request form or "academic purposes only". | Zenodo records |
| CocoChorales, AAM (Artificial Audio Multitracks) | Licence accepts (CC BY 4.0), **not used** | Synthetic, no vocals (CocoChorales 16 kHz; AAM 209 GB). | https://magenta.tensorflow.org/datasets/cocochorales |
| Archive.org multitracks labelled CC0 or CC BY by non-owners (Earth Wind & Fire, Bee Gees, Madonna, Queen, Static-X, Fort Minor, Eiffel 65 and others) | **Reject** | Famous commercial multitracks tagged CC0 by third parties. The label is not the rights holder's. | archive.org metadata |
| Adam Fielding "Are You With Me", WangleLine stems, Silverman Sound "Womp" | **Reject** | Description says CC BY-NC-SA while the tag says by/3.0; extra no-resale restriction on CC BY; stems only with the paid licence. | archive.org / itch.io / silvermansound.com |
| Freesound, Wikimedia Commons loops (Loop Cult trap, 808 one-shots, Arabic percussion, oud, rock loops) | Licence accepts (CC0), **not used for calibration** | Single loops from different uploaders, not songs. Downloaded as "constructed kits" and left out so that every track is a real multitrack. They would be the way to add trap/808 and Arabic percussion if wanted. | Freesound pages |
| Mesostic (3 songs), NotMeat2020 (5), Falcon remix kit (5), We Are Not Sick | Licence accepts, **not used** | Stems are numbered or generic ("Stems-1", "Bus 1", "Greek Life1.L"), so their role (drums, bass, vocals) cannot be assigned without listening. | Commons / Freesound / archive.org |
| Other deadrobotmusic kits (9) and other Freesound kits | Licence accepts (CC0), **not used** | 7 to 19 s loops, shorter than a 30 s window. | Freesound pages |
| Free Music Archive, Jamendo, Wikimedia Commons music, Bandcamp | Nothing usable | Full mixes only, or SA/NC, or an email address needed for a free download. | |

## The chosen set (30 tracks)

Counts: 20 train / 10 test by a hash of the id, fixed before any number was computed. 17 tracks with vocals, 13
without. Windows: up to three non-overlapping 30 s windows per track. Per-file sha256 and the role of every file are
in `tools/qa/stembench/licence_safe_index.json`; attributions are in `third_party/licence-safe-music/NOTICE.md`.

| Track id | Author | Licence | Genre (as the source states it) | Vocals | Codec | Length | Stems | Split |
|---|---|---|---|---|---|---|---|---|
| `pick-a-side` | Eric Snydr (Vermin Industries LLC) | CC-BY-4.0 | unstated (band: vocals, drums, bass, guitar, keys, strings) | yes | wav | 334 s | 10 | train |
| `vasas-living-room-floor` | Mike Vasas | CC-BY-3.0 | funk / neo-soul (live-played) | yes | wav | 265 s | 12 | train |
| `van-klimen-cabeza-de-platino` | Van Klimen | CC-BY-4.0 | Spanish-language pop / electronic | yes | wav | 142 s | 10 | test |
| `ten-letters-into-the-light` | Ten Letters | CC0-1.0 | unstated (band + female vocal, cello, flute, sax) | yes | wav | 210 s | 6 | train |
| `opticalnoise-mirage` | opticalnoisee | CC-BY-4.0 | electronic (not verified by ear) | yes | mp3 | 231 s | 5 | test |
| `deadrobot-orion` | deadrobotmusic | CC0-1.0 | EDM / dance (author tags: edm, dance, lofi) | yes | mp3 | 60 s | 11 | train |
| `deadrobot-web-crawler` | deadrobotmusic | CC0-1.0 | drum and bass / EDM | yes | mp3 | 41 s | 9 | train |
| `jcmac-let-me-get-a-drink` | J.C.MAC | CC-BY-4.0 | hip-hop / pop (not verified by ear) | yes | mp3 | 38 s | 10 | test |
| `pascoe-file-bomb` | Richard Pascoe | CC0-1.0 | dubstep / reggae (sub bass) | no | wav | 220 s | 16 | train |
| `wainwright-under-the-over` | A. R. Wainwright | CC0-1.0 | house | no | mp3 | 320 s | 7 | test |
| `wainwright-hardcore-1` | A. R. Wainwright | CC-BY-3.0 | hardcore (160 BPM) | no | mp3 | 339 s | 5 | train |
| `wainwright-death-of-ase` | A. R. Wainwright | CC-BY-3.0 | drum and bass | no | mp3 | 156 s | 5 | test |
| `wainwright-trance-17` | A. R. Wainwright | CC0-1.0 | trance | no | mp3 | 317 s | 5 | train |
| `wainwright-zopiclone` | A. R. Wainwright | CC0-1.0 | electronic | no | mp3 | 295 s | 6 | train |
| `wainwright-sizzle` | A. R. Wainwright | CC0-1.0 | electronic | no | mp3 | 414 s | 5 | train |
| `wainwright-fdt-y` | A. R. Wainwright | CC-BY-3.0 | electronic | no | mp3 | 384 s | 5 | test |
| `arteshtorm-out-of-control` | Arteshtorm | CC-BY-4.0 | drum and bass / jungle (163 BPM) | no | ogg | 171 s | 24 | train |
| `arteshtorm-welcome-to-paradtise` | Arteshtorm | CC-BY-4.0 | rock / metal-leaning (193 BPM, distortion guitar); no bass stem | no | ogg | 153 s | 12 | train |
| `arteshtorm-dull-jungle` | Arteshtorm | CC-BY-4.0 | jungle with distortion guitar and orchestra | no | ogg | 210 s | 9 | train |
| `arteshtorm-mirage-or-quantum` | Arteshtorm | CC-BY-4.0 | orchestral / metal chords with 808 | no | ogg | 167 s | 22 | test |
| `arteshtorm-baussea` | Arteshtorm | CC-BY-4.0 | EDM | no | ogg | 177 s | 15 | train |
| `albumdb-01` to `albumdb-09` (9 songs) | McKenzie, Moliner Juanpere, Wright | CC-BY-4.0 | indie rock / folk (lead and backing vocals) | yes | wav | 114 to 282 s | 23 to 35 | train 6 / test 3 (01, 02, 06) |

Genres are the sources' own words or file names; **nobody listened to these tracks** for this page.

## Arabic pop and trap/808: nothing qualifies today (searched 10 November 2026)

The UAE launch needs a stems test that includes Arabic pop (khaleeji or Egyptian) and trap/808. A second search for
CC0 or CC BY full songs with true stems in those two genres found **no qualifying source**. Nothing was downloaded.

| Genre | Closest finds | Why they do not qualify |
|---|---|---|
| Arabic pop | Remix <-> Culture "Zalazil / Tanfis II" (Arab traditional: oud, qanun, darbouka, vocals) | CC BY-NC-SA 4.0, and the page says to ask for a licence for commercial use. Traditional, not pop; hundreds of loops and one-shots. The best lead for a written commercial licence. |
| Arabic pop | Two Freesound CC0 Arabic vocal hits | A 6 s processed vocal and a 3 s syllable slice. Not songs. |
| Trap / 808 | WaivOps HH-TRP, Zenodo 15734094, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/) | About 15,000 generated trap and drill drum loops, 22 GB. Drums only: no 808 bass, no vocals, not songs. Built from third-party kits whose licences were not checked. |
| Trap / 808 | "Trap Pack (CC-BY)" by Of Far Different Nature, itch.io | Three bass-heavy instrumental loops; stems not listed. |
| Trap / 808 | Arteshtorm "Mirage or quantum? B-Side" (already in the set) | Has 808 stems at 140 BPM but is orchestral/dubstep, instrumental, and built from a commercial sample pack. |
| both | ccMixter (13 hip-hop-tagged CC BY songs, no Arabic) | The file host blocks scripted downloads; a person could fetch them in a browser. |

Rejected on licence: every stem set found under NC or ND terms, and archive.org "multitrack" items labelled CC0 or CC
BY by people who are not the artists (famous commercial recordings). CC BY-SA items exist (several rap stem packs on
archive.org with no creator named) and are not counted.

What would close the gap, in order of certainty:
1. **Commission stems** from a khaleeji or Egyptian pop producer and a trap producer and rapper, as work-for-hire or an
   exclusive licence that covers the master, the composition and the stems, use inside a paid DJ-mix product, and
   machine analysis. Only this route settles composition rights, sample clearance and the artists' identity.
2. **Ask Remix <-> Culture for a written commercial licence** for their Arab-traditional stems (not pop).
3. **License from a Gulf or Egyptian label or a stems library** with written terms that allow derivative DJ mixes.
4. **Ask CC BY artists** (ccMixter hip-hop, Bandcamp) to confirm a commercial grant and supply stems.

## Limits that follow

- **Few tracks, few artists.** 9 of the 30 are one band on one album, 7 are one electronic producer's account, 5 are
  one producer's FL Studio exports. Results describe these artists' mixing habits more than "the genre".
- **No Arabic/world and no trap/808 song.** The judge was not calibrated on them. Sub-bass behaviour comes from the
  dubstep/reggae track, the EDM tracks and the orchestral-metal track with an 808, not from trap.
- **Reference mix = sum of stems, not the released master.** Stems come from DAW exports that often do not sum to the
  master; real separators work on the master. A calibration on summed stems is cleaner than real use.
- **16 tracks are lossy** (MP3 or Ogg stems summed), which adds codec noise to the chance level.
- **Role assignment is by file name** (for example, AlbumDB percussion counts as drums). Nobody checked each role by ear.
- **Rights are only as good as the uploader's claim.** The stems are licensed; the underlying compositions are
  assumed to be the uploader's own. Three are not certain: Wainwright's account is not a named author, "Death of Ase"
  is Grieg's public-domain piece in an arrangement, and FL Studio and sample-pack producers may use third-party
  samples inside their stems. Attribution is carried for CC BY works in `third_party/licence-safe-music/NOTICE.md`.
- **The separators' weights are a different question** (some were trained on MUSDB). That is recorded in
  `third_party/*/NOTICE.md` and is outside this change.
