from datetime import date

import pytest

from app.domain.claims import Actor, ClaimService

TODAY = date(2026, 12, 5)


@pytest.fixture
def service():
    return ClaimService(today=lambda: TODAY)


@pytest.fixture
def admin():
    return Actor(id="admin-1", is_admin=True)


@pytest.fixture
def post(service):
    """Post a valid synthetic item; override any field with keyword arguments."""

    def _post(**overrides):
        data = {
            "finder_id": "finder-1",
            "photo": "wallet.jpg",
            "category": "Wallet",
            "place": "Library",
            "found_on": date(2026, 12, 1),
            "question": "What is on the keychain?",
            "answer": "Red star",
        }
        data.update(overrides)
        return service.post_item(**data)

    return _post
