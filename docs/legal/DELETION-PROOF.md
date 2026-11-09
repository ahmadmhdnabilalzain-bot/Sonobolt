# Deletion proof: how we show that audio was deleted and never backed up

8 November 2026. Internal procedure, written so that the UAE Data Office, a consumer inspector, a court or a court-appointed expert can follow it without us. It backs these promises: Terms 9.1, 9.2 and 9.4, Privacy 4 and 7, Copyright Policy 1.

**Status: not yet true.** The product today deletes on schedule but records almost none of the evidence below. The gaps are D1 to D11 in `CODE-CHANGES.md` section 5. They are launch blockers, because the Terms and the Privacy Policy now describe the deletion log, the cancelled link and the backup exclusion as fact.

## 1. What we promise

1. Uploaded songs, stems and working files are deleted as soon as the mix render is ready (Terms 9.1). A job that ends without a mix loses all its audio when it ends.
2. The finished mix is deleted 24 hours after its link is sent, and the link is cancelled at the same time (Terms 9.2).
3. No backup or snapshot ever holds audio, stems or mixes (Terms 9.4, Privacy 7).
4. No log or event holds audio, lyrics or file names (Privacy 7).

Why this matters in law: PDPL Art 5(7) (no retention after the purpose is spent) and Art 7(1) and (4) (security; the record of processing must state "the mechanism for erasing"); Copyright Decree-Law 38/2021 Art 1 (even temporary storage is reproduction, so every hour we keep a copy counts); Electronic Transactions Decree-Law 46/2021 Arts 6 and 18 (a stored electronic record is admissible evidence). All read on uaelegislation.gov.ae; links in `RED-TEAM.md` section 2.

## 2. The four pieces of evidence

### 2.1 The deletion log (D1, D2, D3)

One append-only file, `deletions.jsonl`, on the data volume next to `notices.jsonl`. One JSON line per deleted file:

| Field | Meaning |
|---|---|
| `seq` | Line number, starting at 1, no gaps |
| `at` | UTC time the deletion succeeded |
| `job` | Job number |
| `kind` | `upload`, `song`, `stem`, `work`, `mix`, `temp`, `error_file` |
| `sha256`, `bytes`, `created`, `mtime`, `method` | Size, creation and last-change times and how it was deleted. The hash is of the file as it was just before deletion, taken for uploads, songs (hard links of the uploads), the mix, records and invoices. Stems, working files and temp files have `sha256: null` and are identified by size, `mtime` and class: hashing tens of GB of intermediates is not worth the minutes it adds to every job, and nobody holds a hash to match them to. The hash is taken ahead of the deletion and reused only if size and `mtime` are unchanged |
| `reason` | `render_ready`, `link_expired`, `job_failed`, `withdrawn`, `account_deleted`, `takedown`, `stray_24h`, `legal_hold_lifted`, and for housekeeping `record_expired` (the 6 and 7 year purges) and `temp_discarded` (a temp file a step made and threw away) |
| `prev` | SHA-256 of the previous line, so that editing or removing any line breaks every later one |

Extra lines, with the same `seq`, `at`, `job` and `prev`: `token_cancelled` when a download token is cancelled, `hold_set` and `hold_lifted` for a legal hold (so audio kept past its time is explained), and `record_purged` when a 6-year record or a 7-year invoice is deleted.

No line holds audio, a file name, a song title, an email or an IP address. Upload hashes are the same values as `files_sha256` in the job's `attestation.json`, which ties each upload to its deletion.

Kept 6 years from the deletion (Privacy 4), then purged with a `record_purged` line.

### 2.2 Daily anchor (D4)

Once a day the service emails the latest `seq` and its line hash to management@quotesdone.com. The receiving mail server's timestamp is outside our control, so a log rewritten later no longer matches the emails. Keep these emails for 6 years. If the mailbox changes, keep the old one readable. The chain alone cannot show that the last line was edited, that the tail was cut off, or that the whole file was rewritten with a recomputed chain; the anchors can. `python -m djai.lean.web.deletion_log verify --anchor SEQ:SHA` checks the file against any anchor email, the daily audit checks every anchor the service has sent, and `report` lists each anchor with the hash the file gives now at that line.

### 2.3 The storage is outside every backup (D5, D6, D7)

