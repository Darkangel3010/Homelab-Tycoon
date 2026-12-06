"""Exact era arithmetic over the committed operational-time counter."""

from fractions import Fraction

from sqlalchemy import RowMapping


def elapsed_us(clock: RowMapping) -> int:
    return int(clock.technology_ms) * 1000 + int(clock.technology_remainder_us)


def position(clock: RowMapping, at_us: int) -> Fraction:
    """Technology years elapsed, with the current rate applied only after its anchor."""
    return Fraction(int(clock.technology_base_num), int(clock.technology_base_den)) + Fraction(
        at_us - int(clock.technology_anchor_us), int(clock.technology_year_seconds) * 1_000_000
    )
