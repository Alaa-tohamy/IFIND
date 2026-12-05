"""Step definitions for the Gherkin scenarios in tests/features (pytest-bdd)."""

from datetime import date

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app.domain.claims import Actor, ClaimError
from app.domain.search import search_items

scenarios("features")


@pytest.fixture
def ctx():
    return {"error": None, "results": None, "item": None}


def _day(text):
    return date.fromisoformat(text)


def _attempt(ctx, action):
    try:
        return action()
    except (ClaimError, ValueError) as error:
        ctx["error"] = error
        return None


# ---- Given ------------------------------------------------------------------------
@given(
    parsers.parse('a found "{category}" at "{place}" on "{day}" with answer "{answer}"')
)
def given_found_item(service, ctx, category, place, day, answer):
    ctx["item"] = service.post_item(
        finder_id="finder-1",
        photo="item.jpg",
        category=category,
        place=place,
        found_on=_day(day),
        question="Describe a detail",
        answer=answer,
    )


@given("an admin")
def given_admin(ctx, admin):
    ctx["admin"] = admin


# ---- When -------------------------------------------------------------------------
@when(
    # Regex instead of parsers.parse so an empty field like "" still matches the step.
    parsers.re(
        r'a finder posts a "(?P<category>[^"]*)" found at "(?P<place>[^"]*)"'
        r' on "(?P<day>[^"]*)" with answer "(?P<answer>[^"]*)"'
    )
)
def when_finder_posts(service, ctx, category, place, day, answer):
    ctx["item"] = _attempt(
        ctx,
        lambda: service.post_item(
            finder_id="finder-1",
            photo="item.jpg",
            category=category,
            place=place,
            found_on=_day(day),
            question="Describe a detail",
            answer=answer,
        ),
    )


@when(parsers.parse('owner "{owner}" submits a claim with answer "{answer}"'))
def when_owner_claims(service, ctx, owner, answer):
    _attempt(ctx, lambda: service.submit_claim(ctx["item"].id, owner, answer))


@when(parsers.parse("the admin approves claim {claim_id:d}"))
def when_admin_approves(service, ctx, claim_id):
    service.approve_claim(ctx["admin"], claim_id)


@when(parsers.parse("the admin tries to approve claim {claim_id:d}"))
def when_admin_tries_to_approve(service, ctx, claim_id):
    _attempt(ctx, lambda: service.approve_claim(ctx["admin"], claim_id))


@when(parsers.parse("a regular user tries to approve claim {claim_id:d}"))
def when_regular_user_approves(service, ctx, claim_id):
    user = Actor(id="owner-1", is_admin=False)
    _attempt(ctx, lambda: service.approve_claim(user, claim_id))


@when("the admin marks the item returned")
def when_admin_returns(service, ctx):
    service.mark_returned(ctx["admin"], ctx["item"].id)


@when(parsers.parse('I search for category "{category}" at place "{place}"'))
def when_search_category_place(service, ctx, category, place):
    ctx["results"] = search_items(service.items(), category=category, place=place)


@when(parsers.parse('I search from "{start}" to "{end}"'))
def when_search_dates(service, ctx, start, end):
    ctx["results"] = search_items(
        service.items(), date_from=_day(start), date_to=_day(end)
    )


# ---- Then -------------------------------------------------------------------------
@then(parsers.parse('the action is rejected with "{message}"'))
def then_rejected(ctx, message):
    assert ctx["error"] is not None, "expected the action to be rejected"
    assert message in str(ctx["error"])


@then(parsers.parse('claim {claim_id:d} has status "{status}"'))
def then_claim_status(service, claim_id, status):
    assert service.get_claim(claim_id).status == status


@then("the item is in active search results")
def then_item_in_search(service, ctx):
    assert ctx["item"] in search_items(service.items())


@then("the item is not in active search results")
def then_item_not_in_search(service, ctx):
    assert ctx["item"] not in search_items(service.items())


@then(parsers.parse("the search returns {count:d} items"))
def then_search_count(ctx, count):
    assert len(ctx["results"]) == count
