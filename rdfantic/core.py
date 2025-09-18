"""
RDFantic - Core Module

This module provides the core classes and functionality for RDFantic, including
Resource, Datatype, Property, Class, and Model classes, as well as datatype handling.
"""

import abc
import copy
from collections.abc import Callable, MutableSet, Iterable
from contextlib import contextmanager
from dataclasses import dataclass
import datetime
import functools
import inspect
import types
import logging
from types import GenericAlias
from typing import (
    Annotated,
    Any,
    Iterator,
    ForwardRef,
    Generic,
    Generator,
    Union,
    Dict as _Dict,
    List as _List,
    Set as _Set,
    ParamSpec,
    Self,
    Sized,
    TypeVar,
    Optional,
    cast,
    TYPE_CHECKING,
    get_args,
    get_origin,
    get_type_hints,
)
import warnings
from weakref import (
    WeakValueDictionary,
)
from rdflib import (
    Graph,
    Namespace,
    OWL,
    RDF,
    RDFS,
    SH,
    XSD,
)
from rdflib.term import (
    BNode,
    Literal,
    Identifier,  # URIRef, BNode or Literal
    IdentifiedNode,  # URIRef or BNode
    URIRef,
)
from rdflib.query import ResultRow
from .shape import (
    Constraint,
    PropertyShape,
)

# create a module logger
_log = logging.getLogger(__name__)

if not TYPE_CHECKING:

    def reveal_type(*args):
        pass


def graph_id(graph: Graph | None) -> str:
    """
    This is a utility function that returns a string for the
    graph, the default isn't useful in an application with
    lots of graphs.
    """
    if graph is not None:
        return f"<Graph {id(graph)}>"
    else:
        return "<Graph None>"


#
#   Resource
#

TResourceType = TypeVar("TResourceType", bound="ResourceType")


class ResourceType(type):
    _model: type["Model"]

    def __new__(
        cls: type[TResourceType],
        name: str,
        bases: tuple[type, ...],
        attrs: dict[str, Any],
    ) -> TResourceType:
        _log.debug(f"ResourceType.__new__ {name} ...")
        _log.debug(f"    - bases: {bases}")
        _log.debug(f"    - attributes: {attrs}")
        _log.debug(f"    - annotations: {attrs.get('__annotations__', {})}")

        attrs["_model"] = None
        attrs["_property_shapes"] = {}

        attrs["_graph"] = None
        attrs["_properties"] = {}

        # inits are accumulated from bases and this class
        inits = {}
        for base in reversed(bases):
            if hasattr(base, "_inits"):
                _log.debug(f"    - base {base} has inits: {base._inits}")
                inits.update(base._inits)
        for attr, value in attrs.items():
            if attr.startswith("_") or inspect.isfunction(value):
                continue

            _log.debug(f"    - adding {attr} to inits")
            inits[attr] = value
        attrs["_inits"] = inits

        return super().__new__(cls, name, bases, attrs)


class Resource(metaclass=ResourceType):
    _id: IdentifiedNode | None = RDFS.Resource

    # label: Annotated[str, RDFS.label]
    # comment: Annotated[str, RDFS.comment]
    # seeAlso: Annotated[IdentifiedNode, RDFS.seeAlso]
    # isDefinedBy: Annotated[IdentifiedNode, RDFS.isDefinedBy]

    # class attributes
    _model: type["Model"]
    _property_shapes: dict[str, "PropertyShape"]
    _inits: dict[str, Any]
    _kwargs: dict[str, Any]

    # instance attributes
    _root: "Model"
    _graph: Optional[Graph]
    _properties: dict[str, "BoundPropertyShape"]

    def __init__(
        self,
        _id: IdentifiedNode | None = None,
        **kwargs: Any,
    ) -> None:
        _log.debug(f"Resource.__init__ {_id}")
        _log.debug(f"    - {self.__class__ = }")
        _log.debug(f"    - {kwargs = }")

        # the resource needs an identifier, if one wasn't provided then
        # use a blank node.
        self._id = _id or BNode()

        # these statements might end up calling __setattr__ before the properties
        # are resolved, but because they are not in the _properties dict
        # they will raise an AttributeError and be handled as usual
        _root = kwargs.pop("_root", None)
        if _root is not None:
            self._root = _root
        _log.debug(f"    - {_root = }")

        _graph = kwargs.pop("_graph", None)
        if _graph is not None:
            self._graph = _graph
        _log.debug(f"    - {_graph = }")

        # nothing to be done here until this resource instance is
        # bound to a root, keep track of the kwargs for when a cloned
        # copy of this is bound
        self._kwargs = kwargs

        # perhaps this can be bound now
        if _root is not None:
            self._bind_to_root(_root)

    def _bind_to_root(self, _root: "Model", _graph: Optional[Graph] = None) -> None:
        _log.debug(f"Resource._bind_to_root {self._id} {_root}")
        if hasattr(self, "_root"):
            _log.debug(f"    - self._root = {graph_id(self._root)}")
        if hasattr(self, "_graph"):
            _log.debug(f"    - self._graph = {graph_id(self._graph)}")
        assert self._id

        # save the root reference
        self._root = _root

        # most resources are bound to the same graph as the root, property
        # instances are bound to the schema graph
        if _graph is None:
            _graph = _root
        self._graph = _graph

        # no properties yet
        self._properties = {}

        # create a bound property shape for each property shape
        _log.debug(f"    - {self.__class__.__mro__ = }")
        for cls in self.__class__.__mro__:
            if not issubclass(cls, Resource):
                continue
            _log.debug(f"    - {cls = }")
            _log.debug(f"    - {cls._property_shapes = }")

            for attr, shape in cls._property_shapes.items():
                _log.debug(f"    - {attr} = {shape}")
                assert shape.path, "shape {shape} has no path"
                if attr in self._properties:
                    _log.debug(f"        - {attr} already in {self._properties}")
                    continue

                # create a BoundPropertyShape for each property shape
                self._properties[attr] = BoundPropertyShape(
                    root=_root,
                    graph=_graph,
                    subj=self._id,
                    shape=shape,
                )
        _log.debug(f"    - {self._properties = }")

        # make a copy of the inits, so we can update it with kwargs
        inits = copy.copy(self._inits)
        inits.update(self._kwargs)
        _log.debug(f"    - {inits = }")

        for attr, value in list(inits.items()):
            if (attr in self._properties) and (value is not None):
                _log.debug(f"    - {attr} = {value}")
                setattr(self, attr, value)
                del inits[attr]
        if inits:
            _log.debug(f"    - extra inits: {inits.keys()}")

        # don't talk about fight club
        if (self._id in RDF) or (self._id in RDFS) or (self._id in OWL):
            return

        # not all instances are bound to a graph
        if self._graph is None:
            _log.debug("    - not bound to a graph")
            return

        # it's a thing of each of its types
        for cls in self.__class__.__mro__:
            if not issubclass(cls, Resource):
                _log.debug("    - not a subclass of Resource")
                continue
            if cls is Resource:
                break

            # get the class's identifier
            _class_uri = cls._id
            _log.debug(f"    - {_class_uri = }")

            # if this is None then it is an abstract class
            if _class_uri is None:
                continue

            # everything is a resource
            if _class_uri is RDFS.Resource:
                continue

            statement = (self._id, RDF.type, _class_uri)
            _log.debug(f"    - {statement = }")
            if statement not in self._graph:
                _log.debug(
                    f"    - not a known instance of {_class_uri} in {graph_id(self._graph)}"
                )
            if not isinstance(self._id, BNode):
                self._graph.add(statement)

    @classmethod
    def _add_property(cls: type["Resource"], attr: str, annotation: Any) -> None:
        """
        Add a property to the class, the annotation will be converted to a
        PropertyShape.
        """
        _log.debug(f"Resource._add_property {cls} {attr}")

        if not cls.__name__.endswith("*"):
            _log.debug(f"    - modifying an unbound resource")

        property_shape = annotation_to_propertyshape(annotation, None)
        _log.debug(f"    - {property_shape = }")

        cls._property_shapes[attr] = property_shape
        cls._model._property_shapes[attr] = property_shape

    @classmethod
    def _types(cls: type["Resource"]) -> list[type["Resource"]]:
        _types: list[type["Resource"]] = []

        for supercls in cls.__mro__[:-1]:
            if supercls is Class:
                break

            class_uri = cast(Class, supercls)._id
            if class_uri:
                _types.append(supercls)

        return _types

    def __getattr__(self, name: str) -> Any:
        """Get the value of a property of the subject."""
        _log.debug(f"__getattr__ {name!r} of {self}")
        if name.startswith("_"):
            pass
        else:
            bound_property_shape = self._properties.get(name, None)
            if bound_property_shape is None:
                _log.debug(f"    - {name} not in {self._properties}")
            else:
                _log.debug(f"    - {bound_property_shape = }")
                return bound_property_shape.get_object()

        _log.debug("    - super().__getattr__")

        raise AttributeError(f"{self.__class__.__name__} has no attribute {name}")

    def __setattr__(self, name: str, value: Any) -> None:
        """Set the value of a property of the subject."""
        _log.debug(f"__setattr__ {self} {name!r} to {value!r}")
        if name.startswith("_"):
            pass
        else:
            _log.debug(f"    - {self._properties = }")
            bound_property_shape = self._properties.get(name, None)
            if bound_property_shape is None:
                _log.debug(f"    - {name} not in {self._properties}")
            else:
                _log.debug(f"    - {bound_property_shape = }")
                return bound_property_shape.set_object(value)

        _log.debug("    - super().__setattr__")

        # For all others, let Python handle it
        super().__setattr__(name, value)

    def __delattr__(self, name: str) -> Any:
        """Delete the property from the subject."""
        _log.debug(f"__delattr__ {name!r} of {self}")
        if name.startswith("_"):
            pass
        else:
            bound_property_shape = self._properties.get(name, None)
            if bound_property_shape is None:
                _log.debug(f"    - {name} not in {self._properties}")
            else:
                _log.debug(f"    - {bound_property_shape = }")
                return bound_property_shape.delete_object()

        # For all others, let Python handle it
        super().__delattr__(name)

    def __getitem__(self, name: str) -> Any:
        """Get the value of a property from a subject."""
        raise NotImplementedError(f"__getitem__ {name}")

    def __setitem__(self, name: str, value: Any) -> None:
        """Set the value of a property on a subject."""
        _log.debug(f"__setitem__ {name!r} {value!r} of {self}")
        raise NotImplementedError(f"__getitem__ {name}")

    def __delitem__(self, name: str) -> None:
        """Delete the value of a property on a subject."""
        _log.debug(f"__delitem__ {name!r} of {self.__class__.__name__}")
        raise NotImplementedError(f"__getitem__ {name}")

    def __eq__(self, other: object) -> bool:
        assert isinstance(other, Resource)
        return self._id == other._id

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} {getattr(self, '_id', '?')}>"


#
#   Property
#

TPropertyType = TypeVar("TPropertyType", bound="PropertyType")


