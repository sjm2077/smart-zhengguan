"""Shared year options; availability is independent of the filter vocabulary."""
DISPLAY_YEARS = list(range(2026, 2019, -1))


def latest_observed(years):
    return max((y for y in years if y in DISPLAY_YEARS), default=None)
