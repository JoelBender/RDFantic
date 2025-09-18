from dataclasses import dataclass
from typing import Any
from rdflib import URIRef


class Constraint:
    """
    This is the parent class to the various types of
    constraints.
    """

    pass


@dataclass
class Shape:
    severity: URIRef | None = None
    message: str | None = None
    deactivated: bool | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class ValueTypeConstraint(Constraint):
    class_: URIRef | None = None
    datatype: URIRef | None = None  # xsd:integer, xsd:string, ...
    nodeKind: URIRef | None = None  # sh:BlankNode, sh:IRI, sh:Literal, ...

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class CardinalityConstraint(Constraint):
    minCount: int | None = None
    maxCount: int | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class ValueRangeConstraint(Constraint):
    """
    The value constraints are literals or can be converted to literals.
    """

    minExclusive: Any = None
    minInclusive: Any = None
    maxExclusive: Any = None
    maxInclusive: Any = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class StringBasedConstraint(Constraint):
    minLength: int | None = None
    maxLength: int | None = None
    pattern: str | None = None
    languageIn: list[URIRef] | None = None
    uniqueLang: bool | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class PropertyPairConstraint(Constraint):
    equals: URIRef | None = None
    disjoint: URIRef | None = None
    lessThan: URIRef | None = None
    lessThanOrEquals: URIRef | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class LogicalConstraint(Constraint):
    """
    References are to well formed shapes, both property or node shapes.
    """

    not_: URIRef | None = None
    and_: list[URIRef] | None = None
    or_: list[URIRef] | None = None
    xone_: list[URIRef] | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class ShapeBasedConstraint(Constraint):
    node: URIRef | None = None
    property_: URIRef | None = None
    qualifiedValueShape: URIRef | None = None
    qualifiedMinCount: int | None = None
    qualifiedMaxCount: int | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class OtherConstraint(Constraint):
    closed: bool | None = None
    ignoredProperties: list[URIRef] | None = None
    hasValue: Any = None
    in_: list[URIRef] | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class PropertyGroup:
    order: Any | None = None

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


@dataclass
class PropertyShape(
    Shape,
    ValueTypeConstraint,
    CardinalityConstraint,
    ValueRangeConstraint,
    StringBasedConstraint,
    PropertyPairConstraint,
    LogicalConstraint,
    ShapeBasedConstraint,
    OtherConstraint,
):
    name: str | None = None
    path: URIRef | None = None  # one of the property paths below
    description: str | None = None
    order: int | None = None  # decimals
    group: URIRef | None = None  # property group reference
    defaultValue: Any = None

    property_: Any = (
        None  # reference from an annotation interpretation that includes a property
    )

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )


# PredicatePath:    schema:name
# InversePath:      [sh:inversePath schema:knows]
# SequencePath:     (schema:knows schema:name)
# AlternativePath:  [sh:alternativePath (schema:knows schema:follows)]
# zeroOrOnePath:    [sh:zeroOrOnePath schema:knows]
# OneOrMorePath:    [sh:oneOrMorePath schema:knows]
# zeroOrMorePath:   ([sh:zeroOrMorePath schema:knows] schema:name)


@dataclass
class NodeShape(Shape):
    targetNode: URIRef | None = None  # node reference
    targetClass: URIRef | None = None  # class reference
    targetSubjectOf: URIRef | None = None  # property reference
    targetObjectsOf: URIRef | None = None  # property reference
    property_: list[PropertyShape] | None = None  # list of property shapes

    def __repr__(self) -> str:
        attrs = (
            (k, v)
            for k, v in self.__dict__.items()
            if (not k.startswith("_") and v is not None)
        )
        return (
            "<"
            + self.__class__.__name__
            + " "
            + ", ".join(f"{k}={v!r}" for k, v in attrs)
            + ">"
        )
