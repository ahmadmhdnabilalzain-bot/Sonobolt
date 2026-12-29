"""The drill's checks proved before the DJ is asked anything: for every task a correct answer passes and a planted wrong
one fails. Made-up sounds; no model is called."""
from __future__ import annotations

import pytest

pytest.importorskip("scipy")
pytest.importorskip("pyloudnorm")

from dj_drill import all_tasks  # noqa: E402
from dj_drill.core import mark  # noqa: E402
from dj_drill.coverage import required  # noqa: E402
from dj_drill.songs import songs  # noqa: E402

TASKS = all_tasks()


@pytest.fixture(scope="module")
def made():
    return songs()


@pytest.mark.parametrize("task", TASKS, ids=[t.id for t in TASKS])
def test_the_right_answer_passes(task, made):
    got = mark(task, task.solution, made)
    assert got["control"] and got["plays"] and got["measured"], got


@pytest.mark.parametrize("task", TASKS, ids=[t.id for t in TASKS])
def test_a_planted_wrong_answer_fails(task, made):
    got = mark(task, task.wrong, made)
    assert not (got["control"] and got["measured"]), got


def test_ids_are_unique_and_the_text_does_not_name_the_control():
    ids = [t.id for t in TASKS]
    assert len(ids) == len(set(ids))
    named = [t.id for t in TASKS if ("_" in t.control or "." in t.control) and t.control.split(".")[-1] in t.text.split()
             and "_" in t.control.split(".")[-1]]
    assert not named, named


def test_every_control_he_has_is_drilled():
    have = {t.control for t in TASKS}
    assert not set(required()) - have, sorted(set(required()) - have)
