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
)

_log = logging.getLogger(__name__)


class MyModel(Model):
    class Person(Resource):
        """A person with a name and an age."""

        name: str
        age: int


def test_01() -> None:
    """
    Create an instance of the Person class.
    """
    _log.debug(f"test_01")

    model = MyModel()
    _log.debug(f"    - {model = }")

    # shortcut namespace and Person class reference
    EX = model._namespace
    _log.debug(f"    - {model.Person}")
    _log.debug(f"    - {model.Person._model = }")
    _log.debug(f"    - {model.Person._graph = }")

    # make an instance
    adam = model.Person(EX.adam, name="Adam")
    _log.debug(f"    - {adam._properties = }")

    # check the instance in the data graph
    assert model.ask_model("ex:adam a ex:Person")
    assert model.ask_model("ex:adam ex:name 'Adam'")
    assert not model.ask_model("ex:adam ex:age ?age")

    # check the instance via the API
    assert adam.name == "Adam"
    with pytest.raises(AttributeError):
        _ = adam.age


def test_02() -> None:
    """
    Update a property of an instance of the Person.
    """
    _log.debug(f"test_02")

    model = MyModel()
    _log.debug(f"    - {model = }")

    # shortcut namespace
    EX = model._namespace

    # make an instance
    _ = model.Person(EX.adam)

    # get the instance from the model
    adam = model.get_resource(EX.adam)
    assert isinstance(adam, model.Person)

    # update the instance
    adam.age = 42

    # dump the model to see the changes
    _log.debug("    - module_model:\n" + model.turtle)

    # check the instance
    assert adam.age == 42

    # delete the attribute
    del adam.age

    # dump the model to see the changes
    _log.debug("    - module_model:\n" + model.turtle)

    # check the instance again
    with pytest.raises(AttributeError):
        _ = adam.age
