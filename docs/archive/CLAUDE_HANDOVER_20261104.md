# DJAI handover, 4 Nov 2026 (16:45 Dubai)

Handover for a new Claude Code session. **`main` is the source of truth** and is green. One
unmerged work-in-progress branch is described below.

## 1. Read first (in this order)
1. `AGENTS.md`: process rules (claude/ branches, PR plus green CI, no audio or credentials in git).
2. `docs/USER-REQUIREMENTS-LEDGER.md`: every user instruction. DJAI-049..078 are the current ones.
3. `docs/LEAN-PIPELINE.md`: how the engine works, module by module.
4. `docs/PRODUCER-BRAIN.md`: capability map, built / building / later.
5. `docs/STATUS-20261104.md`: what was measured on the 28-song set (critic 8.8/10, 1 blocking).
6. `docs/ANALYSIS-UPGRADE.md` and `docs/DAW-CORE.md`: analysis v2 and the DAW core.

## 2. What the product does now (all on `main`)
- **DJ-edit format (DJAI-069):** `[8-bar intro from stems] → chorus → verse 1 → mix chorus`. Mixing out happens in the last 8 bars of the mix chorus, and the handover lands exactly on that chorus's last bar (DJAI-076). Cuts land on the one; pickups are carried.
- **2-minute cap for DJ mixes (DJAI-075):** `djedit.plan_edit(max_play_s=120)` picks `full` → `verse_trim` → `skip_verse` → `mix_chorus_only`, preferring high-energy blocks.
- **Structure:**
  - `structure.py` uses LRCLIB synced lyrics aligned to Whisper, an ASR-only path for unknown songs, phrase snapping, chorus ends at the next section's downbeat, and optional imported section labels.
  - Measured on 16 songs with published labels: chorus start 91% exact, mix-chorus end 13/16 exact (16/16 within ±1 bar) automatically.
  - On the 10 unseen CC songs: chorus start and end both right on 19 of 28 runs.
- **Analysis:** Beat This! grid, weighted beat-1 vote, re-barring at phase shifts, energy model (Spearman 0.80 vs published values), Krumhansl key.
- **Mixing:**
  - bass-knob swap (DJAI-055) and tempo meet at the midpoint;
  - half/double-time blends, with entry/exit tempos;
  - key-clash rule: drums+bass bed and outgoing mids −4 dB;
  - intro ride, constant-energy overlap ride, post-handover seam ride;
  - echo-out plus a riser ending on the one;
  - tempo-locked fills, levelled for phone audibility.
- **Levels (DJAI-068):** songs peak at −3 dBTP and sit within 1 LU of each other; the master has a −3 dBTP brickwall.
- **Ears:** `djai.lean.ears` is the automatic critic, with confidence, phrase-start checks and calibration against the DJ's notes. `cli mix|set --revise N` runs the self-revision loop.
- **Set planner:** build-up / start_high / peak_end / low_end / peak_middle / descend shapes, energy rules, BPM gap ≤10 (half/double allowed).
- **Web app (`djai.lean.web`):**
  - the DJ preset uses djedit; full-songs preset (`web/fullsongs.py`);
  - every job is critiqued, and rejected mixes are held for review (admin endpoints);
  - pricing $50/h on the actual delivered length; 48 h download links.
- **DAW core (`djai.lean.daw`):** built and tested, but the live mixer has **not** been moved onto it yet.

## 3. Unmerged WIP branch: `claude/wip-no-drop-tempo-cuts-20261104`
It is pushed but has no PR. Its purpose: a client's songs must all play (DJAI-064).
- **Done there:**
  - **No-drop planner:** `setplan.plan_order` keeps every song and uses the fewest tempo cuts. It reports `transition`, `tempo_cuts` and `client_notes`.
  - **Tempo-cut transition:** `mix.plan(allow_cuts=True)` does a high-pass sweep plus echo-out/riser, then drops into incoming intro bar 4 on the one.
  - **Web client note:** `web/jobs.py` adds the note to the job result.
  - **`cli.align_stems`:** local HTDemucs stems from MP3 inputs are **1105 samples (25 ms) late**. This was the real cause of the flams on songs 31–40; MVSEP stems are aligned.
  - **Phase-based beat alignment** (±100 ms cap), intro level match on stereo power, riser preset retry, a stacked-effects guard, and the seam ride after cuts.
- **Not done:**
  - Run `python -m djai.lean.ears out/new10_v3 --work tracks` and iterate. The v2 render scored 8.5 with 4 blocking: level after the cuts, a 39→31 flam, and a loud fill after a cut.
  - Fix 4 web tests that still assume the old drop rule:
    - `test_lean_web::test_songs_refused_in_pipeline_are_reported`
    - `test_lean_web::test_job_fails_cleanly_when_nothing_blends`
    - `test_lean_web_business::test_failed_job_uploads_expire_and_invoice_is_voided`
    - `test_lean_web_business::test_void_invoice_is_not_finalized`

    Make jobs fail another way, e.g. a corrupt upload.
  - Then open a PR from the branch (merge `main` first).

