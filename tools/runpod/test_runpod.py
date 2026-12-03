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
NOT_STEMS = {"alm-ear-test"} | OWN3          # jobs outside tools/stemtrain (alm-ear-test DJAI-310; its own test below)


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
            {"id": "other", "name": f"sonobolt-gpu-test", "desiredStatus": "RUNNING"},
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
    (src / "entry.log").write_text("\n".join(f"line {i}" for i in range(100)))
    (src / "vocals.flac").write_bytes(b"fLaC")
    (src / "other.json").write_text("{}")
    d = R.digest(src)
    assert d.index("----- status.json") < d.index("----- steps.jsonl") < d.index("----- entry.log")
    assert "required_failed" in d and "line 99" in d and "line 59" not in d and "vocals" not in d and "other.json" not in d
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
                   "--stage", "--init", "--base", "--data", "--max-usd", "--usd-per-hour", "--max-seconds", "resume-state.pt", "resume-adam.pt", "djai.lean.stems_sonobolt surgery", "--rhythm-sources drums,bass", "--vocals-source vocal", "stems_sonobolt.py is not in this tree", "own3_r0.json",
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
