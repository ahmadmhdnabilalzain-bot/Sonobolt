"""tools/runpod/runner.py: cap math, the floor rule, the allow-list and the refusal paths. RunPod is a fake; nothing
reaches the network or starts a pod. Run: python -m pytest tools/runpod/test_runpod.py"""
import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import runner as R  # noqa: E402

BUDGET = {"total_cap_usd": 24, "per_run_cap_usd": 6, "balance_floor_usd": 12.0}
JOB = {"entry": "tools/x/pod_entry.sh", "ship": ["tools/x", "src/djai/lean"], "image": "runpod/pytorch:1.6.0-cu1281",
       "gpus": ["NVIDIA RTX A5000", "NVIDIA L4"], "min_vram_gb": 20, "max_price_per_hr": 0.60, "disk_gb": 80,
       "max_hours": 1.0, "inputs": None, "weights_release": "djai-private-w", "weights_globs": ["*.ckpt"]}
JOBS = {"jobs": {"smoke": JOB}}
ROWS = [{"id": "NVIDIA L4", "vram": 24, "price": 0.59, "stock": "High"},
        {"id": "NVIDIA RTX A5000", "vram": 24, "price": 0.27, "stock": "Low"},
        {"id": "NVIDIA RTX 4090", "vram": 24, "price": 0.34, "stock": "High"},
        {"id": "NVIDIA RTX A4500", "vram": 20, "price": 0.25, "stock": "None"}]


# ------------------------------------------------------------------ the committed files
def test_committed_budget_and_jobs():
    b = R.load("budget.json")
    assert b["total_cap_usd"] == 24 and b["per_run_cap_usd"] == 6 and b["balance_floor_usd"] == 0.0     # max(0, 13.59 - 24), DJAI-246
    jobs = R.load("jobs.json")
    j = R.validate_job("stems-finetune-smoke", jobs)          # shape only; the entry lands with PR #255
    assert j["entry"] == "tools/stemtrain/pod_entry.sh" and j["weights_release"].startswith("djai-private-")
    assert "PR #255" in j["_note"]


def test_example_job_refuses_while_its_entry_is_missing():
    with pytest.raises(R.Refused, match="not at this ref: tools/stemtrain/pod_entry.sh"):
        R.validate_job("stems-finetune-smoke", R.load("jobs.json"), lambda p: p != "tools/stemtrain/pod_entry.sh")


STEMS_ORDER = ["stems-finetune-smoke", "listen-render", "eval-scoreboard", "eval-competitors", "train-drums", "train-drums-cont", "eval-parts",
               "train-bass", "train-bass-cont", "eval-parts", "listen-render"]    # listen-render: baseline, then best    # docs/stems/LAUNCH-ORDER.md


OWN3 = {"own3-baseline", "own3-surgery", "own3-train", "own3-eval"}          # tools/runpod/own3; tests at the end of this file
NOT_STEMS = {"alm-ear-test", "runpod-smoke", "stems-batch", "groove-batch", "words-batch", "splitter-bench", "resplit-mega"} | OWN3          # jobs outside tools/stemtrain (alm-ear-test DJAI-310; its own test below)


def test_every_committed_job_is_valid_and_costed_within_the_cap():
    jobs, b = R.load("jobs.json"), R.load("budget.json")
    for name in jobs["jobs"]:
        j = R.validate_job(name, jobs)
        assert j["max_price_per_hr"] <= 0.80 and j["max_hours"] <= 5.5
        assert j["dispatch_max_usd"] <= b["per_run_cap_usd"] <= 6
        if name in NOT_STEMS:
            continue
        assert j["entry"].startswith("tools/stemtrain/") and j["weights_release"] == "djai-private-stemtrain-weights-20261110"
        if name.endswith("-cont"):
            assert j["inputs"]["release"] == j["weights_release"] and j["inputs"]["patterns"]
    assert {"stems-finetune-smoke", "eval-scoreboard", "eval-competitors", "train-drums", "train-drums-cont", "eval-parts", "train-bass",
            "train-bass-cont", "train-vocals", "listen-render"} | NOT_STEMS == set(jobs["jobs"])
    # the order, from first to last, costs at most the owner's total (expected high end; eval-parts and listen-render run twice)
    high = sum(jobs["jobs"][n]["est_usd_high"] for n in STEMS_ORDER)
    assert high == pytest.approx(20.56) and high <= b["total_cap_usd"]
    orders = [jobs["jobs"][n]["run_order"] for n in dict.fromkeys(STEMS_ORDER)]    # eval-parts: first use
    assert orders == sorted(orders)


def test_alm_ear_test_job_is_bounded_and_returns_text_only():
    """DJAI-310: at most US$3.00, cards at most US$0.80/h with 48 GB, entry under tools/alm_ear, inputs from its own
    private draft release, no weights release (nothing but text comes back)."""
    j = R.validate_job("alm-ear-test", R.load("jobs.json"))
    assert j["entry"] == "tools/alm_ear/pod_entry.sh" and j["ship"] == ["tools/alm_ear"]
    assert j["dispatch_max_usd"] <= 3.00 and j["max_price_per_hr"] <= 0.80 and j["min_vram_gb"] >= 44
    assert j["inputs"] == {"release": "djai-private-alm-ear-test-20261116", "patterns": ["alm-ear-clips-v1.tar"]}
    assert j["weights_release"] is None and not j["weights_globs"] and "versions" not in j
    worst = (j["max_price_per_hr"] + R.disk_usd_per_hr(j["disk_gb"])) * j["max_hours"]
    assert worst <= 3.00                     # even at the dearest allowed card for the whole pod life


def test_listen_render_job_is_valid_and_versioned():
    jobs = R.load("jobs.json")
    j = R.validate_job("listen-render", jobs)
    assert j["entry"] == "tools/stemtrain/jobs/listen-render.sh" and j["dispatch_max_usd"] <= 1.00
    assert j["inputs"]["release"] == "djai-private-playlist24-inputs-20261015"
    assert sorted(j["inputs"]["patterns"]) == ["06-*.mp3", "07-*.mp3", "30-*.mp3", "playlist24-inputs.json"]   # three songs only
    assert j["versions"] == ["baseline", "best"] and j["version_inputs"] == {"best": ["train-*_best.ckpt"]}
    assert j["listen_release_prefix"] == "djai-private-stems-listen" and "*.flac" in j["listen_globs"]
    assert not any(fnmatch_any(g, ["*.ckpt", "*.pt"]) for g in j["listen_globs"])
    assert R.with_version(j, "best")["version"] == "best"
    for bad in ("", "other", "baseline; x"):
        with pytest.raises(R.Refused, match="needs version"):
            R.with_version(j, bad)
    with pytest.raises(R.Refused, match="takes no version"):
        R.with_version(R.validate_job("train-drums", jobs), "best")


def fnmatch_any(g, pats):
    import fnmatch
    return any(fnmatch.fnmatch(g, p) for p in pats)


def test_listen_tag_and_routing_and_upload(tmp_path, monkeypatch):
    jobs = R.load("jobs.json")
    j = R.with_version(R.validate_job("listen-render", jobs), "baseline")
    assert R.listen_tag(j, "20261111") == "djai-private-stems-listen-baseline-20261111"
    assert R.listen_tag(R.validate_job("train-drums", jobs)) is None
    src = tmp_path / "out"
    (src / "listen/06-x").mkdir(parents=True)
    for f in ("listen/06-x/vocals.flac", "listen/LISTENING-SHEET.md", "listen/residual.json", "entry.log", "w/ep.ckpt", "x.wav"):
        (src / f).parent.mkdir(parents=True, exist_ok=True)
        (src / f).write_bytes(b"1")
    got = R.sort_outputs(src, j)
    assert sorted(r for _, r, _ in got["listen"]) == ["listen/06-x/vocals.flac", "listen/LISTENING-SHEET.md", "listen/residual.json"]
    assert [r for _, r, _ in got["text"]] == ["entry.log"] and [r for _, r, _ in got["dropped"]] == ["x.wav"] and [r for _, r, _ in got["weights"]] == ["w/ep.ckpt"]
    assert not any(r.endswith(".flac") for _, r, _ in got["text"])      # audio never reaches the workflow artifact
    calls = []
    monkeypatch.setattr(R, "release_is_draft", lambda tag, create: calls.append(tag) or True)
    monkeypatch.setattr(R, "listen_tag", lambda job, today=None: "djai-private-stems-listen-baseline-20261111")
    monkeypatch.setattr(R.subprocess, "run", lambda args, **k: calls.append(args[:4]) or type("P", (), {"returncode": 0})())
    rec = R.deliver(got, j, "7", tmp_path / "dest", upload=True)
    assert len(rec["listen"]) == 3 and all(x[3] == "in draft release djai-private-stems-listen-baseline-20261111" for x in rec["listen"])
    assert not list((tmp_path / "dest").rglob("*.flac"))
    rec = R.deliver(R.sort_outputs(src, j), j, "rehearsal", tmp_path / "d2", upload=False)
    assert all("not uploaded" in x[3] for x in rec["listen"])


def test_bad_listen_fields_refused():
    base = R.load("jobs.json")["jobs"]["listen-render"]
    for change in ({"listen_release_prefix": "public-listen"}, {"listen_globs": []}, {"versions": ["A b"]},
                   {"version_inputs": {"other": ["*"]}}):
        with pytest.raises(R.Refused):
            R.validate_job("listen-render", {"jobs": {"listen-render": {**base, **change}}})


def test_floor_zero_is_accepted_and_the_balance_bounds_the_room():
    b = R.load("budget.json")
    assert R.floor_of(b) == 0.0
    assert R.room_usd(3.40, 13.59, R.floor_of(b), b) == pytest.approx(3.40)
    assert R.room_usd(3.40, 2.00, R.floor_of(b), b) == pytest.approx(2.00)    # never below a zero balance


# ------------------------------------------------------------------ allow-list
@pytest.mark.parametrize("name", ["nope", "", "SMOKE", "smoke; rm -rf /", "../smoke", None])
def test_only_allow_listed_names(name):
    with pytest.raises(R.Refused):
        R.validate_job(name, JOBS)


@pytest.mark.parametrize("change", [{"entry": "/etc/passwd"}, {"entry": "tools/y/run.sh"}, {"ship": ["../outside"]},
                                    {"ship": []}, {"gpus": []}, {"max_price_per_hr": 5}, {"disk_gb": 2},
                                    {"max_hours": 9}, {"weights_release": "public-weights"},
                                    {"inputs": {"release": "x", "patterns": ["*"]}}, {"entry": "-rf"}])
def test_bad_job_entries_refused(change):
    with pytest.raises(R.Refused):
        R.validate_job("smoke", {"jobs": {"smoke": {**JOB, **change}}})


def test_good_job_passes():
    assert R.validate_job("smoke", JOBS)["name"] == "smoke"


# ------------------------------------------------------------------ cap math
def test_disk_rate_matches_stemlab():
    assert R.disk_usd_per_hr(40) == 0.01 and R.disk_usd_per_hr(120) == 0.02 and R.disk_usd_per_hr(80) == 0.02


def test_run_cap_hard_max_six():
    assert R.run_cap("2.50", BUDGET) == 2.5
    assert R.run_cap("6", {**BUDGET, "per_run_cap_usd": 50}) == 6.0          # budget.json cannot raise it
    for bad in ("6.01", "0", "-1", "", None, "nan", "inf", "two"):
        with pytest.raises(R.Refused):
            R.run_cap(bad, BUDGET)
    with pytest.raises(R.Refused):
        R.run_cap("5", {**BUDGET, "per_run_cap_usd": 4})


