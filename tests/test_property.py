"""
Test Model
----------
"""

import logging
import pytest
from typing import (
    Generator,
)
from rdfantic import (
    Resource,
    Model,
    Property,
    FunctionalProperty,
    InverseFunctionalProperty,
    SymmetricProperty,
)

_log = logging.getLogger(__name__)


class MyModel(Model):
    class Thing(Resource):
        """A simple class with no properties."""

        pass


@pytest.fixture(scope="module")
def model(module_model: Model) -> Generator[Model, None, None]:
    """
    Fixture to define a test model at the module level.
    """
    _log.debug("module_model")

    yield MyModel()


def test_property(model: MyModel) -> None:
    """Test adding and removing a property."""
    _log.debug("test_property")

    EX = model._namespace
    thing1 = model.Thing(EX.thing1)
    thing2 = model.Thing(EX.thing2)
    p = Property(EX.p)
    p._bind_to_root(model)

    p.add(thing1, thing2)
    _log.debug("added model:\n" + model.turtle)

    assert model.ask_model("ex:thing1 ex:p ex:thing2")

    p.remove(thing1, thing2)
    _log.debug("removed model:\n" + model.turtle)

    assert not model.ask_model("ex:thing1 ex:p ex:thing2")


def test_functional_property(model: MyModel) -> None:
    """Test adding and removing a functional property."""
    _log.debug("test_functional_property")

    EX = model._namespace
    thing1 = model.Thing(EX.thing1)
    thing2 = model.Thing(EX.thing2)
    p = FunctionalProperty(EX.p)
    p._bind_to_root(model)

    p.add(thing1, thing2)
    _log.debug("added model:\n" + model.turtle)

    assert model.ask_model("ex:thing1 ex:p ex:thing2")

    p.remove(thing1, thing2)
    _log.debug("removed model:\n" + model.turtle)

    assert not model.ask_model("ex:thing1 ex:p ex:thing2")


def test_inverse_functional_property(model: MyModel) -> None:
    """Test adding and removing an inverse functional property."""
    _log.debug("test_inverse_functional_property")

    EX = model._namespace
    thing1 = model.Thing(EX.thing1)
    thing2 = model.Thing(EX.thing2)
    p = InverseFunctionalProperty(EX.p)
    p._bind_to_root(model)

    p.add(thing1, thing2)
    _log.debug("added model:\n" + model.turtle)

    assert model.ask_model("ex:thing1 ex:p ex:thing2")

    p.remove(thing1, thing2)
    _log.debug("removed model:\n" + model.turtle)

    assert not model.ask_model("ex:thing1 ex:p ex:thing2")


def test_symmetric_property(model: MyModel) -> None:
    """Test adding and removing a symmetric property."""
    _log.debug("test_symmetric_property")

    EX = model._namespace
    thing1 = model.Thing(EX.thing1)
    thing2 = model.Thing(EX.thing2)
    p = SymmetricProperty(EX.p)
    p._bind_to_root(model)

    p.add(thing1, thing2)
    _log.debug("added model:\n" + model.turtle)

    assert model.ask_model("ex:thing1 ex:p ex:thing2")
    assert model.ask_model("ex:thing2 ex:p ex:thing1")

    p.remove(thing1, thing2)
    _log.debug("removed model:\n" + model.turtle)

    assert not model.ask_model("ex:thing1 ex:p ex:thing2")
    assert not model.ask_model("ex:thing2 ex:p ex:thing1")
