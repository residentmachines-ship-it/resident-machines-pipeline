"""The limiter loop in assemble.py keeps both loudness and true peak inside qc.py's limits."""
from pipeline import assemble as A


def test_good_try_stops():
    assert A.next_try(-2.5, 0.0, -14.1, -2.0) is None


def test_high_peak_lowers_ceiling_gently():
    ceiling, gain = A.next_try(-2.5, 0.0, -13.9, 2.2)  # RM-S007's first try on Dec 16
    assert -5.0 < ceiling < -3.5 and gain == 0.0


def test_quiet_after_hard_limiting_adds_gain():
    ceiling, gain = A.next_try(-6.2, 0.0, -15.2, -3.9)  # RM-S007's second try on Dec 16
    assert ceiling == -6.2 and abs(gain - 1.2) < 1e-9


def test_both_wrong_fixes_both():
    ceiling, gain = A.next_try(-2.5, 0.0, -15.0, -0.5)
    assert ceiling < -2.5 and gain > 0


def test_score_zero_only_inside_qc_limits():
    assert A.score(-14.0, -1.5) == 0.0
    assert A.score(-15.2, -3.9) > 0.0
    assert A.score(-13.9, 2.2) > A.score(-14.6, -0.9)