- All audio lives under one path, `DJAI_DATA/jobs` (`/data/djai/jobs` in the container), on one volume. Temporary files go to `DJAI_DATA/tmp` on the same volume (D6), not the system temp folder.
- At the host: automatic server backups off, no scheduled snapshots of the data volume, and the volume left out of any backup tool's include list. If the owner later backs up records (R1 in `CODE-CHANGES.md`), the backup copies only the record files by name, never the `jobs/*/uploads`, `songs`, `work` or `out` folders.
- No core dumps (container `ulimit core=0`), and swap off or encrypted, because both can write audio from memory to disk (D7).
- Evidence of the setting: on the day of launch and then every month, export the host's backup and snapshot settings for the server and the volume (control-panel screenshot and the provider's API or CLI output), date it and keep it with the monthly audit (section 3). Commit the non-secret deploy configuration to `deploy/`, so the git history shows what ran when.

### 2.4 Cancelled links and clean logs (D3, D8, D9)

- When the mix is deleted the stored token hash is removed and a `token_cancelled` line is written. The link then returns "expired" from a record with no token, not from a missing file.
- `/api/jobs/{id}/mix.mp3` and `/download/{token}` send `Cache-Control: private, no-store`, and any CDN in front of the app bypasses its cache for app routes, so no edge server keeps a copy of a mix (D8).
- Access logs stay off (uvicorn `--no-access-log`, no Caddy `log` block). Job events carry ids, stages, counts and error types only. The 24-hour `error.txt` traceback and the job log are deleted with the audio. A test fails if a log line contains a file name or title (D9).

## 3. Self-audit

**Daily, automatic (D10).** A task:

1. walks `DJAI_DATA` and the temp folder and finds every audio file, by extension and by content signature (ID3, `fLaC`, `RIFF....WAVE`, `OggS`, `ftyp`, MPEG frame sync);
2. flags any audio file whose job is past its deletion time, or that belongs to no live job, unless a legal hold covers it;
3. deletes what it flags, through the normal deletion path, so the deletion is logged with reason `stray_24h`;
4. re-reads the whole deletion log and checks every `prev`;
5. writes `audits/YYYY-MM-DD.json` (counts, findings, chain result, no file names) and emails the owner if anything was found or the chain fails.

**Monthly, by the owner (about 20 minutes).** Record the answers in `audits/YYYY-MM.md`:

1. Last 30 daily audits present and clean? If not, what was found and fixed.
2. Chain check passes, and the last daily anchor email matches the log.
3. Pick five jobs from the month. For each: every hash in `attestation.json` has an `upload` line; there is a `mix` line about 24 hours after the delivery email; there is a `token_cancelled` line; the job folder holds no audio.
4. Host backup and snapshot settings exported and saved (section 2.3).
5. Deployed version (git commit) noted.

Keep audits for 6 years. Do not edit an old audit: add a dated correction instead.

## 4. How an authority or court can check a claim

Asked "did you keep my songs?" or "prove you deleted job X", we hand over, for the job and the period:

1. the job's `attestation.json` (upload hashes and time) and the order record;
2. the deletion log lines for the job, and the full log so the chain can be checked;
3. the daily anchor emails for the dates involved, with headers;
4. the host backup and snapshot settings saved for those months;
5. the daily and monthly audits for those months;
6. the git commit that was running, with its tests and this procedure.

An expert checks it this way: recompute each line's hash and compare with the next line's `prev`; compare the line hashes on the anchor dates with the emails; match each upload hash to an `upload` line; confirm the times against Terms 9.1 and 9.2; confirm the host settings show no backup or snapshot of the volume; and, if allowed, list the live `jobs/` folder to see it holds no audio for closed jobs. With the authority's agreement, an expert may also run the daily audit task in their presence.

Personal data in this pack is limited to the job and account records the request concerns (PDPL Art 4(3) and Art 15(3)(b)).

## 5. Limits we state openly

- Deletion removes a file from the file system. It does not overwrite the disk, and on SSD or cloud block storage the old blocks can survive until reused. The Service cannot reach them, but a forensic image of the raw disk might. Host disk encryption (C13) protects a stolen or discarded disk, not a running one. Per-job encryption keys destroyed at deletion would close this; not planned.
- The log proves what our software recorded. It cannot prove a negative about copies outside our servers: the customer's own download, a mail provider's copy of the email (which carries a link, never audio), or a host's internal replication of the live volume, which is part of that volume and not a backup we can restore from.
- The chain and the daily email show that the log was not rewritten after the email was sent. They do not stop someone with server access from writing a false line before it. The monthly sample check and the host settings are the controls on that.
- Until D1 to D11 ship, none of this evidence exists, and the honest answer to an authority is the code and its tests (`retention.py`, `tests/test_lean_web_retention.py`).