class PropertyType(ResourceType):
    """
    Metaclass for Property, which is a subclass of Resource.
    """

    def __new__(
        cls: type[TPropertyType],
        name: str,
        bases: tuple[type, ...],
        attrs: dict[str, Any],
    ) -> TPropertyType:
        _log.debug(f"PropertyType.__new__ {name} ...")
        _log.debug(f"    - bases: {bases}")
        _log.debug(f"    - attributes: {attrs}")
        _log.debug(f"    - annotations: {attrs.get('__annotations__', {})}")

        # Create the class
        new_class = super().__new__(cls, name, bases, attrs)
        _log.debug(f"    - new class: {dir(new_class)}")

        return new_class


P = ParamSpec("P")


_reentrant_calls: set[tuple[Any, ...]] = set()


@contextmanager
def _reentrant_guard(key: tuple[Any, ...]) -> Generator[Any, None, None]:
    global _reentrant_calls

    # first call is an empty set
    firstime: bool = not _reentrant_calls

    try:
        if key in _reentrant_calls:
            yield False  # Prevent reentrant call
        else:
            _reentrant_calls.add(key)
            yield True
    finally:
        if firstime:
            _reentrant_calls = set()


def reentrant_guard(func: Callable[P, None]) -> Callable[P, None]:
    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> None:
        key: tuple[Any, ...] = (
            func,
            id(args[0]),
            args[1],
            args[2],
            cast(Graph, args[3]).identifier,
        )
        _log.debug(f"reentrant_guard.wrapper {key}")

        with _reentrant_guard(key) as call_ok:
            if call_ok:
                func(*args, **kwargs)

    return wrapper


class Property(Resource, metaclass=PropertyType):
    _id: IdentifiedNode | None = RDF.Property
    # subPropertyOf: Annotated["Property" | IdentifiedNode, RDFS.subPropertyOf]
    # domain: Annotated["Class" | IdentifiedNode, RDFS.domain]
    # range: Annotated["Class" | IdentifiedNode, RDFS.range]
    # inverseOf: Annotated["Property" | IdentifiedNode, OWL.inverseOf]

    _shape: PropertyShape | None

    def __init__(
        self,
        _id: IdentifiedNode | None = None,
        **kwargs: Any,
    ) -> None:
        _log.debug(f"Property.__init__ {_id} {kwargs}")

        # users can create an instance of a property or one of its subclasses
        # without providing the _id and _graph argument, it will be like a
        # template for a copy bound to the root
        _log.debug(f"    - _root = {kwargs.get('_root', None)}")
        _log.debug(f"    - _graph = {kwargs.get('_graph', None)}")

        _shape = kwargs.pop("_shape", None)
        _log.debug(f"    - {_shape = }")

        super().__init__(
            _id,
            **kwargs,
        )

        # save a reference to the shape if that's the way it was defined
        self._shape = _shape

    def _bind_to_root(self, _root: "Model", _graph: Optional[Graph] = None) -> None:
        _log.debug(f"Property._bind_to_root {_root}")
        assert self._id

        if isinstance(self._id, BNode):
            raise RuntimeError(f"attempting to bind a blank node to the root")

        # unless it is explicitly overridden, property instances belong in the
        # schema graph
        if _graph is None:
            _graph = _root._schema_graph

        super()._bind_to_root(_root, _graph)

        if (self._id not in RDF) and (self._id not in RDFS) and (self._id not in OWL):
            schema_graph = self._root._schema_graph
            _log.debug(f"    - schema_graph = {graph_id(schema_graph)}")

            statement = (self._id, RDF.type, RDF.Property)
            _log.debug(f"    - {statement = }")

            if statement not in schema_graph:
                _log.debug(f"    - {self._id} not a known property in schema graph")
                schema_graph.add(statement)

    def _resolve_subject(
        self,
        subj: Resource | IdentifiedNode,
        _graph: Graph | None = None,
    ) -> tuple[IdentifiedNode, Graph]:
        """
        Resolve the subject relative to this property, used by add() and remove().
        """
        # get the graph from the subject or the property's model
        if isinstance(subj, Resource):
            assert subj._id, f"{subj} does not have an ID"
            assert subj._graph is not None, f"{subj} is not associated with a graph"
            subj_id = subj._id
            _graph = subj._graph
        # if the subj is just an identifier and no graph has been provided
        # then assume the resource is in the root
        elif isinstance(subj, IdentifiedNode):
            subj_id = subj
            if _graph is None:
                _graph = self._root
        else:
            raise TypeError(f"{subj} must be a Resource or IdentifiedNode")
        assert _graph is not None

        return subj_id, _graph

    def _resolve_object(
        self,
        obj: Any,
    ) -> Identifier:
        """
        Resolve the object relative to this property, used by add() and remove().
        """
        # normalize the object
        obj_id: Identifier
        if isinstance(obj, Resource):
            assert obj._id, f"{obj} missing an identifier"
            obj_id = obj._id
        elif isinstance(obj, Identifier):
            obj_id = obj
        elif (obj_type := type(obj)) in builtin_to_datatype:
            obj_id = builtin_to_datatype[obj_type].object_to_identifier(obj)
        else:
            raise TypeError(
                f"{obj} must be a Resource or Identifier (Literal, URIRef, or BNode)"
            )

        return obj_id

    @reentrant_guard
    def _add(self, subj_id: IdentifiedNode, obj_id: Identifier, _graph: Graph) -> None:
        _log.debug(f"Property._add {subj_id} {self} {obj_id}")
        assert isinstance(self._graph, Graph)
        assert self._id

        # propose a statement
        statement = (subj_id, self._id, obj_id)
        if statement in _graph:
            _log.debug(f"    - existing statement: {statement}")
        _graph.add(statement)

        sub_property_ids = [
            cast(IdentifiedNode, pid)
            for pid in self._graph.objects(self._id, RDFS.subPropertyOf)
        ]
        _log.debug(f"    - {sub_property_ids = }")

        for sub_property_id in sub_property_ids:
            sub_property = self._root._properties.get(sub_property_id, None)
            _log.debug(f"    - {sub_property = }")
            if not sub_property:
                raise RuntimeError("unable to resolve sub-property identifier")

            # pass it along to the sub-property
            sub_property._add(subj_id, obj_id, _graph)

        inverse_property_ids = [
            cast(IdentifiedNode, pid)
            for pid in self._graph.objects(self._id, OWL.inverseOf)
        ]
        _log.debug(f"    - {inverse_property_ids = }")

        for inverse_property_id in inverse_property_ids:
            inverse_property = self._root._properties.get(inverse_property_id, None)
            _log.debug(f"    - {inverse_property = }")
            if not inverse_property:
                _log.debug(f"@@@ {self._root._properties.keys() = }")
                raise RuntimeError("unable to resolve inverse property identifier")

            # both the subject and the object of a property that has an inverse must
            # be identified nodes (URIRef, BNode, etc) and not identifiers (which
            # includes literals)
            assert isinstance(obj_id, IdentifiedNode)

            # pass it along to the sub-property
            inverse_property._add(obj_id, subj_id, _graph)

    def add(
        self,
        subj: Resource | IdentifiedNode,
        obj: Any,
        _graph: Graph | None = None,
    ) -> None:
        """
        Add (subj, self, obj).
        """
        _log.debug(f"Property.add {subj} {self} {obj}")
        assert self._id, "Property must have an ID"

        # resolve the subject and object
        subj_id, _graph = self._resolve_subject(subj, _graph)
        obj_id = self._resolve_object(obj)
        _log.debug(f"    - {subj_id = }")
        _log.debug(f"    - _graph = {graph_id(_graph)}")
        _log.debug(f"    - {obj_id = }")

        # follow the subPropertyOf and inverseOf references
        self._add(subj_id, obj_id, _graph)

    @reentrant_guard
    def _remove(
        self, subj_id: IdentifiedNode, obj_id: Identifier, _graph: Graph
    ) -> None:
        _log.debug(f"Property._remove {subj_id} {self} {obj_id}")
        assert isinstance(self._graph, Graph)

        # propose a statement
        statement = (subj_id, self._id, obj_id)
        if statement not in _graph:
            warnings.warn(f"missing statement {statement}")
        _graph.remove(statement)

        sub_property_ids = [
            cast(IdentifiedNode, pid)
            for pid in self._graph.objects(self._id, RDFS.subPropertyOf)
        ]
        _log.debug(f"    - {sub_property_ids = }")

        for sub_property_id in sub_property_ids:
            sub_property = self._root._properties.get(sub_property_id, None)
            _log.debug(f"    - {sub_property = }")
            if not sub_property:
                raise RuntimeError("unable to resolve sub-property identifier")

            # pass it along to the sub-property
            sub_property._remove(subj_id, obj_id, _graph)

        inverse_property_ids = [
            cast(IdentifiedNode, pid)
            for pid in self._graph.objects(self._id, OWL.inverseOf)
        ]
        _log.debug(f"    - {inverse_property_ids = }")

        for inverse_property_id in inverse_property_ids:
            inverse_property = self._root._properties.get(inverse_property_id, None)
            _log.debug(f"    - {inverse_property = }")
            if not inverse_property:
                raise RuntimeError("unable to resolve inverse property identifier")

            # both the subject and the object of a property that has an inverse must
            # be identified nodes (URIRef, BNode, etc) and not identifiers (which
            # includes literals)
            assert isinstance(obj_id, IdentifiedNode)

            # pass it along to the sub-property
            inverse_property._remove(obj_id, subj_id, _graph)

    def remove(
        self,
        subj: Resource | IdentifiedNode,
        obj: Any,
        _graph: Graph | None = None,
    ) -> None:
        """
        Remove (subj, self, obj).
        """
        _log.debug(f"Property.remove {subj} {self} {obj}")
        assert self._id, "Property must have an ID"
        assert self._graph, "property not linked to its schema graph"

        # resolve the subject and object
        subj_id, _graph = self._resolve_subject(subj, _graph)
        obj_id = self._resolve_object(obj)

        # follow the subPropertyOf and inverseOf references
        self._remove(subj_id, obj_id, _graph)


class FunctionalProperty(Property):
    _id: IdentifiedNode | None = OWL.FunctionalProperty

    def add(
        self,
        subj: Resource | IdentifiedNode,
        obj: Any,
        _graph: Graph | None = None,
    ) -> None:
        """
        Add (subj, self, obj).
        """
        _log.debug(f"FunctionalProperty.add {subj} {self} {obj}")
        assert self._id, "FunctionalProperty must have an ID"

        # resolve the subject and object
        subj_id, _graph = self._resolve_subject(subj, _graph)
        obj_id = self._resolve_object(obj)

        # remove existing reference
        for obj2 in _graph.objects(subj_id, self._id):
            self.remove(subj_id, obj2, _graph=_graph)

        # pass to Property which takes care of inverseOf
        super().add(subj_id, obj_id, _graph)


class InverseFunctionalProperty(Property):
    _id: IdentifiedNode | None = OWL.InverseFunctionalProperty

    def add(
        self,
        subj: Resource | IdentifiedNode,
        obj: Any,
        _graph: Graph | None = None,
    ) -> None:
        """
        Add (subj, self, obj).
        """
        assert self._id, "Property must have an ID"

        # resolve the subject and object
        subj_id, _graph = self._resolve_subject(subj, _graph)
        obj_id = self._resolve_object(obj)

        # check for existing reference
        for subj2 in _graph.subjects(self._id, obj_id):
            if subj2 != subj_id:
                warnings.warn(f"{self._id} of {subj2} already exists in {_graph}")

        # pass to Property which takes care of inverseOf
        super().add(subj_id, obj_id, _graph)


