from __future__ import annotations

import pytest
from sqlalchemy.orm.exc import StaleDataError

from porch_package_observation_and_residential_collection_hub.db import (
    Base,
    build_engine,
    build_session_factory,
)
from porch_package_observation_and_residential_collection_hub.models import Package


def test_package_version_prevents_lost_updates(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'versioning.db'}")
    Base.metadata.create_all(engine)
    factory = build_session_factory(engine)
    setup = factory()
    package = Package(
        tracking_code="PX-6001",
        carrier="Courier",
        unit_number="C-405",
        recipient_name="Resident",
        status="arrived",
        created_by="admin:test",
    )
    setup.add(package)
    setup.commit()
    package_id = package.id
    setup.close()

    first, second = factory(), factory()
    first_copy = first.get(Package, package_id)
    second_copy = second.get(Package, package_id)
    first_copy.description = "Updated by first operator"
    first.commit()
    second_copy.description = "Stale update from second operator"
    with pytest.raises(StaleDataError):
        second.commit()
    first.close()
    second.rollback()
    second.close()
    engine.dispose()
