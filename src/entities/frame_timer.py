"""Timing for sprite animations: when to show the next frame."""


class AnimationFrameTimer:
    """Counts animation time and says when the next frame is due.

    Shared by every animated sprite so frame pacing lives in one place.
    """

    def __init__(self, frame_duration: float = 0.1) -> None:
        self.frame_duration = frame_duration
        self.elapsed = 0.0

    def is_next_frame_due(self, dt: float) -> bool:
        """Add dt; return True (and start the next frame's count) once one is due."""
        self.elapsed += dt
        if self.elapsed < self.frame_duration:
            return False
        self.elapsed -= self.frame_duration
        return True

    def restart(self) -> None:
        """Start counting the current frame from zero."""
        self.elapsed = 0.0
