# Final run: dry run on today's main (2 January 2027)

`tools/ops/final_run.py` against main `50a40489`. No build, no machine opened, nothing paid or published. The build
was replayed from two finished, owner-approved builds (123, 69); the DJ was a free stand-in with a made-up price. The
sheet reading, records, folders and packing were the real code. Store numbers only.

## What worked (measured)

| Case | Result |
|---|---|
| Engine guard | Main accepted: holds `86f7d03f` and `817be6f1`, no `DJAI_` switch set. |
| Hand out | Songs taken in the order asked. `check` over `18,53-150`: this machine is ready; the one input missing is 130's parts, as planned (packed from 110). |
| Approved bytes | 123 `867a439f…` and 69 `3f30cf75…`: finished, by the owner, no question, US$0. |
| Resume | Same command again: both skipped, only the failed number fetched again. |
| Hold back | Other bytes than approved: `held`, "NOT the bytes the owner approved". A sheet fault: `held`, fault named. A DJ "ready, not approved": `held`, outcome `usable`. |
| Failures | Input not there: recorded with the reason, tried again. A song the run died on twice: passed over. DJ silent on two songs in a row: stop, exit 4. |
| Money | US$1.00 limit: stopped before the song that could pass it (exit 4), also after a restart. |
| Pack | `finished` with 123 and 69: a zip of 2 songs. |
| Tests | `tests/test_final_run.py`: 34 passed (33 on main, 1 new). |

## One repair (this branch, not merged)

A song that failed after the DJ was paid, then tried again, lost the first payment from its record, so after a restart
the machine limit could be passed by what failed tries had cost. The record now adds both. Test first.

Left as is: a process that crashes during a DJ call has no record of that call (at most one song's cap, US$0.50, per
crash). For a held `usable` song the numbers-only record has no reason; it is in `held/NN_checked.json` (private).

## Not tried

A real build; the real DJ; the listener and its money (`listening.json`, code unchanged); sending files from a
session; two machines at once.

## Needed from the lead before ten machines start

1. **The final commit**, full number, on the remote: `--commit`, and `--contains` for gate A's last one.
2. **The approved bytes at that commit:** 123 and 69 as above, or new ones. Both go on every machine's command;
   123 is also `--also` (built first, stops a machine that differs).
3. **The songs:** still `18,53-150` (99)? The private list now holds 243 recordings, 127 of them with parts.
4. **Slow songs:** confirm the `--first` lists of `20270101-final-run.md` section 3, or send the numbers whose last
   reading on the final commit had a grid fault. The old lists come from older engines.
5. **Variables on every machine:** `DJAI_DJ_VIA=client`, `DJAI_DJ_MODEL=<name: please say>`,
   `DJAI_QWEN_API_KEY=placeholder`, `DJAI_QWEN_ENDPOINT=https://dashscope-intl.aliyuncs.com/compatible-mode/v1`.
   No other `DJAI_` switch.
6. **Environment of every machine:** GitHub access to the private releases; hosts `lrclib.net`, `huggingface.co`,
   `cloud.cp.jku.at`, `dashscope-intl.aliyuncs.com`; the listener's key saved for the last one; 12 GB memory or more.
7. **Money:** `--cap-usd 0.50 --most-usd 5.50 --most-listen-usd 0.70` still the limits?
8. **Where finished files go** (they leave by the chat; its size limit was not tried).

**Time:** the old plan says 3 to 5.5 h a machine. It is probably low for long songs: on the intro branch, 114's
grid stage alone took 27 min here. Time one long song at the final commit before fixing the lists.
