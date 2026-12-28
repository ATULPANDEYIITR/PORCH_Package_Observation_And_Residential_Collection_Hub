"""Compatibility tests for the original framework-neutral service API."""
from porch_package_observation_and_residential_collection_hub.service import ProjectService


def test_service_creates_and_retrieves_records():
    service = ProjectService()
    record = service.create({"name": "sample"})
    assert service.get(record["id"])["name"] == "sample"


def test_service_rejects_empty_payload():
    service = ProjectService()
    try:
        service.create({})
    except ValueError:
        pass
    else:
        raise AssertionError("Empty payload must be rejected")
