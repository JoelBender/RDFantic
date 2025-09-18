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

_log = logging.getLogger(__name__)


def test_01(function_model: Model) -> None:
    """
    Test for an empty model.
    """
    _log.debug(f"test_01 {function_model}")

    # shortcut namespace and check the class map
    EX = function_model._namespace

    # see if there's an instance
    assert function_model.get_resource(EX.adam) is None


def test_02(function_model: Model) -> None:
    """
    Test for an empty model.
    """
    _log.debug(f"test_01 {function_model}")

    # shortcut namespace and check the class map
    EX = function_model._namespace

    # create a resource, it won't appear in the data graph
    # because there are no statements about it
    adam = function_model.Resource(  # type: ignore[attr-defined]
        EX.adam,
        #    _model=function_model,
        #    _graph=function_model,
    )

    # no labels
    assert len(adam.label) == 0

    # this generates a statement
    adam.label.add("Adam")
    _log.debug("model:\n" + function_model.turtle)

    # see if there's an instance
    assert function_model.get_resource(EX.adam) is not None


def test_03(function_model: Model) -> None:
    """
    Attempt to assign the wrong value to a property.
    """
    _log.debug(f"test_03 {function_model}")

    # shortcut namespace and check the class map
    EX = function_model._namespace

    # create a resource it won't appear in the data graph
    # because there are no statements about it
    adam = function_model.new_resource(EX.adam)

    # this generates a error
    with pytest.raises(TypeError):
        adam.seeAlso.add("Adam")

    # this does not
    adam.seeAlso.add(EX.eve)

    # extended creation, appears in the graph
    eve = function_model.new_resource(EX.eve, label="Eve")
    _log.debug("    - {eve = }")

    _log.debug("model:\n" + function_model.turtle)
