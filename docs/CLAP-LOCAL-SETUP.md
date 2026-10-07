# Local CLAP setup

## Status

Pinned assets installed and verified after explicit root authorization. No inference or dependency installation was performed. The acquisition completed in 16.844 seconds; total assets 617,900,277bytes. Process RSS after installation was 41.95 MiB (not peak memory). No staging directory remained.

Model repository: [laion/clap-htsat-unfused](https://huggingface.co/laion/clap-htsat-unfused/tree/8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a). Revision: `8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a`.

The official pinned tree provided byte counts and Git blob SHA1 identities for ordinary assets. Each of eight small assets was independently fetched in memory and matched before full installation. The weight uses its publisher LFS SHA256. [Pinned tree metadata](https://huggingface.co/api/models/laion/clap-htsat-unfused/tree/8fa0f1c6d0433df6e97c127f64b2a1d6c0dcda8a).

| Asset | Bytes | Publisher identity | Local SHA256 |
|---|---:|---|---|
| README.md | 4454 | git: `b866f5bee496710d19b98792fc0f68481b181f2a` | `3542c5c4ce25e7868f2c9c97c16229d876bd8d02049e1e0f4d7675da0e5b5db6` |
| config.json | 5390 | git: `70624c940dc3d35b36bc9de57ee5a958c86e032a` | `9efb9557bc804f2ca6e394486af2e45dfed0b18554909735a99c6220b84e4288` |
| merges.txt | 456356 | git: `6636bda4a1fd7a63653dffb22683b8162c8de956` | `fe36cab26d4f4421ed725e10a2e9ddb7f799449c603a96e7f29b5a3c82a95862` |
| preprocessor_config.json | 541 | git: `e8636819eeb1b19f1e5b6f572eca1a101144062e` | `9739f58296aa6f9ac18008fd0150fb2649bc554985fbde86d0a4041c882ac753` |
| pytorch_model.bin | 614525833 | lfs: `1cd3c601bc4afe0fa87be3de4c13dd2cfadd249fac1e29acf74a9b296c3219bb` | `1cd3c601bc4afe0fa87be3de4c13dd2cfadd249fac1e29acf74a9b296c3219bb` |
| special_tokens_map.json | 280 | git: `d5698132694f4f1bcff08fa7d937b1701812598e` | `06e405a36dfe4b9604f484f6a1e619af1a7f7d09e34a8555eb0b77b66318067f` |
| tokenizer.json | 2108746 | git: `99f518e1ee65361b4d772c6f805508dbf30cfd8b` | `77ef92283d67f0d97e1454909a964afcbfa2019f0fb9f18f8e88d5c25c3ba729` |
| tokenizer_config.json | 384 | git: `058e2e071e2a76af9dc9a10940053477ce8329d3` | `377f91458f7729a4574a84c77bdce67dbc3c58c1a345a29bbf8c4eb1307948a3` |
| vocab.json | 798293 | git: `4ebe4bb3f3114daf2e4cc349f24873a1175a35d7` | `ed19656ea1707df69134c4af35c8ceda2cc9860bf2c3495026153a133670ab5e` |

Manifest SHA256: `47db0f2ad375feffb053063ed97494e2e36edb58db8d14e2b9dad34217e41100`.

## Installer contract

`install_clap_model()` is an explicit network action. `installed_clap_model()` verifies offline and never downloads or repairs. Both live in `src/djai/clap_model.py`; no ML library is imported by this module.

Downloads use at most 1 MiB blocks, exact expected sizes/digests, a 1200-second deadline, and an initial 1 GiB free-space reservation check. Oversized responses, changed partial assets, unknown model-directory files and invalid config/license declarations fail. Staging sits on the same filesystem; exclusive hard-link publication never overwrites existing assets. Good existing files remain intact on download failure. A valid complete installation is reused offline.

The selected checkpoint is 614,525,833bytes with SHA256 `1cd3c601bc4afe0fa87be3de4c13dd2cfadd249fac1e29acf74a9b296c3219bb`. The pinned config identifies `ClapModel`; preprocessing is 48 kHz, ten seconds. The pinned model card declares `license: apache-2.0`; that declaration is retained and checked, but does not grant rights in its training-corpus recordings.

## Verified local runtime

After acquisition, Transformers 5.17.0 and seven supporting packages were installed without changing existing package versions. Compatibility checks passed for 91 packages. The worker uses existing torch 2.8.0 CPU, local-only asset loading, restricted `weights_only=True` checkpoint loading and built-in model/tokenizer implementations. No remote code or inference-time download is enabled.

Six bounded workers completed under the 3 GiB guard, totaling 91.703 seconds with a largest sampled process-tree RSS of 906.922 MiB. Every checkpoint load reported no missing, unexpected, mismatched or error keys. This establishes local execution for these ten-second cases. Arabic-instrument recognition remains experimental: see [the frozen similarity pilot](WORLD-INSTRUMENT-SIMILARITY.md) for incorrect rankings and limitations.

## Verification

Six focused mocked-asset tests passed in 0.29 seconds: offline absence/idempotence, Git/LFS integrity, good-file preservation on oversized-download failure, changed partial/unexpected-file rejection, disk/deadline guards, manifest tampering and exact official checkpoint pins. Mock bytes are never treated as a usable neural model. Actual installed assets passed a fresh offline verification.
