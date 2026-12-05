# OpenProLink study (3 Dec 2026)

**Source:** <https://github.com/Cd1s/OpenProLink>, shallow clone of `main` at `e3db9cb` (one commit). About 15,000 lines of Go. Read only, nothing run.
**Compared against:** `docs/research/deep/BUILD-LIST.md` on branch `claude/build-list-20261203` (PR #363), items 1–58.

## Verdict: thin and off-topic for us

OpenProLink is a **Pioneer Pro DJ Link hardware simulator and packet-capture tool** (a virtual CDJ-3000 plus `prolink-probe`). Its job is to test standalone DJ hardware over Ethernet. It does no audio analysis, mixing, stretching or playback. Almost everything in it (UDP packets, dbserver, NFS, rekordbox/Engine database writers) is hardware-network or DJ-software export, which the owner dropped on 3 Dec 2026.

**Measured:** 4 findings. All are small and none is a new capability. Three are checks or tests to attach to existing build-list items. One is a debugging aid. **Nothing here should displace a current build-list item.** Findings 1 and 2 are test-only unless a test fails.

Method and limits: I read the files named below. Line numbers are from the clone at `e3db9cb`. No number below was measured on our songs. "Gap" is read from our `main` (`grid.py`, `phrases.py`, `waveform.py`, `mix/align.py`, `web/zipsafe.py`), not from running it.

## What the repo claims versus what the code does

| Claim | What I found |
|---|---|
| Packet layouts are `[Confirmed]` against hardware (`docs/PROLINK-WIRE-SPEC.md:7,10`, 138 uses of the tag) | The cited `pkg/prolink/testdata/captured-wire.json` is **not in the repo**. The tree has no capture file at all, only two empty issue templates. The README itself says "only real hardware proves compatibility" (README:15). Treat the tags as the author's assertion. |
| Probe "never sends status, beat, master, sync, fader or load commands" (README, "What the probe does") | Consistent at the level I checked: the only write sites in `cmd/prolink-probe/main.go` are the keepalive/media-query UDP send (`:412`) and the dbserver TCP writes (`:613`, `:636`). I did not audit packet contents. |
| IP/MAC redaction (README "Privacy") | A `redactor` exists (`main.go:14-15`, `:133`, `:149`). I did not test it. |
| "Independent sides" so both ends cannot agree on the same mistake (`CLAUDE.md:10`, `ARCHITECTURE.md:55`) | True in structure: `pkg/cdj/` is separate from `third_party/enginex/`. Only a test-design idea for us (finding 4). |
| Beat-grid handling: Engine "per-beat BPM jumps between 130.15 and 129.87" (`performance.go:85-91`) | Code matches the comment (`beatPositions`, `performance.go:92-115`). The 18 ms figure is the author's calculation in a comment, not a test. Finding 1. |

## Findings

### 1. Constant-run exact beat step: a rounding regression test
- **Where:** `third_party/enginex/enginedb/performance.go:85-115` (`beatPositions`).
- **What it does:** rekordbox beat times are whole milliseconds, so a 130 BPM track alternates 461 and 462 ms gaps and the derived per-beat BPM jumps between 130.15 and 129.87. For each run of beats with equal BPM (tolerance 0.005, `:96`) it places beats at one exact step from the first beat. The step is 60000/BPM, unless the 0.01-precision BPM would leave the last beat more than 1 ms from its stored time (`:105`); then it uses (last − first)/span. The comment (`:90`) says rounding alone reaches 18 ms over 1000 beats at 130 BPM.
- **Key numbers:** 1 ms time quantum, 0.005 BPM run tolerance, 1 ms end-drift limit, 18 ms per 1000 beats at 130 BPM (author's figure, unverified).
- **Our gap:** small. `grid.py:259` `comb_fit` already fits a constant period and phase, and `waveform.py:160` stores beats at 4 decimals (0.1 ms). The risk is any consumer that rebuilds beats from a rounded BPM plus a first-beat time. That includes the player and the build-list grid audit (#5) and click-track (#6). I did not find such a consumer in `src/djai/lean`, so this is a guard, not a fix.
- **Build:** a test, plus a helper only if it fails. Target `src/djai/lean/grid.py` (test in `tests/`): for a synthetic constant-tempo grid at 100–180 BPM, 1000 beats, rebuild beats from `round(bpm, 2)` and the first beat. Assert the last-beat error stays under 1 ms. If it does not, store the period in seconds (float64) in the record instead of BPM.
- **Test:** the one above, parametrised over BPM; fully automated.
- **Effort:** S. **Priority:** low (test only).

### 2. Tempo-map continuity invariant (from Ableton Link's timeline)
- **Where:** `cmd/cdj3000-sim/ablink.go:38-44` (`linkTimeline`, `beatsAt`), `:159` (`mpb = round(60e6/bpm)`), `:193-203` (re-anchor), wire entry `tmln` at `:79`.
- **What it does:** the tempo is an integer in microseconds per beat. A timeline is three integers: µs per beat, a beat origin in micro-beats, and a time origin. `beatsAt(t) = beatOrigin/1e6 + (t − timeOrigin)/microsPerBeat`. When the tempo changes it does not rescale: it sets a new origin at the current beat (`:203`), so beat position never jumps across a tempo change. Re-anchor is triggered when the bar phase drifts more than 5 ms (`:193-194`).
- **Key numbers:** integer µs/beat, 5 ms drift trigger, 4-beat bar.
- **Our gap:** build-list #12 proposes a piecewise tempo map with an error bound but states no continuity rule. `tempo.py:194` copies native bars and follows the tempo for the rest, with no stated invariant at the joins.
- **Build:** a tempo map stored as anchors (time s, beat index) plus a per-segment period. Two invariants added to #12's tests: beat(time) is continuous at every anchor, and time→beat→time round-trips to within 1 µs. Target `src/djai/lean/analysis/tempomap.py` (the file #12 will create). I copy no code; this is the standard piecewise-linear construction.
- **Test:** random piecewise maps (1–8 segments, 60–200 BPM); assert continuity, monotonic increase and the round trip.
- **Effort:** S (rides on #12). **Priority:** low-medium.

### 3. Timestamp-to-events lookup for listening notes (method, not code)
- **Where:** `README.md:75` and `cmd/prolink-probe/main.go:984,1075` (`changed_bytes`).
- **What it does:** for every packet stream the probe records which byte offsets changed during the capture, with first and last change times, the min and max value and the number of distinct values. The user lists their actions with approximate times and matches them to the change times. This is how a person maps "I turned the knob at 0:23" to one field.
- **Key numbers:** changes per field, first/last change time, one action about every 3 s (README method).
- **Our gap:** the owner's ear outranks every score (`AGENTS.md`, `HANDOVER.md`). When he notes "rubbing at 3:41", I found no tool that maps a time to the planner and render decisions in force there. `mix/align.py` builds an `events` list per render, but I did not check whether it is stored with times or exposed for lookup.
- **Build:** `explain_at(record, t, window=2.0)` returns, for one mix: the transition active at `t`, its planned reasons, the stretch/gain/EQ/FX parameters changed in `[t − window, t + window]` with their first and last change times, and the beat-align shift used. Target `src/djai/lean/ears/explain_at.py`, plus a `djai explain-at MIX.json 3:41` command in `cli.py`.
- **Test:** build a synthetic render record with three known events at known times. Assert the lookup returns exactly the events inside the window, and an empty list outside any transition.
- **Effort:** S-M (depends on how complete the stored event data already is; check first). **Priority:** medium. It speeds the owner's feedback loop; it does not improve the sound by itself.

### 4. Independent oracles for grid and click-track tests
- **Where:** `CLAUDE.md:10`, `docs/ARCHITECTURE.md:55`.
- **What it does:** the simulator's encoders are written separately from the device's, so a shared mistake cannot make a test pass.
- **Our gap:** build-list #5 (grid audit), #6 (click-track render) and #14 (second estimator) all risk reusing `grid.py` to judge `grid.py`. Only #14 names independence.
- **Build:** a rule for those tests. The expected value comes from a synthetic click track whose beat times are known by construction, and from a second code path that shares no function with `grid.py`. No new product code. Target: test files for #5/#6.
- **Test:** a mutation check. Perturb the grid by 20 ms in a copy and assert the audit flags it. That proves the oracle is not reading the grid it judges.
- **Effort:** S. **Priority:** low-medium.

## Already covered (no new finding)

- **Phrase structure** (`rekordbox/analysis.go:33-41, 180-203`): mood, bank, and phrases as (index, beat, kind). It names no kinds. Our `phrases.py:98-139` already stores `start_bar` and `start_s` with labels and a reason. Same as build-list #29/#33.
- **Cue and loop model** (`analysis.go:18-27, 139-140`): 8 hot-cue slots, memory cues, loops with a numerator/denominator. Same as #32 (the export part is dropped).
- **Peak-preserving waveform downsample** (`performance.go:211-226`): max-pool per bin, always at least one source sample per bin. Same as #40/#41.
- **Header-only audio probe** (`compat/audio.go:21-52`, `:148-220`): WAV (RF64/`ds64`, extensible format), FLAC and AIFF read without decoding. We already have `ffprobe` checks in `web/engine.py:23` and the zip limits in `web/zipsafe.py:75-108`.
- **Bounded decompression** (`performance.go:33-61`): size limit, length check, no trailing data. Covered by `zipsafe.py` (`MAX_RATIO`, per-file and total budgets).

## Not useful / don't adopt

- **Pro DJ Link wire protocol** (`pkg/cdj/packets.go`, `docs/PROLINK-WIRE-SPEC.md`, `prolink/dbserver.go`, `nfs*.go`, `stage.go`): hardware-network, owner-dropped.
- **rekordbox / Engine database and ANLZ writers** (`rekordbox/*`, `enginedb/*`, `bridge/*`, `pkg/cdj/anlz.go`): DJ-software export, owner-dropped. The ANLZ phrase-section XOR mask (`analysis.go:189-194`) is part of that file format.
- **Ableton Link peer** (`ablink.go` discovery, ping/pong, multicast): a live-sync network feature. Our mixes are rendered offline. Only the timeline arithmetic is useful (finding 2).
- **Phase-lock controller** (`main.go:478-495`: snap at more than 25 ms, a quarter of the error per tick above a 2 ms dead-band, shortest wrap in a 4-beat bar). It steers a live deck. Our `mix/align.py` places the incoming deck once, offline, and a one-shot shift is more exact than a slew. Not adopted.
- **Pitch word** (`packets.go:87-93`, `0x100000` = 0 %): a hardware field encoding.
- **The simulator UI** (`cmd/cdj3000-sim/index.html`): a test bench for hardware.
- **Agent and role setup** (`CLAUDE.md`): the author's own process, nothing for our product.

## Licence note
Not a constraint for reading. No code was copied; the four builds above are described in our own terms.
