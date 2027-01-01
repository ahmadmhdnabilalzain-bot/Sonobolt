# Free performance and notation data for the producer's patterns (1 January 2027)

The owner's wish: is there a site that gives the producer MIDI? Used only for patterns, never for tunes of known songs, and only with a
licence that lets a paid product use it. Refused: NC, ND, SA, unclear, and song files uploaded by users.

**How this was checked.** "Read" means the licence file or page itself was opened. "Search" means only the text a web search gave
back, which can be wrong; such a source is not used until its licence has been read.

| Source | Licence (how known) | What it gives | Taken? |
| --- | --- | --- | --- |
| [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove), Google Magenta, midionly 1.0.0 | CC BY 4.0 (**read**: the LICENSE file in the download) | 1,150 takes of 10 drummers on an e-kit to a click: timing, loudness, fills. Funk, rock, Latin, Afrobeat, hip-hop, pop and more; no club, house or Gulf music | **Taken**: 900 beat bars and 259 fill bars as numbers, `producer/groove_gmd.json`; credit in `credits.py` |
| [E-GMD](https://magenta.tensorflow.org/datasets/e-gmd) | CC BY 4.0 (search) | The same playing with many kits' audio | Not needed: the MIDI is GMD's, the audio is not used |
| [PDMX](https://arxiv.org/abs/2409.10831) (public-domain and CC0 scores) | Per file; about 12 % have conflicting licence notes; use the `no_license_conflict` subset and check each file's `license` (search) | Chord progressions and bass movement, mostly classical, folk and hymns | **Not yet**: licence to be read on the [Zenodo record](https://zenodo.org/records/15571083), which refused this address for too many requests. Worth little for club or Gulf bass; ask before spending on it |
| [4-way tabla stroke set](https://zenodo.org/record/7110248) | CC BY 3.0 or 4.0, two loaders disagree (search) | 1.25 hours of tabla accompaniment with stroke onsets: real keherwa and dadra feel | **Not yet**: licence to be read on the record (same refusal). The one Desi candidate |
| [Tabla solo set](https://zenodo.org/record/1267023) | CC BY-NC-ND (search) | Tintal solos | Refused: NC, ND |
| [SymbTr](https://github.com/MTG/SymbTr) (Turkish makam, usul) | CC BY-NC-SA 4.0 (search) | Scores with usul | Refused: NC, SA |
| [MaqamWorld iqa'at](https://ftp.maqamworld.com/en/iqaa.php) | No reuse terms found (search) | Dum and tak of each iqa' | Refused as data: unclear. A rhythm's strokes are common knowledge; `rhythms.py` writes them from several charts |
| [GrooveSteps patterns](https://huggingface.co/datasets/Janady07/groovesteps-drum-patterns) | CC0 claimed by an unknown uploader (search) | One-bar grids without timing | Refused: provenance unclear, and grids add nothing to our own patterns |
| [Lakh MIDI](https://colinraffel.com/projects/lmd/) | CC BY on the collection; the songs in it are others' (search) | Song files | Refused: rights of the songs |
| [MAESTRO](https://magenta.tensorflow.org/datasets/maestro) | CC BY-NC-SA 4.0 (search) | Classical piano | Refused: NC, SA; and tunes, not patterns |
| Commercial MIDI packs (Splice, Unison, Toontrack) | Paid | Latin and Afro grooves | Refused: nothing may cost money |

**Found nothing usable** for Afro house, amapiano, Khaleeji or Arabic iqa' as played MIDI with a clean licence. Those stay our own
written patterns (`rhythms.py`, `latin_patterns.py`, the styles), with feel taken from the nearest drummers in the Groove set.

**Not reachable from the build machine:** `magenta.tensorflow.org` (refused by our network), so the dataset's page with its own
citation wording was not read; the download at `storage.googleapis.com` was.