class SymmetricProperty(Property):
    _id: IdentifiedNode | None = OWL.SymmetricProperty

    def add(
        self,
        subj: Resource | IdentifiedNode,
        obj: Any,
        _graph: Graph | None = None,
    ) -> None:
        """
        Add (subj, self, obj).
        """
        assert self._id, "Property must have an ID"

        # resolve the subject and object
        subj_id, _graph = self._resolve_subject(subj, _graph)
        obj_id = self._resolve_object(obj)
        if not isinstance(obj_id, IdentifiedNode):
            raise TypeError(f"{obj_id} must be an IdentifiedNode")

        # propose a statement
        statement = (subj_id, self._id, obj_id)
        if statement in _graph:
            _log.warning(f"existing statement {statement}")

        # pass to Property which takes care of inverseOf and subPropertyOf
        super().add(subj_id, obj_id, _graph)

        # check for existing symmetric reference
        statement = (obj_id, self._id, subj_id)
        if statement in _graph:
            _log.warning(f"existing symmetric statement {statement}")

        # pass to Property which takes care of inverseOf and subPropertyOf
        super().add(obj_id, subj_id, _graph)

    def remove(
        self,
        subj: Resource | IdentifiedNode,
        obj: Any,
        _graph: Graph | None = None,
    ) -> None:
        """
        Remove (subj, self, obj).
        """
        assert self._id, "{self} does not have an ID"

        # resolve the subject and object
        subj_id, _graph = self._resolve_subject(subj, _graph)
        obj_id = self._resolve_object(obj)
        if not isinstance(obj_id, IdentifiedNode):
            raise TypeError(f"{obj_id} must be an IdentifiedNode")

        # check for missing statement
        statement = (subj_id, self._id, obj_id)
        if statement not in _graph:
            _log.warning(f"missing statement {statement}")

        # pass to Property which takes care of inverseOf and subPropertyOf
        super().remove(subj_id, obj_id, _graph)

        # check for missing symmetric reference
        statement = (obj_id, self._id, subj_id)
        if statement not in _graph:
            _log.warning(f"missing symmetric statement {statement}")

        # pass to Property which takes care of inverseOf and subPropertyOf
        super().remove(obj_id, subj_id, _graph)


#
#   Class
#

TClassType = TypeVar("TClassType", bound="ClassType")


class ClassType(ResourceType):
    _id: IdentifiedNode | None
    _model: type["Model"]
    _graph: Graph

    def __new__(
        cls: type[TClassType], name: str, bases: tuple[type, ...], attrs: dict[str, Any]
    ) -> TClassType:
        _log.debug(f"ClassType.__new__ {cls} {name} {attrs}")

        # check to see if the class hasn't provided its own URI
        if "_id" in attrs:
            _log.debug(f"    - {name} URI: {attrs['_id']}")
        else:
            _log.debug(f"    - {name} unassigned URI")

        for attr, thing in attrs.items():
            if attr.startswith("_"):
                continue
            if inspect.isclass(thing) and issubclass(thing, Resource):
                raise NotImplementedError("nested classes are not supported")

        new_class = super().__new__(cls, name, bases, attrs)
        _log.debug(f"    - {new_class = }")

        return new_class


class Class(Resource, metaclass=ClassType):
    _id: IdentifiedNode | None = RDFS.Class

    # subClassOf: Property = PropertyShape(class_=RDFS.Class)

    def __init__(
        self,
        _id: IdentifiedNode | None = None,
        **kwargs: Any,
    ) -> None:
        _log.debug(f"Class.__init__ {_id}")

        # this hack is so that users can create an instance of a
        # subclass without providing the _id and _graph argument so
        # pylance doesn't complain
        _log.debug(f"    - _root = {kwargs.get('_root', None)}")
        _log.debug(f"    - _graph = {kwargs.get('_graph', None)}")

        # when creating/binding an instance of this class and the URI
        # isn't known ask the model for a blank node
        if not _id:
            _id = self.__class__._model.blank_node()

        # unless otherwise specified (like the schema graph or shapes graph)
        # the instance of this object is in the model (data graph)
        super().__init__(
            _id,
            **kwargs,
        )

    def _bind_to_root(self, _root: "Model", _graph: Optional[Graph] = None) -> None:
        _log.debug(f"Class._bind_to_root {_root}")
        assert self._id

        if isinstance(self._id, BNode):
            raise RuntimeError(f"weird attempt to bind a blank node to the root")

        # unless it is explicitly overridden, class instances belong in the
        # schema graph
        if _graph is None:
            _graph = _root._schema_graph

        super()._bind_to_root(_root, _graph)

        if (self._id not in RDF) and (self._id not in RDFS) and (self._id not in OWL):
            schema_graph = self._root._schema_graph
            _log.debug(f"    - schema_graph = {graph_id(schema_graph)}")

            statement = (self._id, RDF.type, RDFS.Class)
            _log.debug(f"    - {statement = }")

            if statement not in schema_graph:
                _log.debug(f"    - {self._id} not a known property in schema graph")
                schema_graph.add(statement)


#
#   Containers
#


TContainerType = TypeVar("TContainerType")  # , bound="_Container")


class _Container(Generic[TContainerType], Resource):
    """
    Base class for sequence-like containers providing a common interface
    and implementation for sequence-like containers such as Seq, Bag, and Alt.
    """

    _id: IdentifiedNode | None = None

    def __class_getitem__(cls, params: Any) -> GenericAlias:
        _log.debug(f"__class_getitem__ called on {cls.__name__} with params: {params}")
        return GenericAlias(cls, params)

    def __init__(
        self,
        **kwargs: Any,
    ) -> None:
        _log.debug(f"_Container.__init__")

        # this hack is so that users can create an instance of a
        # subclass without providing the _id and _graph argument so
        # pylance doesn't complain
        _id = kwargs.pop("_id", None)
        _log.debug(f"    - {_id = }")

        _graph = kwargs.pop("_graph", None)
        if _graph is None:
            raise TypeError(f"missing required keyword only argument: _graph")
        _log.debug(f"    - {_graph = }")

        # when creating/binding an instance of this class it is very
        # unusual to use something other than a blank node
        if not _id:
            _id = BNode()  # self.__class__._model.blank_node()

        # unless otherwise specified (like the schema graph or shapes graph)
        # the instance of this object is in the data graph of the model
        super().__init__(
            _id=_id,
            _graph=_graph,
            **kwargs,
        )

    def __iter__(self) -> Iterator[Resource | Literal]:
        """
        Iterate over the items in the container.  This will yield
        Resource, built-in value (like int, str, etc), or a Literal
        (if it can't figure out how to convert it), depending on the
        item in the container.
        """
        raise NotImplementedError("__iter__ not implemented")

    def __len__(self) -> int:
        """
        Get the number of items in the container.
        """
        raise NotImplementedError("__len__ not implemented")

    def clear(self) -> None:
        """
        Clear the items in the container.
        """
        _log.debug(f"Container.clear")

        raise NotImplementedError("clear not implemented")

    def merge(self, items: Iterable[Identifier]) -> None:
        """
        Merge items into the container.
        This is a convenience method to add multiple items at once.
        """
        _log.debug(f"Container.merge {items}")

        raise NotImplementedError("merge not implemented")


TSeqType = TypeVar("TSeqType")


class Seq(_Container[TSeqType]):
    _id: IdentifiedNode | None = RDF.Seq


TBagType = TypeVar("TBagType")


class Bag(_Container[TBagType]):
    _id: IdentifiedNode | None = RDF.Bag


TAltType = TypeVar("TAltType")


class Alt(_Container[TAltType]):
    _id: IdentifiedNode | None = RDF.Alt


