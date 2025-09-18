import logging
import pytest
from _pytest.fixtures import FixtureRequest
from typing import Generator, Dict

_log = logging.getLogger(__name__)


@pytest.fixture(scope="module")
def snork(request: FixtureRequest) -> Generator[Dict[str, str], None, None]:
    """
    Fixture to demonstrate how to access request attributes and yield a base model.
    This fixture is used to test the snork functionality.
    """
    _log.debug(f"snork fixture {request = }")

    for attr in dir(request):
        if not attr.startswith("_"):
            try:
                # Attempt to access the attribute to ensure it exists
                _log.debug(f"    - {attr} = {getattr(request, attr)}")
            except AttributeError as err:
                # If the attribute does not exist, skip it
                _log.debug(f"    - {attr}? {err}")
                continue

    base_model = {"base_key": "base_value"}
    yield base_model  # yield the base model


def test_model_snork(snork: Dict[str, str]) -> None:
    """
    Test function to demonstrate the use of the snork fixture, it checks that
    the base model has the expected key-value pair.
    """
    _log.debug(f"test_model_snork {snork = }")
    assert snork["base_key"] == "base_value"


@pytest.fixture(scope="module")
def model() -> Generator[Dict[str, str], None, None]:
    """
    Fixture to provide a base model for testing, this time without request attributes.
    """
    _log.debug("model fixture")

    # The base model fixture as a generator
    base_model = {"base_key": "base_value"}
    yield base_model  # yield the base model
    # Tear-down logic (if necessary) can go here


@pytest.fixture(scope="module")
def model_01(model: Dict[str, str]) -> Generator[Dict[str, str], None, None]:
    """
    Fixture to modify the base model and yield an updated version.
    """
    _log.debug("model_01 fixture")

    # Modify the base model and yield the updated version
    model_01 = model.copy()  # Make a copy to avoid mutating the original fixture data
    model_01.update({"additional_key": "additional_value"})

    yield model_01  # yield the updated model

    # Tear-down logic for model_01 (if necessary) can go here


def test_model_01_1(model_01: Dict[str, str]) -> None:
    """
    First test function to check the updated model.
    """
    _log.debug(f"test_model_01_1 {id(model_01) = }")
    assert model_01["base_key"] == "base_value"
    assert model_01["additional_key"] == "additional_value"


def test_model_01_2(model_01: Dict[str, str]) -> None:
    """
    Second test function to check the updated model and verify
    it is provided the same instance as in the first test.
    """
    _log.debug(f"test_model_01_2 {id(model_01) = }")
    assert model_01["base_key"] == "base_value"
    assert model_01["additional_key"] == "additional_value"
