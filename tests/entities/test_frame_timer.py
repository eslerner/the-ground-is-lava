"""Unit tests for the shared animation frame timer."""

from entities.frame_timer import AnimationFrameTimer


def test_next_frame_is_not_due_before_the_frame_duration():
    """Time shorter than one frame never advances the animation."""
    timer = AnimationFrameTimer(frame_duration=0.1)
    assert not timer.is_next_frame_due(0.04)
    assert not timer.is_next_frame_due(0.04)


def test_next_frame_is_due_once_the_frame_duration_has_passed():
    """Accumulated time reaching the frame duration makes the next frame due."""
    timer = AnimationFrameTimer(frame_duration=0.1)
    timer.is_next_frame_due(0.06)
    assert timer.is_next_frame_due(0.06)


def test_leftover_time_carries_into_the_next_frame():
    """Time past the frame boundary isn't lost, so pacing stays steady.

    Uses binary-exact durations so float rounding can't make this flaky.
    """
    timer = AnimationFrameTimer(frame_duration=0.25)
    assert timer.is_next_frame_due(0.375)
    assert timer.elapsed == 0.125
    assert timer.is_next_frame_due(0.125)


def test_restart_starts_the_current_frame_over():
    """After a restart, a full frame duration must pass again."""
    timer = AnimationFrameTimer(frame_duration=0.1)
    timer.is_next_frame_due(0.09)
    timer.restart()
    assert not timer.is_next_frame_due(0.09)
