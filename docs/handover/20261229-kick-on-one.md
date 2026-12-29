# Kick on an empty beat 1: WIP (booth session, 29 December 2026, stopped for the weekly limit)

Branch `claude/kick-on-one-20261229`, cut from `claude/jolly-fermi-kcec0r` ad6d33d7. **No engine code changed yet.**

## Done
- Gate builds on untouched ad6d33d7 (Python 3.11, pinned versions, six parts, `S<n>.mp3`, deck=True, sections=True,
  listen=False): store 123 = `867a439f`, the approved hash. Store 69 = `0480518a`, **not** the approved `3f30cf75`: the
  untouched engine does not reproduce it here, so check 69 before calling anything a regression.
- Design: hook in `groove_build._attempt`, after `lay_beat` / `_with_clear_kick`: change only `laid.audio` (and
  `layers["beat"]`) in the intro. Act only where an intro bar has no low stroke on beat 1 while the song's own drum stem
  carries a kick on beat 1 in most bars; take that kick from the drum stem at its own level. Nothing after the entry.

## Not done
- The kick itself and its test; 91's build, MP3 hash and sheet lines (its gate build was stopped).
- Builds and sheet faults of 66, 107, 132, 67, 61, 106, 68.
- Check on 91 whether the song does carry a kick on beat 1 in its own bars: the first description said its pattern leaves
  the 1 empty, in which case this rule would not act on it.

## Next command (inputs as in `20261229-booth.md`, file named `in/S91.mp3`, parts in `stems/S91/`)

    HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2 PYTHONPATH=src python -c "from djai.lean import groove_build as g; \
      g.build_song('in/S91.mp3', 'stems/S91', 'out/91', deck=True, sections=True, listen=False)"

The speech model (`large-v3-turbo`) and the beat tracker (`final0`) have to be downloaded once on a new machine.