def test_room_is_the_smallest_of_cap_balance_and_total():
    assert R.room_usd(6, 30.0, 12.0, BUDGET) == 6          # cap binds
    assert R.room_usd(6, 14.0, 12.0, BUDGET) == 2.0        # floor binds
    assert R.room_usd(6, 11.0, 12.0, BUDGET) == 0.0        # below the floor: nothing


@pytest.mark.parametrize("rate,disk,room,hours,left", [(0.59, 0.02, 6.0, 9, 1e9), (0.27, 0.02, 1.0, 9, 1e9),
                                                        (0.59, 0.02, 0.4, 9, 1e9), (0.27, 0.02, 6.0, 1.0, 1e9),
                                                        (0.27, 0.02, 6.0, 9, 3000)])
def test_pod_life_worst_case_within_room(rate, disk, room, hours, left):
    life = R.pod_life_s(rate, disk, room, hours, left)
    assert (rate + disk) * life / 3600 <= room + 1e-9
    assert life <= hours * 3600 and life <= left and life >= 0


def test_pod_life_examples():
    assert R.pod_life_s(0.59, 0.02, 6.0, 12, 1e9) == int(6.0 / 0.61 * 3600 - R.SAFETY_S)     # about 9.75 h
    assert R.pod_life_s(0.27, 0.02, 6.0, 1.0, 1e9) == 3600                                   # the job's max_hours
    assert R.pod_life_s(0.59, 0.02, 0.30, 9, 1e9) < R.MIN_POD_S                              # under 30 minutes


def test_plan_follows_the_jobs_preference_and_limits():
    assert [r["id"] for r in R.plan(ROWS, JOB)] == ["NVIDIA RTX A5000", "NVIDIA L4"]
    assert R.plan(ROWS, {**JOB, "max_price_per_hr": 0.30}) == [ROWS[1]]
    assert R.plan(ROWS, {**JOB, "min_vram_gb": 48}) == []


# ------------------------------------------------------------------ the floor rule and paid preconditions
def test_floor_unset_refuses_and_names_the_value_to_commit():
    with pytest.raises(R.Refused, match=r"balance_floor_usd = max\(0, 36\.5900 - 24\.00\) = 12\.5900"):
        R.floor_of({**BUDGET, "balance_floor_usd": None}, 36.59)
    with pytest.raises(R.Refused, match="not set"):
        R.floor_of({**BUDGET, "balance_floor_usd": None})


def test_negative_floor_refuses():
    with pytest.raises(R.Refused, match="below zero"):
        R.floor_of({**BUDGET, "balance_floor_usd": 13.59 - 24})


def test_paid_preconditions():
    assert R.paid_preconditions("refs/heads/main", BUDGET, "3", "20.00", 20.004) == (3.0, 12.0)
    cases = [("refs/heads/claude/x", "3", "20", 20.0, "main"), ("refs/heads/main", "7", "20", 20.0, "at most"),
             ("refs/heads/main", "3", "", 20.0, "baseline"), ("refs/heads/main", "3", "21.00", 20.0, "not the balance"),
             ("refs/heads/main", "3", "12.00", 12.0, "spent")]
    for ref, cap, base, bal, msg in cases:
        with pytest.raises(R.Refused, match=msg):
            R.paid_preconditions(ref, BUDGET, cap, base, bal)
    with pytest.raises(R.Refused, match="not set"):
        R.paid_preconditions("refs/heads/main", {**BUDGET, "balance_floor_usd": None}, "3", "20", 20.0)


# ------------------------------------------------------------------ paid run with a fake RunPod
class FakeApi:
    def __init__(self, balance=20.0, rows=ROWS, pods=()):
        self.bal, self.rows, self.pod_list = balance, rows, list(pods)
        self.created, self.terminated = [], []

    def balance(self):
        return self.bal

    def gpu_list(self):
        return self.rows

    def pods(self):
        return self.pod_list

    def create(self, body):
        self.created.append(body)
        return {"id": "pod1", "costPerHr": 0.27}

    def terminate(self, pid):
        self.terminated.append(pid)
        for p in self.pod_list:
            if p["id"] == pid:
                p["desiredStatus"] = "TERMINATED"
        return True


@pytest.fixture
def paid_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JOB", "smoke")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("MAX_USD", "2.00")
    monkeypatch.setenv("BASELINE_BALANCE", "20.00")
    monkeypatch.setenv("JOB_T0", str(int(R.time.time())))
    files = {"jobs.json": JOBS, "budget.json": BUDGET}
    monkeypatch.setattr(R, "load", lambda name: json.loads(json.dumps(files[name])))
    monkeypatch.setattr(R, "git_has", lambda p: True)
    monkeypatch.setattr(R, "prepare", lambda job, wd: ("k", "ssh-ed25519 AAAA test"))
    return files


def test_paid_run_uses_one_pod_within_the_cap(paid_env):
    seen = {}

    def driver(api, job, g, life, disk, keys, workdir):
        seen.update(gpu=g["id"], life=life, disk=disk)
        return {"ended": "done", "exit_code": 0, "cost_estimate_usd": 0.1}

    api = FakeApi()
    assert R.run(api, driver) == 0
    assert seen["gpu"] == "NVIDIA RTX A5000" and seen["life"] == 3600          # the job's max_hours binds
    rec = json.loads(Path("runpod-out/run.json").read_text())
    assert rec["room_usd"] == 2.0 and rec["cap_usd"] == 2.0 and rec["floor"] == 12.0


def test_paid_run_refusals_start_nothing(paid_env, monkeypatch):
    api = FakeApi()
    for var, value, msg in [("GITHUB_REF", "refs/heads/claude/x", "main"), ("MAX_USD", "6.50", "at most"),
                            ("MAX_USD", "", "number"), ("BASELINE_BALANCE", "19.00", "not the balance")]:
        old = R.os.environ[var]
        monkeypatch.setenv(var, value)
        with pytest.raises(R.Refused, match=msg):
            R.run(api, lambda *a: pytest.fail("no pod"))
        monkeypatch.setenv(var, old)
    assert api.created == []


def test_paid_run_refuses_unset_floor(paid_env):
    paid_env["budget.json"] = {**BUDGET, "balance_floor_usd": None}
    with pytest.raises(R.Refused, match=r"max\(0, 20\.0000 - 24\.00\) = 0\.0000"):
        R.run(FakeApi(), lambda *a: pytest.fail("no pod"))


def test_paid_run_refuses_under_thirty_minutes(paid_env, monkeypatch):
    monkeypatch.setenv("BASELINE_BALANCE", "12.10")
    with pytest.raises(R.Refused, match="30 minutes"):
        R.run(FakeApi(balance=12.10), lambda *a: pytest.fail("no pod"))          # 0.10 above the floor


def test_paid_run_refuses_missing_entry(paid_env, monkeypatch):
    monkeypatch.setattr(R, "git_has", lambda p: p != JOB["entry"])
    with pytest.raises(R.Refused, match="not at this ref"):
        R.run(FakeApi(), lambda *a: pytest.fail("no pod"))


def test_paid_run_next_card_when_no_capacity(paid_env):
    tried = []

    def driver(api, job, g, life, disk, keys, workdir):
        tried.append(g["id"])
        return None if len(tried) == 1 else {"ended": "done", "exit_code": 0}

    assert R.run(FakeApi(), driver) == 0 and tried == ["NVIDIA RTX A5000", "NVIDIA L4"]


def http_error(code, body):
    return R.D.urllib.error.HTTPError("https://rest.runpod.io/v1/pods", code, "x", {}, io.BytesIO(body))


def test_run_pod_no_capacity_answer_tries_the_next_card(paid_env, tmp_path):
    api = FakeApi()

    def create(body):
        raise http_error(500, b'{"error":"create pod: There are no instances currently available","status":500}')

    api.create = create
    assert R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path) is None
    assert api.terminated == []


@pytest.mark.parametrize("err", [http_error(500, b"internal error"), http_error(502, b""), TimeoutError("timed out")])
def test_run_pod_other_create_errors_end_our_pods_and_stop(paid_env, tmp_path, err):
    api = FakeApi(pods=[{"id": "ghost", "name": "sonobolt-run-smoke-1", "desiredStatus": "RUNNING"},
                        {"id": "theirs", "name": "owner-pod", "desiredStatus": "RUNNING"}])

    def create(body):
        raise err

    api.create = create
    with pytest.raises(R.CreateFailed):
        R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert api.terminated == ["ghost"]


def test_paid_run_does_not_try_another_card_after_an_unclear_create_error(paid_env):
    api = FakeApi(pods=[{"id": "ghost", "name": "sonobolt-run-smoke-1", "desiredStatus": "RUNNING"}])
    tried = []

    def create(body):
        tried.append(body["gpuTypeIds"])
        raise http_error(500, b"boom")

    api.create = create
    assert R.run(api) == 1 and len(tried) == 1 and api.terminated == ["ghost"]
    assert "create failed" in json.loads(Path("runpod-out/run.json").read_text())["ended"]


def test_run_pod_refuses_a_dearer_pod_and_terminates_it(paid_env, monkeypatch, tmp_path):
    api = FakeApi()
    api.create = lambda body: {"id": "pod9", "costPerHr": 0.90}
    rec = R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert rec["ended"].startswith("refused") and api.terminated == ["pod9"]


def test_run_pod_body_and_self_deletion_time(paid_env, tmp_path):
    api = FakeApi()
    api.address = lambda pid, s: None
    t = R.time.time()
    rec = R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3000, 0.02, ("k", "ssh-ed25519 PUB"), tmp_path)
    body = api.created[0]
    assert body["name"].startswith("sonobolt-run-smoke-") and R.deadline_of(body["name"]) == int(body["env"]["POD_EXPIRES_AT"])
    assert body["cloudType"] == "SECURE" and body["interruptible"] is False
    assert body["volumeInGb"] == 0 and body["containerDiskInGb"] == 80 and body["gpuTypeIds"] == ["NVIDIA RTX A5000"]
    assert abs(int(body["env"]["POD_EXPIRES_AT"]) - (t + 3000)) < 5
    assert set(body["env"]) == {"PUBLIC_KEY", "POD_EXPIRES_AT", "JOB_ENTRY", "FETCH_S"}          # no token, no key
    assert "self_delete" in body["dockerStartCmd"][0] and 'bash "$JOB_ENTRY"' in body["dockerStartCmd"][0]
    assert rec["worst_case_usd"] == round(0.29 * 3000 / 3600, 4) and api.terminated == ["pod1"]


# ------------------------------------------------------------------ outputs and cleanup
def test_outputs_sorted_audio_never_in_the_artifact(tmp_path):
    src = tmp_path / "out"
    (src / "sub").mkdir(parents=True)
    (src / "metrics.json").write_text("{}")
    (src / "entry.log").write_text("ok")
    (src / "sub" / "model.ckpt").write_bytes(b"0" * 10)
    (src / "vocals.wav").write_bytes(b"RIFF")
    (src / "big.log").write_bytes(b"0" * (R.TEXT_MAX_BYTES + 1))
    got = R.sort_outputs(src, JOB)
    assert [r for _, r, _ in got["text"]] == ["entry.log", "metrics.json"]
    assert [r for _, r, _ in got["weights"]] == ["sub/model.ckpt"]
    assert sorted(r for _, r, _ in got["dropped"]) == ["big.log", "vocals.wav"]
    rec = R.deliver(got, {**JOB, "name": "smoke"}, "1", tmp_path / "art", upload=False)
    assert sorted(p.name for p in (tmp_path / "art").rglob("*") if p.is_file()) == ["entry.log", "metrics.json"]
    assert rec["weights"][0][3] == "not uploaded (rehearsal)"


