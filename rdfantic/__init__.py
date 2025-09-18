import os
import logging

__version__ = "0.1.0"
__author__ = "Joel Bender"
__author_email__ = "joel@carribender.com"
__license__ = "MIT"
__copyright__ = "Copyright 2025 Joel Bender"

__all__ = [
    "Resource",
    "Datatype",
    "Property",
    "FunctionalProperty",
    "InverseFunctionalProperty",
    "SymmetricProperty",
    "Class",
    "Seq",
    "Bag",
    "Alt",
    "Model",
]

# create a package logger, turn off propagation
_package_logger = logging.getLogger("rdfantic")
_package_logger.propagate = False

# set the level if it hasn't already been set so that child loggers can
# have handlers attached and have their effective level default to DEBUG
if _package_logger.level == 0:
    _package_logger.setLevel(logging.DEBUG)

# logging
_log_level = os.getenv("RDFANTIC_LOG", None)
if _log_level:
    try:
        _numeric_level = int(_log_level)
    except ValueError:
        _numeric_level = getattr(logging, _log_level.upper(), None)  # type: ignore[assignment]
    if not isinstance(_numeric_level, int):
        raise ValueError(f"invalid log level: {_log_level}")

    # create a file or stream handler
    _handler: logging.Handler
    _log_filename = os.getenv("RDFANTIC_LOG_FILENAME", None)
    if _log_filename:
        _handler = logging.FileHandler(_log_filename)
    else:
        _handler = logging.StreamHandler()
    _handler.setLevel(_numeric_level)
    _handler.setFormatter(
        logging.Formatter("%(levelname)s:%(name)s:%(lineno)d:%(message)s", None)
    )

    # add the handler and set the level
    _package_logger.addHandler(_handler)
    _package_logger.setLevel(_numeric_level)
else:
    # add a null handler:
    # https://docs.python.org/3/howto/logging.html#configuring-logging-for-a-library
    _package_logger.addHandler(logging.NullHandler())

from .core import (
    Resource,
    Datatype,
    Property,
    FunctionalProperty,
    InverseFunctionalProperty,
    SymmetricProperty,
    Class,
    Seq,
    Bag,
    Alt,
    Model,
)
