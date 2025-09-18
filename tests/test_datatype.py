"""
Test Model
----------
"""

import logging
import pytest
from typing import (
    Generator,
)
from rdflib import (
    Literal,
)
from rdfantic import (
    Resource,
    Model,
)

_log = logging.getLogger(__name__)


@pytest.fixture(scope="module")
def model(module_model: Model) -> Generator[Model, None, None]:
    yield module_model


def test_datatype_int(model: Model) -> None:
    """Test extracting and converting int values."""
    _log.debug("test_datatype_int")

    EX = model._namespace
    model.add((EX.Adam, EX.age, Literal(12)))
    _log.debug("model:\n" + model.turtle)

    # unbound vars
    ((result,),) = model.query_model("select ?who where { ?who ex:age 12 }")
    _log.debug(f"    - {result = }")

    assert isinstance(result, Resource)  # result is some kind of Resource
    assert result._id == EX.Adam  # result references Adam

    # bound vars
    ((result,),) = model.query_model(
        "select ?age where { ?who ex:age ?age }", who=EX.Adam
    )
    _log.debug(f"    - {result = }, {type(result)}")

    assert result == 12


def test_datatype_bool(model: Model) -> None:
    """Test extracting and converting bool values."""
    _log.debug("test_datatype_bool")

    EX = model._namespace
    model.add((EX.Adam, EX.old, Literal(False)))
    _log.debug("model:\n" + model.turtle)

    # unbound vars
    ((result,),) = model.query_model("select ?who where { ?who ex:old false }")
    _log.debug(f"    - {result = }")

    assert isinstance(result, Resource)  # result is some kind of Resource
    assert result._id == EX.Adam  # result references Adam

    # bound vars
    ((result,),) = model.query_model(
        "select ?old where { ?who ex:old ?old }", who=EX.Adam
    )
    _log.debug(f"    - {result = }, {type(result)}")

    assert type(result) is bool and not result


def test_datatype_str(model: Model) -> None:
    """Test extracting and converting string values."""
    _log.debug("test_datatype_str")

    EX = model._namespace
    model.add((EX.Adam, EX.name, Literal("Adam")))
    _log.debug("model:\n" + model.turtle)

    # unbound vars
    ((result,),) = model.query_model("select ?who where { ?who ex:name 'Adam' }")
    _log.debug(f"    - {result = }")

    assert isinstance(result, Resource)  # result is some kind of Resource
    assert result._id == EX.Adam  # result references Adam

    # bound vars
    ((result,),) = model.query_model(
        "select ?name where { ?who ex:name ?name }", who=EX.Adam
    )
    _log.debug(f"    - {result = }, {type(result)}")

    assert result == "Adam"


def test_datatype_float(model: Model) -> None:
    """Test extracting and converting float (double) values."""
    _log.debug("test_datatype_float")

    float_value = 98.6
    _log.debug(f"    - {float_value = }")

    EX = model._namespace
    model.add((EX.Adam, EX.temp, Literal(float_value)))
    _log.debug("model:\n" + model.turtle)

    if 0:
        for row in model.query(
            """
            select ?who ?temptype
            where {
                ?who ex:temp ?temp .
                bind(datatype(?temp) as ?temptype)
            }
            """
        ):
            _log.debug(f"    - {row = }")

    # bound vars
    ((result,),) = model.query_model(
        "select ?temp where { ?who ex:temp ?temp }", who=EX.Adam
    )
    _log.debug(f"    - {result = }, {type(result)}")

    assert result == float_value
