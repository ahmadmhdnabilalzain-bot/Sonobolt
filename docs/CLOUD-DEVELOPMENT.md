# Cloud development and source verification

The repository contains setup instructions for GitHub Actions and a Linux development container. These files do not create a Codespace, approve billing, start persistent development, or prove that any cloud check has passed. Read the actual Actions run and its artifacts after publication.

## Automated source checks

The [workflow](../.github/workflows/verify.yml) runs base software checks on Ubuntu 24.04 and Windows Server 2022. It installs Python 3.11, Node 22, the project's base and development dependencies, and FFmpeg with its Rubber Band filter. The Windows essentials-build ZIP must match the publisher's SHA-256; Linux uses distribution packages. Runtime versions, package versions and JUnit test outcomes are uploaded for seven days. No recording, model checkpoint, optional model package, API key, or paid service is required.

The first actual Windows run failed before tests because the requested full-build ZIP returned HTTP 404. The publisher provides full builds as 7z and essentials builds as ZIP; its essentials library list includes Rubber Band. The corrected workflow uses that ZIP with native PowerShell extraction and retains the checksum and runtime-filter checks. The [corrected run at commit 2954c241baa63961e30baea2bc2bbdd5853031a3](https://github.com/ahmadmhdnabilalzain-bot/djai-engine/actions/runs/37629844385) passed both base jobs; container verification failed separately. [Publisher formats and library list](https://www.gyan.dev/ffmpeg/builds/).

The jobs have read-only repository permissions, disabled persisted checkout credentials, bounded timeouts and cancellation of superseded runs. Official Actions are pinned to full commit identities, verified against their publisher repositories on 7 October 2026. [GitHub explains immutable action pinning and minimum token permissions](https://docs.github.com/en/actions/reference/security/secure-use).

### Integration qualification ordering

The [integration qualification workflow](../.github/workflows/qualify-integration.yml) runs by manual dispatch after the same commit's full selected verification workflow has completed successfully and its source and original evidence have received independent review. It does not start on pushes. Dispatch a fresh qualification for that exact head; a missing, failed or stale qualification still blocks merge. A new commit requires fresh selected CI, independent review and qualification. The qualifier's original evidence and required-check criteria remain unchanged.

### Exact coverage boundary

The base gate explicitly excludes four files that require PyTorch: `test_tag_model_cnn14.py`, `test_veracity_network.py`, `test_veracity_streaming.py`, and `test_veracity_activity_worker.py`. It also deselects the two PyTorch deserialization cases in `test_veracity_probe.py`: `test_restricted_loading_has_no_unsafe_fallback` and `test_restricted_loading_rejects_nonfinite_tensor`. Their absence is a dependency boundary, not a successful test result. The default-off `check_torch` input runs exactly those files and cases on Ubuntu using PyTorch 2.8.0 and torchaudio 2.8.0 CPU packages from the [official package index documented by PyTorch](https://pytorch.org/get-started/previous-versions/). It preserves installed versions and JUnit outcomes, including missing audited-source skips. No model checkpoint is acquired, and this selected software gate does not cover every optional analysis dependency or model accuracy.

Existing `importorskip` cases for structure and HTDemucs dependencies remain visible in JUnit and pytest output. Node report cases resolve the configured executable through `PATH`, with the historical Windows path as a fallback; absent Node is an explicit skip. Headless presenter tests substitute views and do not require a visible Tk window. Neither matrix job establishes actual native dialog behavior, audible quality, expert DJ acceptance, or multilingual model accuracy.

The manual `check_staged` input runs preserved `development/staged-*` tests independently of the base job, including worker lifecycle cases. The structure stage contains an unfinished implementation and known failing expectations. This job reports failure normally; it does not mask failure with `continue-on-error`. Staged real-audio opt-in tests remain off by default. A passing staging test would still require reviewed integration and a fresh production gate.

The independent `check_candidates` input selects reviewed job-integrity, worker-lifecycle, GUI-lifecycle, automatic-analysis and structure-recurrence candidate tests under `development/`. It selects `development/automatic-analysis-candidate` and `development/structure-recurrence-candidate`, preserving the older staged copies as separate evidence. This selection requires a fresh cloud result for the published commit; it does not prove production integration by itself.

### Opt-in execution gates

All execution inputs default to off. After the base test step succeeds, `check_native` runs the hidden real Tk/customer-flow driver through the resource supervisor on each operating system. Linux installs signed distribution `xvfb` and `xauth` packages and runs the driver in a virtual display. Windows runs it without Xvfb. These checks exercise actual widgets, controller, analysis, planning, rendering and save/export while substituting file-picker responses and external-player boundaries; they are not visual or artistic acceptance.

The manual `check_effects` input sets `DJAI_TECHNIQUES_REAL=1` only on the base pytest step when that workflow-dispatch input is true. It enables the three actual FFmpeg/EBU cut, echo and scratch tests alongside the pure production control/proposal cases. Push and pull-request runs leave the real-effect switch off. JUnit records the actual outcomes; neither configuring the switch nor a technical signal pass establishes musical selection quality.

The default-off `check_public_path` input runs the actual synthetic two-, three- and twenty-track request driver on Linux after successful preceding steps. That driver has its own launch headroom, memory, deadline and source-identity checks. Native and public checks run sequentially within the selected base job, with a 45-minute job limit; they retain the existing per-experiment resource limits. No model assets or customer recordings are downloaded.

The base artifact includes guard result JSON and stdout/stderr logs, native and public experiment JSON, and public worker logs, including failure receipts. Artifact selectors exclude WAV recordings, model assets and source archives. Passing these gates establishes the exercised synthetic and hidden-interface behavior only. Actual enabled run outcomes must be inspected before claiming that a gate passed.

Actions jobs execute independently of Codespaces command access. If a Codespace is unavailable, these explicit jobs can verify a published source revision and preserve its receipts. They do not establish that the Codespace works, move an interactive agent there, or authorize additional model acquisition or billing changes.

## Development container

The [configuration](../.devcontainer/devcontainer.json) builds the [Dockerfile](../.devcontainer/Dockerfile), creates `.venv`, and installs only base plus development Python dependencies. FFmpeg resolves through `PATH`, supported by the existing `djai.audio.executable` lookup. Container setup requires internet access for software packages. Hugging Face offline flags prevent automatic hub access by compatible libraries; they are not an operating-system network sandbox. No model acquisition or external API call is part of this configuration.

The manual `check_container` workflow input builds the same Dockerfile and exercises equivalent base setup in a temporary virtual environment. It checks the installed package, Tk library import, FFmpeg, FFprobe, Rubber Band and Node, preserving build logs and actual runtime versions. It downloads ordinary software packages during setup; it does not acquire model assets or recordings. A successful result verifies this bounded Linux environment, not a running Codespace, visible GUI, musical accuracy or unattended agent execution.

The first cloud container build failed during `apt-get update`: the inherited Yarn repository lacked signing key `62D54FD4003F6525`. The [publisher's Python image configuration](https://github.com/devcontainers/images/blob/main/src/python/.devcontainer/devcontainer.json) includes a Node feature, whose [installer](https://github.com/devcontainers/features/blob/main/src/node/install.sh) identifies `/etc/apt/sources.list.d/yarn.list` as its Yarn source file. The project does not require Yarn, so its Dockerfile removes only that optional source before the normal signed Debian update. Signature verification remains enabled. The changed Dockerfile requires a fresh cloud build and smoke check; no local build has been executed.

The requested host resources are four CPU cores, 8 GiB RAM and 32 GiB storage for base development. They do not establish adequate resources for every optional model. Check actual free RAM before heavy work and keep model/resource admission guards enabled. The image tag and distribution packages can change; installation is repeatable in structure but has no immutable transitive dependency or binary lock yet.

GitHub uses the `.devcontainer` configuration when a Codespace is created. Creation and billing remain separate account operations. [GitHub's development-container documentation](https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/adding-a-dev-container-configuration/introduction-to-dev-containers) describes this setup.

### Codespaces command access

The first connection attempt to the created Codespace failed because its image lacked an SSH server. The [GitHub CLI SSH documentation](https://cli.github.com/manual/gh_codespace_ssh) requires a preinstalled server and supports installing it in the Dockerfile. The image now installs Debian's `openssh-server` through the existing signed package setup and checks that `/usr/sbin/sshd` is executable; [Debian's package file list](https://packages.debian.org/bookworm/amd64/openssh-server/filelist) identifies that binary. The project does not start a separate public SSH service or change SSH authentication settings. This source change does not prove that a connection succeeds.

After publishing the change, update the checkout inside the existing Codespace through its browser terminal before rebuilding. Preserve any local edits and confirm the changed Dockerfile is present. The [CLI rebuild command](https://cli.github.com/manual/gh_codespace_rebuild) uses the Codespace's working-directory configuration, so pushing a commit alone does not update that configuration. Rebuild with `gh codespace rebuild -c CODESPACE_NAME --full`, or use the browser editor's Codespaces: Rebuild Container command. Once rebuilding completes, a fresh `gh codespace ssh -c CODESPACE_NAME -- true` and base environment check must establish actual access. A replacement Codespace created from the corrected commit also requires those checks; preserve the older workspace during replacement. No SSH connection, rebuild or replacement was executed as part of this source edit.

Run the same base gate in a cloud terminal:

```bash
.venv/bin/python -m pytest -q --junitxml=verification/base-tests.xml \
  --ignore=tests/test_tag_model_cnn14.py \
  --ignore=tests/test_veracity_network.py \
  --ignore=tests/test_veracity_streaming.py \
  --ignore=tests/test_veracity_activity_worker.py \
  --deselect=tests/test_veracity_probe.py::test_restricted_loading_has_no_unsafe_fallback \
  --deselect=tests/test_veracity_probe.py::test_restricted_loading_rejects_nonfinite_tensor
```

Keep model assets, customer recordings, caches and render outputs outside committed source. Preserve their source rights, asset identities and experiment receipts when they are acquired separately. Run actual analysis/render verification only after adequate headroom and source checks. Windows lifecycle and native interface acceptance still require Windows execution.

## Delivery target

The full objective remains automatic files-plus-total-duration mixing with broad music understanding, any-language lyrics, verified chorus instructions, overlapping decks, appropriate techniques and independent artistic evaluation. Cloud setup removes one local execution dependency; it does not finish those capabilities. The five-day milestone targets a limited usable version and must state its actual tested domain. Consult the [plan](../PLAN.md) and [acceptance requirements](PRODUCT-ACCEPTANCE.md) for full scope.

## Current source and execution authority

The user now requires GitHub as source of truth and cloud execution for builds and tests. The existing approved cloud resources have no user spending ceiling. This supersedes per-run spending-limit prompts for those resources only. Do not create new resources, upload to new destinations or perform new account actions under that approval. Preserve runtime recovery receipts and original supervision limits; exact-head green CI and independent integration verification remain mandatory before merge.
