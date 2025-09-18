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
        friend: "MyModel.Person"
        age: int


def test_00() -> None:
    """ """
    _log.debug("test_00")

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
    Create an instances of a Person.
    """
    _log.debug("test_01")

    model = MyModel()
    _log.debug(f"    - {model = }")

    # shortcut namespace and Person class reference
    EX = model._namespace

    # make an instance
    adam = model.Person(EX.adam, name="Adam")
    _log.debug(f"    - {adam._properties = }")

    # make an instance that has a friend
    eve = model.Person(EX.eve, name="Eve", friend=adam)
    _log.debug(f"    - {eve._properties = }")

    # check the instance in the data graph
    assert model.ask_model("ex:eve ex:friend ex:adam")
    assert not model.ask_model("ex:adam ex:friend ?anybody")

    # check the instance via the API
    assert eve.friend == adam
    with pytest.raises(AttributeError):
        _ = adam.friend


def test_02() -> None:
    """
    Make a new person Dave that has Adam as a friend and
    change the relationship from Eve to Adam to Eve to Dave.
    """
    _log.debug(f"test_02")

    model = MyModel()
    _log.debug(f"    - {model = }")

    # shortcut namespace and Person class reference
    EX = model._namespace

    # make an some instances
    model.Person(EX.adam, name="Adam")
    model.Person(EX.eve, name="Eve", friend=EX.adam)

    # get the people from the model
    adam = model.get_resource(EX.adam)
    eve = model.get_resource(EX.eve)
    assert isinstance(eve, model.Person)

    # dump the model to see the changes
    _log.debug("    - module_model:\n" + model.turtle)

    # make a new friend for Eve that has Adam as a friend
    dave = model.Person(EX.dave, name="Dave", friend=adam)
    _log.debug(f"    - {dave._properties = }")

    # update the instance
    eve.friend = dave

    # dump the model to see the changes
    _log.debug("    - module_model:\n" + model.turtle)

    # check the instance again
    assert eve.friend == dave
    assert eve.friend.name == "Dave"
    assert eve.friend.friend == adam

    # delete the attribute
    del eve.friend

    # check the instance again
    with pytest.raises(AttributeError):
        _ = eve.friend
