# Final run: song order, machines, money (2 January 2027)

Store numbers only. Environment for the machines: `Sonobolt`.

## Order

72 (5 h) and 96 (over 4 h) as the lead gave them; then 95, 114, 103; the rest by length times tempo stretches,
longest first. Lengths measured from the 98 recordings (8.3 h of audio). Stretches: 2 for 71 and 73, 1 for all others
(**not yet checked**: asked of the two-tempo session).

`72,96,95,114,103,71,73,121,107,78,60,120,82,93,128,77,122,105,119,150,127,89,56,106,88,64,62,85,129,70,84,87,108,86,81,55,53,76,146,102,92,18,110,104,91,74,111,99,68,58,79,147,61,80,101,54,59,125,83,131,145,69,126,94,63,100,118,149,97,140,148,109,116,124,75,90,112,143,142,65,66,113,136,144,67,57,135,137,98,132,133,138,117,139,115,141,134`

## Ten machines

Every command has `--also 123`. `--songs` is the machine's list (no `--share`). The tool builds the `--first` songs in
number order, then the rest in number order; it does not keep the order written.

| Machine | Songs | h (estimate) | `--songs` | `--first` |
|---|---|---|---|---|
| M01 | 1 | 5.3 | `72` | `72` |
| M02 | 3 | 5.0 | `96,113,133` | `96` |
| M03 | 8 | 4.9 | `59,63,68,95,116,137,142,146` | `95` |
| M04 | 9 | 5.2 | `54,65,98,99,102,109,114,126,141` | `114` |
| M05 | 9 | 5.2 | `66,92,94,101,103,111,115,132,148` | `103` |
| M06 | 13 | 5.0 | `71,75,79,81,106,110,117,118,125,128,129,136,150` | `128` |
| M07 | 13 | 5.0 | `18,58,70,73,83,86,88,93,100,119,124,138,144` | `93` |
| M08 | 14 | 5.2 | `57,61,74,76,82,85,89,90,97,105,108,121,134,145` | `82,121` |
| M09 | 14 | 5.2 | `53,62,87,91,107,120,122,127,131,135,139,140,143,147` | `107,120` |
| M10 | 13 | 4.9 | `55,56,60,64,67,69,77,78,80,84,104,112,149` | `60,78` |

130 is not built: it is packed from 110's file.

**The hours are rough.** One build of an ordinary song took 2.0 to 3.7 s a second of audio here (68 took 8.5): 3.0 is
used, plus 5 min a song. 95, 114 and 103 are assumed at 150 min (not timed). A song with a grid fault is built again
on other maps and takes several times its estimate; which songs will do that is not known.

## Money

| Limit | Means |
|---|---|
| `--cap-usd 0.50` | One song, the DJ's written calls. Looked at before each question, so one call (about US$0.40 at most) can go past it. |
| `--most-usd 5.50` | One machine. No song is started if what is spent plus 0.50 would pass it (exit 4). Kept over restarts with `353bac28`. |
| `--most-listen-usd 0.70` | One machine, the listener. Each request is charged at its worst before it is sent; also US$0.15 a song. |

| 99 songs, ten machines | US$ |
|---|---|
| At most: DJ (10 × 5.50, each up to one call over) | about 59 |
| At most: listener (10 × 0.70) | 7 |
| **At most in all** | **about 66** |
| Typical: DJ, every unapproved song asked at 0.27 | about 26 |
| **Typical in all** (listener between 0 and 7) | **about 26 to 33** |

0.27 is the mean of five rounds on record (91 0.16, 139 0.13, 136 0.30, 137 0.32, 132 0.45). The dry run used a
stand-in, so it measured no cost. A song with a measured fault is not asked about, which lowers the sum.
The listener is the Qwen key inside the owner's US$8 (DJAI-657, about 0.28 used). The DJ with `DJAI_DJ_VIA=client`
is the signed-in `claude` command of the machine: what it reports is counted; whose account pays depends on that
sign-in, which was not checked.

## The DJ's model

The code has **no default**: with `DJAI_DJ_MODEL` unset the DJ cannot be asked and `final_run` refuses to start.
DJAI-542 pins one exact model by its full ID in private configuration. It must be set on every machine.

## Finished files

`final_run` uploads nothing. `2026-12-29.md` records that uploading release assets was refused from a cloud session
(not tried again). Until that is solved, files leave a machine by its chat.
