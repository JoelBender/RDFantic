"""
Test Model
----------
"""

import logging

from rdflib import (
    RDF,
)
from rdfantic import (
    Resource,
    Model,
)

_log = logging.getLogger(__name__)


def test_default_namespace() -> None:
    """This is a module level test function."""
    _log.debug("test_default_namespace")

    model = Model()
    _log.debug(f"    - {model = }")

    # use the default namespace to create a URI
    Adam = model._namespace.Adam
    _log.debug(f"    - {Adam = }")


def test_ask_model() -> None:
    """Test the ask() method."""
    _log.debug("test_ask_model")

    model = Model()
    _log.debug(f"    - {model = }")

    EX = model._namespace
    model.add((EX.Adam, RDF.type, EX.Person))

    # _log.debug(model.turtle)

    assert model.ask_model("ex:Adam a ex:Person")
    assert not model.ask_model("ex:Adam a ex:Fish")

    # unbound vars
    assert model.ask_model("?who a ex:Person")
    assert not model.ask_model("?who a ex:Fish")

    # bound vars
    assert model.ask_model("?who a ex:Person", who=EX.Adam)
    assert not model.ask_model("?who a ex:Fish", who=EX.Adam)


def test_query_model(module_model: Model) -> None:
    """Test the query_model() method."""
    _log.debug("test_query_model")

    model = Model()
    _log.debug(f"    - {model = }")

    EX = model._namespace
    model.add((EX.Adam, RDF.type, EX.Person))

    # unbound vars
    results = list(model.query_model("select ?who where { ?who a ex:Person }"))
    for row in results:
        _log.debug(f"    - who = {row}")

    assert len(results) == 1  # one result row
    assert isinstance(results[0][0], Resource)  # result is some kind of Resource
    assert results[0][0]._id == EX.Adam  # result references Adam

    # bound vars
    results = list(
        model.query_model("select ?type where { ?who a ?type }", who=EX.Adam)
    )
    for row in results:
        _log.debug(f"    - type = {row}")

    assert len(results) == 1  # one result row
    assert isinstance(results[0][0], Resource)  # result is some kind of Resource
    assert results[0][0]._id == EX.Person  # result references Person