class BoundPropertyShape:
    root: "Model"
    graph: Graph
    subj: IdentifiedNode
    shape: PropertyShape

    class_type: Optional[type[Resource]] = None
    datatype_instance: Optional["Datatype"] = None
    property_instance: Property

    def __init__(
        self,
        root: "Model",
        graph: Graph,
        subj: IdentifiedNode,
        shape: PropertyShape,
    ) -> None:
        """
        Initialize a BoundPropertyShape instance.

        :param graph: The graph that the subject is bound to.
        :param subj: The subject IdentifiedNode this property shape applies to.
        :param shape: The PropertyShape instance that constrains the property.
        """
        _log.debug(f"BoundPropertyShape.__init__ {subj} {shape}")
        _log.debug(f"        - {self = }")
        _log.debug(f"        - {shape.datatype = }")
        _log.debug(f"        - {shape.class_ = }")

        self.root = root
        self.graph = graph
        self.subj = subj
        self.shape = shape

        # the model instance contains a mapping between the property _id
        # in the shape and the property instance bound to the root
        assert isinstance(shape.path, IdentifiedNode)
        property_instance = root._properties.get(shape.path, None)
        if not property_instance:
            _log.debug(f"        - {root._properties = }")
            raise ValueError(f"unable to resolve property {shape.path}")
        self.property_instance = property_instance
        _log.debug(f"        - {self.property_instance = }")

        if shape.datatype is not None:
            self.datatype_instance = uri_to_datatype[shape.datatype]
            _log.debug(f"        - {self.datatype_instance = }")
        elif shape.class_ is not None:
            self.class_type = self.root._classes[shape.class_]
            _log.debug(f"        - {self.class_type = }")
        else:
            raise ValueError(
                f"BoundPropertyShape must have either a datatype or class_: {shape}"
            )

    def __iter__(self) -> Iterator[Class | Literal]:
        """
        Iterate over the objects in the group.
        select ?obj where { self.subj self.property_instance._id ?obj }

        If the ?obj is a IdentifiedNode, return a Class instance associated with
        that IdentifiedNode. If the ?obj is a Literal, return a Literal instance
        converted to the appropriate Python type.
        """
        _log.debug(
            f"BoundPropertyShape.__iter__ {self.subj} {self.property_instance._id}"
        )

        # get the current literals or URIRefs for the subject and predicate
        objects = list(self.graph.objects(self.subj, self.property_instance._id))

        # if there's nothing there, raise an error
        if not objects:
            _log.debug("    - no objects found")
            raise AttributeError(
                f"{self.subj} has no attribute {self.property_instance._id}"
            )

        # if there can be only one it's a functional property
        if (self.shape.maxCount == 1) and len(objects) > 1:
            raise RuntimeError(
                f"Expected one object for {self.subj} {self.property_instance._id}, found {len(objects)}"
            )

        if self.datatype_instance:
            for obj in objects:
                _log.debug(f"    - yielding object {obj}")
                yield cast(Literal, obj)
        elif self.class_type:
            # delegate to the class if it supports __iter__
            if hasattr(
                self.class_type, "__iter__"
            ):  # from collections.abc import Iterable; issubclass(self.class_type, Iterable)
                _log.debug("    - functional property, class supports __iter__")
                if len(objects) > 1:
                    _log.warning("    - more than one object found")
                _log.debug(f"    - delegating to {objects[0]}")
                # for obj in self.class_type(
                #     objects[0], _model=self.model, _graph=self.model
                # ):
                #     _log.debug(f"    - yielding object {obj}")
                #     yield obj  # type: ignore[misc]
            else:
                _log.debug("    - functional property, class does not support __iter__")
                # if the class doesn't support __iter__, we can't iterate
                # over it, so we raise an error
                raise RuntimeError("no interation")
        else:
            _log.debug("    - no datatype or class type, yielding objects directly")
            # if there's no datatype or class type, yield the objects directly
            for obj in objects:
                _log.debug(f"    - yielding object {obj}")
                yield obj  # type: ignore[misc]

    def __len__(self) -> int:
        """
        Get the number of objects in the group.
        select (count(?obj) as ?count) where { self.subj self.property_instance._id ?obj }
        """
        _log.debug(
            f"BoundPropertyShape.__len__ {self.subj} {self.property_instance._id}"
        )

        # get the current literals or URIRefs for the subject and predicate
        objects = list(self.graph.objects(self.subj, self.property_instance._id))

        # if there's nothing there, raise an error
        if not objects:
            _log.debug("    - no objects found")
            raise AttributeError(
                f"{self.subj} has no attribute {self.property_instance._id}"
            )

        # if there can be only one it's a functional property
        if (self.shape.maxCount == 1) and len(objects) > 1:
            raise RuntimeError(
                f"Expected one object for {self.subj} {self.property_instance._id}, found {len(objects)}"
            )

        if self.datatype_instance:
            return len(objects)
        elif self.class_type:
            # delegate to the class if it supports __len__
            if hasattr(
                self.class_type, "__len__"
            ):  # from collections.abc import Iterable; issubclass(self.class_type, Iterable)
                _log.debug("    - functional property, class supports __len__")
                if len(objects) > 1:
                    _log.warning("    - more than one object found")
                _log.debug(f"    - delegating to {objects[0]}")
                # return len(
                #     self.class_type(objects[0], _model=self.model, _graph=self.model)
                # )
                return -1
            else:
                _log.debug("    - functional property, class does not support __len__")
                # if the class doesn't support __len__, we can't iterate
                # over it, so we raise an error
                raise RuntimeError("no interation")
        else:
            return len(objects)

    def __iadd__(self, obj: Any) -> None:
        """
        Add an object to the group.
        insert { self.subj self.property_instance._id ?obj }
        """
        raise NotImplementedError("__iadd__ not implemented")

    def __isub__(self, obj: Any) -> None:
        """
        Remove an object from the group.
        delete { self.subj self.property_instance._id ?obj }
        """
        raise NotImplementedError("__isub__ not implemented")

    def __contains__(self, obj: Any) -> bool:
        """
        Check if an object is in the group.
        select ?obj where { self.subj self.property_instance._id ?obj }
        """
        raise NotImplementedError("__contains__ not implemented")

    def validate(self, obj: object) -> None:
        """
        Validate
        """
        # if the user is providing a IdentifiedNode, I hope they know what they are doing
        if isinstance(obj, IdentifiedNode):
            _log.debug(f"    - setting IdentifiedNode {obj}")
            pass

        elif self.datatype_instance == AnyURI:
            if not isinstance(obj, Resource):
                raise TypeError(f"Resource expected: {type(obj)}")

        elif self.datatype_instance:
            datatype: Datatype | None = builtin_to_datatype.get(type(obj), None)
            if not datatype:
                raise TypeError(
                    f"unsupported {type(obj)}, expecting {self.datatype_instance}"
                )
            if datatype is not self.datatype_instance:
                raise TypeError(
                    f"Expected {self.datatype_instance} for {obj}, got {datatype}"
                )

        elif self.class_type:
            # we expect a single object
            if not isinstance(obj, self.class_type):
                raise TypeError(
                    f"Expected {self.class_type} for {obj}, got {type(obj)}"
                )

        # the shape isn't restricted to a datatype or class type, and the caller
        # has provide an Identifier (Literal, URIRef, or BNode), so we can add it directly
        elif isinstance(obj, Identifier):
            pass

        # the shape isn't restricted to a datatype or class type, and the caller
        # provided a value that we can convert to a literal, do that
        elif type(obj) in builtin_to_datatype:
            pass

        else:
            raise TypeError(
                f"{self.property_instance._id} unsupported type {type(obj)}"
            )

    def get_object(self) -> Any:
        """
        Select ?obj where { self.subj self.property_instance._id ?obj }.

        For a functional property, this should return a single object.
        For a non-functional property, this should return an ObjectGroup.
        """
        _log.debug(
            f"BoundPropertyShape.get_object {self.subj} {self.property_instance._id}"
        )
        assert self.property_instance._id
        _log.debug(f"    - is root: {self.graph is self.root}")
        _log.debug(f"    - is schema: {self.graph is self.root._schema_graph}")
        _log.debug(f"    - {self.shape = }")
        _log.debug(f"    - {self.property_instance = }")

        # if this is a functional property, or there can only be one value because
        # the shape says so, return just the thing
        if isinstance(self.property_instance, FunctionalProperty) or (
            self.shape.maxCount == 1
        ):
            _log.debug("    - a functional property")

            # get the current literals or URIRefs for the subject and predicate
            objects = list(self.graph.objects(self.subj, self.property_instance._id))
            _log.debug(f"    - {objects = }")

            if not objects:
                _log.debug("    - no objects found")
                raise AttributeError(
                    f"{self.subj} has no property {self.property_instance._id}"
                )
            if len(objects) > 1:
                raise RuntimeError(
                    f"Expected one object for {self.subj} {self.property_instance._id}, found {len(objects)}"
                )
            return self.root.term_to_object(cast(Identifier, objects[0]))

        else:
            # defer to an object set
            return ObjectSet(self)

    def set_object(self, obj: Any) -> None:
        """
        Set the object of a property on a subject.
        insert { self.subj self.property_instance._id ?obj }

        For a functional property, this replaces the existing triple
        with the new one.  It is an error to assign a value to a
        non-functional property.
        """
        _log.debug(
            f"BoundPropertyShape.set_object {self.subj} {self.property_instance._id} = {obj}"
        )
        _log.debug(f"    - {self.property_instance = }")
        assert self.property_instance._id

        # the asignment statement might something like '+=' which has
        # already been handled by the object set proxy
        if isinstance(obj, ObjectSet) and (obj.property_shape is self):
            _log.debug(f"    - managed by object set")
            return

        # see if the object is valid for the property
        self.validate(obj)

        # get the current literals or URIRefs for the subject and predicate
        objects = list(self.graph.objects(self.subj, self.property_instance._id))

        # this is a functional property, or there can only be one value because
        # the shape says so
        if isinstance(self.property_instance, FunctionalProperty) or (
            self.shape.maxCount == 1
        ):
            _log.debug(f"    - a functional property {self.shape.maxCount = }")

            # dont set something that has more than one value
            if len(objects) > 1:
                raise RuntimeError(
                    f"Expected one object for {self.subj} {self.property_instance._id}, found {len(objects)}"
                )
        else:
            # allow an assignment if there are no statements so
            # kwargs can be used in __init__
            if len(objects) > 0:
                warnings.warn(f"{self.property_instance._id} already assigned a value")
                return

        # set the value
        refid = self.root.object_to_term(
            obj,
            datatype_instance=self.datatype_instance,
            class_type=self.class_type,
        )
        self.property_instance.add(self.subj, refid, _graph=self.graph)

    def delete_object(self) -> None:
        """
        Delete (self.subj, self.property_instance._id, ?obj) from the graph.
        For a functional property, this should delete one triple.
        For a non-functional property, this should delete all triples.
        """
        _log.debug(
            f"BoundPropertyShape.delete_object {self.subj} {self.property_instance._id}"
        )
        assert self.property_instance._id

        # get the current literals or URIRefs for the subject and predicate
        objects = list(self.graph.objects(self.subj, self.property_instance._id))

        # if there are no objects, raise an error
        if not objects:
            _log.debug("    - no objects found")
            raise AttributeError(
                f"{self.subj} has no attribute {self.property_instance._id}"
            )

        # dont delete something that has more than one value (?)
        if len(objects) > 1:
            raise RuntimeError(
                f"Expected one object for {self.subj} {self.property_instance._id}, found {len(objects)}"
            )

        # if this is a container, we need to clear it
        if self.class_type and issubclass(self.class_type, _Container):
            assert isinstance(objects[0], IdentifiedNode)

            # create wrapper for the instance of the container
            container = self.class_type(_id=objects[0], _graph=self.graph)

            # tell the container to empty itself
            container.clear()

        # delete the reference to the object
        self.property_instance.remove(self.subj, objects[0])


#
#   ObjectSet
#

_T = TypeVar("_T")


class ObjectSet(MutableSet[_T]):
    """
    An ObjectSet is a virtual set of all of the objects (subj, property_instance._id, _)
    when the property is nota FunctionalProperty.  For example, RDFS.label is not a
    FunctionalProperty, when x.label is accessed an instance of an ObjectSet is returned.
    """

    property_shape: BoundPropertyShape

    def __init__(
        self,
        property_shape: BoundPropertyShape,
    ) -> None:
        _log.debug(f"ObjectSet.__init__ {property_shape}")
        self.property_shape = property_shape

    def __contains__(self, item: object) -> bool:
        _log.debug(f"__contains__ {item}")

        shape = self.property_shape
        assert shape.property_instance._id

        refid = shape.root.object_to_term(item)
        return (shape.subj, shape.property_instance._id, refid) in shape.graph

    def __iter__(self) -> Generator[Any, None, None]:
        _log.debug(f"ObjectSet.__iter__")

        shape = self.property_shape
        for obj in shape.graph.objects(shape.subj, shape.property_instance._id):
            yield shape.root.term_to_object(cast(Identifier, obj))

    def __len__(self) -> int:
        _log.debug("ObjectSet.__len__")

        shape = self.property_shape
        return len(list(shape.graph.objects(shape.subj, shape.property_instance._id)))

    def add(self, value: object) -> None:
        _log.debug(f"ObjectSet.add {value}")

        shape = self.property_shape
        assert shape.property_instance._id

        # validate the value according to the shape
        shape.validate(value)

        refid = shape.root.object_to_term(value)
        shape.property_instance.add(shape.subj, refid)

    def __iadd__(self, value: object) -> "ObjectSet[_T]":
        _log.debug(f"ObjectSet.__iadd__ {value}")
        self.add(value)
        return self

    def discard(self, value: object) -> None:
        _log.debug(f"ObjectSet.discard {value}")

        shape = self.property_shape
        assert shape.property_instance._id

        refid = shape.root.object_to_term(value)
        shape.property_instance.remove(shape.subj, refid)

    def __isub__(self, value: object) -> "ObjectSet[_T]":
        _log.debug(f"ObjectSet.__isub__ {value}")
        self.discard(value)
        return self

    def clear(self) -> None:
        _log.debug(f"ObjectSet.clear")
        pass


#
#   Datatype
#

uri_to_datatype: dict[IdentifiedNode | None, "Datatype"] = {}
builtin_to_datatype: dict[type, "Datatype"] = {}


