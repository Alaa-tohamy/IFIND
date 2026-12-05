from datetime import date

import pytest

from app.domain.search import InvalidDateRangeError, search_items


@pytest.fixture
def catalogue(service, post):
    post(category="Wallet", place="Library", found_on=date(2026, 12, 1))
    post(category="Phone", place="Library", found_on=date(2026, 12, 3))
    post(category="Wallet", place="Cafeteria", found_on=date(2026, 12, 4))
    return service.items()


def test_no_filters_returns_all_active(catalogue):
    assert len(search_items(catalogue)) == 3


def test_category_filter_is_case_insensitive(catalogue):
    result = search_items(catalogue, category="wallet")
    assert {i.category for i in result} == {"Wallet"}
    assert len(result) == 2


def test_place_filter(catalogue):
    assert len(search_items(catalogue, place="library")) == 2


def test_date_range_filter_is_inclusive(catalogue):
    result = search_items(catalogue, date_from=date(2026, 12, 3), date_to=date(2026, 12, 4))
    assert len(result) == 2


def test_open_ended_date_filters(catalogue):
    assert len(search_items(catalogue, date_from=date(2026, 12, 4))) == 1
    assert len(search_items(catalogue, date_to=date(2026, 12, 1))) == 1


def test_combined_filters_apply_all_conditions(catalogue):
    result = search_items(
        catalogue, category="Wallet", place="Library", date_from=date(2026, 12, 1)
    )
    assert len(result) == 1


def test_no_match_returns_empty_list(catalogue):
    assert search_items(catalogue, category="Laptop") == []


def test_invalid_range_is_rejected(catalogue):
    with pytest.raises(InvalidDateRangeError):
        search_items(catalogue, date_from=date(2026, 12, 5), date_to=date(2026, 12, 1))


def test_returned_items_are_hidden(service, post, admin):
    item = post()
    claim = service.submit_claim(item.id, "owner-1", "red star")
    service.approve_claim(admin, claim.id)
    assert search_items(service.items()) == [item]
    service.mark_returned(admin, item.id)
    assert search_items(service.items()) == []
