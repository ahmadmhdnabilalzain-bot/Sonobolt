# DJAI local mix interface — development pilot guide

7 October 2026. The native interface implements the customer's **songs + total duration + optional instructions** flow. Its reviewed controller, presenter and root launcher are integrated as development code; the latest changes still require fresh integrated verification. This guide describes the implemented flow and its actual limits. Native visual interaction and a successful complete real two-/three-/twenty-song run remain unverified. This is not a claim of expert artistic quality.

The project lives at `C:\Users\Opera\Projects\DJAI`, outside OneDrive. The native interface runs local Python/Tk and a supervised local worker. It requires no API key and does not send songs to an online service. Initial runtime/model installation is a separate explicit setup operation.

## Launch

Run the installed development entry point from the project:

```powershell
Set-Location -LiteralPath 'C:\Users\Opera\Projects\DJAI'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\Start-DJAI-Mix.ps1
```

The launcher hides the worker's console and opens a native window titled **DJAI — create a mix**. It uses this project's `.venv`, not a system Python installation. If the launcher reports that Python is missing, prepare the local environment with `Setup.ps1` and retain the setup error if preparation fails. The existing **DJAI Music Analyzer** launcher is the separate single-recording analysis interface.

Do not launch `.runtime/staged-r6/Start-DJAI-Mix.ps1` in place: the launcher resolves its project directory from its own location and belongs at the project root after integration. No native window was opened as part of the latest unattended development work.

## Create a mix

1. Click **Add songs** and select 2–20 distinct local recordings. You can add another selection or remove selected rows before generation. File names appear in upload order.
2. Enter **Total mix duration (seconds)**. For example, `600` requests a ten-minute finished timeline. The supported pilot range is positive duration up to `1200` seconds, with at least two output samples.
3. Leave **Optional instructions** blank for the automatic technical policy. To preserve file order, enter `keep upload order`.
4. Click **Generate mix**. The app checks sources, analyzes each song, chooses its bounded schedule and renders the performance. Progress reports the stage and analyzed-song count; it does not claim an estimated finish time or musical confidence.
5. When the status says **Your mix is ready. Open it or save a copy.**, use **Open mix** or **Save mix as...**. A completed technical result still carries the pilot's musical limitations below.

No cue points, per-song durations, BPM, key, stems, beat grids, model selection or customer annotations are mandatory. While a job is active, the songs, duration and instructions are locked. Completion or completed cancellation releases the controls for another request.

## What the automatic policy currently does

The public path analyzes the original files with the baseline rhythm method. It requires usable regular estimated pulse clocks and a common rendering tempo within each source's `0.8–1.25` tempo multiplier. Unless instructed to keep upload order, it orders by estimated source tempo. It jointly searches bounded exits and duration, retains every supplied source once, schedules adjacent two-deck overlaps and exchanges the bass during those overlaps.

The global renderer preserves one output timeline, carries filter state across processing blocks and applies one final set-level attenuation. The target is stereo 44.1 kHz WAV with exactly `round(requested_seconds × 44100)` frames. Tempo transforms and overlap time are included in that accounting. Publication also checks the saved output identity and measured headroom. Technical tests and one real true-peak waveform regression support parts of this implementation; a complete real public-path set has not yet passed under the current machine's memory pressure.

This path currently uses estimated pulses rather than verified bars or phrases. Its four-pulse overlaps, ordering and bass exchanges are engineering policies without independent artistic calibration. The final exact-duration ending can interrupt a musical phrase or lyric. Optional lyrics, stems, instrument, harmony, section and note tools exist separately, but the automatic worker currently does not select those branches. It does not yet choose a full library of techniques, scratches or a judged best transition. See [the connected build evidence](AUTONOMOUS-MIX-BUILD.md) and [the remaining full-target gates](FINAL-TARGET-GAP-AUDIT.md).

## Optional instructions: what is supported

The pilot preserves the exact Unicode instruction text, including Arabic script. Preservation is distinct from interpreting or obeying it.

| Input | Current result |
|---|---|
| Blank | Automatic bounded technical policy; no optional instruction requested. |
| `keep upload order` | Parsed order constraint; upload order is preserved when a supported plan can be made. |
| `switch after the second chorus` or `switch after the 2nd chorus of each song` | English syntax is recognized. The job remains unsupported because verified chorus identity, occurrence and ending evidence are unavailable. No compliant mix is claimed. |
| Other wording, unknown clauses or Arabic instructions | The fixed English parser leaves unresolved meaning explicit. It does not silently ignore an unknown clause. |

For unresolved instruction syntax, the native status displays:

> This request needs additional music support: This pilot cannot interpret these optional instructions. You can leave them blank or use "keep upload order".

For the recognized chorus request, the current planner reason is:

> Verified chorus identity and occurrence boundaries are not available.

Leaving instructions blank can test the technical path; it does not fulfill an original chorus constraint. Reliable optional instructions, including multilingual wording and protected phrase endings, remain required product work.

## Limits and result meanings