## 4. Next steps, by priority
1. Finish and merge the WIP branch above.
2. Re-render the 10-song CC set (all 10 must play) and the 28-song set; confirm the critic shows no blocking findings.
3. Remaining structure failures:
   - 37's final whoa-oh chorus;
   - 40's fragmentary last chorus;
   - 34, 33 and 38 starts off by 1–2 bars;
   - the 06 breakdown counted as a chorus;
   - chorus tails on 06, 11, 21, 24 and 28.

   See the agent notes in §7.
4. Key clashes: 23/27 joints in the 28-song set clash. Consider pitch shifting (key matching) or stricter key weighting in the planner.
5. Move the live mixer onto `daw/`. Then the later items: genre remix MVP (`docs/REMIX-RESEARCH.md`), wordplay, scratches, clean mix (hidden in pricing until built).
6. Hosting only when the user says the app is ready (DJAI-060).

## 5. Environment and data (what is NOT in git)
The previous session ran in an ephemeral cloud container (2 CPU, 7 GB RAM). **Its work data is lost with that container.** Regenerate as follows.
- **Inputs:** the 30 user songs are in the private draft release `djai-private-playlist24-inputs-20261015` (release id 414007390; manifest `playlist24-inputs.json`). Download them to `work/inputs/NN.mp3`.
- **Stems:**
  - MVSEP BS-RoFormer SW 6-stem (paid API; key in the repo secret `MVSEP_API_KEY`; client `djai.lean.web.mvsep` with a cost guard) went to `work/mvsep/NN/{vocals,drums,bass,other,guitar,piano}.mp3`.
  - The alternative is local HTDemucs (`cli analyze` without `--mvsep-root`). Realign its stems by +25 ms (WIP branch).
  - The MVSEP stems could not be uploaded from the old workspace, because its network proxy refuses binary uploads.
- **Per song:**
  - `cd work && PYTHONPATH=<repo>/src python -m djai.lean.cli analyze inputs/NN.mp3 --work tracks [--mvsep-root mvsep] --v2`
  - then `python -m djai.lean.upgrade tracks/NN --promote`
  - then `python -m djai.lean.structure tracks/NN` (LRCLIB is fetched and cached in `tracks/NN/lyrics_ref.json`; never commit lyrics)
  - then `setplan.song_profile`

  Cost: about 7 min per song on 2 CPUs with HTDemucs and Whisper large-v3-turbo.
- **Published section labels** for 16 of the 30 songs are in `tools/qa/chorus_ref/refs_raw.py` (labels and line indices only). Import them with `structure --import-sections` and score with `tools/qa/chorus_ref/evaluate.py`.
- **CC test corpus (10 songs, DJAI-078):**
  - Source: JamendoLyrics on Hugging Face (`jamendolyrics/jamendolyrics`; the `mp3/*.mp3` files are pointers to `subsets/<lang>/mp3/...`, fetched via `.../resolve/main/<path>`).
  - The song map and licences are in `tools/qa/newcorpus/map.json` (inputs 31–40).
  - Ground-truth word/line timings are in the same dataset (`annotations/`). Scoring: `tools/qa/newcorpus/eval_gt.py` and `eval_struct.py` (reference choruses in `gt_chorus.json`).
  - Testing only; delete the audio afterwards.
- **Sound library:** CC0 VCSL / Sonic Pi / Karoryfer samples plus synthesized ones. Rebuild with `python -m djai.lean.sounds fetch|synth|build` (see `docs/SOUND-LIBRARY.md`).
- **Other caches:** energy lookup cache (ReccoBeats, free, no key; needs an honest User-Agent) and `energy_reference.json` (published energy values for 28 songs; re-collect if needed).
- The tools in `tools/qa/` hard-code `/home/claude/work` paths; change them to your work dir.

## 6. Process notes
- `scripts/ship.sh`: merges `origin/main`, pushes the branch, opens a PR if none is open, and enables auto-merge via `PUT /repos/{o}/{r}/pulls/{n}/ccr/auto_merge`. Update the session link in it. The required check is `test` (`.github/workflows/lean-tests.yml`). The Windows/Ubuntu "Base software" checks are legacy and not required.
- **New test files must be appended to the pytest line in `lean-tests.yml`.**
- GitHub GraphQL is blocked in Claude Code cloud sessions; use `gh api` REST. Auto-merge can't be enabled once a PR is already "unstable"; enable it right after pushing.
- **`pgrep -f` / `pkill -f` match your own shell command.** Use `ps -eo args | grep … | grep -v grep`.
- Keep renders one at a time on small machines. Delete `mix.wav`, `decks/` and `*.npy` after critiquing; a 28-song render uses about 4 GB of disk.
- The user is often on a phone. Send short updates. The user wants many agents in parallel, all work kept on GitHub, and the engine to judge its own output (he won't listen to every render).

## 7. Measured results to reproduce
- 28-song DJ-edit set v3: critic 8.8/10, 1 blocking. Its effect tail at 11:12 is likely the incoming song's own opening hit.
- 10-song CC set (before the WIP): 9.1/10, but 3 songs dropped. WIP v2: 8.5/10 with all 10 songs and 4 blocking.
- Half/double handovers: 30→03 critic 8.3, 03→30 8.9, handover vs chorus end 0.000 ms.
- 2-minute cap: Zina 150 → 120 s; the 28-song set estimate drops from 46.9 to 41.5 min.