class Datatype:
    """Base class for RDFS datatypes."""

    _id: IdentifiedNode
    builtin_type: type

    def __init__(self, _id: IdentifiedNode, builtin_type: type) -> None:
        """
        Initialize a Datatype instance.
        """
        _log.debug(f"Datatype.__init__ {_id} {builtin_type}")
        self._id = _id

        # save a reference for type checking
        self.builtin_type = builtin_type

        # register the datatype by its URI and builtin type
        uri_to_datatype[_id] = self
        builtin_to_datatype[builtin_type] = self

    def identifier_to_object(
        self, value: Identifier, get_resource: Callable[..., Resource | None]
    ) -> object:
        """
        Convert a Literal to a Python object.  Pass in a reference to the bound method
        get_resource() from the model to resolve an IdentifiedNode to a Resource instance.
        The return value is normally a Class instance but if the identifier doesn't have
        any useful RDF.type information it will just be a Resource.
        """
        if not isinstance(value, Literal):
            raise TypeError(f"Literal expected: {value}")

        if value.datatype != self._id:
            raise TypeError(f"Invalid datatype: {value.datatype} != {self._id} {self}")
        return value.value

    def object_to_identifier(self, value: object) -> Identifier:
        """Convert a Python object to a Literal."""
        if not isinstance(value, self.builtin_type):
            raise TypeError(
                f"Invalid value type: {type(value)} != {self.builtin_type} {self}"
            )

        return Literal(value, datatype=self._id)


class StringDatatype(Datatype):
    """
    Special class for strings.  There is a datatype for strings in RDF,
    but it is not used in the same way as other datatypes.  Strings are
    treated as literals without a specific datatype URI, and they are
    converted to Python strings directly.
    """

    def __init__(self) -> None:
        super().__init__(XSD.string, str)

        # strings do not have a URI
        uri_to_datatype[None] = self

    def identifier_to_object(
        self, value: Identifier, get_resource: Callable[..., Resource | None]
    ) -> object:
        """Convert a Literal to a Python object."""
        if not isinstance(value, Literal):
            raise TypeError(f"Literal expected: {value}")

        # strings do not have a URI
        assert value.datatype is None, (
            f"Invalid datatype: {value.datatype} != None {self}"
        )
        return value.value

    def object_to_identifier(self, value: object) -> Identifier:
        """Convert a Python object to a Literal."""
        if not isinstance(value, str):
            raise TypeError(f"string expected: {value}")

        # do not pass a datatype
        return Literal(value)


class AnyURIDatatype(Datatype):
    """
    Special class for IdentifiedNode.
    """

    def __init__(self) -> None:
        _log.debug("URIRefDatatype.__init__")

        super().__init__(XSD.anyURI, URIRef)

        _log.debug("Registered datatypes:")
        for _id, datatype in uri_to_datatype.items():
            _log.debug(f"    - {_id} -> {datatype.builtin_type.__name__}")
        _log.debug("Registered built-in datatypes:")
        for builtin_type, datatype in builtin_to_datatype.items():
            _log.debug(
                f"    - {builtin_type.__name__} -> {datatype}, {getattr(datatype, '_id', '???')}"
            )

    def identifier_to_object(
        self, value: Identifier, get_resource: Callable[..., Resource | None]
    ) -> object:
        """Convert a Literal to a Python object."""
        raise NotImplementedError("now what?")

    def object_to_identifier(self, value: object) -> Identifier:
        """Convert a Python object to a Literal."""
        if isinstance(value, IdentifiedNode):
            return value
        if isinstance(value, Resource):
            assert value._id
            return value._id

        raise TypeError(f"identified node or resource expected: {value}")


#
#   Model
#


TModelType = TypeVar("TModelType", bound="ModelType")


class ModelType(abc.ABCMeta):
    # model defined property shapes
    _property_shapes: dict[str, PropertyShape]

    def __new__(
        cls: type[TModelType],
        name: str,
        bases: tuple[type, ...],
        attrs: dict[str, Any],
    ) -> TModelType:
        _log.debug(f"ModelType.__new__ {name}")
        _log.debug(f"    - bases: {bases}")
        _log.debug(f"    - attributes: {attrs}")
        _log.debug(f"    - annotations: {attrs.get('__annotations__', {})}")

        # class level attributes
        _property_shapes: dict[str, PropertyShape] = {}
        _property_instances: dict[str, Property] = {}
        _resource_instances: dict[str, Resource] = {}  # a.k.a. named individuals

        for attr, value in attrs.items():
            if attr.startswith("_"):
                continue
            if isinstance(value, Property):
                _property_instances[attr] = value
            elif isinstance(value, Resource):
                _resource_instances[attr] = value
            elif isinstance(value, PropertyShape):
                raise ValueError("use annotations of a Property")

        attrs["_property_shapes"] = _property_shapes
        attrs["_property_instances"] = _property_instances
        attrs["_resource_instances"] = _resource_instances

        # instance level attibutes
        attrs["_classtypes"] = []
        attrs["_classes"] = {}
        attrs["_properties"] = {}

        new_class = super().__new__(cls, name, bases, attrs)
        _log.debug(f"    - created {new_class}")

        return new_class


TNamespaceBinding = TypeVar("TNamespaceBinding", bound="NamespaceBinding")


class NamespaceBinding(Namespace):
    prefix: str
    ref: str

    def __new__(cls, prefix: str, ref: str) -> "NamespaceBinding":
        instance = cast(
            "NamespaceBinding", super(NamespaceBinding, cls).__new__(cls, ref)
        )
        instance.prefix = prefix
        instance.ref = ref
        return instance

    def __hash__(self) -> int:
        return hash((self.prefix, self.ref))


def get_class_attributes(cls: type) -> dict[str, Any]:
    """
    Returns a dictionary of attributes specific to the given class,
    excluding attributes from parent classes.
    """
    _log.debug(f"get_class_attributes {cls}")

    members = inspect.getmembers(cls)
    class_attrs = {k: v for k, v in members if k in cls.__dict__}

    # Remove private attributes and built-ins
    class_attrs = {k: v for k, v in class_attrs.items() if not k.startswith("_")}
    _log.debug(f"    - {class_attrs = }")

    return class_attrs


def make_dynamic_class(
    name: str, mro: tuple[type, ...], _root: "Model", _graph: Graph
) -> type[Any]:
    # this is a placeholder for the __init__ that will be corrected
    # after the dynamic class is created
    def injected_init(self: Any, *init_args: Any, **init_kwargs: Any) -> None:
        pass

    class_attributes = {
        "_root": _root,
        "_graph": _graph,
        "__init__": injected_init,
    }

    # Create the class dynamically
    DynamicClass: type[Any] = type(name, mro, class_attributes)

    # re-assign the __init__ method, correctly referencing DynamicClass
    def corrected_injected_init(self: Any, *init_args: Any, **init_kwargs: Any) -> None:
        _log.debug(
            f"corrected_injected_init {self} {self.__class__.__name__} (dynamic init)"
        )
        _log.debug(f"    - {init_args = }")

        if "_root" not in init_kwargs:
            init_kwargs["_root"] = _root
        if "_graph" not in init_kwargs:
            init_kwargs["_graph"] = _graph
        _log.debug(f"    - {init_kwargs = }")

        super(DynamicClass, self).__init__(*init_args, **init_kwargs)

    # replace the placeholder with the corrected method
    DynamicClass.__init__ = corrected_injected_init
    return DynamicClass