| Limit or status | Meaning |
|---|---|
| 2–20 songs | Public request and interface limit. Exact duplicate picks are deduplicated by the interface's resolved path. Detection/policy for different files containing identical audio remains unfinished. |
| Each source up to 20 minutes / 2 GiB | Existing bounded ingestion policy. Supported source rate/channels are checked by the decoder. A list-length check is not a demonstrated twenty-song product-scale run. |
| Output up to 20 minutes | Exact requested timeline, including overlap and tempo transforms. |
| Instructions up to 8192 Unicode characters | Fixed request/parser limit; this is not a language-support guarantee. |
| Worker up to 10 minutes | Generation deadline, separate from requested playback duration. |
| Process tree up to 3072 MiB | Supervisor budget for its own worker and discovered children. |
| At least 256 MiB available system RAM | The job stops when the available-memory floor is breached. This is a failure guard, not sufficient headroom for every supported-size request. |
| `complete` | Verified technical output for a supported request. It does not mean the full expert-DJ target is accepted. |
| `unsupported` | The current syntax, evidence or transition policy cannot support the request. For example, missing usable pulses, incompatible tempos, irregular timing or chorus requirements. |
| `infeasible` | Declared available-content bounds cannot fit the requested timeline. The engine does not silently omit a required song or change the duration. |
| `failed` | Processing, resource, input-integrity or output verification failed. Retained partial files are not a delivered mix. |
| `cancelled` | Cancellation and owned-process cleanup completed. Original songs remain separate from derived output. |

The planner distinguishes proved content-bound infeasibility from an exhausted bounded search. A search failure does not establish that no real DJ could mix the collection. Music without a regular pulse, widely different tempos and live/flexible performances need additional transition policies; rejection is truthful current behavior and remains a coverage gap.

## Cancel and close

Click **Cancel** to request cancellation. The status stays **Stopping the mix...** while the supervisor terminates its owned worker tree. It checks process creation times before selecting PIDs for termination; it does not close unrelated applications. Controls remain busy until cleanup ends.

Closing the window during a job requests cancellation, withdraws the window and waits for the controller's terminal result before destroying the interface. Killing the GUI externally or restarting Windows can leave an interrupted record; automatic resume and recovery for every interrupted stage remain unfinished. A new Generate operation creates a new job rather than resuming a cancelled one.

## Open and save the result

**Open mix** rechecks the generated file's identity and passes its path to the Windows audio application. The application and playback quality depend on the local Windows association; native playback interaction has not yet been visually exercised in this build.

**Save mix as...** creates a new WAV copy at the chosen path. It does not overwrite an existing file or an original selected recording. It verifies both generated audio and the copied bytes. If saving fails, it removes its newly created partial copy where possible; a cleanup failure displays the retained partial path. The generated output remains in its original job folder.

The app currently exports WAV. FLAC/compressed export, delay/padding accounting and associated format-specific acceptance remain future work.

## Where records are kept

Each generation creates `outputs\ui-job-<unique-id>\` with separate supervisor and core records:

| File/folder | Purpose |
|---|---|
| `ui-request.json` | Selected local paths, total duration and original optional instruction text. |
| `controller-result.json` | Supervisor state, limits, resource observations, provenance, failure/cancellation and final verified output identity. |
| `cli-result.json` | Retained worker stdout, expected to contain final job JSON when the CLI finishes normally. |
| `cli-error.log` | Worker diagnostics; retained even after a noncomplete outcome. |
| `frozen-source\` | Captured source inventory and separate controller archive for provenance. |
| `worker\mix-job-<unique-id>\` | Core `result.json`, saved request, maps, planning and derived rendering artifacts, when those stages ran. |
| `worker\mix-job-<unique-id>\render\mix.wav` | Published technical audio only when the complete result has passed verification. |

These records contain local file paths and may contain instruction/analysis text. They stay on the hard drive; they are not automatically uploaded. Failed/core partial artifacts remain distinguishable from the supervisor's completed result.

## Recovery after an error

Read the displayed reason before retrying. If memory is insufficient, wait for substantial free RAM and retry a new job; the worker does not free RAM by terminating other applications or weakening its floor. A shorter supported collection may test the technical path, but does not establish the larger request's acceptance. If a source changed or was moved, select the stable original again. If saving failed because the destination exists or is inaccessible, choose a new writable destination.

Persistent unexplained errors have the local records above. The customer does not need to open JSON, label music or provide listening feedback to operate the intended product. Developers use those records to fix defects and independently evaluate the remaining musical features.

## Verification boundary

Earlier staging checks passed before the final request/plan/output and cleanup fixes. The latest full pure suite is queued after guarded attempts stopped at the available-memory floor. Staged source review found no remaining blocking issue in its narrow scope, but fresh tests, integration, native visual behavior and real complete-set scale remain separate pending gates. [PRODUCT-ACCEPTANCE.md](PRODUCT-ACCEPTANCE.md) defines the full technical, musical and artistic acceptance; this guide does not waive it.
