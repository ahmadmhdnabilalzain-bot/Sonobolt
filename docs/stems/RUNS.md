# Stems runs on RunPod: the record

Sonobolt (code name DJAI). One line per dispatch of `.github/workflows/runpod-run.yml` that started a pod or was meant
to (DJAI-239: US$24 in total, at most US$6 a run; DJAI-297: finish stems first). Costs are the runner's estimate
(pod seconds x the pod's hourly rate + disk), not RunPod's bill; the balance column is what the next read-only run
printed. Outputs: the workflow artifact and, from 16 Nov 2026, a zip of the same text files as an asset of the private
draft release `djai-private-runpod-out` (`runpod-<job>-<run id>.zip`), readable where artifact storage is not.

| Date (UTC) | Run id | Job, mode | Card, US$/h | Cost (estimate) | Balance after | Result |
|---|---|---|---|---|---|---|
| 10 Nov 2026 19:39 | (no pod) | `stems-finetune-smoke`, paid | none in stock | 0.00 | 13.5936 | No card of the job's list in stock; nothing started |
| 10 Nov 2026 20:22 | 42894547087 | `stems-finetune-smoke`, paid, max 1.00 | NVIDIA L4, 0.59 | 0.5665 | about 13.03 | Workflow green but **not clean**: the licence-safe fetch got HTTP 500 from archive.org for the Arteshtorm packs (14 of 17 tracks complete; `arteshtorm-dull-jungle`, `arteshtorm-mirage-or-quantum`, `arteshtorm-baussea` incomplete), then Gate 0 crashed opening `ia-arteshtorm-baussea/Bass Pizzicato.ogg` (a file of an incomplete pack) and the entry still exited 0. From the job log: install, weights, preflight, sources and render started; whether the training settings and the resume check passed is in the artifact, which this session cannot open (artifact storage refused by its network). Fixed in the PR that adds this file: fetch retries with backoff and skips a failed pack with a count and reason, Gate 0 and the scoreboard's clips skip unreadable windows with a count, a required step that fails makes the entry and the workflow fail, and the outputs' summaries are printed into the job log |
