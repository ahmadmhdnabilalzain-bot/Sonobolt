# Producer: credits, licences and set-up of the recorded sounds

Implemented and tested without a network. Nothing here is legal advice.

## Credits
- `producer/credits.py`: `credits(score)` gives one line for each maker owed by the sounds the score really plays: the credit as
  the pack's manifest has it (title and maker), the source page, the licence's address, what was changed, and the sounds.
  CC0, public-domain and made sounds owe nothing; the song's own parts and chops are not listed.
- It raises for a sound whose files cannot be told, so a render with one stops.
- The render's report carries `credits`; a run's folder has `turns/NN/mix.credits.txt` beside each render and `CREDITS.txt`
  beside `remix.flac` (the best score's).
- Test over the whole registry: every sound is either made by one of our three synth files, or has its files listed with an
  allowed licence, and every CC-BY file its credit.
- Owed today by four packs: `inst_salamander` (CC BY 3.0, `piano.grand`), `inst_wurli` (CC BY 3.0, `epiano.wurli`),
  `inst_rhodes` (CC BY 4.0, `epiano.rhodes`), `inst_choir` (CC BY 4.0, `choir.ah`, two files). None of them is in `CORE_PACKS`.

**Not done:** whoever hands the remix to a customer (site, download) must carry `CREDITS.txt` with it; nothing outside the
producer reads it yet.

## Licences, checked again (1 January 2027)
Read: the licence file at the root of each source repository, at the pinned commit (for the two release-file sources, the
repository as it stood). Also the readme and text notes of the drum sources for restrictive words. Not read: every sample's own
history.

| Source (github.com/...) | Packs | Licence file says |
|---|---|---|
| sgossner/VCSL | `hits-vcsl`, `inst_upright`, `inst_tranh`, `inst_mallets`, `inst_vcsl_keys` | CC0 1.0 |
| sgossner/VSCO-2-CE | `inst_strings`, `inst_strings_short`, `inst_winds`, `inst_brass` | CC0 1.0 (its readme also asks for credit and not to sell the samples as samples) |
| sfzinstruments/karoryfer.{big-rusty-drums, swirly-drums, black-and-blue-basses, black-and-green-guitars, meatbass, shinyguitar} | `hits-big-rusty`, `hits-swirly`, `inst_bbbass`, `inst_blackgreen`, `inst_meatbass`, `inst_shiny` | CC0 1.0 |
| sfzinstruments/{body_percussion, aliexpress-erhu, hungarian_zither} | `hits-body`, `inst_erhu`, `inst_zither` | CC0 1.0 |
| freepats/{world-percussion, button-accordion-HN, bagpipe, spanish-classical-guitar} | `hits-freepats`, `inst_accordion`, `inst_bagpipe`, `inst_classical` | CC0 1.0 (world-percussion's claves and conga come from VCSL; its picture is CC BY and is not fetched) |
| BillyDM/meadowlark-factory-library | `hits-meadowlark` | CC0 1.0 |
| Faderhaus-vst/soundpacks | `hits-faderhaus` | CC0 1.0 |
| sonic-pi-net/sonic-pi | `hits-sonic-pi` | `LICENSE.md`: every bundled sample CC0 1.0 (the program itself is AGPL and is not taken) |
| sfzinstruments/jlearman.jRhodes3d | `inst_rhodes` | samples CC BY 4.0 |
| sfzinstruments/SalamanderGrandPiano | `inst_salamander` | CC BY 3.0 |
| sfzinstruments/GregSullivan.E-Pianos | `inst_wurli` | CC BY 3.0 |
| thepok/epic-choir | `inst_choir` | CC BY 4.0 |

No NC, ND, SA or "no redistribution" was found. Nothing was taken out. One thing is weaker than the rest, for the lead to
decide (the other, VocalSet, was read at its source once zenodo.org was allowed):

1. **VocalSet (the choir's recordings): settled.** [Zenodo record 1442513](https://zenodo.org/records/1442513), the one the
   choir's credit line names, gives its licence as `cc-by-4.0`, access open (read through Zenodo's API, 1 January 2027).
2. **Sonic Pi's tabla** (`hit.tabla_*`): CC0 by Sonic Pi's word; its links to the original Freesound pages (user `dio_333`) are
   marked deprecated, so the maker's own statement cannot be read. The DJ's drum box left Sonic Pi out for the like reason
   (`docs/SOUND-SOURCES-20261228.md`). Taking the five `tabla_*` sounds out is a change to `hits.json` and its pack list.

## Fetch and set-up
    python -m djai.lean.producer.packs fetch          # CORE_PACKS, about 500 MB
    python -m djai.lean.producer.packs fetch all      # every pack, about 1.2 GB (the choir downloads about 175 MB to keep 3)
    python -m djai.lean.producer.packs fetch NAME ... # those

- Pinned by SHA-256 as before. A broken fetch goes on: what is here and right is not asked for again; a ZIP is downloaded again
  while any file of it is missing.
- Without a network it says how many files are still to come and to run it again; no traceback. Tries wait 1, 2, 4 s.
- `tools/ops/setup_env.sh` fetches only when `DJAI_PRODUCER_PACKS` is set (`core`, `all`, or names with commas). **A machine
  that should remix needs it set**, or a fetch by hand.
- A score naming a recorded sound that is not here is refused with the pack to fetch and the nearest made sound
  (`score.made_instead`; the table is a judgement by kind of instrument, not by ear).
- `CORE_PACKS` has no recorded drums (the `hits-*` packs, 80 MB); the made drums cover a machine without them.

## Changed outside this part
`score.py` (the refusal's words), `render.py` (one report key), `agent.py` (the two credit files), `packs.py` (default, offline
message, backoff), `__main__.py` (one message), `tools/ops/setup_env.sh`. Two tests of other builders: the renderer's
stand-ins are now "own synth" (a sound of unknown licence no longer renders), and the basses' crossfade test looks at made
basses only.

The sound yardstick's list of allowed differences gained one name (`strings.pizz`, peak). The yardstick's "early" and the
choir's pitch are settled in the sound, not allowed (`20270101-producer-instruments.md`); its "late" lines for my instruments
are no longer needed. `DJAI_PRODUCER_PACKS` in `setup_env.sh` is here too; the lead has given that to the join's session.

**Failing after this work, each failing before it in the joined branch too** (1 January, join at `bcc45db3`):
- `test_lean_producer_checks.py::test_no_style_no_balance`: expects no balance for "house", whose style file now gives one.
- `test_lean_producer_sound_yardstick.py`: `stab.saw` sounds 49 dB under its peak before its start; and the table lacks
  `buzuq.risha`, `choir.ah`, `lead.pluck`, `mizmar.reed`, `stab.saw`: run `python -m djai.lean.producer.yardstick write`
  with every pack fetched.

## Sound files that joined later

`credits.sources` also knows the kits (`kit.*`), the Latin percussion (`latin.*`), the keys (`keys.*`) and the racks
(`rack.*`, which owe what their layers owe). A new sound file needs no edit here: give it
`files_of(name) -> [(pack, file)]`, or None for a name it has no recordings for. A new recorded sound of notes also needs
its made stand-in in `score.MADE_INSTEAD`; the credits tests name any that is missing.

**Since then (train 3):** `setup_env.sh` turns fetching by need on and no longer fetches the instrument packs;
`DJAI_PRODUCER_PACKS=core` means the drum hits. See "Fetch by need" in the instruments page.