def test_cleanup_terminates_only_ours_and_fails_on_leftovers():
    api = FakeApi(pods=[{"id": "a", "name": "sonobolt-run-smoke", "desiredStatus": "RUNNING"},
                        {"id": "b", "name": "someone-else", "desiredStatus": "TERMINATED"}])
    assert R.cleanup(api) == 0 and api.terminated == ["a"]
    api = FakeApi(pods=[{"id": "c", "name": "sonobolt-gpu-test", "desiredStatus": "RUNNING"}])          # not ours
    assert R.cleanup(api) == 0 and api.terminated == []
    api = FakeApi(pods=[{"id": "d", "name": "sonobolt-run-smoke-1", "desiredStatus": "RUNNING"}])
    api.terminate = lambda pid: False          # could not be ended: the leak fails the job
    assert R.cleanup(api) == 1


def test_sweep_ends_only_our_pods_an_hour_past_their_deadline():
    now = 2_000_000_000
    pods = [{"id": "old", "name": f"sonobolt-run-smoke-{now - 3601}", "desiredStatus": "RUNNING"},
            {"id": "live", "name": f"sonobolt-run-smoke-{now + 600}", "desiredStatus": "RUNNING"},
            {"id": "grace", "name": f"sonobolt-run-smoke-{now - 3000}", "desiredStatus": "RUNNING"},
            {"id": "other", "name": "sonobolt-gpu-test", "desiredStatus": "RUNNING"},
            {"id": "plain", "name": "sonobolt-run-smoke", "desiredStatus": "RUNNING"}]
    api = FakeApi(pods=pods)
    assert R.sweep(api, now) == 0 and api.terminated == ["old"]


