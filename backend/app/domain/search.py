"""Search and filter rules for active (not returned) found items."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from app.domain.claims import ACTIVE, Item


class InvalidDateRangeError(ValueError):
    """The start date is after the end date."""


def search_items(
    items: Iterable[Item],
    category: str | None = None,
    place: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[Item]:
    """Return active items matching every selected filter (all filters are ANDed)."""
    if date_from and date_to and date_from > date_to:
        raise InvalidDateRangeError("start date must not be after end date")

    results = []
    for item in items:
        if item.status != ACTIVE:
            continue
        if category and item.category.lower() != category.strip().lower():
            continue
        if place and item.place.lower() != place.strip().lower():
            continue
        if date_from and item.found_on < date_from:
            continue
        if date_to and item.found_on > date_to:
            continue
        results.append(item)
    return results
