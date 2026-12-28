"""``beat_grid.fit_line`` when the first detection is out of phase with the rest."""
import numpy as np
import pytest

from djai.lean.analysis import beat_grid as BG


def test_a_stray_first_beat_does_not_crash_the_line_fit():
    det = np.concatenate(([0.26], 4.74 + 0.5 * np.arange(200)))
    period, _ = BG.fit_line(det, 0.5)
    assert period == pytest.approx(0.5, abs=1e-4)
