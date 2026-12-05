"""Found-item, claim, verification and return rules.

This module has no web or database dependencies, so every rule can be unit tested.
In production the same rules must also be enforced by the database, for example:

    CREATE UNIQUE INDEX one_approved_claim_per_item
        ON claims (item_id) WHERE status = 'approved';

The lock in ``ClaimService`` protects the in-process rule; the index protects it across
several server processes.
"""

from __future__ import annotations

import hashlib
import hmac
import itertools
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

ACTIVE = "active"
RETURNED = "returned"

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"

ALLOWED_PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png")
HASH_ITERATIONS = 100_000


class ClaimError(Exception):
    """Base class for every rule violation."""


class ItemValidationError(ClaimError):
    """A found-item post is missing or has invalid fields."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


class NotFoundError(ClaimError):
    """The item or claim does not exist."""


class PermissionDeniedError(ClaimError):
    """The actor is not allowed to do this."""


class InvalidStateError(ClaimError):
    """The item or claim is not in a state that allows this action."""


class DuplicateClaimError(InvalidStateError):
    """The same user already claimed this item."""


class AlreadyApprovedError(InvalidStateError):
    """The item already has an approved claim."""


class VerificationFailedError(ClaimError):
    """The verification answer does not match the finder's answer."""


@dataclass(frozen=True)
class Actor:
    """The person performing an action."""

    id: str
    is_admin: bool = False


@dataclass
class Item:
    id: int
    finder_id: str
    photo: str
    category: str
    place: str
    found_on: date
    question: str
    salt: str
    answer_hash: str
    status: str = ACTIVE


@dataclass
class Claim:
    id: int
    item_id: int
    claimer_id: str
    answer_correct: bool
    status: str = PENDING


def normalise(answer: str) -> str:
    """Ignore case and extra spaces so 'Blue  Case' matches 'blue case'."""
    return " ".join(answer.strip().lower().split())


def hash_answer(answer: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256", normalise(answer).encode(), salt.encode(), HASH_ITERATIONS
    )
    return digest.hex()


class ClaimService:
    def __init__(self, today: Callable[[], date] = date.today):
        self._today = today
        self._items: dict[int, Item] = {}
        self._claims: dict[int, Claim] = {}
        self._item_ids = itertools.count(1)
        self._claim_ids = itertools.count(1)
        self._lock = threading.RLock()

    # ---- Epic 1: post found item -------------------------------------------------
    def post_item(
        self,
        finder_id: str,
        photo: str,
        category: str,
        place: str,
        found_on: date | None,
        question: str,
        answer: str,
    ) -> Item:
        problems: list[str] = []
        if not photo:
            problems.append("photo is required")
        elif not photo.lower().endswith(ALLOWED_PHOTO_EXTENSIONS):
            problems.append("photo must be a .jpg, .jpeg or .png image")
        if not (category or "").strip():
            problems.append("category is required")
        if not (place or "").strip():
            problems.append("place is required")
        if found_on is None:
            problems.append("date is required")
        elif found_on > self._today():
            problems.append("date cannot be in the future")
        if not (question or "").strip() or not normalise(answer or ""):
            problems.append("verification question and answer are required")
        if problems:
            raise ItemValidationError(problems)

        salt = os.urandom(8).hex()
        with self._lock:
            item = Item(
                id=next(self._item_ids),
                finder_id=finder_id,
                photo=photo,
                category=category.strip(),
                place=place.strip(),
                found_on=found_on,
                question=question.strip(),
                salt=salt,
                answer_hash=hash_answer(answer, salt),
            )
            self._items[item.id] = item
        return item

    def get_item(self, item_id: int) -> Item:
        item = self._items.get(item_id)
        if item is None:
            raise NotFoundError(f"item {item_id} not found")
        return item

    def items(self) -> list[Item]:
        return list(self._items.values())

    # ---- Epic 3: claim and verification -----------------------------------------
    def submit_claim(self, item_id: int, claimer_id: str, answer: str) -> Claim:
        if not normalise(answer or ""):
            raise ItemValidationError(["verification answer is required"])
        with self._lock:
            item = self.get_item(item_id)
            if item.status != ACTIVE:
                raise InvalidStateError("item is not active")
            if item.finder_id == claimer_id:
                raise PermissionDeniedError("finders cannot claim their own item")
            if any(
                c.item_id == item_id and c.claimer_id == claimer_id
                for c in self._claims.values()
            ):
                raise DuplicateClaimError("you already submitted a claim for this item")
            correct = hmac.compare_digest(
                hash_answer(answer, item.salt), item.answer_hash
            )
            claim = Claim(
                id=next(self._claim_ids),
                item_id=item_id,
                claimer_id=claimer_id,
                answer_correct=correct,
            )
            self._claims[claim.id] = claim
            return claim

    def get_claim(self, claim_id: int) -> Claim:
        claim = self._claims.get(claim_id)
        if claim is None:
            raise NotFoundError(f"claim {claim_id} not found")
        return claim

    # ---- Epic 4: admin approval and return --------------------------------------
    @staticmethod
    def _require_admin(actor: Actor) -> None:
        if not actor.is_admin:
            raise PermissionDeniedError("admin access required")

    def list_claims(self, actor: Actor, status: str | None = None) -> list[Claim]:
        self._require_admin(actor)
        return [c for c in self._claims.values() if status is None or c.status == status]

    def approve_claim(self, actor: Actor, claim_id: int) -> Claim:
        self._require_admin(actor)
        with self._lock:
            claim = self.get_claim(claim_id)
            item = self.get_item(claim.item_id)
            if claim.status != PENDING:
                raise InvalidStateError(f"claim is already {claim.status}")
            if item.status != ACTIVE:
                raise InvalidStateError("item is not active")
            if any(
                c.item_id == item.id and c.status == APPROVED
                for c in self._claims.values()
            ):
                raise AlreadyApprovedError("this item already has an approved claim")
            if not claim.answer_correct:
                raise VerificationFailedError("verification answer is incorrect")
            claim.status = APPROVED
            return claim

    def reject_claim(self, actor: Actor, claim_id: int) -> Claim:
        self._require_admin(actor)
        with self._lock:
            claim = self.get_claim(claim_id)
            if claim.status != PENDING:
                raise InvalidStateError(f"claim is already {claim.status}")
            claim.status = REJECTED
            return claim

    def mark_returned(self, actor: Actor, item_id: int) -> Item:
        self._require_admin(actor)
        with self._lock:
            item = self.get_item(item_id)
            if item.status == RETURNED:
                raise InvalidStateError("item is already returned")
            if not any(
                c.item_id == item_id and c.status == APPROVED
                for c in self._claims.values()
            ):
                raise InvalidStateError("item has no approved claim")
            item.status = RETURNED
            return item
