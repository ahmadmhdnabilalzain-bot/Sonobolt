# Read-only MVSEP preflight

This auxiliary probe observes account and response structure before the proposed
thirty-song batch. It creates no separation, uploads no audio, changes no account
setting, purchases nothing and installs no model. Canonical source and permanent
tests remain unchanged at parent7c65a9b5b8ff9b6fd94de4e866e95f794afdf484.

## Cloud interface

```
python development/playlist24-batch/preflight.py --output NEW_REPORT.json
```

The cloud job supplies `MVSEP_API_KEY` from its GitHub secret. The key is not a
command argument and is only sent to the fixed HTTPS de2.mvsep.com origin, in
the documented query parameter for GET user and GET account queue summary.
The public algorithms GET receives no key. No redirect or network retry is
allowed; TLS verification remains enabled. Existing requests2.34.2 is required,
with10s connect/30s read timeout,60s checked response budget and2MiB JSON cap.
The outer workflow supervisor provides the hard process-tree deadline.

The three endpoints are `/api/app/user`, `/api/app/queue/summary`, and
`/api/app/algorithms`. Account success, premium_enabled, premium_minutes and
current_queue count/shape are projected. Queue counts and model63 match count,
orientation, price coefficient and option structure are observed. Daily free
quota remaining is unknown, not inferred from credit balance or history.

`--existing-result` optionally uses the private `MVSEP_OUTRO_INPUTS` JSON's
source URL to derive the already-existing job. It must be a recognized same-host
MVSEP temporary MP3 path with consistent folder/hash prefix and no unsupported
query keys. A malformed or unknown descriptor is skipped, never guessed. The
known task is only GET-polled with mirror0 and no key; no audio is downloaded.
Do not inject this additional private secret unless the optional read is desired.

## Response trust boundary

`safe_shape`, `number`, `project_response`, `existing_hash` and injectable
`run_probe(...,fetch=...)` expose pure seams for independently authored controls.
Structure copies only fixed allowlisted schema keys, types, counts and bounded
item samples. Unknown key names and ALL arbitrary string values are omitted.
Only finite nonnegative numeric fields, fixed status enums, and documented0/1
account flags can enter value projections. The report never contains raw JSON,
provider messages, user name/email, echoed token, job hash, private URL or request
exception text. Exceptions become fixed categories; stdout gives status only.
The report is exclusively created and cannot overwrite prior evidence.

The eligibility boolean only describes observed free serial configuration:
authenticated account, credit spending disabled, empty queue and one available
standard model63 record. It does not establish the remaining daily quota, free
API admission of a new job, successful thirty-song processing, stem quality or
permission to upload. A successful observation can still report eligibility
false. HTTP/auth failures remain explicit typed observations, without raw error
strings. Probe failure does not trigger account toggles, retries or another host.

Primary contracts: https://mvsep.com/en/full_api and
https://mvsep.com/misc/mvsep-openapi-spec.json; quotas https://mvsep.com/en/plans.
The OpenAPI response schemas are incomplete. This probe closes actual structure
only, not provider behavior by assumption. No target execution, API request,
audio processing or model acquisition was performed locally during preparation.
