import logging
from typing import (
    Generator,
)
import pytest

from rdfantic import (
    Model,
)

_log = logging.getLogger(__name__)


@pytest.fixture(scope="function")
def function_model() -> Generator[Model, None, None]:
    """Create a Model instance for testing."""
    _log.debug("function_model")

    test_model = Model()
    _log.debug(f"    - {test_model = }")

    yield test_model


@pytest.fixture(scope="module")
def module_model() -> Generator[Model, None, None]:
    """
    Fixture to define a test model at the module level.
    """
    _log.debug("module_model")

    yield Model()
