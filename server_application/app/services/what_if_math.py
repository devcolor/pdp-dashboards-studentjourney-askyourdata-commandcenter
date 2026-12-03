"""Askme What-If's math: no database, no AI, so every number is easy to check by hand.

Two groups of students, those in the lever's group ("did", e.g. completed gateway math) and the
rest ("didn't"), and how many of each reached the outcome (e.g. came back next fall). Moving
`students` from "didn't" to "did", at the "did" group's rate, changes the overall rate by
students × gap ÷ everyone. It's an estimate from a measured gap, not a prediction: students who
already did it may differ in other ways, so it reads as "up to about".

Rates are 0 to 1 here; the page shows them as percents.
"""

import math
from dataclasses import dataclass

# 95%: the range the page shows around each estimate.
Z = 1.959964


@dataclass(frozen=True)
class Group:
    students: int
    reached: int

    @property
    def rate(self) -> float:
        return self.reached / self.students


@dataclass(frozen=True)
class Range:
    value: float
    low: float
    high: float

    @property
    def clear(self) -> bool:
        """Whether the whole range is on one side of 0: a gap that crosses 0 could go either way."""
        return self.low > 0 or self.high < 0


def wilson(group: Group) -> tuple[float, float]:
    """The 95% range for one group's rate: Wilson's score interval, which stays inside 0 to 1 and
    holds up for small groups and rates near 0 or 1."""
    n, p = group.students, group.rate
    middle = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return middle - half, middle + half


@dataclass(frozen=True)
class Comparison:
    did: Group
    didnt: Group

    @property
    def everyone(self) -> int:
        return self.did.students + self.didnt.students

    @property
    def rate(self) -> float:
        """Everyone's rate today."""
        return (self.did.reached + self.didnt.reached) / self.everyone

    @property
    def gap(self) -> Range:
        """The "did" rate minus the "didn't" rate, with its 95% range (Newcombe's method 10, from
        each group's Wilson range)."""
        did_low, did_high = wilson(self.did)
        didnt_low, didnt_high = wilson(self.didnt)
        gap = self.did.rate - self.didnt.rate
        return Range(
            gap,
            gap - math.hypot(self.did.rate - did_low, didnt_high - self.didnt.rate),
            gap + math.hypot(did_high - self.did.rate, self.didnt.rate - didnt_low),
        )

    def shift(self, students: int) -> Range:
        """Everyone's rate if `students` more were in the "did" group, with its range."""
        if not 0 <= students <= self.didnt.students:
            raise ValueError(f"Between 0 and {self.didnt.students} students can move.")
        share = students / self.everyone
        gap = self.gap
        return Range(
            self.rate + share * gap.value,
            _clamp(self.rate + share * gap.low),
            _clamp(self.rate + share * gap.high),
        )

    def students_needed(self, target: float) -> int | None:
        """How many more students in the "did" group would bring everyone's rate to `target`: 0 when
        it's already there, None when this lever can't get there."""
        if target <= self.rate:
            return 0
        gap = self.gap.value
        if gap <= 0:
            return None
        needed = math.ceil((target - self.rate) * self.everyone / gap - 1e-9)
        return needed if needed <= self.didnt.students else None


def _clamp(rate: float) -> float:
    return min(1.0, max(0.0, rate))