class Model(Graph, metaclass=ModelType):
    _namespace = NamespaceBinding("ex", "http://example.org/")

    # class level attributes, things defined in a specific model
    _property_shapes: dict[str, PropertyShape]
    _property_instances: dict[str, Property]
    _resource_instances: dict[str, Resource]

    # instance level attributes
    _schema_graph: Graph
    _shapes_graph: Graph

    _classtypes: list[IdentifiedNode]
    _classes: dict[str | IdentifiedNode, type[Resource]]
    _properties: dict[str | IdentifiedNode, Property]

    _resource_cache: WeakValueDictionary[tuple[IdentifiedNode, Graph], Resource]

    def __init__(
        self,
        *args: Any,
        schema_graph: Graph | None = None,
        shapes_graph: Graph | None = None,
        **kwargs: Any,
    ) -> None:
        _log.debug(f"{type(self)}.__init__")

        # pass the rest on to Graph
        super().__init__(*args, **kwargs)

        _log.debug(f"    - initialize graphs and cache")
        self._schema_graph = schema_graph or Graph()
        self._shapes_graph = shapes_graph or self._schema_graph
        self._classtypes = []
        self._classes = {}
        self._properties = {}
        self._resource_cache = WeakValueDictionary()

        _log.debug(f"    - root graph {graph_id(self)}")
        _log.debug(f"    - schema graph {graph_id(self._schema_graph)}")
        _log.debug(f"    - shapes graph {graph_id(self._shapes_graph)}")

        # discover classes and namespaces
        discovered_classes: set[type[Resource]] = set()
        discovered_namespaces: set[NamespaceBinding] = set()

        # Property instances are created and added to this list which
        # are then bound later.  This is a list rather that a set because
        # some properties might have been given additional kwargs like
        # a label that create a circular dependency
        unbound_properties: list[Property] = []

        # when a resource is wrapped this keeps track of the
        # original resource to its wrapped version
        wrapped_classes: dict[type[Resource], type[Resource]] = {}

        # keep a list of the MROs for each child class
        class_mros: list[list[type]] = []

        property_class: type[Property]
        _log.debug(" - loop 0")

        # create Property instances of the basic properties which
        # will remain unbound until later
        cls: type
        for cls in (Resource, Property, Class):
            for property_name, property_shape in cls._property_shapes.items():
                _log.debug(f"    - {property_name = } {property_shape = }")
                assert property_shape.path

                # assume none of these properties are a
                # FunctionalProperty
                basic_property = Property(
                    property_shape.path,
                    _graph=self._schema_graph,
                    _shape=property_shape,
                )

                self._properties[property_shape.path] = basic_property
                unbound_properties.append(basic_property)

        _log.debug(f"        - {self._properties = }")

        _log.debug(" - loop 1")

        # the Resource class would be defined in the base
        # model but doesn't show up as a "discovered" class
        discovered_classes.add(Resource)

        # check each of the models bottom up
        model_mro = list(reversed(self.__class__.__mro__))
        for model_cls in model_mro[model_mro.index(Model) :]:
            if not issubclass(model_cls, Model):
                continue
            _log.debug(f"    - {model_cls = }")

            # the namespace for this model in the graphs
            if model_cls._namespace not in discovered_namespaces:
                self.bind_namespace(model_cls._namespace.prefix, model_cls._namespace)
                discovered_namespaces.add(model_cls._namespace)

            _log.debug(" - loop 1-A")

            # give the classes identities if they need them
            for thing_name, thing in model_cls.__dict__.items():
                if thing_name.startswith("_"):
                    continue
                _log.debug(f"    - {thing_name} {type(thing)}")
                if (not inspect.isclass(thing)) or (not issubclass(thing, Resource)):
                    continue

                # see if the child class needs an identifier
                if "_id" not in thing.__dict__:
                    thing._id = model_cls.class_identifier(
                        thing.__name__, model_cls._namespace
                    )
                _log.debug(f"    - {thing_name} {thing} {thing._id} discovered")
                assert thing._id
                discovered_classes.add(thing)

                # child classes do not know the class of the containing class,
                # which in our case is model_cls.
                # classes like Resource, Property, and Class they have been
                # added via _add_class() so they do know.
                if thing._model is None:
                    thing._model = model_cls

                cls_mro = list(thing.__mro__)
                _log.debug(f"    - {cls_mro = }")
                class_mros.append(cls_mro)

        _log.debug(" - loop 2")

        # merge the class MROs and check each one bottom up
        classes: list[type] = [cls for cls in reversed(merge_mros(class_mros))]
        _log.debug(f"   - {classes = }")

        for cls in classes:
            _log.debug(f"    - {cls}")

            if not issubclass(cls, Resource):
                _log.debug(f"    - {cls} not a subclass of Resource")
                continue
            assert cls._id

            # create an MRO based on the wrapped versions if you find them
            new_mro: list[type] = []
            for subcls in cls.__mro__:
                if subcls in wrapped_classes:
                    new_mro.append(wrapped_classes[subcls])
                else:
                    new_mro.append(subcls)
            _log.debug(f"    - {new_mro = }")

            wrapped_class = cast(
                type[Resource],
                make_dynamic_class(
                    "Wrapped" + cls.__name__, tuple(new_mro), _root=self, _graph=self
                ),
            )
            _log.debug(f"    - {wrapped_class = }")
            _log.debug(f"    - {wrapped_class._model = }")

            # jump the shark
            wrapped_class._property_shapes = cls._property_shapes
            assert isinstance(wrapped_class._id, IdentifiedNode)

            # if cls appears in the mro of subsequent classes, use
            # the wrapped version.
            wrapped_classes[cls] = wrapped_class

            # append the identifier to classtypes so get_resource can use
            # to find the most specific class in the heirarchy
            if cls._id in self._classtypes:
                raise RuntimeError(f"    - class {cls} already in classtypes")
            self._classtypes.append(cls._id)

            # property shapes that want to refer to this class will
            # reference it by its id
            self._classes[cls._id] = wrapped_class

            # save the wrapped class as an attribute of this instance
            setattr(self, cls.__name__, wrapped_class)

        _log.debug(" - loop 3")

        # check each of the models bottom up for property instances
        model_mro = list(reversed(self.__class__.__mro__))
        for model_cls in model_mro[model_mro.index(Model) :]:
            if not issubclass(model_cls, Model):
                continue

            _log.debug(" - loop 3-A")
            _log.debug(f"    - {model_cls = }")

            # look for property instances that are named like 'age = Property(...)'
            for attr, property in model_cls._property_instances.items():
                _log.debug(f"    - {attr} = {property}")
                _log.debug(f"    - {property._property_shapes = }")

                # assign a property identifier if one hasn't already been
                # provided in the instance
                property_identifier = property._id
                if isinstance(property._id, BNode):
                    property_identifier = model_cls.property_identifier(
                        None, attr, model_cls._namespace
                    )
                assert isinstance(property_identifier, URIRef)

                # create a property shape that would match
                property_shape = PropertyShape(path=property_identifier)
                if isinstance(property, FunctionalProperty):
                    property_shape.minCount = 0
                    property_shape.maxCount = 1

                # use the property as a template to create a new one
                # that will be eventually be bound
                property_clone = property.__class__(
                    property_identifier,
                    _graph=self._schema_graph,
                    _shape=property_shape,
                    **property._kwargs,
                )

                model_cls._property_shapes[attr] = property_shape

                self._properties[property_identifier] = property_clone
                unbound_properties.append(property_clone)

                _log.debug(f"        - {self._properties = }")

                setattr(self, attr, property_clone)

            _log.debug(" - loop 3-B")

            model_annotations = inspect.get_annotations(model_cls)
            _log.debug(f"    - {model_annotations = }")

            # look for property declarations via annotations
            for attr, annotation in model_annotations.items():
                if attr.startswith("_"):
                    continue
                _log.debug(f"    - {attr = }, {annotation = }")

                property_shape = annotation_to_propertyshape(annotation, self)
                _log.debug(f"    - {property_shape = }")

                # assign a property identifier if one hasn't already been
                # provided in the shape, like Annotated[int, EX.age]
                if not (property_identifier := property_shape.path):
                    property_identifier = model_cls.property_identifier(
                        None, attr, model_cls._namespace
                    )
                    property_shape.path = property_identifier

                # this is now available for instances of child classes to
                # synchronize an attribute name with a model level property
                # shape which can re-define an existing inherited model level
                # property shape
                model_cls._property_shapes[attr] = property_shape

            _log.debug(" - loop 3-C")

            for attr, property_shape in model_cls._property_shapes.items():
                _log.debug(f"    - {attr = }, {property_shape = }")
                assert property_shape.path
                if property_shape.path in self._properties:
                    _log.debug("        - already set in loop 3-A")
                    continue

                if property_shape.property_ is not None:
                    # use the property as a template to create a new one
                    # that will be eventually be bound
                    property = property_shape.property_.__class__(
                        property_shape.path,
                        _graph=self._schema_graph,
                        _shape=property_shape,
                        **property_shape.property_._kwargs,
                    )
                else:
                    # check the annotation for a functional property
                    if property_shape.maxCount == 1:
                        property_class = FunctionalProperty
                    else:
                        property_class = Property
                    _log.debug(f"    - {property_class = }")

                    # make an instance of it and store that in our map
                    property = property_class(
                        property_shape.path,
                        _graph=self._schema_graph,
                        _shape=property_shape,
                    )

                self._properties[property_shape.path] = property
                unbound_properties.append(property)

                _log.debug(f"    - {attr} = {property}")

                # save the property as an attribute of this instance
                setattr(self, attr, property)

        _log.debug("   - loop 4")

        # merge the class MROs and check each one bottom up
        classes = [cls for cls in reversed(merge_mros(class_mros))]
        _log.debug(f"   - {classes = }")

        for cls in classes:
            _log.debug(f"    - {cls}")

            if not issubclass(cls, Resource):
                _log.debug(f"    - {cls} not a subclass of Resource")
                continue
            assert cls._id

            model = cls._model
            _log.debug(f"    - {model = }")
            _log.debug(f"    - {model._property_shapes = }")

            # look through the annotations for properties
            for attr, annotation in get_type_hints(cls, include_extras=True).items():
                if attr.startswith("_"):
                    continue
                _log.debug(f"    - {attr = }, {annotation = }")

                # if this attribute already appears in the property shapes for
                # the class then it has been inherited
                # if attr in cls._property_shapes:
                #     _log.debug("    - inherited")
                #     continue

                property_shape = annotation_to_propertyshape(annotation, self)
                _log.debug(f"    - {property_shape = } (before merge)")

                # if the attribute name appears in the model property shapes
                # then the class level property shape attributes inherit
                # from the model level one
                _log.debug(f"    - {model._property_shapes = }")
                if model_property_shape := model._property_shapes.get(attr, None):
                    _log.debug(f"    - {model_property_shape = }")
                    for shape_attr, shape_value in vars(model_property_shape).items():
                        if (shape_value is not None) and (
                            getattr(property_shape, shape_attr) is None
                        ):
                            setattr(property_shape, shape_attr, shape_value)
                _log.debug(f"    - {property_shape = } (after merge)")

                # the property shape needs a path
                if not (property_identifier := property_shape.path):
                    # if a property instance has been provided in the annotation
                    # and it has been given a specific identifier, then this
                    # property shape 'inherits' the id
                    if (property_shape.property_ is not None) and not (
                        isinstance(property_shape.property_._id, BNode)
                    ):
                        property_identifier = property_shape.property_._id
                    else:
                        # assign a property identifier if one hasn't already been
                        # provided in the shape, unlike the code above that is
                        # at the model level, this is at the class level and the
                        # generated name may include the class's identifier
                        property_identifier = model.property_identifier(
                            cls._id, attr, model._namespace
                        )
                        property_shape.path = property_identifier

                        # the property identifier must be unique to the model
                        if property_identifier in self._properties:
                            raise ValueError(
                                f"property {property_identifier} already defined"
                            )

                _log.debug(f"    - {attr} = {property_shape}")
                cls._property_shapes[attr] = property_shape

                # if the property identifier is already defined in the
                # root, don't jump on its definition here
                if property_identifier in self._properties:
                    _log.debug(
                        f"    - {property_identifier} already has a property instance"
                    )
                    _log.debug(f"        - {self._properties[property_identifier] = }")
                else:
                    _log.debug(f"    - {property_identifier} needs a property instance")

                    if property_shape.property_ is not None:
                        _log.debug(f"    - @5 {property_identifier = }")
                        # an instance was provided as a constraint in the shape
                        # so make a copy that can be bound to this root
                        property = copy.copy(property_shape.property_)

                        # if this property was not given an identifier then it
                        # 'inherits' the one specified in the shape which may have
                        # been constructed by the model
                        if isinstance(property._id, BNode):
                            property._id = property_identifier
                    else:
                        _log.debug("    - @6")
                        # check the annotation for a functional property
                        if property_shape.maxCount == 1:
                            property_class = FunctionalProperty
                        else:
                            property_class = Property
                        _log.debug(f"    - {property_class = }")

                        # make an instance of it and store that in our map
                        property = property_class(
                            property_shape.path,
                            _graph=self._schema_graph,
                            _shape=property_shape,
                        )
                    _log.debug(f"    - {property = }")

                    assert isinstance(property_identifier, URIRef)

                    self._properties[property_identifier] = property
                    unbound_properties.append(property)

        _log.debug(" - loop 5")

        for property in unbound_properties:
            _log.debug(f"    - {property}")
            property._bind_to_root(self)

        _log.debug(" - loop 6")

        # the context classes are all those found in the MRO's that the classes
        # in this model reference, which may be classes in inherited models
        for cls in discovered_classes:
            assert cls._id

            # don't talk about fight club
            if (cls._id in RDF) or (cls._id in RDFS):
                continue
            _log.debug(f"    - {cls = } {cls._id = }")

            # check to see if this is known to be a class in the schema graph
            if self._schema_graph is not None:
                _schema_graph = self._schema_graph
                statement = (cls._id, RDF.type, RDFS.Class)
                if statement not in _schema_graph:
                    _log.debug("        - not a known class in schema graph")
                    _schema_graph.add(statement)

                # make sure subClassOf statements are in the _schema_graph
                superclasses = list(cls.__mro__)
                _log.debug(f"        - {superclasses = }")
                for supercls in superclasses[1:]:
                    if not issubclass(supercls, Resource):
                        continue

                    superclass_id = supercls._id
                    if superclass_id is None:
                        continue
                    assert isinstance(superclass_id, URIRef)

                    if superclass_id is RDFS.Resource:
                        continue

                    statement = (cls._id, RDFS.subClassOf, superclass_id)
                    if statement not in _schema_graph:
                        _log.debug(
                            f"        - subClassOf {superclass_id} not known in schema graph"
                        )
                        _schema_graph.add(statement)

            # check to see if this is known to be a node shape in the shapes graph
            if self._shapes_graph is not None:
                _shapes_graph = self._shapes_graph
                statement = (cls._id, RDF.type, SH.NodeShape)
                if statement not in _shapes_graph:
                    _log.debug("        - not a known node shape in shapes graph")
                    _shapes_graph.add(statement)
                    _shapes_graph.add((cls._id, SH.targetClass, cls._id))

        _log.debug("<<< Model")

    @classmethod
    def class_identifier(cls, class_name: str, namespace: NamespaceBinding) -> URIRef:
        _log.debug(f"class_identifier {class_name!r}")
        return namespace[class_name]

    @classmethod
    def property_identifier(
        cls,
        class_id: IdentifiedNode | None,
        property_name: str,
        namespace: NamespaceBinding,
    ) -> URIRef:
        _log.debug(f"property_identifier {class_id!r} {property_name!r}")
        return namespace[property_name]

    @classmethod
    def _add_class(cls, model_cls: type["Resource"]) -> None:
        """
        Add a child class to the model.
        """
        _log.debug(f"Model._add_class {model_cls}")

        # the class is associate with the model and then referenced
        # as one of the classes in the model.  When the Model is
        # instantiated a wrapped version of this class will be added
        # as an attribute of the instance.
        model_cls._model = cls
        setattr(cls, model_cls.__name__, model_cls)
        _log.debug(f"    {cls.__dict__ = }")

    @classmethod
    def blank_node(cls) -> IdentifiedNode:
        """
        Return a blank node identifier, override for custom URIs.
        """
        _log.debug(f"Model.blank_node {cls}")
        return BNode()

    @property
    def turtle(self) -> str:
        """
        Return the data graph as Turtle.
        """
        return self.serialize(format="turtle")

    def bind_namespace(self, prefix: str, uri: str) -> Namespace:
        """
        Create a Namespace and bind a prefix to it in the graphs.
        """
        namespace = Namespace(uri)

        self.namespace_manager.bind(prefix, URIRef(uri))
        if self._schema_graph is not self:
            self._schema_graph.namespace_manager.bind(prefix, URIRef(uri))
        if self._shapes_graph is not self._schema_graph:
            self._shapes_graph.namespace_manager.bind(prefix, URIRef(uri))

        return namespace

    def __call__(self, cls: type[Resource]) -> type[Resource]:
        _log.debug(f"Model.__call__ {cls}")
        raise NotImplementedError("nope")

    def get_resource(
        self,
        _id: IdentifiedNode,
        *,
        _graph: Graph | None = None,
    ) -> Resource | None:
        """
        Get an item from a graph, defaults to the data graph.
        """
        _log.debug(f"Model.get_resource {_id} {_graph}")
        if not _graph:
            _graph = self

        # check the cache first, we may already have a reference to this resource
        # or it hasn't been garbage collected yet
        obj: Resource | None = None
        if (obj := self._resource_cache.get((_id, _graph), None)) is not None:
            _log.debug(f"    - found in cache: {obj}")
            return obj

        class_uri: IdentifiedNode
        classtype: type | None = None

        # check the graph for the type of the resource, the most specific class
        # type will be the one that has the highest index in the
        # classtypes list, which is ordered by the order they were added
        classtype_index: int = -1
        for class_uri in _graph.objects(_id, RDF.type):  # type: ignore[assignment]
            _log.debug(f"    - {class_uri}")
            try:
                _index = self._classtypes.index(class_uri)
                _log.debug(f"        - {_index}")
                if _index > classtype_index:
                    classtype_index = _index
                    classtype = self._classes[class_uri]
            except ValueError:
                _log.debug("        - nope")
                continue

        # if the class type is not found, check to see if there's anything
        # in the graph that matches the URI, if so, use Resource
        if classtype_index < 0:
            if (_id, None, None) in _graph:
                classtype = self._classes[RDFS.Resource]
        _log.debug(f"    - {classtype = }")

        # if the class type is found, create an instance of it and bind it
        # to the model and graph
        if classtype:
            obj = cast(Resource, classtype(_id))

        return obj

    def new_resource(
        self,
        _id: IdentifiedNode | None = None,
        *,
        _graph: Graph | None = None,
        **kwargs: Any,
    ) -> Resource:
        """
        Create a new Resource, defaults to the data graph.
        """
        _log.debug(f"new_resource {_id} {_graph}")

        if _id is None:
            _id = self.blank_node()
        if _graph is None:
            _graph = self
        elif _graph not in (self, self._schema_graph, self._shapes_graph):
            raise ValueError(f"{_graph} not part of the model")

        # check the cache first, we may already have a reference to this resource
        # or it hasn't been garbage collected yet
        if self._resource_cache.get((_id, _graph), None) is not None:
            raise ValueError("resource {_id} already exists")
        if (_id, None, None) in _graph:
            raise ValueError("resource {_id} already exists")

        return Resource(_id, _root=self, _graph=_graph, **kwargs)

    def term_to_object(self, term: Identifier, _graph: Graph | None = None) -> object:
        _log.debug(f"Model.term_to_object: {term} {_graph}")

        if _graph is None:
            _graph = self
        elif _graph not in (self, self._schema_graph, self._shapes_graph):
            warnings.warn(f"graph {_graph} is not part of {self}")

        obj: object
        if isinstance(term, IdentifiedNode):
            obj = self.get_resource(term, _graph=_graph) or Resource(
                term, _root=self, _graph=_graph
            )
        elif isinstance(term, Literal):
            # check if the datatype is known
            if term.datatype in uri_to_datatype:
                datatype_class = uri_to_datatype[term.datatype]
                obj = datatype_class.identifier_to_object(term, self.get_resource)
            else:
                obj = term.value
        else:
            raise TypeError(f"Unsupported type for {term}: {type(term)}")
        _log.debug(f"    - {obj = }")

        return obj

    def object_to_term(
        self,
        obj: object,
        _graph: Graph | None = None,
        class_type: Optional[type[Resource]] = None,
        datatype_instance: Optional["Datatype"] = None,
    ) -> Identifier:
        _log.debug(f"Model.object_to_term: {obj} {_graph}")

        if _graph is None:
            _graph = self
        elif _graph not in (self, self._schema_graph, self._shapes_graph):
            warnings.warn(f"graph {_graph} is not part of {self}")

        if isinstance(obj, Identifier):
            # BNode, URIRef, Literal
            return obj

        if isinstance(obj, Resource):
            if class_type is not None:
                if not isinstance(obj, class_type):
                    raise TypeError(f"{class_type} expected")
            if obj._id is None:
                raise ValueError(f"unbound resource")
            return obj._id

        datatype: Datatype | None = builtin_to_datatype.get(type(obj), None)
        if datatype is not None:
            if datatype_instance is not None and datatype is not datatype_instance:
                raise TypeError(f"{datatype_instance} expected")
            return datatype.object_to_identifier(obj)

        raise TypeError(f"unsupported {type(obj)}")

    def query_model(
        self,
        question: str,
        *,
        _graph: Graph | None = None,
        _eval: bool = True,
        **kwargs: Any,
    ) -> Generator[Any, None, None]:
        """
        Query a graph.  Find the "?var" references in the string that
        are also in the context.
        """
        _log.debug(f"Model.query_model: {question}")

        if _graph is None:
            _graph = self
        elif _graph not in (self, self._schema_graph, self._shapes_graph):
            warnings.warn(f"graph {_graph} is not part of {self}")

        # convert the initial bindings to the correct types
        converted_bindings: dict[str, Identifier] = {}
        for var, var_value in kwargs.items():
            _log.debug(f"    - processing {var}: {var_value} - {type(var_value)}")

            if isinstance(var_value, URIRef):
                converted_bindings[var] = var_value
            elif isinstance(var_value, Resource):
                assert var_value._id, f"{var_value} does not have an ID"
                converted_bindings[var] = var_value._id
            elif isinstance(var_value, (str, int, float)):
                converted_bindings[var] = Literal(var_value)
            else:
                raise TypeError(f"Unsupported type for {var}: {type(var_value)}")
        _log.debug(f"    - converted_bindings: {converted_bindings}")

        # run the query
        query_results = _graph.query(
            question,
            initBindings=converted_bindings,
        )
        _log.debug(f"    - query_results: {query_results}")

        # convert the results to Resources or Python native values
        if _eval:
            _log.debug("    - eval the query results")
            for row in query_results:
                assert isinstance(row, ResultRow)

                converted_row: list[Any] = []
                for term in row:
                    obj = self.term_to_object(term)
                    converted_row.append(obj)
                _log.debug(f"    - converted_row: {converted_row}")

                yield converted_row
        else:
            # if _eval is False, just return the query results as is
            _log.debug("    - returning raw query results")
            yield from query_results

    def ask_model(
        self,
        question: str,
        *,
        _graph: Graph | None = None,
        **kwargs: Any,
    ) -> bool:
        """
        Ask a question by submitted an ASK query and returning the result.
        """
        _log.debug(f"ask_model: {question}")

        if _graph is None:
            _graph = self
        elif _graph not in (self, self._schema_graph, self._shapes_graph):
            warnings.warn(f"graph {_graph} is not part of {self}")

        # convert the initial bindings to the correct types
        converted_bindings: dict[str, Identifier] = {}
        for var, var_value in kwargs.items():
            _log.debug(f"    - processing {var}: {var_value} - {type(var_value)}")

            if isinstance(var_value, URIRef):
                converted_bindings[var] = var_value
            elif isinstance(var_value, Resource):
                assert var_value._id, f"{var_value} does not have an ID"
                converted_bindings[var] = var_value._id
            elif isinstance(var_value, (str, int, float)):
                converted_bindings[var] = Literal(var_value)
            else:
                raise TypeError(f"Unsupported type for {var}: {type(var_value)}")
        _log.debug(f"    - converted_bindings: {converted_bindings}")

        # run the query, the askAnswer will be a bool, but mypy doesn't know that
        ask_result: bool | None = _graph.query(
            "ask where { " + question + " }",
            initBindings=converted_bindings,
        ).askAnswer
        assert isinstance(ask_result, bool)

        _log.debug(f"    - ask_result: {ask_result}")

        return ask_result


