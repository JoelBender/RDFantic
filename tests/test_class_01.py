"""
Test Model
----------
"""

import logging
import pytest
from rdfantic import (
    Resource,
    Model,
)
from typing import cast

_log = logging.getLogger(__name__)


class MyModel(Model):
    class Person(Resource):
        """A person with a name and an age."""

        name: str
        age: int


def test_00() -> None:
    """ """
    _log.debug(f"test_00")

    model = MyModel()
    _log.debug(f"    - {model = }")

    # debugging to see what the model looks like
    _log.debug("---- model ----\n" + model.turtle)
    _log.debug(
        "---- schema graph ----\n" + model._schema_graph.serialize(format="turtle")
    )

    # this statement is needed to ensure the class is in the schema graph
    assert model.ask_model("ex:Person a rdfs:Class", _graph=model._schema_graph)


def test_01() -> None:
    """
    Test for an empty model.
    """
    _log.debug(f"test_01")

    model = MyModel()

    # shortcut namespace and check the class map
    EX = model._namespace
    assert EX.Person in model._classes
    assert EX.name in model._properties

    # see if there's an instance
    assert model.get_resource(EX.adam) is None


def test_02() -> None:
    """
    Create an instance of the Person class.
    """
    _log.debug(f"test_02")

    model = MyModel()

    # shortcut namespace and Person class reference
    EX = model._namespace

    # make an instance
    adam = model.Person(EX.adam, name="Adam")
    _log.debug(f"    - {adam._properties = }")

    # debugging to see what the model looks like
    _log.debug("---- model ----\n" + model.turtle)
    _log.debug(
        "---- schema graph ----\n" + model._schema_graph.serialize(format="turtle")
    )

    # check the instance in the data graph
    assert model.ask_model("ex:adam a ex:Person")
    assert model.ask_model("ex:adam ex:name 'Adam'")
    assert not model.ask_model("ex:adam ex:age ?age")

    # check the instance via the API
    assert adam.name == "Adam"
    with pytest.raises(AttributeError):
        _ = adam.age


def test_03() -> None:
    """
    Update a property of an instance of the Person.
    """
    _log.debug(f"test_03")

    model = MyModel()

    # shortcut namespace and Person class reference
    EX = model._namespace

    # make an instance
    adam = model.Person(EX.adam, name="Adam")
    _log.debug(f"    - {adam._properties = }")

    # dump the model to see the result
    _log.debug("    - module_model:\n" + model.turtle)

    # get the instance from the model
    adam = cast(MyModel.Person, model.get_resource(EX.adam))  # cast() is for mypy
    assert isinstance(adam, model.Person)  # make sure it really is a person

    # update the instance
    adam.age = 42

    # dump the model to see the change
    _log.debug("    - module_model:\n" + model.turtle)

    # check the instance again
    assert adam.age == 42


def test_04() -> None:
    """
    Delete an attribute of the Person.
    """
    _log.debug(f"test_04")

    model = MyModel()

    # shortcut namespace and Person class reference
    EX = model._namespace

    # make an instance
    adam = model.Person(EX.adam, name="Adam", age=42)
    _log.debug(f"    - {adam._properties = }")

    # dump the model to see the result
    _log.debug("    - module_model:\n" + model.turtle)

    # delete the attribute
    del adam.age

    # dump the model to see the changes
    _log.debug("    - module_model:\n" + model.turtle)

    # check the instance again
    with pytest.raises(AttributeError):
        _ = adam.age
