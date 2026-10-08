# Verified optimized connected release

The parent executed the unchanged 29-case gate after the actual 23-failure /
6-control RED. **All 29 cases passed**, with zero failures, errors or skips;
JUnit time was **29.500 seconds**. The retained XML and guard receipt were read
locally as data after the run; no test or model execution occurred locally.

- Guard: `a2c560e106f24713a41456b2bff95f35`
- Outcome: complete, exit 0, production source unchanged
- Outer elapsed: 30.329445837 seconds
- Sampled process-tree peak: 59.43359375 MiB
- Limits: one 600-second deadline, 3072-MiB process-tree ceiling,
  256-MiB available-memory floor
- XML: `.runtime/cloud-reports/spleeter-optimized-connected-green.xml`
- Guard: `.runtime/cloud-reports/spleeter-optimized-connected-green-guard.json`

## Accepted source identities for the next clone gate

| Relative file | Bytes | SHA-256 |
| --- | ---: | --- |
| `jobs.py` | 29518 | `8df2fc25c157747727fba1f34d357a625cf333cbb8a1c54f2f469e5589b9b695` |
| `runtime/isolated_backend.py` | 17246 | `754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d` |
| `runtime/selection_verifier_candidate.py` | 15507 | `0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3` |

The tests remain exactly `131921ae17a5691e7d1fb3cf7f4ffba192124bc7fb1c14f278f14ff9f0dc5408`
and `8feffbc7a9d5531f18b9ace4263742ef27e88e230f0885a25b3b79da588505eb`.
All original 26 test-function ASTs are preserved. Independent source review
confirmed that only the helper-directory literal and verifier pin changed;
entry, worker, original runtime contract, external helper and dispatcher retain
their previously verified bytes. The default no-context route is unchanged.

This release permits the architecture-owned metadata clone packet to bind the
backend/verifier pair above and earn its own RED/GREEN gate. It does not establish
an authentic cloned prefix, new runtime seal, actual TensorFlow inference,
complete guarded PJS execution, speed for that complete route, or musical quality.
The connected gate uses numerical/process boundary fakes and genuine file,
schema, context, source, output, callback and cleanup checks.

`GREEN-FREEZE.json` and `IMPLEMENTATION.md` retain their historical pre-GREEN
state and exact bytes. This new receipt records the later verified result without
rewriting that frozen evidence. `VERIFIED-RELEASE.json` binds the retained actual
receipts and current release files.