def test_main_reports_refusal_with_exit_2(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JOB", "not-a-job")
    assert R.main(["runner.py", "check"]) == 2
    assert "not in tools/runpod/jobs.json" in json.loads(Path("runpod-out/refused.json").read_text())["refused"]


def test_digest_prints_the_summaries_and_the_log_tail_within_its_limit(tmp_path, monkeypatch):
    src = tmp_path / "out"
    (src / "listen").mkdir(parents=True)
    (src / "steps.jsonl").write_text('{"step": "gate0", "exit": 1, "s": 3}\n')
    (src / "status.json").write_text('{"mode": "smoke", "exit": 1, "required_failed": "gate0", "degraded": "fetch_eval"}')
    (src / "entry.log").write_text("\n".join(f"[{i} s] step s{i}" for i in range(100)))
    (src / "vocals.flac").write_bytes(b"fLaC")
    (src / "other.json").write_text("{}")
    d = R.digest(src)
    assert d.index("----- status.json") < d.index("----- steps.jsonl") < d.index("----- entry.log")
    assert "required_failed" in d and "step s99" in d and "step s59" not in d and "vocals" not in d and "other.json" not in d
    monkeypatch.setattr(R, "DIGEST_MAX_BYTES", 120)
    assert "not printed (digest limit)" in R.digest(src)
    assert R.digest(tmp_path / "none") == "(no outputs)\n"


def test_mirror_zips_text_outputs_into_the_draft_release_and_refuses_audio(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JOB", "eval-scoreboard")
    monkeypatch.setenv("GITHUB_RUN_ID", "77")
    calls = []
    monkeypatch.setattr(R, "release_is_draft", lambda tag, create: calls.append(("draft", tag, create)) or True)
    run = lambda args, **k: calls.append(args) or type("P", (), {"returncode": 0})()       # noqa: E731
    assert R.mirror(run) == 0 and calls == []                    # nothing there yet: nothing copied
    (R.OUT / "eval-scoreboard").mkdir(parents=True)
    (R.OUT / "eval-scoreboard" / "scoreboard.md").write_text("| a |")
    assert R.mirror(run) == 0
    assert calls[0] == ("draft", "djai-private-runpod-out", True)
    up = calls[1]
    assert up[:4] == ["gh", "release", "upload", "djai-private-runpod-out"] and up[4].endswith("runpod-eval-scoreboard-77.zip")
    import zipfile
    assert [n for n in zipfile.ZipFile(up[4]).namelist() if not n.endswith("/")] == ["eval-scoreboard/scoreboard.md"]
    (R.OUT / "eval-scoreboard" / "vocals.flac").write_bytes(b"fLaC")
    calls.clear()
    assert R.mirror(run) == 0 and calls == []                    # audio never leaves through the mirror


# ------------------------------------------------------------------ DNS retry, GraphQL fallback, loud failure
import socket  # noqa: E402
import subprocess  # noqa: E402
import urllib.error  # noqa: E402

D = R.D


def dns_error():
    return urllib.error.URLError(socket.gaierror(-2, "Name or service not known"))


class FakeResp:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


@pytest.fixture(autouse=True)
def no_unreachable_memory(monkeypatch):
    """The driver remembers hosts that did not resolve (one quick try afterwards); every test starts with none."""
    monkeypatch.setattr(D, "UNREACHABLE", set())
    monkeypatch.setattr(D, "SLEEP_POLL", lambda s: None)


@pytest.fixture
def net(monkeypatch):
    """urllib replaced: `hosts` maps a hostname to a list of answers (an exception is raised, anything else returned)."""
    calls, hosts = [], {}

    def urlopen(req, timeout=0):
        host = req.full_url.split("/")[2]
        calls.append((host, req.get_method(), req.data))
        ans = hosts[host].pop(0) if len(hosts[host]) > 1 else hosts[host][0]
        if isinstance(ans, Exception):
            raise ans
        return FakeResp(ans)

    monkeypatch.setattr(D.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(D, "SLEEP", lambda s: calls.append(("sleep", s)))
    monkeypatch.setenv("RUNPOD_API_KEY", "k")
    return calls, hosts


def test_dns_failure_is_retried_with_backoff_then_succeeds(net):
    calls, hosts = net
    hosts["rest.runpod.io"] = [dns_error(), [{"id": "a"}]]
    assert D.list_pods() == [{"id": "a"}]
    assert [c for c in calls if c[0] == "sleep"] == [("sleep", 2)] and "api.runpod.io" not in {c[0] for c in calls}


def test_rest_host_down_falls_back_to_graphql(net):
    calls, hosts = net
    hosts["rest.runpod.io"] = [dns_error()]
    hosts["api.runpod.io"] = [{"data": {"myself": {"pods": [{"id": "g", "name": "sonobolt-run-x-1", "desiredStatus": "RUNNING"}]}}}]
    assert D.list_pods()[0]["id"] == "g"
    assert [c[0] for c in calls if c[0] != "sleep"] == ["rest.runpod.io"] * 3 + ["api.runpod.io"]      # 3 tries, then GraphQL
    assert [c for c in calls if c[0] == "sleep"] == [("sleep", 2), ("sleep", 4)]
    assert b"myself { pods { id name desiredStatus } }" in calls[-1][2]


def test_both_hosts_down_raises_naming_both(net):
    _, hosts = net
    hosts["rest.runpod.io"] = [dns_error()]
    hosts["api.runpod.io"] = [dns_error()]
    with pytest.raises(D.HostUnreachable) as e:
        D.list_pods()
    assert "rest.runpod.io" in str(e.value) and "api.runpod.io" in str(e.value)


def test_http_errors_are_not_retried_or_rerouted(net):
    calls, hosts = net
    hosts["rest.runpod.io"] = [urllib.error.HTTPError("u", 401, "no", {}, io.BytesIO(b""))]
    with pytest.raises(urllib.error.HTTPError):
        D.list_pods()
    assert [c[0] for c in calls] == ["rest.runpod.io"]


def test_terminate_uses_graphql_when_rest_host_is_down(net):
    calls, hosts = net
    hosts["rest.runpod.io"] = [dns_error()]
    hosts["api.runpod.io"] = [{"data": {"podTerminate": None, "myself": {"pods": []}}}]
    assert D.terminate("pod9") is True
    muts = [c for c in calls if c[0] == "api.runpod.io" and b"podTerminate" in c[2]]
    assert muts and b"pod9" in muts[0][2]


def test_sweep_main_prints_one_error_naming_the_host_and_exits_1(monkeypatch, capsys):
    def boom(*a):
        raise D.HostUnreachable("rest.runpod.io and api.runpod.io")
    monkeypatch.setattr(R.Api, "pods", staticmethod(boom))
    assert R.main(["runner.py", "sweep"]) == 1
    out = capsys.readouterr().out
    assert out.count("::error::") == 1 and "rest.runpod.io" in out


def test_sweep_lists_our_pods_with_status_and_deadline(capsys):
    now = 2_000_000_000
    api = FakeApi(pods=[{"id": "p1", "name": f"sonobolt-run-smoke-{now + 600}", "desiredStatus": "RUNNING"},
                        {"id": "p2", "name": "sonobolt-gpu-test", "desiredStatus": "RUNNING"}])
    assert R.sweep(api, now) == 0
    out = capsys.readouterr().out
    assert "pods seen: 1" in out and "p1" in out and "RUNNING" in out and "deadline in 600 s" in out and "p2" not in out.split("pods seen")[1].split("running within")[0]


# ------------------------------------------------------------------ own3-* jobs (docs/stems/OWN-3STEM-MODEL.md)
def test_own3_jobs_are_valid_bounded_and_text_or_weights_only():
    jobs, b = R.load("jobs.json"), R.load("budget.json")
    assert OWN3 <= set(jobs["jobs"])
    for name in OWN3:
        j = R.validate_job(name, jobs)
        assert j["entry"].startswith("tools/runpod/own3/") and "tools/runpod/own3" in j["ship"]
        assert j["max_price_per_hr"] <= 0.80 and j["max_hours"] <= 5.5 and 0 < j["dispatch_max_usd"] <= b["per_run_cap_usd"]
        assert 0 < j["est_usd_low"] <= j["est_usd_high"] <= j["dispatch_max_usd"] + 1e-9 or name == "own3-train"
        assert j["weights_release"] == "djai-private-own3-weights-20261203" and R.RELEASE.fullmatch(j["weights_release"])
        assert j["weights_globs"] == ["*.ckpt", "*.pt", "*.pth", "*.safetensors"]          # weights to the draft release, never audio
        assert "own3_eval.py" in " ".join(j["ship"]) or name == "own3-surgery"


def test_own3_baseline_costs_one_to_two_dollars_and_takes_no_version():
    j = R.validate_job("own3-baseline", R.load("jobs.json"))
    assert (j["est_usd_low"], j["est_usd_high"]) == (1.0, 2.0) and j["dispatch_max_usd"] >= 2.0
    assert j["inputs"] is None and "versions" not in j
    with pytest.raises(R.Refused, match="takes no version"):
        R.with_version(j, "f1")


def test_own3_train_stage_is_the_version_and_inputs_chain_through_the_weights_release():
    jobs = R.load("jobs.json")
    j = R.validate_job("own3-train", jobs)
    assert j["versions"] == ["f1", "f2", "d1", "f1-cont", "f2-cont", "d1-cont"]
    for v in j["versions"]:
        assert R.with_version(j, v)["version"] == v
    for bad in ["", "f3", "F1", "f1cont"]:
        with pytest.raises(R.Refused, match="needs version"):
            R.with_version(j, bad)
    vi = j["version_inputs"]
    assert set(vi) == set(j["versions"])
    init = "own3-surgery-*-own3_init.pt"
    assert vi["f1"] == [init]
    assert set(vi["f2"]) == {"own3-train-*-own3_f1_best.pt", init}          # F2/D1 also need the surgery output (--base)
    assert {"own3-train-*-own3_f2_best.pt", init, "own3-data-*.tar"} == set(vi["d1"])
    for st in ("f1", "f2", "d1"):                                           # a resume restores the whole --out of the last dispatch
        assert set(vi[f"{st}-cont"]) == set(vi[st]) | {f"own3-train-*-own3_{st}_{x}" for x in ("best.pt", "last.pt", "resume-state.pt", "resume-adam.pt")}
        assert not any("resume" in x for x in vi[st])                       # a fresh start asks for none (the download would fail)
    assert j["inputs"] == {"release": "djai-private-runpod-out", "patterns": ["runpod-own3-baseline-*.zip"]}     # R0's numbers
    assert R.fnmatch.fnmatch("own3-train-123-own3_f1_best.pt", vi["f2"][0] if "f1_best" in vi["f2"][0] else vi["f2"][1])
    assert R.fnmatch.fnmatch("own3-surgery-9-own3_init.pt", init)
    assert R.fnmatch.fnmatch("own3-train-77-own3_f2_resume-adam.pt", "own3-train-*-own3_f2_resume-adam.pt")


def test_own3_eval_versions_name_the_checkpoint_and_need_r0():
    j = R.validate_job("own3-eval", R.load("jobs.json"))
    assert j["versions"] == ["init", "f1", "f2", "d1"] and j["inputs"]["patterns"] == ["runpod-own3-baseline-*.zip"]
    assert set(j["version_inputs"]) == set(j["versions"])


def test_own3_surgery_ships_the_whole_lean_tree_so_the_t1a_module_arrives_with_it():
    j = R.validate_job("own3-surgery", R.load("jobs.json"))
    assert "src/djai/lean" in j["ship"] and j["inputs"] is None and j["dispatch_max_usd"] <= 1.0


def test_own3_scripts_name_every_input_the_jobs_promise():
    sh = Path(__file__).parent.joinpath("own3", "pod.sh").read_text()
    for needle in ["own3_eval.py reach", "licence_safe_fetch.py fetch", "OWN3_MIN_TRACKS", "finish 4", "tools.stemtrain.own3.train",
                   "--stage", "--init", "--base", "--data", "--max-usd", "--usd-per-hour", "--max-seconds", "resume-state.pt", "resume-adam.pt", "djai.lean.stems_sonobolt surgery", "--heads drums,bass,vocal", "stems_sonobolt.py is not in this tree", "own3_r0.json",
                   "runpod-own3-baseline-", "held-out track is in the training data"]:
        assert needle in sh, needle
    for mode in ["baseline", "surgery", "train", "eval"]:
        assert f"pod.sh {mode}" in Path(__file__).parent.joinpath("own3", f"{mode}.sh").read_text()


@pytest.mark.parametrize("name,version", [("own3-baseline", ""), ("own3-surgery", ""), ("own3-train", "f1"), ("own3-eval", "f2")])
def test_own3_read_only_runs_end_to_end_without_creating_a_pod(name, version, monkeypatch, tmp_path):
    """read-only = dryrun: balance, prices, the plan, the budget, pods listing. No pod, no key use beyond reads."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("JOB", name)
    monkeypatch.setenv("JOB_VERSION", version)
    api = FakeApi(balance=13.5, rows=ROWS)
    assert R.dryrun(api) == 0
    assert api.created == [] and api.terminated == []
    rep = json.loads(Path("runpod-out/readonly.json").read_text())
    assert rep["job"] == name and rep["plan"] and rep["balance"] == 13.5


def test_own3_pod_is_named_with_its_deadline_and_gets_the_stage_but_no_secret(paid_env, tmp_path):
    job = {**json.loads(Path(R.HERE / "jobs.json").read_text())["jobs"]["own3-train"], "name": "own3-train", "version": "f1"}
    api = FakeApi()
    api.address = lambda pid, s: None
    t = R.time.time()
    R.run_pod(api, job, ROWS[1], 3000, 0.02, ("k", "ssh-ed25519 PUB"), tmp_path)
    body = api.created[0]
    assert body["name"].startswith("sonobolt-run-own3-train-") and R.deadline_of(body["name"]) == int(body["env"]["POD_EXPIRES_AT"])
    assert abs(R.deadline_of(body["name"]) - (t + 3000)) < 5 and R.is_ours(body)
    assert body["env"]["JOB_VERSION"] == "f1" and body["env"]["JOB_ENTRY"] == "tools/runpod/own3/train.sh"
    assert set(body["env"]) == {"PUBLIC_KEY", "POD_EXPIRES_AT", "JOB_ENTRY", "FETCH_S", "JOB_VERSION"}
    assert api.terminated == ["pod1"]


def test_own3_paid_life_is_cut_to_max_usd(paid_env, monkeypatch):
    job = {**json.loads(Path(R.HERE / "jobs.json").read_text())["jobs"]["own3-baseline"], "gpus": JOB["gpus"]}
    paid_env["jobs.json"] = {"jobs": {"own3-baseline": job}}
    monkeypatch.setenv("JOB", "own3-baseline")
    monkeypatch.setenv("MAX_USD", "0.80")
    seen = {}
    R.run(FakeApi(), lambda api, j, g, life, disk, keys, wd: seen.update(life=life) or {"ended": "done", "exit_code": 0})
    assert seen["life"] <= (0.80 / (0.27 + 0.01)) * 3600 - 300 + 1           # (price + disk) x life <= max_usd, less the safety margin
    monkeypatch.setenv("MAX_USD", "6.50")
    with pytest.raises(R.Refused, match="at most"):
        R.run(FakeApi(), lambda *a: pytest.fail("no pod"))


# ------------------------------------------------------------------ pod creation through GraphQL when rest.runpod.io does not resolve
# Every transport is a mock: no test here reaches RunPod or the network.
BODY = {"name": "sonobolt-run-smoke-1796400000", "imageName": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204", "gpuTypeIds": ["NVIDIA RTX A5000"],
        "gpuCount": 1, "cloudType": "SECURE", "interruptible": False, "containerDiskInGb": 80, "volumeInGb": 0, "ports": ["22/tcp"],
        "minVCPUPerGPU": 4, "minRAMPerGPU": 16, "dockerEntrypoint": ["/bin/bash", "-c"],
        "dockerStartCmd": ['echo "$HOME" && echo \'quoted\' $(date)\nexit 0\n'],
        "env": {"PUBLIC_KEY": "ssh-ed25519 AAAA t", "POD_EXPIRES_AT": "1796400000", "JOB_ENTRY": "tools/x/e.sh", "FETCH_S": "600"}}


class FakeGql:
    """Answers the two introspection reads and records every query; `create` is what the mutation does."""

    def __init__(self, create=None, inputs=R.GQL_CREATE_FIELDS, pod_fields=("id", "name", "costPerHr", "volumeInGb")):
        self.queries, self.create, self.inputs, self.pod_fields = [], create, inputs, pod_fields

    def __call__(self, q):
        self.queries.append(q)
        if "__type" in q:
            names = self.inputs if "inputFields" in q else self.pod_fields
            return {"__type": {("inputFields" if "inputFields" in q else "fields"): [{"name": n} for n in names]}}
        if self.create is None:
            return {"podFindAndDeployOnDemand": {"id": "gqlpod", "costPerHr": 0.27, "volumeInGb": 0}}
        return self.create(q)

    def mutations(self):
        return [q for q in self.queries if q.startswith("mutation")]


def dns_down(body):
    raise R.D.HostUnreachable("rest.runpod.io")


def test_rest_create_ok_never_touches_graphql():
    gql = FakeGql()
    assert R.create_pod(BODY, rest=lambda b: {"id": "restpod", "costPerHr": 0.27}, gql=gql) == {"id": "restpod", "costPerHr": 0.27}
    assert gql.queries == []


def test_rest_dns_failure_creates_the_same_pod_through_graphql():
    gql = FakeGql()
    pod = R.create_pod(BODY, rest=dns_down, gql=gql)
    assert pod == {"id": "gqlpod", "costPerHr": 0.27, "volumeInGb": 0, "_via": "graphql"}
    (m,) = gql.mutations()
    for needle in ['name: "sonobolt-run-smoke-1796400000"', 'imageName: "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204"',
                   'gpuTypeId: "NVIDIA RTX A5000"', "cloudType: SECURE", "gpuCount: 1", "volumeInGb: 0", "containerDiskInGb: 80",
                   "minVcpuCount: 4", "minMemoryInGb: 16", 'ports: "22/tcp"', '{key: "PUBLIC_KEY", value: "ssh-ed25519 AAAA t"}',
                   '{key: "POD_EXPIRES_AT", value: "1796400000"}', '{key: "JOB_ENTRY"', "podFindAndDeployOnDemand", "id costPerHr volumeInGb"]:
        assert needle in m, needle
    assert "interruptible" not in m and "networkVolume" not in m          # secure cloud, no volume: as the REST body
    # the start script is carried whole as `/bin/bash -c '<script>'` inside one GraphQL string
    import shlex
    args = json.loads(m.split("dockerArgs: ", 1)[1].split(', ports:', 1)[0])
    assert shlex.split(args) == ["/bin/bash", "-c", BODY["dockerStartCmd"][0]]
    assert len(gql.queries) == 3 and "__type" in gql.queries[0] and "__type" in gql.queries[1]          # introspection first, then one create


def test_graphql_create_with_a_volume_in_the_body_is_refused_unsent():
    gql = FakeGql()
    with pytest.raises(RuntimeError, match="volume"):
        R.create_pod({**BODY, "volumeInGb": 20}, rest=dns_down, gql=gql)
    assert gql.mutations() == []


def test_graphql_missing_fields_stop_before_anything_is_sent():
    gql = FakeGql(inputs=[f for f in R.GQL_CREATE_FIELDS if f != "dockerArgs"])
    with pytest.raises(RuntimeError, match=r"no field\(s\) \['dockerArgs'\]; nothing was sent"):
        R.create_pod(BODY, rest=dns_down, gql=gql)
    assert gql.mutations() == []
    gql = FakeGql(pod_fields=("id", "name"))                                    # no costPerHr: the price could not be read
    with pytest.raises(RuntimeError, match=r"Pod has no field"):
        R.create_pod(BODY, rest=dns_down, gql=gql)
    assert gql.mutations() == []


@pytest.mark.parametrize("err", [http_error(500, b'{"error":"There are no instances currently available"}'), http_error(401, b"unauthorized"),
                                 http_error(400, b"bad request"), TimeoutError("timed out")])
def test_any_rest_answer_or_timeout_keeps_todays_behaviour_and_never_calls_graphql(err):
    gql = FakeGql()

    def rest(b):
        raise err
    with pytest.raises(type(err)):
        R.create_pod(BODY, rest=rest, gql=gql)
    assert gql.queries == []


def test_run_pod_refuses_a_graphql_pod_dearer_than_the_plan_and_terminates_it(paid_env, tmp_path):
    api = FakeApi()
    gql = FakeGql(create=lambda q: {"podFindAndDeployOnDemand": {"id": "gqlpod", "costPerHr": 0.95, "volumeInGb": 0}})
    api.create = lambda body: R.create_pod(body, rest=dns_down, gql=gql)
    rec = R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)          # ROWS[1]: listed 0.27
    assert rec["ended"].startswith("refused") and api.terminated == ["gqlpod"] and rec["pod_id"] == "gqlpod"


def test_run_pod_refuses_a_graphql_pod_whose_price_is_unknown_and_terminates_it(paid_env, tmp_path):
    api = FakeApi()
    gql = FakeGql(create=lambda q: {"podFindAndDeployOnDemand": {"id": "gqlpod", "costPerHr": None}})
    api.create = lambda body: R.create_pod(body, rest=dns_down, gql=gql)
    rec = R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert rec["ended"] == "refused: the GraphQL answer gave no price for the pod" and api.terminated == ["gqlpod"]


def test_graphql_pod_at_the_listed_price_goes_on_to_the_ssh_step(paid_env, tmp_path):
    api = FakeApi()
    api.address = lambda pid, s: None                                                # stops at "no public SSH", the step after the checks
    gql = FakeGql()
    api.create = lambda body: R.create_pod(body, rest=dns_down, gql=gql)
    rec = R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert rec["ended"] == "no public SSH address within the boot limit" and rec["pod_id"] == "gqlpod" and api.terminated == ["gqlpod"]


def test_graphql_timeout_after_send_sweeps_our_pods_by_name_then_stops(paid_env, tmp_path):
    api = FakeApi(pods=[{"id": "maybe", "name": "sonobolt-run-smoke-1796400000", "desiredStatus": "RUNNING"},
                        {"id": "theirs", "name": "owner-pod", "desiredStatus": "RUNNING"}])
    seen = []

    def create(q):
        seen.append(q)
        raise TimeoutError("timed out")

    gql = FakeGql(create=create)
    api.create = lambda body: R.create_pod(body, rest=dns_down, gql=gql)
    with pytest.raises(R.CreateFailed):
        R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert api.terminated == ["maybe"] and len(seen) == 1          # swept by name (ours only), one create attempt


def test_paid_run_makes_one_graphql_create_attempt_after_an_unclear_outcome(paid_env):
    api = FakeApi(pods=[{"id": "maybe", "name": "sonobolt-run-smoke-1", "desiredStatus": "RUNNING"}])
    tries = []

    def create(q):
        tries.append(q)
        raise RuntimeError("GraphQL: something unexpected")

    gql = FakeGql(create=create)
    api.create = lambda body: R.create_pod(body, rest=dns_down, gql=gql)
    assert R.run(api) == 1 and len(tries) == 1 and api.terminated == ["maybe"]          # no second card, no second pod
    assert "create failed" in json.loads(Path("runpod-out/run.json").read_text())["ended"]


def test_graphql_no_capacity_tries_the_next_card_without_a_sweep(paid_env, tmp_path):
    api = FakeApi(pods=[{"id": "other", "name": "sonobolt-run-smoke-1", "desiredStatus": "RUNNING"}])

    def create(q):
        raise RuntimeError("GraphQL: There are no longer any instances available with the requested specifications")

    gql = FakeGql(create=create)
    api.create = lambda body: R.create_pod(body, rest=dns_down, gql=gql)
    assert R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path) is None
    assert api.terminated == []


def test_graphql_answer_without_a_pod_id_is_an_unclear_outcome(paid_env, tmp_path):
    api = FakeApi(pods=[{"id": "maybe", "name": "sonobolt-run-smoke-1", "desiredStatus": "RUNNING"}])
    gql = FakeGql(create=lambda q: {"podFindAndDeployOnDemand": None})
    api.create = lambda body: R.create_pod(body, rest=dns_down, gql=gql)
    with pytest.raises(R.CreateFailed):
        R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert api.terminated == ["maybe"]


def test_cleanup_and_sweep_find_a_graphql_created_pod_by_name(paid_env):
    now = int(R.time.time())
    api = FakeApi(pods=[{"id": "gqlpod", "name": f"sonobolt-run-own3-baseline-{now - 7200}", "desiredStatus": "RUNNING"}])
    assert R.sweep(api, now) == 0
    assert api.terminated == ["gqlpod"]          # the sweep lists pods through D.list_pods, which falls back to GraphQL; pod names are the same


def test_graphql_create_check_reports_missing_fields_read_only():
    ok = R.graphql_create_check(FakeGql())
    assert ok["ok"] and ok["input_missing"] == [] and ok["pod_missing"] == []
    bad = R.graphql_create_check(FakeGql(inputs=("name",), pod_fields=("id",)))
    assert not bad["ok"] and "dockerArgs" in bad["input_missing"] and bad["pod_missing"] == ["costPerHr"]


def test_dryrun_prints_the_graphql_create_check_and_creates_nothing(paid_env, monkeypatch, capsys):
    api = FakeApi()
    api.create_check = lambda: R.graphql_create_check(FakeGql(inputs=("name",)))
    monkeypatch.setenv("JOB", "smoke")
    assert R.dryrun(api) == 0 and api.created == []
    assert "GraphQL create fallback: NOT usable" in capsys.readouterr().out
    assert json.loads(Path("runpod-out/readonly.json").read_text())["graphql_create"]["ok"] is False
    api.create_check = lambda: (_ for _ in ()).throw(OSError("net down"))
    assert R.dryrun(api) == 0                                                  # information only: never fails the read-only run


# ------------------------------------------------------------------ the 400 of run 47236478858: introspection refused, error bodies shown
def test_graphql_create_request_body_is_exactly_this():
    """The whole mutation text for BODY, as sent to api.runpod.io (a change to it must be deliberate)."""
    import shlex
    m = R.gql_create_mutation(BODY, ["id", "costPerHr", "volumeInGb"])
    script = json.dumps("/bin/bash -c " + shlex.quote(BODY["dockerStartCmd"][0]))
    assert m == ('mutation { podFindAndDeployOnDemand(input: {cloudType: SECURE, gpuCount: 1, volumeInGb: 0, containerDiskInGb: 80, '
                 'minVcpuCount: 4, minMemoryInGb: 16, gpuTypeId: "NVIDIA RTX A5000", name: "sonobolt-run-smoke-1796400000", '
                 'imageName: "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204", dockerArgs: ' + script + ', ports: "22/tcp", '
                 'env: [{key: "FETCH_S", value: "600"}, {key: "JOB_ENTRY", value: "tools/x/e.sh"}, '
                 '{key: "POD_EXPIRES_AT", value: "1796400000"}, {key: "PUBLIC_KEY", value: "ssh-ed25519 AAAA t"}]}) '
                 '{ id costPerHr volumeInGb } }')


def test_introspection_refused_with_400_still_creates_and_says_so(capsys):
    class NoIntrospection(FakeGql):
        def __call__(self, q):
            if "__type" in q:
                self.queries.append(q)
                raise R.D.GqlError("GraphQL: HTTP 400: introspection is disabled", 400)
            return super().__call__(q)
    gql = NoIntrospection()
    pod = R.create_pod(BODY, rest=dns_down, gql=gql)
    assert pod["id"] == "gqlpod" and len(gql.mutations()) == 1
    assert "introspection unavailable" in capsys.readouterr().out
    assert R.graphql_create_check(NoIntrospection())["ok"] is None


def test_gql_http_error_shows_message_and_path_never_the_key(monkeypatch):
    import io
    import urllib.error
    monkeypatch.setenv("RUNPOD_API_KEY", "SECRET-KEY-123")
    body = json.dumps({"errors": [{"message": 'Unknown argument "foo" on field "podFindAndDeployOnDemand"', "path": ["podFindAndDeployOnDemand"]}]})

    def boom(*a, **k):
        raise urllib.error.HTTPError("https://api.runpod.io/graphql", 400, "Bad Request", {}, io.BytesIO(body.encode()))
    monkeypatch.setattr(R.D, "http", boom)
    with pytest.raises(R.D.GqlError) as ei:
        R.D.gql("query { x }")
    text = str(ei.value)
    assert ei.value.code == 400 and 'Unknown argument "foo"' in text and "(path podFindAndDeployOnDemand)" in text
    assert "SECRET-KEY-123" not in text
    monkeypatch.setattr(R.D, "http", lambda *a, **k: (_ for _ in ()).throw(
        urllib.error.HTTPError("u", 400, "Bad Request", {}, io.BytesIO(b"<html>nope</html>"))))
    with pytest.raises(R.D.GqlError, match="HTTP 400 \\(no readable error body\\)"):
        R.D.gql("query { x }")


# ------------------------------------------------------------------ runpod-smoke: the cheapest end-to-end proof of the RunPod path
def test_runpod_smoke_is_tiny_bounded_and_text_only():
    jobs, b = R.load("jobs.json"), R.load("budget.json")
    j = R.validate_job("runpod-smoke", jobs, lambda p: (Path(R.HERE).parent.parent / p).exists())
    assert j["entry"] == "tools/runpod/smoke/smoke.sh" and j["ship"] == ["tools/runpod/smoke"]
    assert j["max_hours"] <= 0.5 and j["dispatch_max_usd"] <= 0.30 and j["est_usd_high"] <= 0.20 and j["max_price_per_hr"] <= 0.40
    assert j["inputs"] is None and j["weights_release"] is None and "own3" not in json.dumps(j)
    # a card at the job's price ceiling still gets at least the minimum pod life inside the US$0.30 dispatch
    life = R.pod_life_s(0.40, 20 * R.DISK_USD_PER_GB_MONTH / 730, 0.30, j["max_hours"], 3600)
    assert life >= R.MIN_POD_S          # else the runner refuses with "no card gets 30 minutes of pod life"
    assert j["dispatch_max_usd"] <= b["per_run_cap_usd"]


# ------------------------------------------------------------------ stems-batch: any songs of the playlist release, any recipe, one zip per song
def test_stems_batch_job_is_bounded_audio_goes_to_a_private_draft_release_never_git():
    jobs, b = R.load("jobs.json"), R.load("budget.json")
    j = R.validate_job("stems-batch", jobs)
    assert j["entry"] == "tools/stemtrain/jobs/stems-batch.sh" and "tools/stemtrain" in j["ship"] and j["takes_songs"] is True
    assert j["versions"] == ["cascade", "launch"] and j["max_price_per_hr"] <= 0.80 and j["dispatch_max_usd"] <= b["per_run_cap_usd"]
    # DJAI-386: only the owner's own songs, from a dedicated private release; no existing song release
    assert j["inputs"]["release"] == "djai-private-intro-test-inputs" and "intro-inputs.json" in j["inputs"]["patterns"] and j["inputs_required"] is True
    assert "playlist24" not in json.dumps(j) and {"*.mp3", "*.wav", "*.flac", "*.m4a", "*.aac", "*.aiff"} <= set(j["inputs"]["patterns"])
    assert j["listen_release_prefix"] == "djai-private-stems-batch" and j["listen_globs"] == ["*.zip", "batch.json"]
    assert R.listen_tag(R.with_version(j, "cascade"), "20261204") == "djai-private-stems-batch-cascade-20261204"
    assert j["est_usd_low"] == pytest.approx(24 * 0.04) and j["est_usd_high"] == pytest.approx(24 * 0.06)          # per song US$0.04-0.06 x 24
    with pytest.raises(R.Refused, match="needs version"):
        R.with_version(j, "")
    with pytest.raises(R.Refused, match="needs version"):
        R.with_version(j, "best")


def test_songs_input_is_only_for_jobs_that_take_it_and_must_be_order_numbers():
    jobs = R.load("jobs.json")
    j = R.with_version(R.validate_job("stems-batch", jobs), "launch")
    assert R.with_songs(j, "") is j and R.with_songs(j, " 6, 7,30 ")["songs"] == "6,7,30"
    for bad in ("6;rm -rf /", "a,b", "6,,7", "1000", "-1", "6 7", ",6"):
        with pytest.raises(R.Refused, match="order numbers"):
            R.with_songs(j, bad)
    other = R.validate_job("listen-render", jobs)
    assert R.with_songs(other, "") is other
    with pytest.raises(R.Refused, match="takes no songs"):
        R.with_songs(other, "6")


def test_stems_batch_script_calls_batch_mode_with_the_recipe_and_songs_and_keeps_audio_out_of_git_and_the_artifact():
    root = Path(R.HERE).parent.parent
    assert "pod_entry.sh batch" in (root / "tools/stemtrain/jobs/stems-batch.sh").read_text()
    pod = (root / "tools/stemtrain/pod_entry.sh").read_text()
    batch = pod.split("batch() {", 1)[1].split("\n}\n", 1)[0]
    for needle in ('--batch --index intro-inputs.json --recipe "$rec"', '--songs "${JOB_SONGS:-all}"', '--zip-dir "$OUT/batch"', '"$W/batch-flac"', "--deadline"):
        assert needle in batch, needle
    assert "batch) batch ;;" in pod
    wf = (root / ".github/workflows/runpod-run.yml").read_text()
    assert wf.count("JOB_SONGS: ${{ inputs.songs }}") == 2 and "songs:" in wf


# ------------------------------------------------------------------ the pod's SSH address through GraphQL when rest.runpod.io does not resolve (paid smoke 47240794233)
POD_RUNNING = {"data": {"pod": {"id": "p1", "desiredStatus": "RUNNING", "runtime": {"uptimeInSeconds": 40, "ports": [
    {"ip": "10.0.0.5", "isIpPublic": False, "privatePort": 22, "publicPort": 22, "type": "tcp"},
    {"ip": "203.0.113.7", "isIpPublic": True, "privatePort": 22, "publicPort": 41022, "type": "tcp"}]}}}}
POD_BOOTING = {"data": {"pod": {"id": "p1", "desiredStatus": "RUNNING", "runtime": None}}}


def test_pod_query_text_is_exactly_this():
    assert D.POD_QUERY % "p1" == ('query { pod(input: {podId: "p1"}) { id desiredStatus runtime { uptimeInSeconds '
                                  'ports { ip isIpPublic privatePort publicPort type } } } }')
    seen = []
    D_gql = D.gql
    try:
        D.gql = lambda q: seen.append(q) or {"pod": None}
        assert D.gql_ssh_address('a"b') is None
    finally:
        D.gql = D_gql
    assert seen == [D.POD_QUERY % "ab"]          # a quote in an id cannot break out of the string


def test_ssh_from_runtime_takes_the_public_port_for_22_and_tolerates_null_and_partial_data():
    assert D.ssh_from_runtime(POD_RUNNING["data"]["pod"]["runtime"]) == ("203.0.113.7", 41022)
    for bad in (None, {}, {"ports": None}, {"ports": []}, {"ports": [{"privatePort": 22}]},
                {"ports": [{"ip": "10.0.0.5", "isIpPublic": False, "privatePort": 22, "publicPort": 22}]},
                {"ports": [{"ip": "1.2.3.4", "isIpPublic": True, "privatePort": 8888, "publicPort": 9}]}):
        assert D.ssh_from_runtime(bad) is None


def test_address_through_graphql_when_rest_is_down_waits_through_a_null_runtime(net):
    calls, hosts = net
    hosts["rest.runpod.io"] = [dns_error()]
    hosts["api.runpod.io"] = [POD_BOOTING, POD_BOOTING, POD_RUNNING]
    assert D.ssh_address("p1", 600) == ("203.0.113.7", 41022)
    gql_calls = [c for c in calls if c[0] == "api.runpod.io"]
    assert len(gql_calls) == 3 and all(b'pod(input: {podId: \\"p1\\"})' in c[2] for c in gql_calls)
    # REST: 3 tries (2 s + 4 s of waiting) on the first poll only; later polls try once and fall back at once
    assert [c for c in calls if c[0] == "sleep"] == [("sleep", 2), ("sleep", 4)]
    assert [c[0] for c in calls if c[0] == "rest.runpod.io"].count("rest.runpod.io") == 3 + 1 + 1


def test_address_falls_back_to_the_pod_list_when_the_pod_query_is_refused(net):
    calls, hosts = net
    hosts["rest.runpod.io"] = [dns_error()]
    refused = {"errors": [{"message": 'Cannot query field "pod" on type "Query".'}]}
    listing = {"data": {"myself": {"pods": [{"id": "other", "runtime": None}, {"id": "p1", "runtime": POD_RUNNING["data"]["pod"]["runtime"]}]}}}
    hosts["api.runpod.io"] = [refused, listing]
    assert D.ssh_address("p1", 600) == ("203.0.113.7", 41022)
    assert b"myself { pods { id runtime" in [c for c in calls if c[0] == "api.runpod.io"][-1][2]


def test_address_not_found_returns_none_at_the_limit_and_never_raises(net):
    _, hosts = net
    hosts["rest.runpod.io"] = [dns_error()]
    hosts["api.runpod.io"] = [POD_BOOTING]
    assert D.ssh_address("p1", 0) is None


def test_a_host_that_did_not_resolve_is_tried_once_next_time_and_forgiven_when_it_answers(net):
    calls, hosts = net
    hosts["rest.runpod.io"] = [dns_error(), dns_error(), dns_error(), dns_error(), [{"id": "a"}]]
    with pytest.raises(D.HostUnreachable):
        D.rest("GET", "/pods")
    assert "rest.runpod.io" in D.UNREACHABLE
    with pytest.raises(D.HostUnreachable):
        D.rest("GET", "/pods")          # one try, no sleep
    assert [c[0] for c in calls].count("rest.runpod.io") == 4 and [c for c in calls if c[0] == "sleep"] == [("sleep", 2), ("sleep", 4)]
    assert D.rest("GET", "/pods") == [{"id": "a"}] and "rest.runpod.io" not in D.UNREACHABLE


# ------------------------------------------------------------------ stems-batch reads only the owner's songs; an empty or missing release is refused with no pod
def stems_batch():
    return R.with_version(R.validate_job("stems-batch", R.load("jobs.json")), "cascade")


def test_inputs_problem_missing_empty_incomplete_and_ready():
    j = stems_batch()
    assert "does not exist" in R.inputs_problem(j, lambda tag: None)
    assert "no intro-inputs.json" in R.inputs_problem(j, lambda tag: []) and "no audio files" in R.inputs_problem(j, lambda tag: [])
    assert "no audio files" in R.inputs_problem(j, lambda tag: ["intro-inputs.json"])
    assert "no intro-inputs.json" in R.inputs_problem(j, lambda tag: ["01-abc.mp3"])
    assert R.inputs_problem(j, lambda tag: ["intro-inputs.json", "01-abc.m4a", "02-def.WAV"]) is None
    asked = []
    R.inputs_problem(j, lambda tag: asked.append(tag) or ["intro-inputs.json", "01-a.flac"])
    assert asked == ["djai-private-intro-test-inputs"]
    assert R.inputs_problem(R.validate_job("listen-render", R.load("jobs.json")), lambda tag: None) is None          # other jobs: untouched


def test_prepare_refuses_before_any_pod_when_the_input_release_is_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "release_assets", lambda tag, **k: None)
    calls = []
    monkeypatch.setattr(R.subprocess, "run", lambda *a, **k: calls.append(a) or None)
    with pytest.raises(R.Refused, match="does not exist"):
        R.prepare(stems_batch(), tmp_path)
    assert calls == []          # no git archive, no download, no ssh key: nothing was started


def test_dryrun_reports_an_empty_input_release_and_creates_nothing(paid_env, monkeypatch, capsys):
    paid_env["jobs.json"]["jobs"]["stems-batch"] = json.loads((Path(R.HERE) / "jobs.json").read_text())["jobs"]["stems-batch"]
    monkeypatch.setenv("JOB", "stems-batch")
    monkeypatch.setenv("JOB_VERSION", "cascade")
    monkeypatch.setattr(R, "release_assets", lambda tag, **k: [])
    api = FakeApi()
    assert R.dryrun(api) == 0 and api.created == []
    assert "paid and rehearse would refuse: the input release djai-private-intro-test-inputs is empty or incomplete" in capsys.readouterr().out


def test_pod_script_reads_the_owners_index_not_the_playlist():
    pod = (Path(R.HERE).parent.parent / "tools/stemtrain/pod_entry.sh").read_text()
    batch = pod.split("batch() {", 1)[1].split("\n}\n", 1)[0]
    assert "--index intro-inputs.json" in batch and "playlist24" not in batch


# ------------------------------------------------------------------ the GraphQL create must send the job's image, the same as the REST create (paid smoke 47247753092)
def test_graphql_and_rest_creates_send_the_same_image_for_a_job(paid_env, tmp_path):
    job = {**JOB, "name": "smoke", "image": "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204"}
    sent = {}

    def run(via):
        api = FakeApi()
        api.address = lambda pid, s: None
        gql = FakeGql()
        if via == "rest":
            api.create = lambda body: sent.setdefault("rest", body) and R.create_pod(body, rest=lambda b: {"id": "restpod", "costPerHr": 0.27}, gql=gql)
        else:
            api.create = lambda body: sent.setdefault("gql_body", body) and R.create_pod(body, rest=dns_down, gql=gql)
        R.run_pod(api, job, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
        return gql
    run("rest")
    gql = run("graphql")
    assert sent["rest"]["imageName"] == sent["gql_body"]["imageName"] == job["image"]          # one body feeds both paths
    (m,) = gql.mutations()
    assert 'imageName: "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204"' in m
    assert "templateId" not in m          # no template: the image named above is the whole environment


# ------------------------------------------------------------------ a DRAFT release is found by listing releases (read-only run 47259153719: "does not exist")
class FakeRel:
    """A fake `gh`: `gh api repos/.../releases?per_page=100&page=N` lists the releases (drafts included); `gh release view/download <tag>` would
    not show a draft with no git tag, so a command of that kind fails."""

    def __init__(self, releases, per_page=100):
        self.releases, self.calls, self.per_page = releases, [], per_page

    def __call__(self, cmd, capture_output=False, text=False, stdout=None):
        self.calls.append(cmd)
        if cmd[1:3] == ["release", "view"] or cmd[1:3] == ["release", "download"]:
            return subprocess.CompletedProcess(cmd, 1, "", "release not found")
        if cmd[1] == "api" and "/releases?" in cmd[2]:
            page = int(cmd[2].split("&page=")[1])
            rows = self.releases[(page - 1) * self.per_page: page * self.per_page]
            return subprocess.CompletedProcess(cmd, 0, json.dumps(rows), "")
        if cmd[1] == "api" and "/releases/assets/" in cmd[-1]:
            stdout.write(f"BYTES-OF-{cmd[-1].rsplit('/', 1)[1]}".encode())
            return subprocess.CompletedProcess(cmd, 0, None, "")
        raise AssertionError(cmd)


INTRO_DRAFT = {"tag_name": "untagged-abc123", "name": "djai-private-intro-test-inputs", "draft": True, "assets": [
    {"id": 11, "name": "01-04397b923f8e.mp3", "state": "uploaded"}, {"id": 12, "name": "02-71106ed5a883.mp3", "state": "uploaded"},
    {"id": 13, "name": "intro-inputs.json", "state": "uploaded"}, {"id": 14, "name": "half.mp3", "state": "starter"}]}


def test_a_draft_release_found_by_listing_counts_as_present(monkeypatch):
    gh = FakeRel([{"tag_name": "v1", "name": "v1", "draft": False, "assets": []}, INTRO_DRAFT])
    rel = R.find_release("djai-private-intro-test-inputs", gh)
    assert rel["draft"] is True and rel["tag_name"] == "untagged-abc123"          # matched by name: an untagged draft has no real tag
    assert R.release_assets("djai-private-intro-test-inputs", gh) == ["01-04397b923f8e.mp3", "02-71106ed5a883.mp3", "intro-inputs.json"]          # half-uploaded asset left out
    assert R.release_assets("djai-private-nothing", gh) is None
    assert not any(c[1:3] == ["release", "view"] for c in gh.calls)


def test_listing_is_paged_so_a_draft_beyond_the_first_100_releases_is_found():
    rows = [{"tag_name": f"t{i}", "name": f"t{i}", "draft": False, "assets": []} for i in range(100)] + [INTRO_DRAFT]
    gh = FakeRel(rows)
    assert R.find_release("djai-private-intro-test-inputs", gh)["draft"] is True
    assert sum(1 for c in gh.calls if "/releases?" in c[2]) == 2


def test_inputs_problem_is_none_for_a_draft_with_the_index_and_audio_and_names_what_is_missing_otherwise(monkeypatch):
    j = stems_batch()
    monkeypatch.setattr(R.subprocess, "run", FakeRel([INTRO_DRAFT]))
    assert R.inputs_problem(j) is None          # the real path: find_release by listing, no `gh release view`
    only_index = {**INTRO_DRAFT, "assets": [a for a in INTRO_DRAFT["assets"] if a["name"] == "intro-inputs.json"]}
    monkeypatch.setattr(R.subprocess, "run", FakeRel([only_index]))
    assert "no audio files" in R.inputs_problem(j)
    monkeypatch.setattr(R.subprocess, "run", FakeRel([]))
    assert "does not exist" in R.inputs_problem(j)


def test_download_release_assets_takes_a_draft_by_asset_id_and_writes_the_files(tmp_path):
    gh = FakeRel([INTRO_DRAFT])
    got = R.download_release_assets("djai-private-intro-test-inputs", ["intro-inputs.json", "*.mp3", "*.wav"], tmp_path, gh)
    assert sorted(got) == ["01-04397b923f8e.mp3", "02-71106ed5a883.mp3", "intro-inputs.json"]          # *.wav matched nothing: only an empty match is an error
    assert (tmp_path / "intro-inputs.json").read_bytes() == b"BYTES-OF-13" and (tmp_path / "01-04397b923f8e.mp3").read_bytes() == b"BYTES-OF-11"
    assert not (tmp_path / "half.mp3").exists()
    with pytest.raises(R.Refused, match="has no asset matching"):
        R.download_release_assets("djai-private-intro-test-inputs", ["*.flac"], tmp_path / "x", gh)
    with pytest.raises(R.Refused, match="does not exist"):
        R.download_release_assets("djai-private-other", ["*"], tmp_path / "y", gh)


def test_prepare_downloads_the_inputs_of_a_draft_release(tmp_path, monkeypatch):
    gh = FakeRel([INTRO_DRAFT])
    real_run = R.subprocess.run

    def run(cmd, *a, **k):
        if cmd[0] == "git":
            Path(cmd[cmd.index("-o") + 1]).write_bytes(b"tgz")
            return subprocess.CompletedProcess(cmd, 0)
        if cmd[0] == "ssh-keygen":
            Path(cmd[-1]).write_text("k")
            Path(cmd[-1] + ".pub").write_text("ssh-ed25519 AAAA t")
            return subprocess.CompletedProcess(cmd, 0)
        return gh(cmd, *a, **k)
    monkeypatch.setattr(R.subprocess, "run", run)
    key, pub = R.prepare(stems_batch(), tmp_path)
    assert pub.startswith("ssh-ed25519") and (tmp_path / "inputs" / "intro-inputs.json").exists() and len(list((tmp_path / "inputs").glob("*.mp3"))) == 2
    assert R.subprocess.run is run and real_run is not run


def test_release_is_draft_uses_the_listing_and_does_not_create_an_existing_draft(monkeypatch):
    gh = FakeRel([INTRO_DRAFT])
    monkeypatch.setattr(R.subprocess, "run", gh)
    assert R.release_is_draft("djai-private-intro-test-inputs", create=True) is True
    assert not any(c[1:3] == ["release", "create"] for c in gh.calls)


# ------------------------------------------------------------------ a failing `gh api` is not "the release does not exist" (read-only run 47260584815: no GH_TOKEN)
def failing_gh(stderr, rc=4):
    return lambda cmd, capture_output=False, text=False, stdout=None: subprocess.CompletedProcess(cmd, rc, "", stderr)


def test_inputs_problem_names_a_gh_failure_instead_of_saying_the_release_does_not_exist(monkeypatch):
    j = stems_batch()
    monkeypatch.setattr(R.subprocess, "run", failing_gh("gh: To use GitHub CLI in automation, set the GH_TOKEN environment variable.\nsecond line"))
    msg = R.inputs_problem(j)
    assert msg == "cannot list releases (gh api failed: gh: To use GitHub CLI in automation, set the GH_TOKEN environment variable.)"
    assert "does not exist" not in msg and "second line" not in msg
    monkeypatch.setattr(R.subprocess, "run", failing_gh("", rc=1))
    assert R.inputs_problem(j) == "cannot list releases (gh api failed: no message)"
    monkeypatch.setattr(R.subprocess, "run", lambda cmd, **k: subprocess.CompletedProcess(cmd, 0, "<html>", ""))
    assert "not JSON" in R.inputs_problem(j)
    monkeypatch.setattr(R.subprocess, "run", FakeRel([]))
    assert R.inputs_problem(j) == "the input release djai-private-intro-test-inputs does not exist: upload the songs first"


def test_find_release_non_strict_still_answers_none_on_a_failure_and_strict_raises():
    gh = failing_gh("boom")
    assert R.find_release("x", gh) is None and R.release_assets("x", gh) is None
    with pytest.raises(R.ReleaseListError, match="boom"):
        R.find_release("x", gh, strict=True)


def test_download_and_prepare_refuse_with_the_gh_message_when_the_listing_fails(tmp_path):
    with pytest.raises(R.Refused, match=r"cannot list releases \(gh api failed: HTTP 401"):
        R.download_release_assets("djai-private-intro-test-inputs", ["*"], tmp_path, failing_gh("HTTP 401: Bad credentials"))


def test_every_workflow_step_that_calls_the_release_listing_has_a_token():
    import re
    wf = (Path(R.HERE).parent.parent / ".github/workflows/runpod-run.yml").read_text()
    step = re.search(r"- name: Balance, prices, plan and budget \(read-only\)\n(.*?)\n      (?:#|- name)", wf, re.S).group(1)
    assert "GH_TOKEN: ${{ github.token }}" in step and "runner.py dryrun" in step
    assert "runner.py run" in wf and wf.count("GH_TOKEN: ${{ github.token }}") >= 5


# ------------------------------------------------------------------ a pod that deleted itself is "gone", not an error (run 47260706057: `pod not found to terminate`)
def test_terminate_call_treats_pod_not_found_as_gone_on_graphql_and_rest(monkeypatch, capsys):
    monkeypatch.setattr(D, "rest", lambda *a, **k: (_ for _ in ()).throw(D.HostUnreachable("rest.runpod.io")))
    monkeypatch.setattr(D, "gql", lambda q: (_ for _ in ()).throw(D.GqlError("GraphQL: pod not found to terminate (path podTerminate)")))
    D.terminate_call("p1")
    assert "already gone" in capsys.readouterr().out
    monkeypatch.setattr(D, "rest", lambda *a, **k: (_ for _ in ()).throw(urllib.error.HTTPError("u", 404, "Not Found", {}, None)))
    D.terminate_call("p1")
    monkeypatch.setattr(D, "gql", lambda q: (_ for _ in ()).throw(D.GqlError("GraphQL: something else")))
    monkeypatch.setattr(D, "rest", lambda *a, **k: (_ for _ in ()).throw(D.HostUnreachable("rest.runpod.io")))
    with pytest.raises(D.GqlError, match="something else"):
        D.terminate_call("p1")


def test_terminate_confirms_gone_after_a_not_found_and_survives_a_graphql_error(monkeypatch):
    monkeypatch.setattr(D, "SLEEP", lambda s: None)
    monkeypatch.setattr(D, "terminate_call", lambda pid: (_ for _ in ()).throw(D.GqlError("GraphQL: pod not found to terminate")))
    monkeypatch.setattr(D, "pod_gone", lambda pid: True)
    assert D.terminate("p1") is True
    monkeypatch.setattr(D, "pod_gone", lambda pid: False)
    assert D.terminate("p1") is False          # six tries, no crash


def test_run_pod_keeps_its_record_when_terminate_itself_fails(paid_env, tmp_path, capsys):
    api = FakeApi()
    api.address = lambda pid, s: None
    api.terminate = lambda pid: (_ for _ in ()).throw(D.GqlError("GraphQL: boom"))
    rec = R.run_pod(api, {**JOB, "name": "smoke"}, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert rec["terminated_confirmed"] is False and rec["ended"] == "no public SSH address within the boot limit" and "cost_estimate_usd" in rec
    assert "terminate failed: GqlError" in capsys.readouterr().out


def test_batch_json_is_in_the_log_digest(tmp_path):
    (tmp_path / "batch").mkdir()
    (tmp_path / "batch" / "batch.json").write_text('{"per_song": [{"order": 1, "wall_s": 232.1}], "remaining": []}')
    out = R.digest(tmp_path)
    assert "batch.json" in out and "232.1" in out


# ------------------------------------------------------------------ groove-batch (DJAI-518): stems and groove intros in one run
def test_groove_batch_job_is_bounded_and_returns_only_number_named_files_to_a_private_draft_release():
    jobs, b = R.load("jobs.json"), R.load("budget.json")
    j = R.validate_job("groove-batch", jobs)
    assert j["entry"] == "tools/stemtrain/jobs/groove-batch.sh" and {"src/djai/lean", "tools/stemtrain"} <= set(j["ship"])
    assert j["versions"] == ["cascade"] and j["takes_songs"] is True and j["inputs_required"] is True
    assert j["max_price_per_hr"] <= 0.80 and j["dispatch_max_usd"] <= b["per_run_cap_usd"]
    assert (j["max_price_per_hr"] + R.disk_usd_per_hr(j["disk_gb"])) * j["max_hours"] <= j["dispatch_max_usd"]
    assert j["image"].endswith("ubuntu2404")          # Rubber Band 3 (one_tempo calls `rubberband -3`)
    assert j["inputs"]["release"] == "djai-private-intro-test-inputs" and {"intro-inputs.json", "*.mp3", "*.zip"} <= set(j["inputs"]["patterns"])
    assert j["listen_release_prefix"] == "djai-private-groove-batch" and not j.get("weights_release")
    assert R.listen_tag(R.with_version(j, "cascade"), "20261227") == "djai-private-groove-batch-cascade-20261227"
    # every delivered name goes to the private release, never the public artifact (the MP3 and report name the song)
    for name in ("07-stems.zip", "07-intro.mp3", "07-qa.json", "07-build.log", "batch.json"):
        assert any(fnmatch_any(name, [g]) for g in j["listen_globs"]), name
    for name in ("entry.log", "batch.log", "models.json", "status.json", "steps.jsonl"):
        assert not fnmatch_any(name, j["listen_globs"]), name


def test_groove_batch_pod_mode_installs_fetches_the_models_first_and_passes_songs_and_deadline():
    root = Path(R.HERE).parent.parent
    assert "pod_entry.sh groove" in (root / "tools/stemtrain/jobs/groove-batch.sh").read_text()
    pod = (root / "tools/stemtrain/pod_entry.sh").read_text()
    body = pod.split("groove() {", 1)[1].split("\n}\n", 1)[0]
    steps = ["need install ", "need groove_deps ", "need weights ", "need models ", "need batch "]
    assert [body.index(s) for s in steps] == sorted(body.index(s) for s in steps)
    for needle in ('--songs "${JOB_SONGS:-all}"', '"$OUT/batch" "$W/groove"', "--deadline", "${REHEARSE:+--rehearse}", "HF_HUB_OFFLINE=1"):
        assert needle in body, needle
    assert "rubberband-cli" in pod and "groove) groove ;;" in pod


def test_a_job_may_ask_for_more_cpu_and_ram_within_bounds(paid_env, tmp_path):
    for change in ({"min_vcpu": 64}, {"min_ram_gb": 4}):
        with pytest.raises(R.Refused):
            R.validate_job("smoke", {"jobs": {"smoke": {**JOB, **change}}})
    sent = []
    for job in ({**JOB, "name": "smoke"}, {**JOB, "name": "smoke", "min_vcpu": 8, "min_ram_gb": 32}):
        api = FakeApi()
        api.address = lambda pid, s: None
        api.create = lambda body: sent.append(body) or {"id": "p", "costPerHr": 0.27}
        R.run_pod(api, job, ROWS[1], 3600, 0.02, ("k", "pub"), tmp_path)
    assert [(b["minVCPUPerGPU"], b["minRAMPerGPU"]) for b in sent] == [(4, 16), (8, 32)]


# ------------------------------------------------------------------ words-batch: the songs' words from the stem zips
import importlib.util  # noqa: E402
import zipfile as _zipfile  # noqa: E402

_w = importlib.util.spec_from_file_location("words_job", Path(R.HERE) / "words/words.py")
words_job = importlib.util.module_from_spec(_w)
_w.loader.exec_module(words_job)


def test_words_batch_is_a_small_card_job_that_returns_words_only_to_a_private_release():
    j = R.validate_job("words-batch", R.load("jobs.json"))
    assert j["inputs"]["member"] == "vocals.flac" and j["max_price_per_hr"] <= 0.7 and j["max_hours"] <= 1.0
    assert j["dispatch_max_usd"] <= 0.5 and j["listen_release_prefix"].startswith("djai-private-") and not j["weights_release"]
    assert R.with_songs(j, "3, 30")["songs"] == "3,30"
    with pytest.raises(R.Refused, match="one file name"):
        R.validate_job("words-batch", {"jobs": {"words-batch": {**j, "inputs": {**j["inputs"], "member": "../x.flac"}}}})


def stem_release(tmp_path, titles=("Secret Title", "Other Name")):
    """A faked gh: one zip of four stems per song."""
    blobs, assets = {}, []
    for n, title in enumerate(titles, start=1):
        buf = io.BytesIO()
        with _zipfile.ZipFile(buf, "w") as z:
            for k in ("vocals", "drums", "bass", "melody"):
                z.writestr(f"{n:02d}-{title}/{k}.flac", f"{k} of {n}")
        blobs[n] = buf.getvalue()
        assets.append({"id": n, "name": f"batch__{n:02d}-{title}.zip", "state": "uploaded"})

    def run(cmd, stdout=None, **kw):
        if "releases/assets/" in cmd[-1]:
            stdout.write(blobs[int(cmd[-1].rsplit("/", 1)[1])])
            return subprocess.CompletedProcess(cmd, 0)
        return subprocess.CompletedProcess(cmd, 0, json.dumps([{"tag_name": "djai-private-s", "assets": assets}]), "")

    return run


def test_only_the_asked_songs_vocals_are_taken_and_named_by_number(tmp_path):
    got = R.download_members("djai-private-s", ["batch__*.zip"], "vocals.flac", "2", tmp_path / "in", stem_release(tmp_path))
    assert got == ["02.flac"] and (tmp_path / "in" / "02.flac").read_text() == "vocals of 2"
    assert [p.name for p in (tmp_path / "in").iterdir()] == ["02.flac"]
    assert R.download_members("djai-private-s", ["batch__*.zip"], "vocals.flac", None, tmp_path / "all",
                              stem_release(tmp_path)) == ["01.flac", "02.flac"]


def test_a_missing_song_is_refused_by_number_without_a_title(tmp_path):
    with pytest.raises(R.Refused) as e:
        R.download_members("djai-private-s", ["batch__*.zip"], "vocals.flac", "1,9", tmp_path / "in", stem_release(tmp_path))
    assert "song(s) 9" in str(e.value) and "Secret" not in str(e.value)


def test_words_are_written_per_song_and_the_log_holds_neither_words_nor_error_text(tmp_path, capsys):
    songs = [tmp_path / f"{n:02d}.flac" for n in (1, 2, 3)]

    def transcribe(path):
        if path.stem == "02":
            raise RuntimeError("cannot open Secret Title")
        return {"model": "m", "language": "ar", "words": [{"start": 1.0, "end": 1.5, "word": "kalima", "p": 0.9}]}

    rep = words_job.run(songs, tmp_path / "out", transcribe, device="cuda", deadline=None)
    log = capsys.readouterr().out
    assert rep["done"] == [1, 3] and rep["failed"] == [2] and "kalima" not in log and "Secret" not in log
    got = json.loads((tmp_path / "out" / "01-words.json").read_text(encoding="utf-8"))
    assert got["words"][0]["word"] == "kalima" and got["compute"] == "float16" and got["clock"] == "original song"


def test_a_song_that_would_be_cut_off_is_not_begun(tmp_path):
    clock = iter([0, 0, 100, 100, 100])
    rep = words_job.run([tmp_path / "01.flac", tmp_path / "02.flac"], tmp_path / "out",
                        lambda p: {"model": "m", "language": "en", "words": []}, device="cpu", deadline=200,
                        now=lambda: next(clock))
    assert rep["done"] == [1] and rep["remaining"] == [2]


def test_splitter_bench_job_takes_two_releases_and_keeps_audio_private():
    j = R.validate_job("splitter-bench", R.load("jobs.json"))
    assert j["min_vram_gb"] == 24 and j["dispatch_max_usd"] == 2.0 and j["listen_globs"] == ["*.zip"]
    assert [x["release"] for x in j["extra_inputs"]] == ["djai-private-playlist24-inputs-20261015"]
    with pytest.raises(R.Refused, match="extra_inputs"):
        R.validate_job("x", {"jobs": {"x": {**j, "extra_inputs": [{"release": "public", "patterns": ["*"]}]}}})


def test_idle_costs_are_read_one_by_one_and_never_change_anything():
    asked = []

    def gql(query):
        asked.append(query)
        if "networkVolumes" in query:
            raise RuntimeError("Cannot query field")
        return {"myself": {"currentSpendPerHr": 0.02}}
    got = R.idle_costs(gql)
    assert got["spend_per_hr"] == 0.02 and got["network_volumes"].startswith("not readable")
    assert len(asked) == len(R.IDLE_QUERIES) and all(q.startswith("query {") and "mutation" not in q for q in asked)
    assert not any(word in q for q in asked for word in (" name", " email", " id "))


def test_resplit_job_names_the_same_30_songs_in_both_places_and_rehearses_one():
    j = R.validate_job("resplit-mega", R.load("jobs.json"))
    pod = (Path(R.HERE).parent.parent / "tools/stemtrain/pod_entry.sh").read_text()
    songs = [int(n) for n in pod.split("RESPLIT_SONGS=", 1)[1].split("\n", 1)[0].split(",")]
    assert len(songs) == 30 and j["inputs"]["release"] == "djai-private-intro-test-inputs"
    assert sorted(j["inputs"]["patterns"][1:]) == sorted(f"{n:02d}-*" for n in songs) and songs[:2] == [48, 36]
    assert j["upload_early"] is True and j["dispatch_max_usd"] == 1.5
    body = pod.split("resplit() {", 1)[1].split("\n}\n", 1)[0]
    assert "jobs/resplit.py" in body and "songs=${songs%%,*}" in body


TITLE = "Zebra Lantern"                     # a made-up song title: it must reach neither the log nor the artifact


def test_a_title_in_any_place_stays_private(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    src = tmp_path / "pod"
    rows = {"order": 7, "title": TITLE, "artist": TITLE, "file": f"{TITLE}.mp3", "source": TITLE, "dir": f"07-{TITLE}",
            "song": TITLE, "mode": TITLE, "device": TITLE, "error": f"ValueError: {TITLE}", TITLE: 3.2, "seconds": 9.5,
            "note": TITLE, "failed": [f"{TITLE}.wav: sha256 differs", {"order": 8, "error": TITLE}], "done": [TITLE, 7]}
    files = {"batch.json": json.dumps({"per_song": [rows], TITLE: rows}), "status.json": json.dumps(rows),
             "steps.jsonl": json.dumps(rows) + "\n", "entry.log": f"[1 s] step batch\n{TITLE} failed\n[2 s] step {TITLE}\n",
             "batch.log": f"07-{TITLE}: zip exists\n", f"{TITLE}.json": "{}", f"07-{TITLE}/notes.txt": TITLE,
             "gate0_summary.json": f"not json {TITLE}", "exit_code": TITLE, f"x/{TITLE}.csv": TITLE,
             f"batch/07-{TITLE}.zip": "z", f"{TITLE}.flac": "a", f"w/{TITLE}.ckpt": "w"}
    for rel, body in files.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(body)
    job = {**JOB, "name": "smoke", "listen_globs": ["*.zip"], "weights_globs": ["*.ckpt"]}
    print(R.digest(src))
    rec = R.deliver(R.sort_outputs(src, job), job, "1", R.OUT / "smoke", upload=False)
    print(json.dumps(rec))
    shown = capsys.readouterr().out + "".join(
        str(p.relative_to(R.OUT)) + (p.read_text() if p.is_file() else "") for p in R.OUT.rglob("*"))
    for piece in (TITLE, "Zebra", "Lantern"):
        assert piece.lower() not in shown.lower(), piece
    assert '"order": 7' in shown and '"seconds": 9.5' in shown and "ValueError" in shown and "07.zip" in shown
    assert TITLE in (R.PRIVATE / "smoke" / "batch.json").read_text()          # the private copy is complete


def test_the_splitter_bench_report_survives_the_public_rule():
    report = {"device": "cuda", "usd_per_hr_upper_bound": 0.8, "failed": [], "songs": [
        {"song": "intro-36", "song_s": 200.0, "whole": {"seconds": 9.0, "sum_error_db": -120.0}, "peak_card_gb": 6.1,
         "windows_25s": [{"seconds": 2.0, "gain_db": 0.0}], "windows_seconds": 4.0, "cost_usd_whole": 0.002}]}
    assert R.PUB.data(report) == report


def test_each_finished_song_is_uploaded_at_once_and_only_once(tmp_path, monkeypatch, capsys):
    job = R.with_version(R.validate_job("resplit-mega", R.load("jobs.json")), "mega53")
    monkeypatch.setattr(R, "release_is_draft", lambda tag, create: True)
    uploads, removed = [], []

    def run(args, **k):
        uploads.append(Path(args[4]).name)
        return type("P", (), {"returncode": 0 if "36" not in args[4] else 1})()
    box = type("B", (), {"ssh": lambda self, cmd: removed.append(cmd) or True})()
    early = R.Early(job, tmp_path, run=run)
    listing = lambda: ["batch/48-song.zip", "batch/36-song.zip", "batch/Secret Title.zip", "batch/part.tmp"]
    pull = lambda rel, dest: dest.write_bytes(b"zip") > 0
    early.poll(box, listing, pull)
    early.poll(box, listing, pull)
    assert uploads == ["batch__48-song.zip", "batch__36-song.zip", "batch__36-song.zip"]      # the failed one again
    assert list(early.sent) == ["batch/48-song.zip"] and removed == ["rm -f /root/in/out/batch/48-song.zip"]
    assert "Secret" not in capsys.readouterr().out
