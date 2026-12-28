import pytest

from porch_package_observation_and_residential_collection_hub.domain import (
    PackageStatus,
    can_transition,
    require_transition,
)


def test_package_transition_rules_allow_expected_lifecycle():
    assert can_transition(PackageStatus.ARRIVED, PackageStatus.NOTIFIED)
    assert can_transition(PackageStatus.NOTIFIED, PackageStatus.COLLECTED)
    assert not can_transition(PackageStatus.COLLECTED, PackageStatus.ARRIVED)


def test_invalid_transition_raises_clear_error():
    with pytest.raises(ValueError, match="Invalid package transition"):
        require_transition(PackageStatus.ARRIVED, PackageStatus.COLLECTED)
