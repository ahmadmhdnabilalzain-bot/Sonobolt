# Fixed public combined-rhythm AudioShake pilot

The user accepts bass and the full drum kit together (snare/hat/percussion
included) as the rhythm bed. This sibling of published898 evaluates that changed
granularity. It does not claim individual bass/kick failures were solved.
Canonical source, cues, defaults and existing kick route are unchanged.

Fixed ORION and WEB_CRAWLER inputs remain30s/44100Hz/stereo/1323000frames,
with the existing CC0 controlled source sums and matching references. Each case
uploads only the original mixture, then creates ONE bass+drums Task. There is no
kit target, second task, drum upload, residual, vocals or other request. At the
account-observed enabled unit rates this reserves2credits/case,4total, within
the authorized6. Recheck enabled unit rates and root-confirmed balance>=4 before
POST. Observed GET-only account evidence38727699658 is pinned in SOURCE.json;
it is not a quality test. Shared ledger, sequential cases, no uncertain POST
retry or fresh-ledger replay. Every attempt is recorded before networking.

Parent is5edda3ee3be500c25f90038ef6a70705eedabeff. Original898 four bodies
are preserved outside proposed/. Seven helper pins join exact parent Git. Use
existing provider.admit_raw directly for original ZIP/all13 bodies/producer/
first-observed native identities; never call its model dependencies/forwards.
Root supplies exact ZIPs and safe fresh extraction roots. No GT is uploaded.

Upload is explicitly PCM24 gain1/no-dither/no-clipping, with native readback,
container/PCM identities and quantization loss<=one24bitLSB. Nonfinite or abs>=1
refuses before POST. No rescale, filters, EQ, fitting, normalization or frame
repair. Output WAVs must retain44100Hz/ch2/1323000frames. Unknown output geometry
refuses; WAV does not imply a native preservation guarantee.

Save bass.wav and drums.wav unchanged. Sum decoded float32 samples in float64,
round once to float32, write combined-rhythm.wav as native FLOAT; record source
PCM hashes, roundoff and raw peak. FLOAT sum may exceed1.0: no clipping or gain
is applied. Product headroom/listening mastering is separate from this raw test.
OUTPUTS-SEALED.json status all_three_outputs_sealed_before_gold binds all3.
Both cases must seal before numerical GT loading.

Primary unfitted teacher metric compares saved combined output against
GTbass+GTkick+GTnonkick, with the original10dB positive-reference SNR criterion.
Zero reference cannot pass vacuously. Separate bass/full-drums SNR are diagnostic.
Saved existing SWbass+SWdrums is measured against the SAME new GTsum, without any
model replay/selection. Prior FT/SW individual failures remain retained. No
perhead kick/3dB improvement gate applies to the changed combined requirement.
Whole-window support makes off-support vacuous, not a pass; no hat/attack/vocal/
expert/unseen/original-master claims. CLI0 is not quality acceptance: inspect
both applicable_screen_passed flags in AUDIOSHAKE-PILOT-RESULT.json separately.

## Cloud interface (no execution authorized by source alone)

Each operation uses original600s/3072MiB/CPU2 guard, min1536/floor256. Provider
queue fit remains unknown; no profile increase or retry. Commands use
python -B development/audioshake-public-pilot/runner.py:

    --mode preflight --work-root LEDGER_NEW --confirmed-credits 10
    --mode case --case ORION --extracted-root RAW_ORION --original-zip ORION_ZIP --ledger LEDGER_NEW --work-root BOTH_WORK/ORION
    --mode case --case WEB_CRAWLER --extracted-root RAW_WEB --original-zip WEB_ZIP --ledger LEDGER_NEW --work-root BOTH_WORK/WEB_CRAWLER
    --mode score --case ORION --extracted-root RAW_ORION --original-zip ORION_ZIP --both-case-work BOTH_WORK --work-root SCORES/ORION
    --mode score --case WEB_CRAWLER --extracted-root RAW_WEB --original-zip WEB_ZIP --both-case-work BOTH_WORK --work-root SCORES/WEB_CRAWLER

10 is last root-observed balance, not future balance proof; only4 is reserved.
Only preflight/case receive environment AUDIOSHAKE_PILOT_API_KEY. Scoring/source
controls have no credential. No key/rawAPIbody/signedURL/arbitrary error string
is exported. Typed terminal fields, numericHTTPstatus and static own refusal
enums are retained; unknown reasons are null. No auth forwarded to storage.

17prospective controls adapt existing billing/native/typedmetadata/POST/barrier
checks. Existing native test verifies a real saved FLOAT0.75+0.75 sum stays1.5,
without clipping or gain. No tests/imports/audio/API executed locally. Return
six provider/combined WAVs only if root elects retention, plus metadata/ledger/
conversion/guard receipts; never raw13 ZIPs, GT, credentials or capabilitylinks.
Independent peer/root owns publication, actual validation and interpretation.
