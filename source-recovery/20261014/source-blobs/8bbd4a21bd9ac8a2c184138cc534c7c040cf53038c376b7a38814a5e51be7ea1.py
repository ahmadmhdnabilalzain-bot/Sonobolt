"""Update current terminal facts; keep historical sections unchanged."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root/'docs/ACTIVE-CHECKPOINT.md'
raw = path.read_bytes()
start = raw.index(b'### Current compact publication and authentic trial')
end = raw.index(b'### Evidence leading to the current compact epoch', start)
text = '''### Current compact publication and authentic trial

Source/evidence is published at ceef54b25c59baca903d318d4f24726d3e4e852a:
95 owned files, commit/push exit0, localHEAD/origin/main/native remote/GitHubAPI
all matched and worktree was clean after push. Static3575 tracked files/
128510466B/1427PythonASTs/769 originals/1027 cloud receipts/91 selected-document
links passed with zero errors and identical index/working bytes. Working and
staged diff checks exited0. Fresh CI37788445984 completed SUCCESS at that exact
commit: both platforms1502collected/1490pass/12skip/0failerror;
XML116.035s Linux/189.594s Windows. Five optional jobs and native/public steps
were skipped. Six exact metadata files preserve those separate CI results.

Original absolute parent trial SSH77536 ended1. Guard4fa92bfe55704e82be2e293ba441629e
FAILED2/372.6435778689993s/1353.5234375MiB, summaryUNSUPPORTED:
Local pulse irregularity requires a different transition policy. Both analyses
completed voice/sound/lyrics/pitch/notes; stems/sections unavailable. Both
analysis paths exist, but zero evaluated transitions, empty predictions/scores
and no plan/render/mix. Failed guard has no final unchanged-source assertion.
Separate read-only measurement23387c363cc440c28f00fe9e77f56a12 completed0,
source unchanged/1.008620048s/56.04296875MiB;113launchcore hashes had0errors
and192family identities separately matched. Compact maps9044267/9993398B
fit the unchanged16MiB limit. Firstsource worst original interval499→500 at
207.029116→207.563175s deviates.1161s; initial ingress windows stable on both.
111 source-bound integer placements satisfy unchanged.08/nativecapacity/cues,
as metadata only. No accuratebeat, executedplan or musical-quality claim.

Current causal local-pulse RED6826437a1e564d5db9b6688ca5b45732 FAILED1:
11cases exactly3intended originalwholetrack-veto failures/8pass/0error/skip,
XML4.151s; guard5.226576779s/181.84375MiB.122 frozen identities separately
matched after the failed guard. Four literal copies ended0. The source is
unchanged while a staged single-planner repair is prepared: require stable
original intervals in actual incoming/outgoing overlaps and retain the original
pair residual limit. No later ingress cue search, new tolerance or repaired
timestamp. GREEN and production integration are pending; no unchanged authentic
retry is authorized. Registry currently1047literal records; newly preserved
metadata/docs are unpublished. No numerical cloud job is running.

Seventh native local cleanup completed0 after original physical/hash/index/
publishedceef54b checks immediately before each exact removal:32 redundant
staging files/425352logicalB, zero directories.192 retained family/source
authorities and121production rows matched postflight. Independent postflight
is pending. Cumulative1152files/209605921logicalB; no measured physicalfree
delta or model/environment leaf preservation claim. No old executor may replay.
Active sources, media, models, environments, receipts and unpublished work stay
protected. The full expert-DJ/music-understanding acceptance remains unfinished.

'''
newline = b'\r\n' if b'\r\n' in raw else b'\n'
new = text.encode('utf-8').replace(b'\n', newline)
assert raw[:start]+raw[end:] == (raw[:start]+new+raw[end:])[:start]+(raw[:start]+new+raw[end:])[start+len(new):]
path.write_bytes(raw[:start]+new+raw[end:])
print('Current checkpoint terminal facts updated; history byte-preserved.')