def annotation_to_propertyshape(
    annotation: Any, root: Optional[Model]
) -> PropertyShape:
    """
    Analyze a type annotation and return a matching property shape instance
    which will be bound.
    """
    _log.debug(f"annotation_to_propertyshape {annotation} {root}")

    # Use get_origin and get_args for better compatibility
    origin = get_origin(annotation)
    _log.debug(f"    - {origin = }")
    args = get_args(annotation)
    _log.debug(f"    - {args = }")
    metadata = getattr(annotation, "__metadata__", [])
    _log.debug(f"    - {metadata = }")

    property_shape: PropertyShape | None = None

    # Check for direct reference to a PropertyShape
    if isinstance(annotation, PropertyShape):
        property_shape = copy.copy(annotation)

    # Check for Property, URI of the property is the path
    elif isinstance(annotation, Property):
        property_shape = PropertyShape(path=annotation._id)  # type: ignore[arg-type]

    # check for container types (Union, List, Set, Dict, Annotated, ...)
    elif origin is not None:
        origin_name = getattr(origin, "__name__", str(origin))

        if origin is types.UnionType:
            non_none_args = [arg for arg in args if arg is not type(None)]
            if len(non_none_args) == 0:
                raise NotImplementedError(
                    "Union with only None type is not implemented"
                )
            if len(non_none_args) > 1:
                raise NotImplementedError(
                    "Checking for multiple types is not implemented"
                )

            arg0 = non_none_args[0]
            if arg0 in builtin_to_datatype:
                # If it's a known built-in type, use its URI
                property_shape = PropertyShape(
                    datatype=builtin_to_datatype[arg0]._id,  # type: ignore[arg-type]
                    minCount=0,
                    maxCount=1,
                )
            elif isinstance(arg0, Property):
                property_shape = PropertyShape(
                    path=arg0._id,  # type: ignore[arg-type]
                    minCount=0,
                    maxCount=1,
                )
            elif isinstance(arg0, PropertyShape):
                property_shape = copy.copy(arg0)
                property_shape.minCount = 0
                property_shape.maxCount = 1

            elif isinstance(arg0, type):
                raise NotImplementedError(
                    f"Optional user-defined class {arg0.__name__}"
                )

        elif origin is Annotated:
            # if the annotation is Annotated check to see if it's
            # a set[something], in which case it's a regular property,
            # otherwise it's a functional property
            arg0 = args[0]
            _log.debug(f"    - @0 - {arg0 = }")
            if isinstance(arg0, GenericAlias):
                # if the generic alias says it's set[thing] then this is a
                # regular property
                if arg0.__origin__ in (set, _Set):
                    _log.debug("    - @1 - regular property - exclude functional")
                    arg0 = arg0.__args__[0]
                    property_shape = PropertyShape()
                elif arg0.__origin__ in (list, _List):
                    _log.debug(f"    - {arg0.__origin__ = }")
                    _log.debug(f"    - {arg0.__args__ = }")
                    raise NotImplementedError(f"{arg0.__origin__}")
                elif arg0.__origin__ in (Seq, Bag, Alt):
                    raise NotImplementedError(
                        f"{arg0.__origin__} of {arg0.__args__[0]} not _yet_ implemented"
                    )
                else:
                    raise NotImplementedError(f"{arg0}")
            else:
                _log.debug("    - @2 - functional property - exclude regular")
                property_shape = PropertyShape(
                    minCount=0,
                    maxCount=1,
                )
            assert property_shape

            if arg0 in builtin_to_datatype:
                _log.debug("    - @3 - datatype")
                datatype_instance = builtin_to_datatype[arg0]
                assert isinstance(datatype_instance._id, URIRef)

                property_shape.datatype = datatype_instance._id

            elif inspect.isclass(arg0) and issubclass(arg0, Resource):
                assert isinstance(arg0._id, URIRef)
                _log.debug("    - @4 - class")
                property_shape.class_ = arg0._id

            elif isinstance(arg0, ForwardRef):
                ref_thing = getattr(root, arg0.__forward_arg__, None)
                if inspect.isclass(ref_thing) and issubclass(ref_thing, Resource):
                    assert isinstance(ref_thing._id, URIRef)
                    _log.debug("    - @5 - forwarded class")
                    property_shape.class_ = ref_thing._id
                else:
                    raise TypeError(f"forward reference: {arg0.__forward_arg__}")
            else:
                raise TypeError(f"unknown annotation type: {arg0!r}")

        if origin in (Seq, Bag, Alt):
            raise NotImplementedError(f"{origin} of something not _yet_ implemented")

        if origin in (set, _Set):
            raise NotImplementedError(f"set[{', '.join(map(str, args))}]")

        if origin in (list, _List, dict, _Dict):
            raise NotImplementedError(f"{origin}[{', '.join(map(str, args))}]")

        if not property_shape:
            # If we reach here, we don't know how to handle this container type
            # Raise an error with the origin name and arguments
            _log.debug(f"    - unknown container type {origin_name} with args {args}")
            raise NotImplementedError(f"{origin_name}[{', '.join(map(str, args))}]")

    # Check for simple built-in types
    elif annotation in builtin_to_datatype:
        datatype = builtin_to_datatype[annotation]._id
        _log.debug("")
        _log.debug(f"    - {datatype = }")
        _log.debug(f"    - {builtin_to_datatype = }")
        _log.debug("")

        property_shape = PropertyShape(
            datatype=datatype,  # type: ignore[arg-type]
            minCount=0,
            maxCount=1,
        )

    # Check for None type
    elif annotation is type(None):
        raise NotImplementedError("None type")

    # Check for Union types
    elif origin is Union:
        non_none_args = [arg for arg in args if arg is not type(None)]
        if len(non_none_args) == 0:
            raise NotImplementedError("Union with only None type")
        if len(non_none_args) > 1:
            raise NotImplementedError("Checking for multiple types")

        # If there's only one non-None type, treat it as a single type
        arg0 = non_none_args[0]
        if arg0 in builtin_to_datatype:
            # If it's a known built-in type, use its URI
            property_shape = PropertyShape(
                datatype=builtin_to_datatype[arg0]._id,  # type: ignore[arg-type]
                minCount=0,
                maxCount=1,
            )
        elif isinstance(arg0, Property):
            property_shape = PropertyShape(
                path=arg0._id,  # type: ignore[arg-type]
                minCount=0,
                maxCount=1,
            )
        elif isinstance(arg0, PropertyShape):
            property_shape = copy.copy(arg0)
            property_shape.minCount = 0
            property_shape.maxCount = 1

        elif isinstance(annotation, type):
            raise NotImplementedError(
                f"Optional user-defined class {annotation.__name__}"
            )

    # check for TypeVar
    elif isinstance(annotation, TypeVar):
        raise NotImplementedError(
            f"TypeVar type - {annotation.__name__}, Constraints: {annotation.__constraints__}"
        )

    # check for Any, no restriction on datatype or class, no restrictions on
    # minimum or maximum count
    elif annotation is Any:
        property_shape = PropertyShape(
            # minCount=0,
            # maxCount=1,
        )

    # if the annotation is a string then it's the name of a class, why it doesn't
    # appear at this point like an unresolved forward reference is a mystery
    elif isinstance(annotation, str):
        ref_thing = getattr(root, annotation, None)
        if inspect.isclass(ref_thing) and issubclass(ref_thing, Resource):
            assert isinstance(ref_thing._id, URIRef)
            property_shape = PropertyShape(
                class_=ref_thing._id,
                # minCount=0,
                # maxCount=1,
            )
        else:
            raise TypeError(f"unresolved, assumed class name: {annotation}")

    # Check for user-defined classes, annotation provides the class
    # reference, look up the class to get its URI
    elif isinstance(annotation, type):
        if root is None:
            raise TypeError(f"unable to resolve {annotation.__name__}")

        _log.debug(f"    - looking for {annotation} in {root._classes}")
        for class_uri, cls in root._classes.items():
            _log.debug(f"        - {class_uri} {cls} {cls.__mro__[1]}")

        # all of the classes are wrapped, so the class we are looking for
        # is the next hop down the chain.
        for class_uri, cls in root._classes.items():
            if annotation is cls.__mro__[1]:
                _log.debug(f"    - found class {cls}")
                property_shape = PropertyShape(
                    class_=class_uri,  # type: ignore[arg-type]
                    minCount=0,
                    maxCount=1,
                )
                break
        else:
            raise NotImplementedError(
                f"User-defined class {annotation.__name__} not found in model"
            )

    if not property_shape:
        # For more information about unknown types
        # Try to extract useful information from the annotation
        type_str = str(annotation)
        type_repr = repr(annotation)
        type_dict = (
            {k: v for k, v in annotation.__dict__.items() if not k.startswith("_")}
            if hasattr(annotation, "__dict__")
            else {}
        )
        dir_info = [attr for attr in dir(annotation) if not attr.startswith("_")]
        detailed_info = {
            "type_str": type_str,
            "type_repr": type_repr,
            "dictionary": type_dict,
            "attributes": dir_info,
        }
        raise NotImplementedError(
            f"Unknown annotation: {type(annotation)}\n{detailed_info}"
        )

    # constraints are the additional arguments to the Annotated[] instance
    # and can contain a URIRef or and instance of a Constraint
    for constraint in metadata:
        _log.debug(f"    - {constraint = }")
        if isinstance(constraint, URIRef):
            if property_shape.path is not None:
                raise ValueError(
                    f"property shape already has an ID: {property_shape.path}"
                )
            property_shape.path = constraint
        elif isinstance(constraint, Constraint):
            for attr in dir(constraint):
                if not attr.startswith("_"):
                    attr_value = getattr(constraint, attr)
                    _log.debug(f"    - {attr_value = }")
                    if attr_value is not None:
                        setattr(property_shape, attr, attr_value)
        elif isinstance(constraint, Property):
            if constraint._id is None:
                if property_shape.path is not None:
                    constraint._id = property_shape.path
            else:
                assert isinstance(constraint._id, URIRef)
                if property_shape.path is not None:
                    if property_shape.path != constraint._id:
                        raise ValueError("constraint and property ID conflict")
                else:
                    constraint._id = property_shape.path

            # provide the property reference to the caller
            property_shape.property_ = constraint

        elif inspect.isclass(constraint) and issubclass(constraint, Property):
            _log.debug(f"    - @4")
            # provide an instance of the property reference to the caller
            property_shape.property_ = constraint(property_shape.path)

        else:
            raise ValueError(f"constraint: {constraint}")
    _log.debug(f"    - {property_shape = }")

    return property_shape


