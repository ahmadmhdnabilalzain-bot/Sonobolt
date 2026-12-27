# A RunPod workspace with the tools already there (DJAI-559)

27 December 2026. Nothing here has been run on RunPod or spent anything. The image has not been built.

## What a pod spends on setting up today (from the run logs)

| Run | What | Create to SSH | Install | Downloads | Total before work |
|---|---|---|---|---|---|
| 47272363410 | stems, L4 pod | 142 s | 47 s | 43 s | about 3.9 min |
| 47280250900 | stems, L4 pod | 159 s | 45 s | 112 s | about 5.3 min |
| 47264918160 | stems, L4 pod | not read | 59 s | 38 s | - |
| 52132294432 | groove, free CPU rehearsal on GitHub, not a pod | image pull 145 s | 12 + 8 s | 57 + 22 s | not comparable |

An image or volume can save the install and download part, about 1.5 to 2.6 minutes: at US$0.70 an hour, US$0.02 to
0.03 a run. A groove job on a real pod has never run, so its setup time is not measured.

## The two ways

| | Private container image | Network volume |
|---|---|---|
| Per month | US$0 (GitHub says container storage and transfer are free for now, a month's notice before a change) | 20 GB estimate x US$0.09 = US$1.80 (some RunPod pages still say US$0.07: US$1.40) |
| Per run | no new charge; a large custom image may take longer to pull than today's RunPod image | no new charge |
| Start time | not measured; could be slower than today | install and downloads gone; the volume ties pods to one data centre, so fewer free cards |
| Public? | No (below) | not applicable |
| Code changes | registry credential id in the runner (done here) | runner refuses any volume today; budget floor counts spend by balance, so monthly storage silently eats the US$24 |
| DJAI-213 (no monthly cost) | fits | breaks it |

Break-even for the volume: about 60 to 90 runs a month. Whether RunPod bills the image pull of a Pod was not found.
RunPod's pages could not be opened from the build session; its prices here come from web search results of them
(<https://docs.runpod.io/storage/network-volumes>, <https://docs.runpod.io/pods/pricing>): check the console.
A zero balance stops pods and the volume keeps being charged; RunPod may then delete it.

## Why the image must be private

It would hand the weights on to anyone. `ep_17` and Mega53 are MIT only by the author's issue comments, with training
data caveats (`third_party/bs-roformer/NOTICE.md`); SYH is a bare `license: mit` tag (`third_party/syh-melband-big-v1`).
beat_this states MIT for code and weights; the faster-whisper turbo conversion is tagged MIT. ffmpeg and Rubber Band
are GPL: passing on binaries carries source-offer duties. Cnn14 (CC BY 4.0) is left out: no RunPod job loads it.

## What is in this branch

- `tools/stemtrain/workspace.Dockerfile`: runs `pod_entry.sh workspace` (the pod's own install and download steps).
- `tools/stemtrain/workspace.sh`: a pod uses the image's set only when the constraints and install steps match and the
  driver is CUDA 13; otherwise it installs as before.
- `.github/workflows/runpod-image.yml`: manual; builds; pushes only when asked, on main, and fails if readable publicly.
- `tools/runpod/runner.py`: a job with `registry_auth` sends RunPod's registry credential id; refused before any pod
  if the variable is missing.
- No job in `jobs.json` is switched.

## To switch it on (the owner's steps come first)

1. The owner says yes to pushing a private image.
2. Merge; run "RunPod workspace image" with `push`.
3. The owner makes a GitHub token with `read:packages` only and saves it in RunPod (Settings, Container Registry Auth).
   He puts that credential's id in the GitHub environment `runpod` as the variable `RUNPOD_REGISTRY_AUTH_ID`.
4. In `jobs.json`, give one job `"image": "ghcr.io/...@sha256:..."` and `"registry_auth": true`.
5. Run it once and compare create-to-SSH plus setup with the table. Switch the others only if it is faster.
