# scratch: the splitter trained from random weights

Data with licences: `docs/stems/OWN-SCRATCH-DATA.md`. First paid run: `docs/stems/OWN-SCRATCH-PLAN.md`.

| File | What |
|---|---|
| `manifest.py` | licence gate: a clip without an allowed licence and source address is refused, as are the held-out tracks |
| `mixer.py`, `effects.py` | random mixes with mixing effects; hand percussion counts as drums; stems always sum to the mix |
| `model.py` | compact band-split RoFormer from random weights (heads drums, bass, vocals) |
| `train.py`, `config.yaml` | training; loop, budget stop, losses and checkpoint format are `own3`'s |
| `fetch.py`, `sources.json` | download the listed sources and write the manifest |
| `overfit.py` | CPU proof that it learns (not a quality measure) |

    python -m pytest -q tools/stemtrain/scratch tools/stemtrain/own3
