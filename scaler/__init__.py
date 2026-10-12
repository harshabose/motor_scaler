"""Manufacturer-data motor scaling (voltage and altitude), independent of the apc propeller lookup."""

from .library import AllMotors, AmbiguousMotorError, MotorLibrary
from .motor import Motor, NotAchievable, RunResult

__all__ = [
    "AllMotors",
    "AmbiguousMotorError",
    "Motor",
    "MotorLibrary",
    "NotAchievable",
    "RunResult",
]
