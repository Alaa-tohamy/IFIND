import threading
from datetime import date

import pytest

from app.domain.claims import (
    APPROVED,
    PENDING,
    REJECTED,
    RETURNED,
    Actor,
    AlreadyApprovedError,
    DuplicateClaimError,
    InvalidStateError,
    ItemValidationError,
    NotFoundError,
    PermissionDeniedError,
    VerificationFailedError,
    hash_answer,
    normalise,
)

OWNER = "owner-1"


# ---- Epic 1: post found item -----------------------------------------------------
def test_valid_post_is_saved_active(service, post):
    item = post()
    assert item.status == "active"
    assert service.get_item(item.id) is item


def test_answer_is_stored_hashed_not_plain(post):
    item = post(answer="Red star")
    assert "red star" not in item.answer_hash
    assert item.answer_hash == hash_answer("RED   star", item.salt)


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("photo", "", "photo is required"),
        ("photo", "notes.pdf", "photo must be"),
        ("category", "  ", "category is required"),
        ("place", "", "place is required"),
        ("found_on", None, "date is required"),
        ("found_on", date(2027, 1, 1), "future"),
        ("question", "", "question and answer"),
        ("answer", "   ", "question and answer"),
    ],
)
def test_invalid_post_is_rejected_with_message(post, field, value, message):
    with pytest.raises(ItemValidationError) as error:
        post(**{field: value})
    assert message in str(error.value)


def test_all_problems_are_reported_together(post):
    with pytest.raises(ItemValidationError) as error:
        post(photo="", place="", found_on=None)
    assert len(error.value.problems) == 3


def test_get_unknown_item(service):
    with pytest.raises(NotFoundError):
        service.get_item(999)


# ---- Epic 3: claim and verification ----------------------------------------------
def test_correct_answer_claim_is_pending_and_marked_correct(service, post):
    claim = service.submit_claim(post().id, OWNER, " red STAR ")
    assert claim.status == PENDING
    assert claim.answer_correct is True


def test_wrong_answer_claim_is_marked_incorrect(service, post):
    claim = service.submit_claim(post().id, OWNER, "blue moon")
    assert claim.answer_correct is False


def test_empty_answer_is_rejected(service, post):
    with pytest.raises(ItemValidationError):
        service.submit_claim(post().id, OWNER, "  ")


def test_duplicate_claim_by_same_user_is_rejected(service, post):
    item = post()
    service.submit_claim(item.id, OWNER, "red star")
    with pytest.raises(DuplicateClaimError):
        service.submit_claim(item.id, OWNER, "red star")


def test_finder_cannot_claim_own_item(service, post):
    with pytest.raises(PermissionDeniedError):
        service.submit_claim(post().id, "finder-1", "red star")


def test_cannot_claim_returned_item(service, post, admin):
    item = post()
    claim = service.submit_claim(item.id, OWNER, "red star")
    service.approve_claim(admin, claim.id)
    service.mark_returned(admin, item.id)
    with pytest.raises(InvalidStateError):
        service.submit_claim(item.id, "owner-2", "red star")


def test_claim_on_unknown_item(service):
    with pytest.raises(NotFoundError):
        service.submit_claim(42, OWNER, "x")


def test_get_unknown_claim(service):
    with pytest.raises(NotFoundError):
        service.get_claim(42)


# ---- Epic 4: admin approval and return -------------------------------------------
def test_admin_approves_valid_claim(service, post, admin):
    claim = service.submit_claim(post().id, OWNER, "red star")
    assert service.approve_claim(admin, claim.id).status == APPROVED


def test_wrong_answer_cannot_be_approved(service, post, admin):
    claim = service.submit_claim(post().id, OWNER, "nope")
    with pytest.raises(VerificationFailedError):
        service.approve_claim(admin, claim.id)
    assert claim.status == PENDING


def test_non_admin_cannot_approve_reject_list_or_return(service, post):
    item = post()
    claim = service.submit_claim(item.id, OWNER, "red star")
    user = Actor(id=OWNER, is_admin=False)
    with pytest.raises(PermissionDeniedError):
        service.approve_claim(user, claim.id)
    with pytest.raises(PermissionDeniedError):
        service.reject_claim(user, claim.id)
    with pytest.raises(PermissionDeniedError):
        service.list_claims(user)
    with pytest.raises(PermissionDeniedError):
        service.mark_returned(user, item.id)
    assert claim.status == PENDING


def test_second_approval_for_same_item_is_rejected(service, post, admin):
    item = post()
    first = service.submit_claim(item.id, "owner-1", "red star")
    second = service.submit_claim(item.id, "owner-2", "red star")
    service.approve_claim(admin, first.id)
    with pytest.raises(AlreadyApprovedError):
        service.approve_claim(admin, second.id)
    assert second.status == PENDING


def test_approving_same_claim_twice_is_rejected(service, post, admin):
    claim = service.submit_claim(post().id, OWNER, "red star")
    service.approve_claim(admin, claim.id)
    with pytest.raises(InvalidStateError):
        service.approve_claim(admin, claim.id)


def test_concurrent_approvals_allow_exactly_one(service, post, admin):
    item = post()
    claims = [service.submit_claim(item.id, f"owner-{i}", "red star") for i in range(10)]
    outcomes = []

    def approve(claim_id):
        try:
            service.approve_claim(admin, claim_id)
            outcomes.append("ok")
        except InvalidStateError:
            outcomes.append("rejected")

    threads = [threading.Thread(target=approve, args=(c.id,)) for c in claims]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert outcomes.count("ok") == 1
    assert outcomes.count("rejected") == 9
    assert sum(c.status == APPROVED for c in claims) == 1


def test_reject_claim_and_list_by_status(service, post, admin):
    item = post()
    claim = service.submit_claim(item.id, OWNER, "red star")
    service.submit_claim(item.id, "owner-2", "red star")
    assert len(service.list_claims(admin)) == 2
    assert service.reject_claim(admin, claim.id).status == REJECTED
    assert len(service.list_claims(admin, status=PENDING)) == 1
    with pytest.raises(InvalidStateError):
        service.reject_claim(admin, claim.id)


def test_rejected_claim_cannot_be_approved(service, post, admin):
    claim = service.submit_claim(post().id, OWNER, "red star")
    service.reject_claim(admin, claim.id)
    with pytest.raises(InvalidStateError):
        service.approve_claim(admin, claim.id)


def test_mark_returned_requires_approved_claim(service, post, admin):
    item = post()
    with pytest.raises(InvalidStateError):
        service.mark_returned(admin, item.id)


def test_mark_returned_persists_and_cannot_repeat(service, post, admin):
    item = post()
    claim = service.submit_claim(item.id, OWNER, "red star")
    service.approve_claim(admin, claim.id)
    service.mark_returned(admin, item.id)
    assert service.get_item(item.id).status == RETURNED
    with pytest.raises(InvalidStateError):
        service.mark_returned(admin, item.id)


def test_cannot_approve_claim_on_returned_item(service, post, admin):
    item = post()
    first = service.submit_claim(item.id, "owner-1", "red star")
    second = service.submit_claim(item.id, "owner-2", "red star")
    service.approve_claim(admin, first.id)
    service.mark_returned(admin, item.id)
    with pytest.raises(InvalidStateError):
        service.approve_claim(admin, second.id)


def test_normalise_ignores_case_and_spacing():
    assert normalise("  Red   STAR ") == "red star"
