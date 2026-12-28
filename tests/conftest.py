from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from porch_package_observation_and_residential_collection_hub.main import create_app


@pytest.fixture()
def client():
    app = create_app(
        database_url="sqlite+pysqlite:///:memory:",
        api_keys={
            "admin-test-key-000000000000000000000000": "admin",
            "concierge-test-key-0000000000000000000000": "concierge",
            "collector-test-key-000000000000000000000": "collector",
        },
    )
    with TestClient(app) as test_client:
        yield test_client


def auth(role: str = "admin") -> dict[str, str]:
    tokens = {
        "admin": "admin-test-key-000000000000000000000000",
        "concierge": "concierge-test-key-0000000000000000000000",
        "collector": "collector-test-key-000000000000000000000",
    }
    return {"Authorization": f"Bearer {tokens[role]}"}
