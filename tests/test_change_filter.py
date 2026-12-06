"""Unit tests for sending only changed values, not too often."""

from network.change_filter import ThrottledChangeDetector


def test_only_changes_pass():
    """With no interval, a value passes whenever it differs from the last."""
    changes = ThrottledChangeDetector()
    assert [changes.should_send(v) for v in [1, 1, 2, 2, 1]] == [
        True,
        False,
        True,
        False,
        True,
    ]


def test_changes_pass_at_most_once_per_interval():
    """A change waits until the interval has passed since the last one sent."""
    changes = ThrottledChangeDetector(0.1)
    assert changes.should_send("a", 0.0)
    assert not changes.should_send("b", 0.05)
    assert changes.should_send("b", 0.06)
    assert not changes.should_send("b", 0.5), "Unchanged values never pass"


def test_reset_lets_the_next_value_through():
    """After a reset even the same value passes, at once."""
    changes = ThrottledChangeDetector(10.0)
    changes.should_send("a")
    changes.forget_last_value()
    assert changes.should_send("a")
