# Sonobolt engine (code name DJAI)

Turns ordinary recordings into a beat-aligned DJ mix. The code is `src/djai/lean/`; [the architecture map](docs/ARCHITECTURE.md) shows the layers, the data flow and where to look for a bug by symptom; [the pipeline](docs/LEAN-PIPELINE.md) describes each stage, its method and its limits.

Tests show what they exercise. Synthetic audio does not establish how a mix sounds; [the ledger](docs/USER-REQUIREMENTS-LEDGER.md) and [the progress log](docs/PROGRESS.md) keep "built", "measured" and "listened to" apart.

## Run

Python 3.11. FFmpeg with librubberband on `PATH`.

```sh
pip install -c constraints-lean.txt -e .
# Stems, beats and lyrics also need the models' packages; deploy/Dockerfile has the exact list.

djai set SONG1.mp3 SONG2.mp3 SONG3.mp3 --work WORK/tracks --out OUT      # plan the order, render the set
djai mix SONG1.mp3 SONG2.mp3 --work WORK/tracks --out OUT                # keep this order
python -m djai.lean.ears OUT --work WORK/tracks                          # the critic reads the render

uvicorn djai.lean.web.app:app --workers 1                                # the web app; see deploy/README.md
```

## Test

```sh
pip install -c constraints-lean.txt -e . pytest httpx ruff
ruff check src/djai/lean
python -m pytest -q tests/test_lean*.py
```

`tests/test_lean_golden.py` holds the sound steady: a change it catches is a change in the mix.

## Where things are

| Path | What |
| --- | --- |
| `src/djai/lean/` | the product: engine, critic (`ears/`), web app (`web/`) |
| `src/djai/*.py` | older modules that the optional Cnn14 tagger in `lean/genre.py` still reaches; add nothing here |
| `tools/qa/` | measurement and corpus tools |
| `deploy/` | Docker image and server notes |
| `docs/` | requirements ledger, checklist, engine plan, progress log, legal, brand, studies |
| `third_party/` | notices for code and models in use |
| `scripts/ship.sh` | sync with `main`, push, open a PR, enable auto-merge |

Working rules for agents are in [AGENTS.md](AGENTS.md).

## Older code

The Codex-era tree left `main` on 5 November 2026 (DJAI-163). Nothing was lost: it is at tag `archive/codex-era-20261105`.

```sh
git checkout archive/codex-era-20261105 -- evidence/README.md    # one path back into your tree
```
