"""Unit tests for sending only changed values, not too often."""

from network.change_filter import ChangeFilter


def test_only_changes_pass():
    """With no interval, a value passes whenever it differs from the last."""
    changes = ChangeFilter()
    assert [changes.passes(v) for v in [1, 1, 2, 2, 1]] == [
        True,
        False,
        True,
        False,
        True,
    ]


def test_changes_pass_at_most_once_per_interval():
    """A change waits until the interval has passed since the last one sent."""
    changes = ChangeFilter(0.1)
    assert changes.passes("a", 0.0)
    assert not changes.passes("b", 0.05)
    assert changes.passes("b", 0.06)
    assert not changes.passes("b", 0.5), "Unchanged values never pass"


def test_reset_lets_the_next_value_through():
    """After a reset even the same value passes, at once."""
    changes = ChangeFilter(10.0)
    changes.passes("a")
    changes.reset()
    assert changes.passes("a")