def merge_mros(mros: list[list[type]]) -> list[type]:
    if not any(mros):
        return []
    for candidate, *_ in mros:
        if all(candidate not in tail for _, *tail in mros):
            return [candidate] + merge_mros(
                [tail if head is candidate else [head, *tail] for head, *tail in mros]
            )
    else:
        raise RuntimeError("no legal mro")


# pre-defined datatypes
Integer = Datatype(
    _id=XSD.integer,
    builtin_type=int,
)
Boolean = Datatype(
    _id=XSD.boolean,
    builtin_type=bool,
)
Float = Datatype(
    _id=XSD.double,
    builtin_type=float,
)
Datetime = Datatype(
    _id=XSD.dateTime,
    builtin_type=datetime.datetime,
)
String = StringDatatype()
AnyURI = AnyURIDatatype()

#
#    Resource
#

Model._add_class(Resource)
Resource._add_property("label", PropertyShape(path=RDFS.label, datatype=XSD.string))
Resource._add_property("comment", PropertyShape(path=RDFS.comment, datatype=XSD.string))
Resource._add_property("seeAlso", PropertyShape(path=RDFS.seeAlso, datatype=XSD.anyURI))
Resource._add_property(
    "isDefinedBy", PropertyShape(path=RDFS.isDefinedBy, datatype=XSD.anyURI)
)

#
#    Property
#

Model._add_class(Property)
Property._add_property("domain", PropertyShape(path=RDFS.domain, datatype=XSD.anyURI))
Property._add_property("range", PropertyShape(path=RDFS.range, datatype=XSD.anyURI))
Property._add_property(
    "subPropertyOf", PropertyShape(path=RDFS.subPropertyOf, datatype=XSD.anyURI)
)
Property._add_property(
    "inverseOf", PropertyShape(path=OWL.inverseOf, datatype=XSD.anyURI)
)

Model._add_class(FunctionalProperty)
Model._add_class(InverseFunctionalProperty)

#
#    Class
#

Model._add_class(Class)
Class._add_property(
    "subClassOf", PropertyShape(path=RDFS.subClassOf, datatype=XSD.anyURI)
)
