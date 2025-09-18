"""
FOAF - Friend of a Friend
"""
from typing import Annotated, cast, TYPE_CHECKING

from rdflib import FOAF as _FOAF
from rdfantic import (
    Model,
    Property,
    Resource,
    FunctionalProperty,
    InverseFunctionalProperty,
)
from rdfantic.shape import (
    PropertyShape,
    ValueTypeConstraint,
    CardinalityConstraint,
    StringBasedConstraint,
    OtherConstraint,
)

if not TYPE_CHECKING:

    def reveal_type(*args):
        pass


ex = Model._namespace


class FOAF(Model):
    class Agent(Resource):
        """
        The Agent class is the class of agents; things that do stuff. A well known
        sub-class is Person, representing people. Other kinds of agents include
        Organization and Group.
        """

        #TODO:	gender yahooChatID account birthday icqChatID aimChatID jabberID made mbox interest tipjar skypeID topic_interest age mbox_sha1sum status msnChatID openid weblog
        gender: Annotated[str, OtherConstraint()]  # in_=["male", "female", ...]

    img = Property(subPropertyOf=_FOAF.depiction)

    class Person(Agent):
        """
        The Person class represents people. Something is a Person if it is a person.
        We don't nitpic about whether they're alive, dead, real, or imaginary.
        """

        img: "FOAF.Image"
        knows: "FOAF.Person"
        myersBriggs: Annotated[str, StringBasedConstraint(pattern="^[EI][SN][TF][JP]$")]
        # TODO:	plan pastProject lastName family_name publications currentProject familyName firstName workInfoHomepage myersBriggs schoolHomepage img workplaceHomepage knows

    class Project(Resource):
        """
        The Project class represents the class of things that are 'projects'. These may
        be formal or informal, collective or individual. It is often useful to indicate
        the homepage of a Project.
        """

        pass

    class Organization(Agent):
        """
        This is a more 'solid' class than Group, which allows for more ad-hoc collections
        of individuals. These terms, like the corresponding natural language concepts,
        have some overlap, but different emphasis.
        """

        pass

    class Group(Agent):
        """
        The Group class represents a collection of individual agents (and may itself play
        the role of a Agent, ie. something that can perform actions).
        """

        member: "FOAF.Agent"

    page: "Document"
    # page: Annotated["Document", _FOAF.page]
    homepage: Annotated["Document", Property(subPropertyOf=_FOAF.page)]
    isPrimaryTopicOf: Annotated["Document", InverseFunctionalProperty]

    class Document(Resource):
        primaryTopic = FunctionalProperty(inverseOf=_FOAF.isPrimaryTopicOf)
        topic: Annotated["Resource", Property(inverseOf=_FOAF.page)]

    depiction: Annotated["Image", ValueTypeConstraint(class_=_FOAF.Image)]

    class Image(Document):
        """
        The class Image is a sub-class of Document corresponding to those documents which are images.
        """

        depicts = Property(inverseOf=_FOAF.depiction)
        thumbnail: "FOAF.Image"


m = FOAF()

print(f"{m._property_shapes = }")

a = m.Person()

print(m.serialize(format="turtle"))
# print(m._schema_graph.serialize(format="turtle"))
