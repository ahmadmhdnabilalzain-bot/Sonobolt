# Producer, part "hits": recorded and sampled one-shots (1 January 2027)

Branch `claude/producer-hits-20270101`. Status: **implemented**, unit-tested, files fetched and **measured**; nothing is
**accepted by ear** (nobody has heard any of it).

## What it does
- `producer/packs.py`: fetch, pin by SHA-256, verify, licence and credit record; folder `DJAI_PRODUCER_SOUNDS`, default
  `~/.cache/djai/producer_sounds`. `python -m djai.lean.producer.packs fetch|verify|list|pin`. A pack is a manifest
  `pack_<name>.json` beside the module (other builders add their own); a file may be a member of a ZIP (`x.zip!a.wav`).
- `producer/sounds_hits.py` with `hits.json`: 106 "drum" sounds `hit.<name>` (velocity layers, takes in turn, `tune`,
  `decay`, deterministic). Sources, counts per role, how they were chosen and the gaps: `docs/SOUND-LIBRARY.md`, last section.

## For the lead
- The machine that makes remixes must run `packs fetch` once (set-up script or image); until then these sounds are not
  ready and are left out of the manual.
- The registry's manual spends about 18,200 characters on the 106 sounds. `sounds_hits.compact(sound_registry.manual())`
  puts one line a family in their place, with eleven told in full: about 4,000 characters (measured with all files
  present). `sounds_hits.line(name)` returns one sound's whole line. The brief has to call these; by itself nothing changes.
- A score's `hits` semitones are applied by the renderer (the lead's word); these sounds ignore `Event.pitch`.
- Gaps in Arabic and Gulf percussion: ask the owner's environment to open `freesound.org` and `cdn.freesound.org`.
  The ids to take are listed in `docs/SOUND-LIBRARY.md`. Previews are lossy OGG; originals need a login.
- `packs` opens the network only in `fetch` and `pin`; it reads the proxy settings of the environment.

## Choices I made
- Electronic one-shots synthesised by their maker are included (the brief asks for club drums); their words say
  "synthesised", recorded ones "recorded", Sonic Pi's "sampled". `sounds_drums` has its own made drums besides.
- Names are `hit.<name>` so they cannot collide with made drums.
- Every file is put at the same peak; an event's velocity sets loudness (velocity to the power 1.5) and picks the layer.
- Kicks and snares are folded to the middle.

## Fit for the grid and the mix (after the bass builder's yardstick)
`sounds_hits._load` cuts rumble, folds the bass to the middle and shortens quiet lead-ins; see the last section of
`docs/SOUND-LIBRARY.md`. Left on purpose: 22 sounds read late by a steepest-rise timer (claps, shakers, hand drums).

## How measured
`tests/test_lean_producer_hits.py` (no network, synthetic files). A fresh `packs fetch` of all 406 files and `verify`;
every sound rendered twice at four velocities and with `tune` and `decay` changed (same samples both times, finite, on
time). The selection was a one-off script over `sounds_hits.measure`; `hits.json` is its result.

## Limits
Words come from numbers, not ears. Release archives of one source could be withdrawn by their owner (the hashes stop
change, not removal). Licence reading is not legal advice.
